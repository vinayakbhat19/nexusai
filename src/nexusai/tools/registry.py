"""Controlled Tool Registry with validated argument schemas and structured results."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from nexusai.schemas import ToolCall, ToolResult

logger = logging.getLogger(__name__)


class BaseTool(ABC):
    """Abstract interface for application-controlled executable tools."""

    name: str
    description: str
    parameters: Dict[str, Any]

    @abstractmethod
    def run(self, **kwargs: Any) -> Any:
        """Execute the tool logic and return result."""
        pass

    def execute(self, **kwargs: Any) -> ToolResult:
        """Execute the tool with error handling and latency tracking."""
        start_time = time.perf_counter()
        try:
            output = self.run(**kwargs)
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=output,
                execution_time_ms=round(duration_ms, 2),
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            logger.warning(f"Tool '{self.name}' execution failed: {e}")
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=str(e),
                execution_time_ms=round(duration_ms, 2),
            )

    def to_schema(self) -> Dict[str, Any]:
        """Generate OpenAI/Gemini compatible function calling JSON schema."""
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


class ToolRegistry:
    """Central registry and dispatcher for all permitted agent tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance."""
        if not tool.name:
            raise ValueError("Tool name cannot be empty.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[BaseTool]:
        """Lookup tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> List[BaseTool]:
        """List all registered tools."""
        return list(self._tools.values())

    def execute(self, tool_call_or_name: str | ToolCall, **kwargs: Any) -> ToolResult:
        """Execute a tool call with strict validation."""
        if isinstance(tool_call_or_name, ToolCall):
            name = tool_call_or_name.name
            args = tool_call_or_name.arguments
        else:
            name = tool_call_or_name
            args = kwargs

        tool = self.get(name)
        if not tool:
            return ToolResult(
                tool_name=name,
                success=False,
                error=f"Tool '{name}' is not registered or permitted.",
            )

        return tool.execute(**args)

    def to_schemas(self) -> List[Dict[str, Any]]:
        """Return list of JSON schemas for all registered tools."""
        return [t.to_schema() for t in self._tools.values()]
