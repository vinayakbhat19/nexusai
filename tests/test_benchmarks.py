"""Unit tests for the empirical load testing harness."""

import pytest
from benchmarks.load_test import calculate_metrics


def test_load_harness_records_percentiles():
    """Verify load test harness correctly calculates p50/p95/p99 percentiles, RPM, and error rate."""
    latencies = [100.0, 150.0, 200.0, 250.0, 300.0, 350.0, 400.0, 450.0, 500.0, 1000.0]
    ttfts = [20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 55.0, 60.0, 100.0]

    metrics = calculate_metrics(latencies=latencies, ttfts=ttfts, total_duration_s=2.0, errors=0)

    assert metrics["completed_requests"] == 10
    assert metrics["error_count"] == 0
    assert metrics["error_rate_pct"] == 0.0
    assert metrics["requests_per_minute"] == pytest.approx(300.0)
    assert metrics["p50_latency_ms"] == pytest.approx(325.0, abs=15.0)
    assert metrics["p95_latency_ms"] >= 500.0
    assert metrics["p99_latency_ms"] >= 500.0
    assert metrics["p50_ttft_ms"] == pytest.approx(42.5, abs=10.0)
    assert metrics["p95_ttft_ms"] >= 60.0
