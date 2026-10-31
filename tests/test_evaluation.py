"""Unit tests for evaluation metrics and benchmark suite."""

from nexusai.evaluation import (
    EvalSample,
    EvaluationRunner,
    GenerationMetrics,
    RetrievalMetrics,
)
from nexusai.schemas import Citation


def test_retrieval_metrics():
    retrieved = ["doc-1", "doc-2", "doc-3", "doc-4", "doc-5"]
    relevant = ["doc-2", "doc-5"]

    # Recall@3: doc-2 is in top 3 -> 1/2 = 0.5
    recall_3 = RetrievalMetrics.recall_at_k(retrieved, relevant, k=3)
    assert recall_3 == 0.5

    # Recall@5: doc-2 and doc-5 are in top 5 -> 2/2 = 1.0
    recall_5 = RetrievalMetrics.recall_at_k(retrieved, relevant, k=5)
    assert recall_5 == 1.0

    # Precision@3: 1 hit in 3 -> 1/3 = 0.3333
    prec_3 = RetrievalMetrics.precision_at_k(retrieved, relevant, k=3)
    assert prec_3 == 0.3333

    # MRR: first relevant hit at rank 2 -> 1/2 = 0.5
    mrr = RetrievalMetrics.mean_reciprocal_rank(retrieved, relevant)
    assert mrr == 0.5


def test_generation_metrics():
    # Faithfulness
    evidence = "NexusAI provides intelligent routing, tool calling, and hybrid RAG."
    grounded_ans = "NexusAI supports intelligent routing and hybrid RAG."
    faith = GenerationMetrics.faithfulness(grounded_ans, evidence)
    assert faith >= 0.7

    # Citation precision
    citations = [
        Citation(source="doc.txt", chunk_id="chk-1", snippet="sample"),
        Citation(source="doc.txt", chunk_id="chk-2", snippet="sample"),
    ]
    retrieved_chunk_ids = ["chk-1", "chk-3"]
    cite_prec = GenerationMetrics.citation_precision(citations, retrieved_chunk_ids)
    assert cite_prec == 0.5


def test_evaluation_runner_benchmark():
    runner = EvaluationRunner()
    test_cases = [
        EvalSample(query="orbital velocity of Neptune?", expected_doc_ids=[], should_abstain=True),
        EvalSample(query="distance to Alpha Centauri?", expected_doc_ids=[], should_abstain=True),
    ]
    report = runner.run_benchmark(dataset=test_cases, k=3)

    assert report.total_samples == 2
    assert report.abstention_accuracy == 1.0
    assert report.mean_latency_ms >= 0.0
    assert len(report.sample_details) == 2
