"""Result caching for biological tool calls.

Provides in-memory LRU cache with TTL for reducing redundant API calls
to external databases (NCBI, UniProt, KEGG, AlphaFold).
"""

import hashlib
import json
import time
from collections import OrderedDict
from functools import wraps
from threading import Lock
from typing import Any, Callable


class ResultCache:
    """Thread-safe LRU cache with TTL expiration.

    Caches tool results keyed by a hash of (tool_name, sorted arguments).
    Entries expire after `ttl_seconds` and the cache evicts oldest
    entries when `max_size` is exceeded.
    """

    def __init__(self, max_size: int = 256, ttl_seconds: int = 600) -> None:
        self._cache: OrderedDict[str, tuple[float, Any, int | None]] = OrderedDict()
        self._max_size = max_size
        self._ttl = ttl_seconds
        self._lock = Lock()
        self._hits = 0
        self._misses = 0

    def _make_key(self, tool_name: str, kwargs: dict[str, Any]) -> str:
        """Generate deterministic cache key."""
        raw = json.dumps(
            {"tool": tool_name, "args": kwargs},
            sort_keys=True,
            default=str,
        )
        return hashlib.md5(raw.encode()).hexdigest()

    def get(self, tool_name: str, kwargs: dict[str, Any]) -> Any:
        """Look up cached result. Returns _SENTINEL if not found."""
        key = self._make_key(tool_name, kwargs)

        with self._lock:
            if key not in self._cache:
                self._misses += 1
                return _SENTINEL

            ts, value, entry_ttl = self._cache[key]
            effective_ttl = entry_ttl if entry_ttl is not None else self._ttl
            if time.time() - ts > effective_ttl:
                # Expired
                del self._cache[key]
                self._misses += 1
                return _SENTINEL

            # Move to end (most recently used)
            self._cache.move_to_end(key)
            self._hits += 1
            return value

    def set(self, tool_name: str, kwargs: dict[str, Any], value: Any, ttl: int | None = None) -> None:
        """Store a result in cache.

        Args:
            tool_name: Name of the tool.
            kwargs: Tool arguments.
            value: Result to cache.
            ttl: Optional per-entry TTL override (seconds). None uses the cache default.
        """
        key = self._make_key(tool_name, kwargs)

        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = (time.time(), value, ttl)

            # Evict oldest if over capacity
            while len(self._cache) > self._max_size:
                self._cache.popitem(last=False)

    def invalidate(self, tool_name: str, kwargs: dict[str, Any]) -> None:
        """Remove a specific entry from cache."""
        key = self._make_key(tool_name, kwargs)
        with self._lock:
            self._cache.pop(key, None)

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    @property
    def stats(self) -> dict[str, Any]:
        """Return cache hit/miss statistics."""
        total = self._hits + self._misses
        return {
            "size": len(self._cache),
            "max_size": self._max_size,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": round(self._hits / total, 3) if total > 0 else 0.0,
        }


class _Sentinel:
    """Marker for cache miss."""


_SENTINEL = _Sentinel()


# Global cache instance shared by all tools
_global_cache = ResultCache()


def get_cache() -> ResultCache:
    """Return the global tool result cache."""
    return _global_cache


def cached_tool(
    ttl: int | None = None,
    cache_instance: ResultCache | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator that caches tool function results.

    Args:
        ttl: Override TTL in seconds for this specific tool.
        cache_instance: Override cache instance (default: global cache).

    Usage:
        @bio_tool(name="search_pubmed", description="...")
        @cached_tool(ttl=300)
        def search_pubmed(query: str, max_results: int = 10) -> dict:
            ...
    """
    import inspect

    cache = cache_instance or _global_cache

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        # Cache signature at decoration time (not per-call)
        sig = inspect.signature(func)

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Build a cache-friendly kwargs dict from positional + keyword args
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            cache_kwargs = dict(bound.arguments)

            # Check cache
            hit = cache.get(func.__name__, cache_kwargs)
            if not isinstance(hit, _Sentinel):
                return hit

            # Cache miss — call the real function
            result = func(*args, **kwargs)

            # Store in cache (only cache successful results)
            cache.set(func.__name__, cache_kwargs, result, ttl=ttl)
            return result

        # Expose cache control on the wrapper
        wrapper.cache_clear = lambda: cache.clear()  # type: ignore
        wrapper.cache_stats = lambda: cache.stats  # type: ignore
        return wrapper

    return decorator
