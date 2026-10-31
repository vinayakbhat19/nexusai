"""Base classes and schemas for RAG and LLM evaluation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class EvaluationResult:
    """Outcome of an evaluation run on a model, retriever, or agent."""

    metric_name: str
    score: float
    passed: bool
    reasoning: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "score": self.score,
            "passed": self.passed,
            "reasoning": self.reasoning,
            "metadata": self.metadata,
        }


class BaseEvaluator(ABC):
    """Abstract interface for evaluation metrics."""

    @abstractmethod
    def evaluate(self, **kwargs: Any) -> EvaluationResult:
        """Run evaluation on provided inputs and return an EvaluationResult."""
        pass
