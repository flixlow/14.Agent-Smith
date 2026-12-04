import logging
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Generic

from agent_common.enums import Role, Status
from agent_common.errors import AgentError, LLMClientError
from agent_common.extractor import Extractor
from agent_common.llm_client import LLMClient
from agent_common.models import (
    AgentConfig,
    AgentMsg,
    Message,
    SolutionOutput,
    TaskInputT,
)
from sandbox import Sandbox

logger = logging.getLogger(__name__)


class Agent(ABC, Generic[TaskInputT]):
    # Dependencies
    client: LLMClient
    extractor: Extractor
    sandbox: Sandbox

    # Configuration
    output_file: str
    benchmark: str
    config_model: type[AgentConfig]
    config: AgentConfig

    # Runtime state
    history: list[Message]
    task: TaskInputT
    stdout: str
    stderr: str
    solution: str
    status: Status

    def __init__(
            self,
            client: LLMClient,
            extractor: Extractor,
            sandbox: Sandbox,
            output_file: str,
            config: AgentConfig) -> None:

        self.client = client
        self.extractor = extractor
        self.sandbox = sandbox
        self.output_file = output_file
        self.config: AgentConfig = config

    @property
    @abstractmethod
    def task_id(self) -> str: ...

    @abstractmethod
    def get_system_prompt(self) -> str: ...

    @abstractmethod
    def initialize(self, task: TaskInputT) -> None: ...

    @abstractmethod
    def thought(self) -> None: ...

    @abstractmethod
    def extracting(self) -> None: ...

    @abstractmethod
    def acting(self) -> None: ...

    @abstractmethod
    def observation(self) -> None: ...

    @abstractmethod
    def _update_history(self, assistant_reply: str, user_msg: Message) -> None:
        ...

    def set_status(self, status: Status) -> None:
        if self.status == Status.NEUTRAL or status == Status.NEUTRAL:
            self.status = status

    def _record_sandbox_step(
        self, code: str, stdout: str, stderr: str
    ) -> None:
        if self.client.steps:
            step = self.client.steps[-1]
            step.sandbox_input = code
            if stdout and stderr:
                step.sandbox_output = f"{stdout}\n{stderr}"
            elif stdout:
                step.sandbox_output = stdout
            else:
                step.sandbox_output = stderr

    def save_solution(self, solution: SolutionOutput) -> None:
        try:
            target_file = Path(self.output_file)
            cache_dir = target_file.parent
            cache_dir.mkdir(parents=True, exist_ok=True)
            with open(target_file, "w", encoding="utf-8") as f:
                f.write(solution.model_dump_json(indent=4))

        except OSError as error:
            msg = AgentMsg.CONFIG_FAILURE.value.format(error=error)
            raise AgentError(msg)

    def generate_solution(self) -> None:
        steps = self.client.steps
        success = bool(self.solution)

        solution = SolutionOutput(
            task_id=self.task_id,
            benchmark=self.benchmark,
            success=success,
            solution=self.solution,
            iterations=len(steps),
            total_requests=self.client.total_requests,
            total_input_tokens=sum(step.input_tokens for step in steps),
            total_output_tokens=sum(step.output_tokens for step in steps),
            total_time_seconds=round(time.time() - self.client.start_time, 2),
            steps=steps,
            system_prompt=self.get_system_prompt(),
            error=(None if success else (
                self.stderr or AgentMsg.MAX_ITERATIONS.value)))
        logger.info(solution)
        self.save_solution(solution)

    def run(self, task: TaskInputT) -> None:
        self.status = Status.NEUTRAL
        self.solution = ""
        self.stderr = ""

        self.initialize(task)

        try:
            for _ in range(self.config.max_iterations):
                self.set_status(Status.NEUTRAL)

                self.thought()

                self.extracting()

                self.acting()

                self.observation()

                if self.status == Status.FINISHED:
                    break

        except LLMClientError as error:
            logger.error(f"LLM client error: {error}")
            self.stderr = str(error)

        finally:
            self.generate_solution()
