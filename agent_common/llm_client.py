import json
import logging
import os
import time
import uuid
from collections.abc import Iterator
from typing import Any

import dotenv
from pydantic import ValidationError
from requests import HTTPError, RequestException, Response, Session

from agent_common.enums import KEY_FORMAT
from agent_common.errors import LLMClientError
from agent_common.models import Message, StepMetrics
from agent_common.models.llm_client_model import (
    ActionOnError,
    ErrorResponse,
    LLMParameters,
    LLMResponse,
    ReasoningConfig,
)

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(
        self,
        model: str,
        url: str,
        max_tokens: int,
        max_input_tokens: int,
        max_output_tokens: int,
        temperature: float,
        timeout: int,
    ) -> None:
        dotenv.load_dotenv()

        self.model: str = model
        self.base_url: str = url.rstrip("/")
        self.url: str = self.base_url + "/chat/completions"

        self.max_tokens: int = max_tokens
        self.max_input_tokens: int = max_input_tokens
        self.max_output_tokens: int = max_output_tokens

        self.temperature: float = temperature
        self.timeout: int = timeout

        self.total_requests: int = 0
        self.retries: int = 0
        self.steps: list[StepMetrics] = []
        self.session_id: str = str(uuid.uuid4())
        self.payload: LLMParameters = self._init_payload()
        self.session: Session = Session()
        self.api_key_iterator: Iterator[str] = iter(
            self._list_api_keys(self._find_key_format(url)))
        self._get_next_api_key()
        self.start_time: float = time.time()

    @staticmethod
    def _extract_error(response: Response) -> str:
        try:
            return ErrorResponse.model_validate_json(
                response.content
            ).error.message
        except ValidationError:
            return response.text or ""

    @staticmethod
    def _find_key_format(url: str) -> str:
        key_format = KEY_FORMAT.get(url)
        if not key_format:
            raise LLMClientError(f"Unknown Provider: {url}")
        return key_format

    @staticmethod
    def _list_api_keys(key_format: str) -> list[str]:
        api_keys: list[str] = []

        for k, v in sorted(os.environ.items(), key=lambda x: x[0]):
            if k.startswith(key_format) and v.strip():
                api_keys.append(v)

        if not api_keys:
            raise LLMClientError("API_KEY is missing or empty. Check .env")

        return api_keys

    def _get_next_api_key(self) -> None:
        try:
            api_key = next(self.api_key_iterator)
            self.session.headers["Authorization"] = f"Bearer {api_key}"

        except StopIteration:
            raise LLMClientError("No available API_KEY left.")

    def _init_payload(self) -> LLMParameters:
        session_id: str | None = None
        reasoning_cfg: ReasoningConfig | None = None
        effort: str | None = None
        if "openrouter.ai" in self.url and "gemma" not in self.model:
            session_id = self.session_id
            reasoning_cfg = ReasoningConfig(effort="minimal", exclude=False)
        elif "googleapis.com" in self.url and "gemma" not in self.model:
            effort = "low"

        return LLMParameters(
            model=self.model,
            messages=[],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            session_id=session_id,
            reasoning=reasoning_cfg,
            reasoning_effort=effort,
        )

    def _remaining_output_budget(self) -> int:
        used = sum(step.output_tokens for step in self.steps)
        remaining = self.max_output_tokens - used
        if remaining < 42:
            raise LLMClientError(
                "Output token budget exhausted "
                f"({used}/{self.max_output_tokens})."
            )
        return min(self.max_tokens, remaining)

    def _build_request(self, messages: list[Message]) -> dict[str, Any]:
        self.payload.messages = messages
        self.payload.max_tokens = self._remaining_output_budget()
        payload = self.payload.model_dump(mode="json", exclude_none=True)
        logger.debug("LLM payload:\n%s", json.dumps(payload, indent=4))

        return {"url": self.url, "json": payload, "timeout": (5, 60)}

    def _save_step(self, response: LLMResponse, elapsed_ms: float) -> None:
        self._check_limits()

        raw_output = ""
        if response.choices:
            msg = response.choices[0].message
            raw_output = msg.content or msg.reasoning or ""

        step = StepMetrics(
            step=len(self.steps) + 1,
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            request_time_ms=elapsed_ms,
            api_url=self.base_url,
            model_name=self.model,
            llm_output=raw_output,
            retries=self.retries,
        )
        self.steps.append(step)

    def _handle_error(self, response: Response) -> ActionOnError:
        status = response.status_code
        error_msg = self._extract_error(response)

        match status:
            case 401 | 402:
                logger.warning(f"Code {status} ({error_msg}) -> switch key")
                return ActionOnError.SWITCH_KEY

            case 408 | 429:
                logger.warning(f"Code {status} ({error_msg}) -> retry")
                return ActionOnError.RETRY

            case _ if 500 <= status < 600:
                logger.warning(f"Code {status} ({error_msg}) -> server error")
                return ActionOnError.RETRY

            case _:
                raise LLMClientError(f"(Code {status}): {error_msg}")

    def _attempt(self, messages: list[Message]) -> ActionOnError | Response:
        self.total_requests += 1

        try:
            response = self.session.post(**self._build_request(messages))
            response.raise_for_status()
            return response

        except HTTPError as e:
            if e.response is not None:
                return self._handle_error(e.response)
            raise LLMClientError("HTTP error")

        except RequestException as e:
            logger.warning(f"Network error: {e}")
            return ActionOnError.RETRY

    def _post_with_retry(self, messages: list[Message]) -> Response:
        self.retries = 0
        key_failures = 0

        while True:
            match self._attempt(messages):
                case Response() as response:
                    return response

                case ActionOnError.RETRY:
                    self.retries += 1
                    key_failures += 1
                    if key_failures >= 3:
                        logger.warning("Max retries on this key -> switch key")
                        self._get_next_api_key()
                        key_failures = 0
                    else:
                        logger.info(f"retry in {5 * key_failures + 1}s")
                        time.sleep(5 * key_failures + 1)

                case ActionOnError.SWITCH_KEY:
                    self.retries += 1
                    self._get_next_api_key()
                    key_failures = 0

    def _parse_response(self, http_response: Response) -> LLMResponse | None:
        try:
            return LLMResponse.model_validate_json(http_response.content)
        except ValidationError as e:
            for error in e.errors():
                field = ".".join(map(str, error["loc"]))
                msg = error["msg"]
                logger.warning(f"Invalid API response format: {field}: {msg}")
            return None

    def _check_limits(self) -> None:
        elapsed_time = (time.time() - self.start_time)
        total_input_tokens = sum(step.input_tokens for step in self.steps)

        if elapsed_time > self.timeout:
            raise LLMClientError("Timeout exhausted.")
        if total_input_tokens > self.max_input_tokens:
            raise LLMClientError("input tokens budget exceeded.")

    def call_llm(self, messages: list[Message]) -> Message | None:
        start = time.time()
        http_response: Response = self._post_with_retry(messages)

        response = self._parse_response(http_response)
        if response is None:
            return None

        self._save_step(response, (time.time() - start) * 1000)
        logger.debug(f"Response:\n {response.model_dump_json(indent=4)}")

        if not response.choices:
            logger.warning("Empty choices list received.")
            return None
        return response.choices[0].message

    def close(self) -> None:
        self.session.close()
