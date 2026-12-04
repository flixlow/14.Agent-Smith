class AgentError(Exception):
    """Application base exception."""


class ParsingError(AgentError):
    """Raised when a input file can't be parsed."""


class LLMClientError(AgentError):
    """Raised when the LLM client cannot complete a request."""


class MBPPAgentError(AgentError):
    """Raised when the config as face a problem."""


class SWEBenchAgentError(AgentError):
    """Raised when the config as face a problem."""


class DockerError(AgentError):
    """Raised when docker facing a problem."""
