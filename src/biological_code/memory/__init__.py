"""Memory module for Biological Code (horticultural research agent).

Provides a simple SessionMemory class that combines in-memory
conversation context with SQLite persistence.
"""

from biological_code.memory.manager import SessionMemory

__all__ = ["SessionMemory"]
