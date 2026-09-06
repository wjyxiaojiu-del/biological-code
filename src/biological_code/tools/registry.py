"""Tool registry with Pydantic-generated JSON Schema for OpenAI function calling."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, create_model

from biological_code.exceptions import ToolError


def _build_schema(func: Callable, name: str, description: str) -> dict[str, Any]:
    """Generate OpenAI-compatible function schema from type hints + docstring."""
    hints = inspect.signature(func).parameters
    properties: dict[str, Any] = {}
    required: list[str] = []

    for param_name, param in hints.items():
        if param_name == "self":
            continue
        if param.annotation is not inspect.Parameter.empty:
            try:
                model = create_model("_P", **{param_name: (param.annotation, ...)})
                json_schema = model.model_json_schema()
                prop_schema = json_schema.get("properties", {}).get(param_name, {"type": "string"})
            except Exception:
                prop_schema = {"type": "string"}
            prop_schema["description"] = param_name
        else:
            prop_schema = {"type": "string", "description": param_name}

        properties[param_name] = prop_schema
        if param.default is inspect.Parameter.empty:
            required.append(param_name)

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


class ToolRegistry:
    """Registry of all @hort_tool-decorated functions."""

    def __init__(self) -> None:
        self._tools: dict[str, Callable] = {}
        self._schemas: list[dict[str, Any]] = []

    def register(self, func: Callable, name: str, description: str) -> None:
        schema = _build_schema(func, name, description)
        self._tools[name] = func
        self._schemas.append(schema)

    @property
    def schemas(self) -> list[dict[str, Any]]:
        return list(self._schemas)

    def call(self, name: str, **kwargs: Any) -> Any:
        func = self._tools.get(name)
        if func is None:
            raise ToolError(name, f"Tool '{name}' not found in registry")
        return func(**kwargs)

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {"name": s["function"]["name"], "description": s["function"]["description"]}
            for s in self._schemas
        ]


_registry = ToolRegistry()


def get_registry() -> ToolRegistry:
    return _registry


def hort_tool(
    name: str | None = None,
    description: str | None = None,
    category: str = "general",
) -> Callable:
    """Decorator to register a function as a horticultural tool."""

    def decorator(func: Callable) -> Callable:
        tool_name = name or func.__name__
        tool_desc = description or (func.__doc__ or "").split("\n")[0].strip()
        _registry.register(func, tool_name, tool_desc)
        return func

    return decorator


# Backward compatibility alias
bio_tool = hort_tool
