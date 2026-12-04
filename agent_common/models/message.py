from enum import Enum
from pydantic import BaseModel
from agent_common.enums import Role


class AgentMsg(Enum):
    MAX_ITERATIONS = "Max iterations reached without calling final_answer."
    DEFAULT_ASSERT_ERROR = "AssertionError: test condition returned False."
    CONFIG_FAILURE = "Configuration failure: {error}"


class Message(BaseModel):
    role: Role
    content: str | None = None
    reasoning: str | None = None


class TextMessage(Message):
    content: str
