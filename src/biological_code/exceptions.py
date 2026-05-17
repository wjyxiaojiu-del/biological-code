"""Custom exceptions for Biological Code."""


class BiologicalCodeError(Exception):
    """Base exception for all Biological Code errors."""

    pass


class ToolError(BiologicalCodeError):
    """Raised when a biological tool fails to execute."""

    def __init__(self, tool_name: str, message: str, original_error: Exception | None = None):
        self.tool_name = tool_name
        self.original_error = original_error
        super().__init__(f"Tool '{tool_name}' failed: {message}")


class ToolTimeoutError(ToolError):
    """Raised when a tool execution times out."""

    pass


class ToolRateLimitError(ToolError):
    """Raised when a tool hits rate limit."""

    pass


class AgentError(BiologicalCodeError):
    """Raised when the Agent loop encounters an unrecoverable error."""

    pass


class LLMError(BiologicalCodeError):
    """Raised when LLM API call fails."""

    pass


class MemoryError(BiologicalCodeError):
    """Raised when memory operations fail."""

    pass


class ValidationError(BiologicalCodeError):
    """Raised when user input or tool parameters are invalid."""

    pass
