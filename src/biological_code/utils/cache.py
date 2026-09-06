"""Simple result cache for tool calls — no heavy LRU/TTL/disk persistence."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

# Default TTL in seconds (None = no expiration)
DEFAULT_TTL = 3600


class SimpleCache:
    """Minimal dict-based cache with optional TTL."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str, ttl: int | None = None) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        ts, value = entry
        if ttl is not None and time.time() - ts > ttl:
            del self._store[key]
            self.misses += 1
            return None
        self.hits += 1
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.time(), value)

    def clear(self) -> None:
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)


# Singleton
_cache = SimpleCache()


def get_cache() -> SimpleCache:
    return _cache


def cached_tool(ttl: int | None = DEFAULT_TTL):
    """Decorator that caches tool call results by (tool_name, args_hash)."""
    def decorator(fn: Callable):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            key_data = {"fn": fn.__name__, "args": args, "kwargs": dict(sorted(kwargs.items()))}
            key = hashlib.sha256(json.dumps(key_data, sort_keys=True, default=str).encode()).hexdigest()[:16]
            cached = _cache.get(key, ttl)
            if cached is not None:
                return cached
            result = fn(*args, **kwargs)
            _cache.set(key, result)
            return result
        return wrapper
    return decorator
