"""Empirical load testing harness for NexusAI concurrency and latency benchmarking."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger("nexusai.benchmarks.load_test")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def _percentile(values: List[float], p: float) -> float:
    """Compute empirical percentile on sorted list using linear interpolation."""
    if not values:
        return 0.0
    k = (len(values) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(values[int(k)])
    d0 = values[int(f)] * (c - k)
    d1 = values[int(c)] * (k - f)
    return float(round(d0 + d1, 2))


def calculate_metrics(
    latencies: List[float],
    ttfts: List[float],
    total_duration_s: float,
    errors: int = 0,
) -> Dict[str, Any]:
    """Calculate p50, p95, p99, throughput, and error rates from request timings."""
    completed = len(latencies)
    total_reqs = completed + errors
    error_rate = (errors / total_reqs * 100.0) if total_reqs > 0 else 0.0
    rpm = (completed / total_duration_s * 60.0) if total_duration_s > 0 else 0.0

    sorted_latencies = sorted(latencies)
    sorted_ttfts = sorted(ttfts)

    return {
        "completed_requests": completed,
        "error_count": errors,
        "total_requests": total_reqs,
        "error_rate_pct": round(error_rate, 2),
        "total_duration_s": round(total_duration_s, 3),
        "requests_per_minute": round(rpm, 2),
        "p50_latency_ms": _percentile(sorted_latencies, 50),
        "p95_latency_ms": _percentile(sorted_latencies, 95),
        "p99_latency_ms": _percentile(sorted_latencies, 99),
        "mean_latency_ms": round(sum(latencies) / completed, 2) if completed else 0.0,
        "min_latency_ms": round(min(latencies), 2) if completed else 0.0,
        "max_latency_ms": round(max(latencies), 2) if completed else 0.0,
        "p50_ttft_ms": _percentile(sorted_ttfts, 50),
        "p95_ttft_ms": _percentile(sorted_ttfts, 95),
        "p99_ttft_ms": _percentile(sorted_ttfts, 99),
        "mean_ttft_ms": round(sum(ttfts) / len(ttfts), 2) if ttfts else 0.0,
    }


async def _execute_single_chat_stream(
    client: httpx.AsyncClient,
    base_url: str,
    user_token: str,
    conversation_id: str,
    query: str,
    preferred_provider: str,
    timeout_s: float = 60.0,
) -> Tuple[Optional[float], Optional[float]]:
    """Stream a single chat completion and measure client-side TTFT and total latency in milliseconds."""
    headers = {"Authorization": f"Bearer {user_token}", "Content-Type": "application/json"}
    payload = {
        "conversation_id": conversation_id,
        "query": query,
        "preferred_provider": preferred_provider,
    }

    t_start = time.perf_counter()
    ttft_ms: Optional[float] = None
    total_ms: Optional[float] = None

    try:
        async with client.stream(
            "POST",
            f"{base_url}/api/chat/stream",
            headers=headers,
            json=payload,
            timeout=timeout_s,
        ) as response:
            if response.status_code != 200:
                logger.warning(f"Request failed with status {response.status_code}")
                return None, None

            async for line in response.aiter_lines():
                if ttft_ms is None and line.startswith("data:"):
                    # Record time to first token/event
                    ttft_ms = (time.perf_counter() - t_start) * 1000.0

            total_ms = (time.perf_counter() - t_start) * 1000.0
            return (ttft_ms or total_ms, total_ms)
    except Exception as exc:
        logger.warning(f"Stream error: {exc}")
        return None, None


async def run_load_test(
    concurrency: int,
    base_url: str = "http://localhost:8000",
    preferred_provider: str = "mock",
    num_requests_per_worker: int = 1,
    app: Optional[Any] = None,
) -> Dict[str, Any]:
    """Run concurrent load test registering isolated users and firing concurrent chat streams."""
    transport = httpx.ASGITransport(app=app) if app is not None else None
    limits = httpx.Limits(max_keepalive_connections=concurrency + 10, max_connections=concurrency + 50)

    async with httpx.AsyncClient(transport=transport, limits=limits, timeout=60.0) as client:
        # Step 1: Pre-register isolated test users and create conversations
        users: List[Tuple[str, str]] = []  # (token, conversation_id)
        for i in range(concurrency):
            uid = uuid.uuid4().hex[:8]
            email = f"loaduser_{concurrency}_{i}_{uid}@benchmark.local"
            password = "loadpassword123"
            reg_resp = await client.post(
                f"{base_url}/api/auth/register",
                json={"email": email, "password": password, "name": f"User {i}"},
            )
            token = reg_resp.json().get("token", "")
            conv_resp = await client.post(
                f"{base_url}/api/conversations",
                headers={"Authorization": f"Bearer {token}"},
                json={"title": f"Load Test Conv {i}"},
            )
            conv_id = conv_resp.json().get("id", "")
            users.append((token, conv_id))

        # Step 2: Fire concurrent chat requests simultaneously
        latencies: List[float] = []
        ttfts: List[float] = []
        errors = 0

        async def worker(idx: int):
            nonlocal errors
            token, conv_id = users[idx]
            query = f"Explain the key architectural components of retrieval systems, prompt index {idx}."
            for _ in range(num_requests_per_worker):
                ttft, total = await _execute_single_chat_stream(
                    client=client,
                    base_url=base_url,
                    user_token=token,
                    conversation_id=conv_id,
                    query=query,
                    preferred_provider=preferred_provider,
                )
                if ttft is not None and total is not None:
                    latencies.append(total)
                    ttfts.append(ttft)
                else:
                    errors += 1

        t_wall_start = time.perf_counter()
        tasks = [worker(i) for i in range(concurrency)]
        await asyncio.gather(*tasks)
        t_wall_duration = time.perf_counter() - t_wall_start

        return calculate_metrics(
            latencies=latencies,
            ttfts=ttfts,
            total_duration_s=t_wall_duration,
            errors=errors,
        )


def create_benchmark_app() -> Any:
    """Instantiate benchmark application with isolated in-memory vector store and mock embeddings."""
    os.environ.setdefault("EMBEDDING_PROVIDER", "mock")
    from nexusai.embeddings import MockEmbeddings
    from nexusai.retrieval import QdrantVectorStore
    from nexusai.api.app import create_app

    vstore = QdrantVectorStore(in_memory=True, embeddings=MockEmbeddings(dimension=64))
    return create_app(vector_store=vstore)


async def run_full_baseline_campaign(
    base_url: str = "http://localhost:8000",
    concurrency_levels: Optional[List[int]] = None,
    output_path: str = "benchmarks/baseline_2026-11.json",
    app: Optional[Any] = None,
    test_ollama: bool = False,
    system_state: str = "Post-Upgrade async httpx + PostgreSQL + Redis + Qdrant",
) -> Dict[str, Any]:
    """Execute complete concurrency campaign across concurrency levels 1, 10, 25, 50, 100."""
    app = app or create_benchmark_app()
    levels = concurrency_levels or [1, 10, 25, 50, 100]
    results: Dict[str, Any] = {
        "metadata": {
            "date": time.strftime("%Y-%m-%d"),
            "system_state": system_state,
            "concurrency_levels": levels,
        },
        "mock_provider_runs": {},
        "ollama_provider_runs": {},
    }

    logger.info("==================================================================")
    logger.info("Starting Phase 1 Concurrency Baseline Campaign (Mock Architecture)")
    logger.info("==================================================================")

    for c in levels:
        logger.info(f"Running load test at concurrency {c} with preferred_provider='mock'...")
        metrics = await run_load_test(
            concurrency=c,
            base_url=base_url,
            preferred_provider="mock",
            num_requests_per_worker=1,
            app=app,
        )
        results["mock_provider_runs"][str(c)] = metrics
        logger.info(
            f"Concurrency {c:3d}: p50={metrics['p50_latency_ms']:.1f}ms, "
            f"p95={metrics['p95_latency_ms']:.1f}ms, TTFT_p50={metrics['p50_ttft_ms']:.1f}ms, "
            f"RPM={metrics['requests_per_minute']:.1f}, Errors={metrics['error_count']}"
        )

    if test_ollama:
        logger.info("Running load test with Ollama provider...")
        for c in [1, 5, 10]:
            try:
                metrics = await run_load_test(
                    concurrency=c,
                    base_url=base_url,
                    preferred_provider="ollama",
                    num_requests_per_worker=1,
                    app=app,
                )
                results["ollama_provider_runs"][str(c)] = metrics
            except Exception as e:
                logger.warning(f"Ollama load run at concurrency {c} skipped: {e}")

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2)

    logger.info(f"Baseline measurements successfully written to {out_file}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NexusAI Concurrency Load Test")
    parser.add_argument("--base-url", default="http://localhost:8000", help="NexusAI base URL")
    parser.add_argument("--output", default="benchmarks/baseline_2026-11.json", help="Output JSON path")
    parser.add_argument("--ollama", action="store_true", help="Include Ollama runs")
    parser.add_argument(
        "--system-state",
        default="Post-Upgrade async httpx + PostgreSQL + Redis + Qdrant",
        help="System architecture description stored in report metadata",
    )
    args = parser.parse_args()

    asyncio.run(
        run_full_baseline_campaign(
            base_url=args.base_url,
            output_path=args.output,
            test_ollama=args.ollama,
            system_state=args.system_state,
        )
    )
