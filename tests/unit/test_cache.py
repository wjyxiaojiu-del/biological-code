"""Unit tests for result caching."""

import time
import pytest

from biological_code.utils.cache import ResultCache, cached_tool, _SENTINEL


class TestResultCache:
    """Tests for ResultCache."""

    def test_set_and_get(self) -> None:
        cache = ResultCache(max_size=10, ttl_seconds=60)
        cache.set("tool_a", {"q": "test"}, {"result": 42})

        hit = cache.get("tool_a", {"q": "test"})
        assert hit == {"result": 42}

    def test_cache_miss(self) -> None:
        cache = ResultCache()
        miss = cache.get("tool_a", {"q": "missing"})
        assert miss is _SENTINEL

    def test_ttl_expiration(self) -> None:
        cache = ResultCache(ttl_seconds=0)  # Immediate expiration
        cache.set("tool", {"x": 1}, "value")
        time.sleep(0.01)
        miss = cache.get("tool", {"x": 1})
        assert miss is _SENTINEL

    def test_lru_eviction(self) -> None:
        cache = ResultCache(max_size=2)
        cache.set("t", {"a": 1}, "v1")
        cache.set("t", {"a": 2}, "v2")
        cache.set("t", {"a": 3}, "v3")  # Evicts oldest

        assert cache.get("t", {"a": 1}) is _SENTINEL  # Evicted
        assert cache.get("t", {"a": 2}) == "v2"
        assert cache.get("t", {"a": 3}) == "v3"

    def test_clear(self) -> None:
        cache = ResultCache()
        cache.set("t", {"x": 1}, "val")
        cache.clear()
        assert cache.get("t", {"x": 1}) is _SENTINEL

    def test_stats(self) -> None:
        cache = ResultCache()
        cache.set("t", {"x": 1}, "val")
        cache.get("t", {"x": 1})  # hit
        cache.get("t", {"x": 2})  # miss

        stats = cache.stats
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["size"] == 1

    def test_invalidate(self) -> None:
        cache = ResultCache()
        cache.set("t", {"x": 1}, "val")
        cache.invalidate("t", {"x": 1})
        assert cache.get("t", {"x": 1}) is _SENTINEL


class TestCachedToolDecorator:
    """Tests for the @cached_tool decorator."""

    def test_caches_result(self) -> None:
        call_count = 0

        @cached_tool()
        def my_tool(query: str) -> dict:
            nonlocal call_count
            call_count += 1
            return {"result": query}

        my_tool("test")
        my_tool("test")
        assert call_count == 1  # Second call should be cached

        my_tool("other")
        assert call_count == 2

    def test_different_args_different_cache(self) -> None:
        call_count = 0

        @cached_tool()
        def my_tool(a: int, b: int = 10) -> int:
            nonlocal call_count
            call_count += 1
            return a + b

        my_tool(1, b=2)
        my_tool(1, b=3)
        assert call_count == 2

    def test_cache_clear(self) -> None:
        call_count = 0

        @cached_tool()
        def my_tool(x: int) -> int:
            nonlocal call_count
            call_count += 1
            return x * 2

        my_tool(5)
        my_tool.cache_clear()
        my_tool(5)
        assert call_count == 2
