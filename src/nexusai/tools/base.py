"""Base tool definitions and helper decorators."""

from __future__ import annotations

import inspect
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional


class BaseTool(ABC):
    """Abstract base class for all agent executable tools."""

    name: str
    description: str
    parameters: Dict[str, Any]

    def __init__(
        self,
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ):
        if name:
            self.name = name
        if description:
            self.description = description
        self.parameters = parameters or {}

    @abstractmethod
    def run(self, **kwargs: Any) -> Any:
        """Execute the tool action with given parameters."""
        pass

    def to_schema(self) -> Dict[str, Any]:
        """Output JSON schema definition compatible with standard LLM function calling."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
                or {
                    "type": "object",
                    "properties": {},
                },
            },
        }


class FunctionTool(BaseTool):
    """Wraps a regular Python callable as an agent tool."""

    def __init__(
        self,
        func: Callable[..., Any],
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ):
        fn_name = name or func.__name__
        fn_desc = description or (func.__doc__ or "").strip() or f"Execute {fn_name}"
        super().__init__(name=fn_name, description=fn_desc, parameters=parameters)
        self.func = func

    def run(self, **kwargs: Any) -> Any:
        return self.func(**kwargs)


def tool(
    name: Optional[str] = None,
    description: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None,
) -> Callable[[Callable[..., Any]], FunctionTool]:
    """Decorator to transform a function into a BaseTool instance."""

    def decorator(fn: Callable[..., Any]) -> FunctionTool:
        return FunctionTool(
            func=fn,
            name=name or fn.__name__,
            description=description or inspect.getdoc(fn),
            parameters=parameters,
        )

    return decorator
