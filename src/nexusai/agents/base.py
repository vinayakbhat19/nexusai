"""Base classes and data models for AI Agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AgentStep:
    """Represents a single step in an agent's reasoning trace."""

    thought: Optional[str] = None
    action: Optional[str] = None
    action_input: Optional[Any] = None
    observation: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "thought": self.thought,
            "action": self.action,
            "action_input": self.action_input,
            "observation": self.observation,
        }


@dataclass
class AgentResponse:
    """Final outcome returned by an agent execution."""

    output: str
    steps: List[AgentStep] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "output": self.output,
            "steps": [s.to_dict() for s in self.steps],
            "metadata": self.metadata,
        }


class BaseAgent(ABC):
    """Abstract interface for autonomous agents."""

    @abstractmethod
    def run(self, task: str) -> AgentResponse:
        """Execute a task and return an AgentResponse."""
        pass
