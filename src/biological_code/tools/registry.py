"""Tool registration framework with automatic JSON Schema generation."""

import inspect
from typing import Any, Callable

from pydantic import BaseModel, create_model

from biological_code.exceptions import ToolError, ValidationError


class ToolMetadata:
    """Metadata for a registered biological tool."""

    def __init__(
        self,
        name: str,
        description: str,
        func: Callable[..., Any],
        params_model: type[BaseModel],
    ):
        self.name = name
        self.description = description
        self.func = func
        self.params_model = params_model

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
        """Validate arguments and execute the tool."""
        try:
            validated = self.params_model(**arguments)
            return self.func(**validated.model_dump())
        except Exception as e:
            if isinstance(e, ToolError):
                raise
            raise ValidationError(
                f"Invalid parameters for tool '{self.name}': {e}"
            ) from e


class ToolRegistry:
    """Central registry for all biological tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolMetadata] = {}

    def register(self, tool: ToolMetadata) -> None:
        """Register a tool."""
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

    @property
    def schemas(self) -> list[dict[str, Any]]:
        """Return OpenAI-compatible schemas for all tools."""
        return [tool.schema for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> Any:
        """Execute a tool by name with validated arguments."""
        tool = self.get(name)
        return tool.validate_and_run(arguments)


# Global singleton registry
_registry = ToolRegistry()


def get_registry() -> ToolRegistry:
    """Return the global tool registry."""
    return _registry


def bio_tool(
    name: str | None = None,
    description: str | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to register a function as a biological tool.

    Automatically generates a Pydantic model from type hints for validation.

    Example:
        @bio_tool(
            name="search_pubmed",
            description="Search PubMed for scientific literature"
        )
        def search_pubmed(query: str, max_results: int = 10) -> dict:
            ...
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        tool_name = name or func.__name__
        tool_description = description or (func.__doc__ or "").strip()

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
        )

        _registry.register(metadata)
        return func

    return decorator
