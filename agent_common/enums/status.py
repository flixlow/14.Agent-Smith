from enum import Enum, auto


class Status(Enum):
    NEUTRAL = auto()
    NO_ANSWER = auto()
    NO_CODE = auto()
    NO_OUTPUT = auto()
    CRASH = auto()
    OUTPUT = auto()
    ASSERT_CRASH = auto()
    TESTS_PASSED = auto()
    FINAL_ANSWER_CRASH = auto()
    NO_FINAL_ANSWER = auto()
    FINISHED = auto()
    LLM_ERROR = auto()
