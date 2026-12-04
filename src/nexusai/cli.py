"""Command Line Interface for NexusAI."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import click

from nexusai import __version__
from nexusai.config import get_settings


@click.group()
@click.version_option(version=__version__, prog_name="nexusai")
def main() -> None:
    """NexusAI: Multi-Model RAG, Intelligent Routing, and Tool-Calling Platform."""
    pass


@main.command(name="info")
def info() -> None:
    """Display system status, versions, and active configurations."""
    settings = get_settings()
    click.secho(f"NexusAI Platform v{__version__}", bold=True, fg="cyan")
    click.echo(f"  Python:        {sys.version.split()[0]}")
    click.echo(f"  Environment:   {settings.environment}")
    click.echo(f"  Vector Store:  {settings.vector_store_backend} ({settings.vector_store_path})")
    click.echo(f"  Embedding:     {settings.embedding_provider} ({settings.local_embedding_model})")
    click.echo(f"  Default LLM:   {settings.default_provider} ({settings.default_ollama_model})")
    click.echo(f"  Data Dir:      {settings.data_dir.resolve()}")


@main.command(name="config")
@click.option("--json-out", is_flag=True, help="Output settings in raw JSON format")
def show_config(json_out: bool) -> None:
    """Print active configuration parameters with credentials masked."""
    settings = get_settings()
    masked = settings.masked_dict()
    if json_out:
        click.echo(json.dumps(masked, indent=2, default=str))
    else:
        click.secho("Active NexusAI Configuration:", bold=True)
        for k, v in sorted(masked.items()):
            click.echo(f"  {k}: {v}")


@main.command(name="route")
@click.argument("task_or_query", type=str)
def route_task(task_or_query: str) -> None:
    """Evaluate and explain the model routing decision for a given task or prompt."""
    from nexusai.models.router import ModelRouter

    router = ModelRouter()
    decision = router.route(task_or_query)

    click.secho("Model Routing Decision:", bold=True, fg="green")
    click.echo(f"  Task Type:    {decision.task_type.value}")
    click.echo(f"  Provider:     {decision.selected_provider.value}")
    click.echo(f"  Model:        {decision.selected_model}")
    click.echo(f"  Confidence:   {decision.confidence:.2f}")
    click.echo(f"  Reason:       {decision.reason}")


@main.command(name="ingest")
@click.argument("path", type=click.Path(exists=True))
def ingest_cmd(path: str) -> None:
    """Ingest a file or directory of documents into the vector store."""
    from nexusai.ingestion.pipeline import IngestionPipeline

    pipeline = IngestionPipeline()
    click.echo(f"Starting ingestion for: {path}")
    count = pipeline.ingest_path(Path(path))
    click.secho(f"Successfully ingested and indexed {count} document chunks.", fg="green", bold=True)


@main.command(name="query")
@click.argument("question", type=str)
@click.option("--no-verify", is_flag=True, help="Disable verification step")
def query_cmd(question: str, no_verify: bool) -> None:
    """Query the RAG pipeline with evidence citations and verification."""
    from nexusai.rag.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    response = pipeline.run(question, verify_evidence=not no_verify)

    click.secho("\n--- Answer ---", bold=True, fg="blue")
    click.echo(response.answer)

    if response.abstained:
        click.secho("\n[Notice: System abstained due to insufficient context]", fg="yellow")

    if response.citations:
        click.secho("\n--- Citations ---", bold=True, fg="cyan")
        for i, cite in enumerate(response.citations, 1):
            page_info = f" (page {cite.page})" if cite.page else ""
            click.echo(f'  [{i}] {cite.source}{page_info}: "{cite.snippet}"')

    if response.verification:
        click.secho("\n--- Evidence Verification ---", bold=True, fg="magenta")
        status = "PASSED" if response.verification.is_supported else "FAILED"
        click.echo(f"  Status: {status} (Score: {response.verification.confidence_score:.2f})")
        click.echo(f"  Reason: {response.verification.explanation}")


@main.command(name="eval")
@click.option("--top-k", default=3, help="Top-K retrieval depth for evaluation")
def eval_cmd(top_k: int) -> None:
    """Run deterministic benchmark evaluation measuring retrieval, abstention, and faithfulness."""
    from nexusai.evaluation.metrics import EvaluationRunner

    click.secho("Running NexusAI Benchmark Suite...", bold=True, fg="cyan")
    runner = EvaluationRunner()
    report = runner.run_benchmark(k=top_k)

    click.secho("\n=== Benchmark Evaluation Summary ===", bold=True, fg="green")
    click.echo(f"  Total Samples:       {report.total_samples}")
    click.echo(f"  Mean Recall@{top_k}:       {report.mean_recall_at_k:.2%}")
    click.echo(f"  Mean Precision@{top_k}:    {report.mean_precision_at_k:.2%}")
    click.echo(f"  Abstention Accuracy: {report.abstention_accuracy:.2%}")
    click.echo(f"  Mean Faithfulness:   {report.mean_faithfulness:.2%}")
    click.echo(f"  Mean Latency:        {report.mean_latency_ms:.2f} ms")

    click.secho("\nQuery Breakdown:", bold=True)
    for i, s in enumerate(report.sample_details, 1):
        status = "ABSTAINED" if s["abstained"] else "ANSWERED"
        click.echo(
            f"  [{i}] {s['query'][:45]}... -> {status} (Recall: {s['recall']:.2f}, Latency: {s['latency_ms']:.1f}ms)"
        )


@main.command(name="benchmark")
@click.option("--output", default="benchmark_results.json", help="Path to write JSON benchmark report")
def benchmark_cmd(output: str) -> None:
    """Run comprehensive 11-dimension benchmark campaign across retrieval, quality, routing, security and cost."""
    from nexusai.evaluation.benchmark_suite import run_benchmark_suite

    click.secho("==================================================", fg="cyan", bold=True)
    click.secho("🚀 Starting NexusAI Comprehensive Benchmark Suite", fg="cyan", bold=True)
    click.secho("==================================================", fg="cyan", bold=True)

    results = run_benchmark_suite(output)

    click.secho(f"\n📊 Benchmark Campaign Completed in {results['meta']['duration_seconds']}s", fg="green", bold=True)
    click.echo(
        f"  System: {results['meta']['machine']['system']} {results['meta']['machine']['release']} ({results['meta']['machine']['machine']})"
    )
    click.echo(
        f"  Python: {results['meta']['machine']['python_version']} | Vector Backend: {results['meta']['configuration']['vector_backend']}"
    )

    ret = results["1_retrieval_quality"]
    click.secho("\n[1] Retrieval Quality (Hybrid RRF vs Dense vs Sparse):", bold=True)
    click.echo(
        f"  • Dense Vector:   Recall@3: {ret['dense_retrieval']['recall_at_3']:.2%} | Precision@3: {ret['dense_retrieval']['precision_at_3']:.2%} | MRR: {ret['dense_retrieval']['mrr']:.4f}"
    )
    click.echo(
        f"  • Sparse BM25:    Recall@3: {ret['sparse_bm25_retrieval']['recall_at_3']:.2%} | Precision@3: {ret['sparse_bm25_retrieval']['precision_at_3']:.2%} | MRR: {ret['sparse_bm25_retrieval']['mrr']:.4f}"
    )
    click.echo(
        f"  • Hybrid RRF:     Recall@3: {ret['hybrid_rrf_retrieval']['recall_at_3']:.2%} | Precision@3: {ret['hybrid_rrf_retrieval']['precision_at_3']:.2%} | MRR: {ret['hybrid_rrf_retrieval']['mrr']:.4f}"
    )

    click.secho("\n[2 & 3] Answer Quality & Abstention:", bold=True)
    click.echo(f"  • Mean Faithfulness:        {results['2_answer_quality']['mean_faithfulness']:.2%}")
    click.echo(f"  • Citation Precision:       {results['2_answer_quality']['mean_citation_precision']:.2%}")
    click.echo(f"  • Abstention Accuracy:      {results['3_abstention']['abstention_accuracy']:.2%}")
    click.echo(f"  • Out-of-Domain Rejection:  {results['3_abstention']['out_of_domain_abstention_rate']:.2%}")

    click.secho("\n[4 & 5] Router & Tool Calling:", bold=True)
    click.echo(f"  • Router Task Accuracy:     {results['4_model_routing']['classification_accuracy']:.2%}")
    click.echo(f"  • Tool Execution Success:   {results['5_tool_calling']['success_rate']:.2%}")

    click.secho("\n[6 & 7] Latency & Tokens:", bold=True)
    lat = results["6_performance_latency"]
    click.echo(
        f"  • Pipeline Latency:         p50: {lat['p50_latency_ms']}ms | p90: {lat['p90_latency_ms']}ms | p95: {lat['p95_latency_ms']}ms"
    )
    click.echo(f"  • System Throughput:        {lat['throughput_qps']} QPS")
    click.echo(f"  • Avg Tokens/Query:         {results['7_model_performance']['avg_total_tokens']} tokens")

    click.secho("\n[8, 9 & 10] Cost, Reliability & Security:", bold=True)
    click.echo("  • Cost per 1k (Ollama):     $0.00 (Local)")
    click.echo(
        f"  • Cost per 1k (Gemini):     ${results['8_cost_economics']['cost_per_1000_queries_usd']['google_gemini_1_5_flash']}"
    )
    click.echo(f"  • Fallback Resilience:      {results['9_reliability_resilience']['resilience_recovery_rate']:.0%}")
    click.echo(f"  • Security Sandboxing Pass: {results['10_security_sandboxing']['security_containment_rate']:.2%}")
    click.echo(f"  • Code Quality / Pytest:    {results['11_code_quality']['pytest_status'].upper()}")

    click.secho(f"\nFull report written to: {output}\n", fg="green")


@main.command(name="serve")
@click.option("--host", default=None, help="Host address to bind server")
@click.option("--port", default=None, type=int, help="Port number to bind server")
@click.option("--reload", is_flag=True, help="Enable auto-reload on code change")
def serve_cmd(host: Optional[str], port: Optional[int], reload: bool) -> None:
    """Start the NexusAI FastAPI REST API backend server."""
    import uvicorn

    settings = get_settings()
    server_host = host or settings.api_host
    server_port = port or settings.api_port

    click.secho(f"Starting NexusAI API Server on http://{server_host}:{server_port}...", bold=True, fg="green")
    uvicorn.run("nexusai.api.app:app", host=server_host, port=server_port, reload=reload)


@main.command(name="nightly-eval")
@click.option("--drop-threshold", default=0.05, type=float, help="Max allowed metric drop before failing")
def nightly_eval_cmd(drop_threshold: float) -> None:
    """Execute Phase 9 nightly evaluation, store scores, and alert on metric regression."""
    from nexusai.evaluation.regression import run_nightly_evaluation

    res = run_nightly_evaluation(drop_threshold=drop_threshold, run_type="nightly")
    recorded = res["recorded"]
    click.secho("Nightly Evaluation Completed:", bold=True, fg="cyan")
    click.echo(
        f"  Queries: {recorded['total_queries']} | Recall@3: {recorded['retrieval_recall_at_3']:.2%} | "
        f"Faithfulness: {recorded['faithfulness']:.2%} | Abstention: {recorded['abstention_accuracy']:.2%} | "
        f"Security: {recorded['security_containment']:.2%}"
    )
    if res["regression"]["regression_detected"]:
        click.secho(f"REGRESSION ALERT: {res['regression']['alerts']}", fg="red", bold=True)
        sys.exit(1)
    click.secho("Regression check passed.", fg="green")


if __name__ == "__main__":
    main()
