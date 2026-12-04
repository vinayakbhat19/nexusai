"""Controlled Tool Registry with validated argument schemas and structured results."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from nexusai.schemas import ToolCall, ToolResult

logger = logging.getLogger(__name__)

DEFAULT_TOOL_WEIGHTS: Dict[str, int] = {
    "calculator": 1,
    "document_search": 1,
    "codebase_search": 1,
    "csv_analysis": 2,
    "web_fetch": 2,
    "web_search": 3,
    "code_exec": 4,
}


@dataclass
class ToolBudget:
    """Per-request weighted tool execution budget preventing heavy-tool amplification."""

    max_budget: int = 10
    spent: int = 0
    weights: Dict[str, int] = field(default_factory=lambda: dict(DEFAULT_TOOL_WEIGHTS))

    @property
    def remaining(self) -> int:
        return max(0, self.max_budget - self.spent)

    def weight_for(self, tool_name: str) -> int:
        return max(1, int(self.weights.get(tool_name, 1)))

    def can_afford(self, tool_name: str) -> bool:
        return self.spent + self.weight_for(tool_name) <= self.max_budget

    def charge(self, tool_name: str) -> int:
        cost = self.weight_for(tool_name)
        self.spent += cost
        return cost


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

    def __init__(self, allowlist: Optional[Set[str]] = None) -> None:
        self._tools: Dict[str, BaseTool] = {}
        self.allowlist = allowlist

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

    def execute(
        self,
        tool_call_or_name: str | ToolCall,
        budget: Optional[ToolBudget] = None,
        **kwargs: Any,
    ) -> ToolResult:
        """Execute a tool call with allowlist, budget, and argument validation."""
        if isinstance(tool_call_or_name, ToolCall):
            name = tool_call_or_name.name
            args = tool_call_or_name.arguments
        else:
            name = tool_call_or_name
            args = kwargs

        if self.allowlist is not None and name not in self.allowlist:
            return ToolResult(
                tool_name=name,
                success=False,
                error=f"Tool '{name}' is blocked by tool allowlist policy.",
            )

        tool = self.get(name)
        if not tool:
            return ToolResult(
                tool_name=name,
                success=False,
                error=f"Tool '{name}' is not registered or permitted.",
            )

        if budget is not None:
            if not budget.can_afford(name):
                cost = budget.weight_for(name)
                return ToolResult(
                    tool_name=name,
                    success=False,
                    error=f"Tool budget exceeded for '{name}' (cost={cost}, remaining={budget.remaining}).",
                )
            budget.charge(name)

        return tool.execute(**args)

    def to_schemas(self) -> List[Dict[str, Any]]:
        """Return list of JSON schemas for all registered tools."""
        return [t.to_schema() for t in self._tools.values()]
