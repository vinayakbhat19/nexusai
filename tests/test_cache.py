"""Unit tests for response caching and cache invalidation."""

import time

from nexusai.cache.response_cache import ResponseCache


def test_response_cache_lifecycle(tmp_path):
    cache = ResponseCache()
    cache.clear()

    query = "What is the capital of France?"
    model = "llama3.1:8b"
    answer = "The capital of France is Paris."
    user_id = "user_alice"

    # Cache miss
    miss = cache.get(query=query, model=model, user_id=user_id)
    assert miss is None

    # Set cache entry
    cache.set(
        query=query,
        model=model,
        answer=answer,
        user_id=user_id,
        citations=[{"source": "geography.txt", "snippet": "Paris is capital"}],
        metadata={"latency": 100},
        ttl_seconds=3600,
    )

    # Cache hit
    hit = cache.get(query=query, model=model, user_id=user_id)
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
    user_id = "user_alice"

    cache.set(query=query, model=model, answer=answer, user_id=user_id, ttl_seconds=3600)
    assert cache.get(query=query, model=model, user_id=user_id) is not None

    # Invalidate corpus (e.g. document uploaded or deleted)
    cache.invalidate_corpus()

    # Now the query should miss because corpus fingerprint changed
    miss_after_invalidation = cache.get(query=query, model=model, user_id=user_id)
    assert miss_after_invalidation is None


def test_response_cache_expiration():
    cache = ResponseCache()
    query = "What is the current time?"
    model = "llama3.1:8b"
    answer = "Current time is noon."
    user_id = "user_alice"

    # Set with 1-second TTL
    cache.set(query=query, model=model, answer=answer, user_id=user_id, ttl_seconds=1)

    # Immediate lookup succeeds
    assert cache.get(query=query, model=model, user_id=user_id) is not None

    # Wait for TTL expiration
    time.sleep(1.1)

    # Lookup should now expire and return None
    assert cache.get(query=query, model=model, user_id=user_id) is None


def test_redis_cache_invalidation_across_clients():
    """Verify that user and corpus invalidations propagate across independent client instances.

    Today (pre-Phase 3), _user_fingerprints and _corpus_fingerprint are process-local
    instance attributes. If instance 1 invalidates user_id='user_alice', instance 2
    remains unaware and incorrectly serves stale cache hits.
    With shared state (Redis), invalidation on instance 1 immediately invalidates instance 2.
    """
    cache1 = ResponseCache()
    cache2 = ResponseCache()

    query = "What are the latest compliance guidelines for engineering?"
    model = "mock-model-v1"
    answer = "Compliance guidelines updated November 2026."
    user_id = "user_alice"

    # Instance 1 sets the cache entry for user_alice
    cache1.set(
        query=query,
        model=model,
        answer=answer,
        user_id=user_id,
        use_retrieval=True,
        ttl_seconds=3600,
    )

    # Instance 2 reads the cache entry for user_alice -> Cache Hit
    hit = cache2.get(query=query, model=model, user_id=user_id, use_retrieval=True)
    assert hit is not None
    assert hit["answer"] == answer

    # Instance 1 invalidates user_alice's document cache scope
    cache1.invalidate_user(user_id)

    # Instance 2 MUST observe the invalidation and report a Cache Miss
    miss = cache2.get(query=query, model=model, user_id=user_id, use_retrieval=True)
    assert miss is None, "Instance 2 served stale cache hit because user fingerprint was process-local!"
