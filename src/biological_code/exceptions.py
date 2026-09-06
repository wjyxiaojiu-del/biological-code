"""Exceptions for Horticulture Code."""


class HortError(Exception):
    """Base exception for all Horticulture Code errors."""
    pass


class ToolError(HortError):
    """Raised when a tool fails to execute."""

    def __init__(self, tool_name: str, message: str):
        self.tool_name = tool_name
        super().__init__(f"Tool '{tool_name}' failed: {message}")


class LLMError(HortError):
    """Raised when LLM API call fails."""
    pass
