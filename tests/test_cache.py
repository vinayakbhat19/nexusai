"""Unit tests for response caching and cache invalidation."""

import time

from nexusai.cache.response_cache import ResponseCache


def test_response_cache_lifecycle(tmp_path):
    cache = ResponseCache()
    cache.clear()

    query = "What is the capital of France?"
    model = "llama3.1:8b"
    answer = "The capital of France is Paris."

    # Cache miss
    miss = cache.get(query=query, model=model)
    assert miss is None

    # Set cache entry
    cache.set(
        query=query,
        model=model,
        answer=answer,
        citations=[{"source": "geography.txt", "snippet": "Paris is capital"}],
        metadata={"latency": 100},
        ttl_seconds=3600,
    )

    # Cache hit
    hit = cache.get(query=query, model=model)
    assert hit is not None
    assert hit["answer"] == answer
    assert len(hit["citations"]) == 1
    assert hit["citations"][0]["source"] == "geography.txt"

    stats = cache.get_stats()
    assert stats["hits"] >= 1
    assert stats["cache_entries"] >= 1
    assert stats["hit_rate"] > 0.0


def test_response_cache_corpus_invalidation():
    cache = ResponseCache()
    query = "What is the revenue for Q3?"
    model = "llama3.1:8b"
    answer = "Q3 revenue was $50M."

    cache.set(query=query, model=model, answer=answer, ttl_seconds=3600)
    assert cache.get(query=query, model=model) is not None

    # Invalidate corpus (e.g. document uploaded or deleted)
    cache.invalidate_corpus()

    # Now the query should miss because corpus fingerprint changed
    miss_after_invalidation = cache.get(query=query, model=model)
    assert miss_after_invalidation is None


def test_response_cache_expiration():
    cache = ResponseCache()
    query = "What is the current time?"
    model = "llama3.1:8b"
    answer = "Current time is noon."

    # Set with 1-second TTL
    cache.set(query=query, model=model, answer=answer, ttl_seconds=1)

    # Immediate lookup succeeds
    assert cache.get(query=query, model=model) is not None

    # Wait for TTL expiration
    time.sleep(1.1)

    # Lookup should now expire and return None
    assert cache.get(query=query, model=model) is None
