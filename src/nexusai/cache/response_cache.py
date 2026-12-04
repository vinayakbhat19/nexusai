"""Intelligent response cache with cryptographic keying and user-scoped invalidation backed by Redis."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from typing import Any, ClassVar, Dict, List, Optional

from nexusai.config import get_settings

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Normalize query text for deterministic hashing."""
    cleaned = text.lower().strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Remove trailing punctuation
    cleaned = re.sub(r"[?!.,;]+$", "", cleaned).strip()
    return cleaned


class ResponseCache:
    """Multi-factor response cache with user access scoping backed by Redis and native TTL."""

    _instance: Optional[ResponseCache] = None
    _lock = threading.Lock()

    # Shared class-level memory fallbacks for offline test environments without active Redis
    _shared_memory_store: ClassVar[Dict[str, str]] = {}
    _shared_ttls: ClassVar[Dict[str, float]] = {}
    _shared_user_fingerprints: ClassVar[Dict[str, str]] = {}
    _shared_corpus_fingerprint: ClassVar[str] = "init-v1"

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self.settings = get_settings()
        self._redis_url = redis_url or self.settings.redis_url
        self._redis: Optional[Any] = None
        self._use_redis: bool = False
        self._hits = 0
        self._misses = 0
        self._invalidations = 0

        self._init_redis()

    def _init_redis(self) -> None:
        """Attempt to connect to Redis instance, gracefully falling back if unreachable."""
        try:
            import redis

            client = redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_timeout=0.5,
                socket_connect_timeout=0.5,
            )
            client.ping()
            self._redis = client
            self._use_redis = True
            logger.info(f"Connected to Redis cache at {self._redis_url}")
        except Exception as e:
            logger.debug(f"Redis cache connection unavailable ({e}); using shared memory fallback.")
            self._redis = None
            self._use_redis = False

    @property
    def corpus_fingerprint(self) -> str:
        if self._use_redis and self._redis:
            try:
                fp = self._redis.get("nexusai:cache:corpus_fingerprint")
                if fp:
                    return fp
            except Exception as e:
                logger.warning(f"Error reading corpus fingerprint from Redis: {e}")
        return ResponseCache._shared_corpus_fingerprint

    def get_user_fingerprint(self, user_id: str) -> str:
        """Retrieve user invalidation fingerprint from Redis or shared store."""
        if self._use_redis and self._redis:
            try:
                ufp = self._redis.hget("nexusai:cache:user_fingerprints", user_id)
                if ufp:
                    return ufp
            except Exception as e:
                logger.warning(f"Error reading user fingerprint from Redis: {e}")
        return ResponseCache._shared_user_fingerprints.get(user_id, "u-init")

    def invalidate_corpus(self) -> None:
        """Bump global corpus fingerprint when documents change."""
        new_fp = f"fp-{time.time_ns()}"
        if self._use_redis and self._redis:
            try:
                self._redis.set("nexusai:cache:corpus_fingerprint", new_fp)
            except Exception as e:
                logger.warning(f"Failed to update corpus fingerprint in Redis: {e}")
        ResponseCache._shared_corpus_fingerprint = new_fp
        self._invalidations += 1
        logger.info(f"Response cache global corpus invalidated. New fingerprint: {new_fp}")

    def invalidate_user(self, user_id: str) -> None:
        """Invalidate user-specific response cache when a user's document associations change."""
        new_ufp = f"ufp-{time.time_ns()}"
        if self._use_redis and self._redis:
            try:
                self._redis.hset("nexusai:cache:user_fingerprints", user_id, new_ufp)
            except Exception as e:
                logger.warning(f"Failed to update user fingerprint in Redis: {e}")
        ResponseCache._shared_user_fingerprints[user_id] = new_ufp
        self._invalidations += 1
        logger.info(f"Response cache invalidated for user '{user_id}'. New fingerprint: {new_ufp}")

    def compute_cache_key(
        self,
        query: str,
        model: str,
        user_id: str,
        context_summary: str = "",
        use_retrieval: bool = True,
        system_prompt_version: str = "v1",
    ) -> str:
        """Generate a SHA-256 cache key factoring all elements affecting the response and user access scope."""
        norm_query = _normalize_text(query)
        norm_context = _normalize_text(context_summary)

        if use_retrieval:
            user_fp = self.get_user_fingerprint(user_id)
            corpus_tag = f"{self.corpus_fingerprint}:{user_id}:{user_fp}"
        else:
            corpus_tag = "no-retrieval"

        raw_parts = [
            f"q:{norm_query}",
            f"m:{model.strip()}",
            f"ctx:{norm_context}",
            f"user:{user_id}",
            f"corpus:{corpus_tag}",
            f"prompt_v:{system_prompt_version}",
        ]
        raw_key = "|".join(raw_parts)
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    def get(
        self,
        query: str,
        model: str,
        user_id: str,
        context_summary: str = "",
        use_retrieval: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Look up valid unexpired response from cache for the authenticated user scope."""
        if not self.settings.enable_response_cache or not user_id:
            return None

        cache_key = self.compute_cache_key(
            query=query,
            model=model,
            user_id=user_id,
            context_summary=context_summary,
            use_retrieval=use_retrieval,
        )

        entry_json: Optional[str] = None
        if self._use_redis and self._redis:
            try:
                redis_key = f"nexusai:cache:entry:{cache_key}"
                entry_json = self._redis.get(redis_key)
            except Exception as e:
                logger.warning(f"Redis cache get failed ({e}), checking memory store.")

        if entry_json is None:
            # Check fallback shared memory store with TTL validation
            exp = ResponseCache._shared_ttls.get(cache_key)
            if exp is not None and time.time() > exp:
                ResponseCache._shared_memory_store.pop(cache_key, None)
                ResponseCache._shared_ttls.pop(cache_key, None)
                self._misses += 1
                return None
            entry_json = ResponseCache._shared_memory_store.get(cache_key)

        if not entry_json:
            self._misses += 1
            return None

        try:
            data = json.loads(entry_json)
        except Exception:
            self._misses += 1
            return None

        # Ensure user authorization matches (reject on mismatch including empty user_id)
        cached_user = data.get("user_id") or ""
        if not cached_user or cached_user != user_id:
            self._misses += 1
            return None

        self._hits += 1
        return data

    def set(
        self,
        query: str,
        model: str,
        answer: str,
        user_id: str,
        citations: Optional[List[Dict[str, Any]]] = None,
        verification: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        context_summary: str = "",
        use_retrieval: bool = True,
        ttl_seconds: Optional[int] = None,
    ) -> None:
        """Store an eligible generated response in the cache with user scoping and native TTL."""
        if not self.settings.enable_response_cache or not answer.strip() or not user_id:
            return

        ttl = ttl_seconds or self.settings.cache_ttl_seconds
        now_ts = time.time()
        cache_key = self.compute_cache_key(
            query=query,
            model=model,
            user_id=user_id,
            context_summary=context_summary,
            use_retrieval=use_retrieval,
        )

        meta = dict(metadata or {})
        meta["cached_at_ts"] = now_ts
        entry = {
            "cache_key": cache_key,
            "user_id": user_id,
            "query": query,
            "model": model,
            "answer": answer,
            "citations": citations or [],
            "verification": verification or {},
            "metadata": meta,
            "cached": True,
        }
        entry_json = json.dumps(entry)

        if self._use_redis and self._redis:
            try:
                redis_key = f"nexusai:cache:entry:{cache_key}"
                self._redis.set(redis_key, entry_json, ex=ttl)
                return
            except Exception as e:
                logger.warning(f"Redis cache set failed ({e}), saving to fallback memory store.")

        ResponseCache._shared_memory_store[cache_key] = entry_json
        ResponseCache._shared_ttls[cache_key] = now_ts + ttl

    def clear(self) -> int:
        """Clear all cached entries."""
        cleared = 0
        if self._use_redis and self._redis:
            try:
                keys = self._redis.keys("nexusai:cache:entry:*")
                if keys:
                    cleared = self._redis.delete(*keys)
            except Exception as e:
                logger.warning(f"Redis cache clear failed: {e}")

        cleared += len(ResponseCache._shared_memory_store)
        ResponseCache._shared_memory_store.clear()
        ResponseCache._shared_ttls.clear()
        self._invalidations += 1
        return cleared

    def get_stats(self) -> Dict[str, Any]:
        """Retrieve operational cache metrics."""
        count = 0
        if self._use_redis and self._redis:
            try:
                keys = self._redis.keys("nexusai:cache:entry:*")
                count = len(keys)
            except Exception:
                count = len(ResponseCache._shared_memory_store)
        else:
            count = len(ResponseCache._shared_memory_store)

        total_lookups = self._hits + self._misses
        hit_rate = round(self._hits / total_lookups, 4) if total_lookups > 0 else 0.0
        estimated_savings_usd = round(self._hits * 0.0015, 4)

        return {
            "enabled": self.settings.enable_response_cache,
            "backend": "redis" if self._use_redis else "shared_memory",
            "cache_entries": count,
            "hits": self._hits,
            "misses": self._misses,
            "total_lookups": total_lookups,
            "hit_rate": hit_rate,
            "invalidations": self._invalidations,
            "corpus_fingerprint": self.corpus_fingerprint,
            "estimated_calls_avoided": self._hits,
            "estimated_savings_usd": estimated_savings_usd,
        }


def get_cache() -> ResponseCache:
    """Retrieve singleton ResponseCache instance."""
    if ResponseCache._instance is None:
        with ResponseCache._lock:
            if ResponseCache._instance is None:
                ResponseCache._instance = ResponseCache()
    return ResponseCache._instance
