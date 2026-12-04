from enum import Enum, auto
from typing import Any
from pydantic import BaseModel
from agent_common.models.message import Message


class ErrorDetail(BaseModel):
    code: int | str | None = None
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class ActionOnError(Enum):
    SWITCH_KEY = auto()
    RETRY = auto()


class ReasoningConfig(BaseModel):
    effort: str | None = None  # for openrouter
    exclude: bool = False


class LLMParameters(BaseModel):
    model: str
    messages: list[Message]
    temperature: float
    max_tokens: int
    # stop: list[str] = ["<end_code>"]
    session_id: str | None = None
    reasoning: ReasoningConfig | None = None
    reasoning_effort: str | None = None  # for google


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class Choice(BaseModel):
    index: int = 0
    message: Message
    finish_reason: str | None = None


class LLMResponse(BaseModel):
    id: str
    model: str
    choices: list[Choice]
    usage: Usage
    error: ErrorDetail | dict[str, Any] | str | None = None
