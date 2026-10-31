"""Evaluation package for NexusAI."""

from __future__ import annotations

from nexusai.evaluation.benchmark_suite import (
    ComprehensiveBenchmark,
    run_benchmark_suite,
)
from nexusai.evaluation.metrics import (
    DEFAULT_EVAL_DATASET,
    BenchmarkReport,
    EvalSample,
    EvaluationRunner,
    GenerationMetrics,
    RetrievalMetrics,
)

__all__ = [
    "RetrievalMetrics",
    "GenerationMetrics",
    "EvalSample",
    "BenchmarkReport",
    "EvaluationRunner",
    "DEFAULT_EVAL_DATASET",
    "ComprehensiveBenchmark",
    "run_benchmark_suite",
]
