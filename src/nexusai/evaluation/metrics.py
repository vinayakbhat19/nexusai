"""Deterministic evaluation metrics and benchmark harness for NexusAI."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from nexusai.rag.pipeline import RAGPipeline
from nexusai.schemas import Citation, RAGResponse

logger = logging.getLogger(__name__)

STOPWORDS: Set[str] = {
    "the",
    "a",
    "an",
    "is",
    "in",
    "it",
    "of",
    "and",
    "or",
    "to",
    "this",
    "that",
    "for",
    "with",
    "as",
    "was",
    "by",
    "on",
    "at",
    "from",
    "be",
}


def _tokenize(text: str) -> Set[str]:
    return {w for w in re.findall(r"\b\w{3,}\b", text.lower()) if w not in STOPWORDS}


class RetrievalMetrics:
    """Deterministic retrieval performance metrics."""

    @staticmethod
    def recall_at_k(retrieved_ids: List[str], relevant_ids: List[str], k: int = 5) -> float:
        """Recall@K = |Retrieved@K ∩ Relevant| / |Relevant|."""
        if not relevant_ids:
            return 1.0 if not retrieved_ids else 0.0
        top_k = retrieved_ids[:k]
        hits = sum(1 for rid in relevant_ids if rid in top_k)
        return round(hits / len(relevant_ids), 4)

    @staticmethod
    def precision_at_k(retrieved_ids: List[str], relevant_ids: List[str], k: int = 5) -> float:
        """Precision@K = |Retrieved@K ∩ Relevant| / K."""
        if k <= 0:
            return 0.0
        top_k = retrieved_ids[:k]
        hits = sum(1 for rid in top_k if rid in relevant_ids)
        return round(hits / k, 4)

    @staticmethod
    def mean_reciprocal_rank(retrieved_ids: List[str], relevant_ids: List[str]) -> float:
        """MRR = 1 / rank of first relevant result."""
        for rank, rid in enumerate(retrieved_ids, start=1):
            if rid in relevant_ids:
                return round(1.0 / rank, 4)
        return 0.0


class GenerationMetrics:
    """Factual groundedness, citation validity, and relevance metrics."""

    @staticmethod
    def faithfulness(answer: str, evidence: str, threshold: float = 0.5) -> float:
        """Token groundedness ratio of answer claims against source evidence."""
        ans_tokens = _tokenize(answer)
        ev_tokens = _tokenize(evidence)
        if not ans_tokens:
            return 1.0
        overlap = ans_tokens.intersection(ev_tokens)
        return round(len(overlap) / len(ans_tokens), 4)

    @staticmethod
    def citation_precision(citations: List[Citation], retrieved_chunk_ids: List[str]) -> float:
        """Proportion of cited chunk IDs that exist in the retrieved context."""
        if not citations:
            return 1.0
        valid = sum(1 for c in citations if c.chunk_id in retrieved_chunk_ids)
        return round(valid / len(citations), 4)


@dataclass
class EvalSample:
    """Evaluation test case schema."""

    query: str
    expected_doc_ids: List[str]
    should_abstain: bool = False
    expected_answer_keywords: List[str] = field(default_factory=list)


@dataclass
class BenchmarkReport:
    """Aggregated evaluation results."""

    total_samples: int
    mean_recall_at_k: float
    mean_precision_at_k: float
    abstention_accuracy: float
    mean_faithfulness: float
    mean_latency_ms: float
    sample_details: List[Dict[str, Any]] = field(default_factory=list)


# Curated deterministic evaluation test dataset
DEFAULT_EVAL_DATASET: List[EvalSample] = [
    EvalSample(
        query="What is NexusAI's primary architecture?",
        expected_doc_ids=["doc-nexus"],
        should_abstain=False,
        expected_answer_keywords=["nexusai", "rag", "routing"],
    ),
    EvalSample(
        query="What are the essential ingredients for baking brownies?",
        expected_doc_ids=["doc-baking"],
        should_abstain=False,
        expected_answer_keywords=["chocolate", "butter", "brownies"],
    ),
    EvalSample(
        query="What is the distance from Jupiter to its moon Europa?",
        expected_doc_ids=[],
        should_abstain=True,
    ),
    EvalSample(
        query="What is the speed of light in deep space vacuum?",
        expected_doc_ids=[],
        should_abstain=True,
    ),
]


class EvaluationRunner:
    """Executes repeatable benchmark evaluations against the RAG pipeline."""

    def __init__(self, pipeline: Optional[RAGPipeline] = None) -> None:
        self.pipeline = pipeline or RAGPipeline()

    def run_benchmark(self, dataset: Optional[List[EvalSample]] = None, k: int = 3) -> BenchmarkReport:
        samples = dataset or DEFAULT_EVAL_DATASET
        details: List[Dict[str, Any]] = []

        recalls: List[float] = []
        precisions: List[float] = []
        faithfulness_scores: List[float] = []
        abstention_matches: List[bool] = []
        latencies: List[float] = []

        for s in samples:
            resp: RAGResponse = self.pipeline.run(s.query, top_k=k)
            retrieved_doc_ids = [
                r.chunk.metadata.get("parent_doc_id", r.chunk.document_id) for r in resp.retrieved_chunks
            ]

            recall = RetrievalMetrics.recall_at_k(retrieved_doc_ids, s.expected_doc_ids, k=k)
            precision = RetrievalMetrics.precision_at_k(retrieved_doc_ids, s.expected_doc_ids, k=k)
            abstention_correct = resp.abstained == s.should_abstain

            evidence_corpus = " ".join(r.chunk.content for r in resp.retrieved_chunks)
            faith = GenerationMetrics.faithfulness(resp.answer, evidence_corpus) if not resp.abstained else 1.0

            recalls.append(recall)
            precisions.append(precision)
            abstention_matches.append(abstention_correct)
            faithfulness_scores.append(faith)
            latencies.append(resp.latency_ms)

            details.append(
                {
                    "query": s.query,
                    "abstained": resp.abstained,
                    "expected_abstain": s.should_abstain,
                    "recall": recall,
                    "precision": precision,
                    "faithfulness": faith,
                    "latency_ms": resp.latency_ms,
                }
            )

        n = len(samples)
        return BenchmarkReport(
            total_samples=n,
            mean_recall_at_k=round(sum(recalls) / n, 4) if n else 0.0,
            mean_precision_at_k=round(sum(precisions) / n, 4) if n else 0.0,
            abstention_accuracy=round(sum(1 for m in abstention_matches if m) / n, 4) if n else 0.0,
            mean_faithfulness=round(sum(faithfulness_scores) / n, 4) if n else 0.0,
            mean_latency_ms=round(sum(latencies) / n, 2) if n else 0.0,
            sample_details=details,
        )
