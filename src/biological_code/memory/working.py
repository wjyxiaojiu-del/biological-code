"""Working memory: short-term conversation context."""

from collections import deque
from typing import Any


class WorkingMemory:
    """Maintains recent conversation history for the current session.

    Uses a sliding window approach: stores last N message pairs,
    with automatic summarization when limit is exceeded.
    """

    def __init__(self, max_turns: int = 10) -> None:
        self.max_turns = max_turns
        self.messages: deque[dict[str, str]] = deque(maxlen=max_turns * 2)
        self.metadata: dict[str, Any] = {}

    def add_user_message(self, content: str) -> None:
        """Add a user message."""
        self.messages.append({"role": "user", "content": content})

    def add_assistant_message(self, content: str) -> None:
        """Add an assistant message."""
        self.messages.append({"role": "assistant", "content": content})

    def add_system_message(self, content: str) -> None:
        """Add a system message (e.g., tool observation)."""
        self.messages.append({"role": "system", "content": content})

    def get_context(self) -> list[dict[str, str]]:
        """Return current conversation context as message list."""
        return list(self.messages)

    def set_context(self, key: str, value: Any) -> None:
        """Store session-level context (e.g., current gene, organism)."""
        self.metadata[key] = value

    def get_context_value(self, key: str, default: Any = None) -> Any:
        """Retrieve session context."""
        return self.metadata.get(key, default)

    def clear(self) -> None:
        """Clear all working memory."""
        self.messages.clear()
        self.metadata.clear()

    @property
    def turn_count(self) -> int:
        """Return number of conversation turns."""
        return len(self.messages) // 2
