"""Tool registration framework with automatic JSON Schema generation.

Supports tool categorization by agent domain, call logging for evaluation,
and automatic parameter validation via Pydantic.
"""

import inspect
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, ParamSpec, TypeVar

from pydantic import BaseModel, create_model

from biological_code.exceptions import ToolError, ValidationError

logger = logging.getLogger(__name__)

# Valid agent categories for tool classification
AGENT_CATEGORIES = {"literature", "experiment", "bioinfo", "general"}


@dataclass
class ToolCallRecord:
    """Record of a single tool invocation for evaluation and debugging."""

    tool_name: str
    agent: str
    arguments: dict[str, Any]
    success: bool
    latency_ms: float
    result_summary: str = ""
    error: str = ""


class ToolCallLog:
    """Accumulator for tool call records within a session."""

    def __init__(self) -> None:
        self._records: list[ToolCallRecord] = []
        self._lock = threading.Lock()

    @property
    def records(self) -> list[ToolCallRecord]:
        with self._lock:
            return self._records.copy()

    def add(self, record: ToolCallRecord) -> None:
        with self._lock:
            self._records.append(record)

    def clear(self) -> None:
        with self._lock:
            self._records.clear()

    def to_dicts(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "tool": r.tool_name,
                    "agent": r.agent,
                    "arguments": r.arguments,
                    "success": r.success,
                    "latency_ms": round(r.latency_ms, 1),
                    "result_summary": r.result_summary[:200],
                    "error": r.error,
                }
                for r in self._records
            ]

    def summary(self) -> dict[str, Any]:
        with self._lock:
            total = len(self._records)
            success = sum(1 for r in self._records if r.success)
            return {
                "total_calls": total,
                "success_count": success,
                "failure_count": total - success,
                "avg_latency_ms": (
                    round(sum(r.latency_ms for r in self._records) / total, 1)
                    if total > 0 else 0
                ),
                "tools_used": list({r.tool_name for r in self._records}),
            }


# Global call log singleton
_call_log = ToolCallLog()


def get_call_log() -> ToolCallLog:
    """Return the global tool call log."""
    return _call_log


class ToolMetadata:
    """Metadata for a registered biological tool."""

    def __init__(
        self,
        name: str,
        description: str,
        func: Callable[..., Any],
        params_model: type[BaseModel],
        agent: str = "general",
    ):
        self.name = name
        self.description = description
        self.func = func
        self.params_model = params_model
        self.agent = agent

    @property
    def schema(self) -> dict[str, Any]:
        """Return OpenAI-compatible function schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.params_model.model_json_schema(),
            },
        }

    def validate_and_run(self, arguments: dict[str, Any]) -> Any:
        """Validate arguments and execute the tool, logging the call."""
        start = time.monotonic()
        try:
            validated = self.params_model(**arguments)
            result = self.func(**validated.model_dump())
            elapsed = (time.monotonic() - start) * 1000
            result_str = json.dumps(result, ensure_ascii=False, default=str)[:300]
            _call_log.add(ToolCallRecord(
                tool_name=self.name,
                agent=self.agent,
                arguments=arguments,
                success=True,
                latency_ms=elapsed,
                result_summary=result_str,
            ))
            return result
        except Exception as e:
            elapsed = (time.monotonic() - start) * 1000
            _call_log.add(ToolCallRecord(
                tool_name=self.name,
                agent=self.agent,
                arguments=arguments,
                success=False,
                latency_ms=elapsed,
                error=str(e),
            ))
            if isinstance(e, ToolError):
                raise
            raise ValidationError(
                f"Invalid parameters for tool '{self.name}': {e}"
            ) from e


# Lock for thread-safe registration during import-time decoration
_registry_lock = threading.Lock()


class ToolRegistry:
    """Central registry for all biological tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolMetadata] = {}

    def register(self, tool: ToolMetadata) -> None:
        """Register a tool (thread-safe)."""
        with _registry_lock:
            if tool.name in self._tools:
                raise ValueError(f"Tool '{tool.name}' is already registered")
            self._tools[tool.name] = tool

    def get(self, name: str) -> ToolMetadata:
        """Get a tool by name."""
        if name not in self._tools:
            raise ToolError(name, f"Tool '{name}' not found in registry")
        return self._tools[name]

    def list_tools(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def list_tools_by_agent(self, agent: str) -> list[str]:
        """List tool names filtered by agent category."""
        return [t.name for t in self._tools.values() if t.agent == agent]

    @property
    def schemas(self) -> list[dict[str, Any]]:
        """Return OpenAI-compatible schemas for all tools."""
        return [tool.schema for tool in self._tools.values()]

    def schemas_for_agent(self, agent: str) -> list[dict[str, Any]]:
        """Return schemas filtered to a specific agent category."""
        return [tool.schema for tool in self._tools.values() if tool.agent == agent]

    def execute(self, name: str, arguments: dict[str, Any]) -> Any:
        """Execute a tool by name with validated arguments."""
        tool = self.get(name)
        return tool.validate_and_run(arguments)


# Global singleton registry
_registry = ToolRegistry()


def get_registry() -> ToolRegistry:
    """Return the global tool registry."""
    return _registry


P = ParamSpec("P")
R = TypeVar("R")


def bio_tool(
    name: str | None = None,
    description: str | None = None,
    agent: str = "general",
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorator to register a function as a biological tool.

    Automatically generates a Pydantic model from type hints for validation.
    Classifies the tool by agent domain for routing and evaluation.

    Args:
        name: Tool name (defaults to function name).
        description: Tool description (defaults to docstring).
        agent: Agent category — one of 'literature', 'experiment',
               'bioinfo', or 'general'.

    Example:
        @bio_tool(
            name="search_pubmed",
            description="Search PubMed for scientific literature",
            agent="literature",
        )
        def search_pubmed(query: str, max_results: int = 10) -> dict:
            ...
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        tool_name = name or func.__name__
        tool_description = description or (func.__doc__ or "").strip()

        if agent not in AGENT_CATEGORIES:
            logger.warning(
                f"Tool '{tool_name}' has unknown agent category '{agent}'. "
                f"Valid categories: {AGENT_CATEGORIES}"
            )

        # Build Pydantic model from function signature
        sig = inspect.signature(func)
        fields: dict[str, Any] = {}
        for param_name, param in sig.parameters.items():
            annotation = param.annotation
            if annotation is inspect.Parameter.empty:
                annotation = Any

            default = param.default
            if default is inspect.Parameter.empty:
                fields[param_name] = (annotation, ...)
            else:
                fields[param_name] = (annotation, default)

        params_model = create_model(
            f"{tool_name}_params",
            **fields,
            __base__=BaseModel,
        )

        metadata = ToolMetadata(
            name=tool_name,
            description=tool_description,
            func=func,
            params_model=params_model,
            agent=agent,
        )

        _registry.register(metadata)
        return func

    return decorator
