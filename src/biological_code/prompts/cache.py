"""System Prompt Cache for reducing compilation overhead."""

import hashlib
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from biological_code.config import get_settings

# Jinja2 environment for template rendering
_template_dir = Path(__file__).parent / "system"
_jinja_env: Environment | None = None


def _get_jinja_env() -> Environment:
    """Lazy-init Jinja2 environment."""
    global _jinja_env
    if _jinja_env is None:
        _template_dir.mkdir(parents=True, exist_ok=True)
        _jinja_env = Environment(
            loader=FileSystemLoader(str(_template_dir)),
            autoescape=select_autoescape(),
            trim_blocks=True,
            lstrip_blocks=True,
        )
    return _jinja_env


class PromptCache:
    """Caches compiled system prompts to avoid repeated template rendering.

    Key features:
    - Hash-based cache invalidation when tools/config change
    - LRU in-memory cache for hot prompts
    - Optional disk cache for cold starts
    """

    def __init__(self, max_size: int = 128) -> None:
        self._memory_cache: dict[str, str] = {}
        self._max_size = max_size
        self._settings = get_settings()

    def _make_key(
        self,
        template_name: str,
        tools_hash: str,
        extra_context: dict | None = None,
    ) -> str:
        """Generate deterministic cache key."""
        key_data = f"{template_name}:{tools_hash}:{sorted((extra_context or {}).items())}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:32]

    def get(
        self,
        template_name: str,
        tools: list[dict] | None = None,
        extra_context: dict | None = None,
    ) -> str | None:
        """Get cached prompt if available."""
        tools_hash = self._hash_tools(tools or [])
        key = self._make_key(template_name, tools_hash, extra_context)
        return self._memory_cache.get(key)

    def set(
        self,
        template_name: str,
        content: str,
        tools: list[dict] | None = None,
        extra_context: dict | None = None,
    ) -> None:
        """Store prompt in cache."""
        if len(self._memory_cache) >= self._max_size:
            # Simple FIFO eviction
            oldest_key = next(iter(self._memory_cache))
            del self._memory_cache[oldest_key]

        tools_hash = self._hash_tools(tools or [])
        key = self._make_key(template_name, tools_hash, extra_context)
        self._memory_cache[key] = content

    def compile(
        self,
        template_name: str,
        tools: list[dict] | None = None,
        extra_context: dict | None = None,
    ) -> str:
        """Compile a system prompt from template, using cache if available.

        Args:
            template_name: Name of the Jinja2 template file (e.g., 'experiment.j2').
            tools: List of tool schemas to inject.
            extra_context: Additional template variables.

        Returns:
            Compiled prompt string.
        """
        # Check cache first
        cached = self.get(template_name, tools, extra_context)
        if cached:
            return cached

        # Compile from template
        env = _get_jinja_env()
        try:
            template = env.get_template(template_name)
        except Exception:
            # Fallback: if template doesn't exist yet, use inline default
            content = self._default_prompt(template_name, tools)
        else:
            ctx = {
                "tools": tools or [],
                "env": self._settings.env,
            }
            if extra_context:
                ctx.update(extra_context)
            content = template.render(ctx)

        # Store in cache
        self.set(template_name, content, tools, extra_context)
        return content

    @staticmethod
    def _hash_tools(tools: list[dict]) -> str:
        """Create a hash representing tool definitions."""
        import json
        return hashlib.sha256(
            json.dumps(tools, sort_keys=True).encode()
        ).hexdigest()[:16]

    def _default_prompt(self, name: str, tools: list[dict] | None = None) -> str:
        """Fallback inline prompt when template file is missing."""
        tool_list = "\n".join(
            f"- {t.get('function', {}).get('name', 'unknown')}: "
            f"{t.get('function', {}).get('description', '')}"
            for t in (tools or [])
        )

        return f"""You are Biological Code, an expert biological research assistant.

## Available Tools
{tool_list or "(No tools loaded)"}

## Guidelines
- Think step by step
- Use tools when you need external data
- Always cite sources (PMID, UniProt ID, etc.)
- If unsure, say so rather than make things up
"""
