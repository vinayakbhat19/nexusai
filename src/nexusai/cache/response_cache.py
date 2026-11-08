"""Intelligent response cache with cryptographic keying and user-scoped invalidation."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional

from nexusai.config import get_settings
from nexusai.db.repository import get_repository

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Normalize query text for deterministic hashing."""
    cleaned = text.lower().strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Remove trailing punctuation
    cleaned = re.sub(r"[?!.,;]+$", "", cleaned).strip()
    return cleaned


class ResponseCache:
    """Multi-factor response cache with user access scoping backed by SQLite and memory metrics."""

    _instance: Optional[ResponseCache] = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self.settings = get_settings()
        self.repo = get_repository()
        self._corpus_fingerprint: str = "init-v1"
        self._user_fingerprints: Dict[str, str] = {}
        self._hits = 0
        self._misses = 0
        self._invalidations = 0

    @property
    def corpus_fingerprint(self) -> str:
        return self._corpus_fingerprint

    def invalidate_corpus(self) -> None:
        """Bump global corpus fingerprint when documents change."""
        with ResponseCache._lock:
            self._corpus_fingerprint = f"fp-{time.time_ns()}"
            self._invalidations += 1
            logger.info(f"Response cache global corpus invalidated. New fingerprint: {self._corpus_fingerprint}")

    def invalidate_user(self, user_id: str) -> None:
        """Invalidate user-specific response cache when a user's document associations change."""
        with ResponseCache._lock:
            self._user_fingerprints[user_id] = f"ufp-{time.time_ns()}"
            self._invalidations += 1
            logger.info(f"Response cache invalidated for user '{user_id}'.")

    def compute_cache_key(
        self,
        query: str,
        model: str,
        context_summary: str = "",
        user_id: str = "",
        use_retrieval: bool = True,
        system_prompt_version: str = "v1",
    ) -> str:
        """Generate a SHA-256 cache key factoring all elements affecting the response and user access scope."""
        norm_query = _normalize_text(query)
        norm_context = _normalize_text(context_summary)

        if use_retrieval:
            user_fp = self._user_fingerprints.get(user_id, "u-init")
            corpus_tag = f"{self._corpus_fingerprint}:{user_id}:{user_fp}"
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
        context_summary: str = "",
        user_id: str = "",
        use_retrieval: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Look up valid unexpired response from cache for the authenticated user scope."""
        if not self.settings.enable_response_cache:
            return None

        cache_key = self.compute_cache_key(
            query=query,
            model=model,
            context_summary=context_summary,
            user_id=user_id,
            use_retrieval=use_retrieval,
        )
        conn = self.repo._get_connection()
        now_ts = time.time()

        cursor = conn.execute(
            """
            SELECT cache_key, user_id, query, model, answer, citations_json,
                   verification_json, metadata_json, expires_at
            FROM response_cache
            WHERE cache_key = ?
            """,
            (cache_key,),
        )
        row = cursor.fetchone()

        if not row:
            self._misses += 1
            return None

        # Ensure user authorization matches (empty user_id in record allows public/test hit)
        cached_user = row["user_id"] or ""
        if cached_user and user_id and cached_user != user_id:
            self._misses += 1
            return None

        expires_at_ts = float(row["expires_at"])
        if now_ts > expires_at_ts:
            with conn:
                conn.execute("DELETE FROM response_cache WHERE cache_key = ?", (cache_key,))
            self._misses += 1
            return None

        self._hits += 1
        return {
            "cache_key": row["cache_key"],
            "query": row["query"],
            "model": row["model"],
            "answer": row["answer"],
            "citations": json.loads(row["citations_json"] or "[]"),
            "verification": json.loads(row["verification_json"] or "{}"),
            "metadata": json.loads(row["metadata_json"] or "{}"),
            "cached": True,
        }

    def set(
        self,
        query: str,
        model: str,
        answer: str,
        citations: Optional[List[Dict[str, Any]]] = None,
        verification: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        context_summary: str = "",
        user_id: str = "",
        use_retrieval: bool = True,
        ttl_seconds: Optional[int] = None,
    ) -> None:
        """Store an eligible generated response in the cache with user scoping."""
        if not self.settings.enable_response_cache or not answer.strip():
            return

        ttl = ttl_seconds or self.settings.cache_ttl_seconds
        now_ts = time.time()
        expires_at_ts = now_ts + ttl
        cache_key = self.compute_cache_key(
            query=query,
            model=model,
            context_summary=context_summary,
            user_id=user_id,
            use_retrieval=use_retrieval,
        )

        cit_json = json.dumps(citations or [])
        ver_json = json.dumps(verification or {})
        meta = dict(metadata or {})
        meta["cached_at_ts"] = now_ts
        meta_json = json.dumps(meta)

        conn = self.repo._get_connection()
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO response_cache (
                    cache_key, user_id, query, model, answer, citations_json,
                    verification_json, metadata_json, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cache_key,
                    user_id,
                    query,
                    model,
                    answer,
                    cit_json,
                    ver_json,
                    meta_json,
                    str(now_ts),
                    str(expires_at_ts),
                ),
            )

    def clear(self) -> int:
        """Clear all cached entries."""
        conn = self.repo._get_connection()
        with conn:
            cursor = conn.execute("DELETE FROM response_cache")
            cleared = cursor.rowcount
        self._invalidations += 1
        return cleared

    def get_stats(self) -> Dict[str, Any]:
        """Retrieve operational cache metrics."""
        conn = self.repo._get_connection()
        cursor = conn.execute("SELECT COUNT(*) as count FROM response_cache")
        row = cursor.fetchone()
        count = row["count"] if row else 0

        total_lookups = self._hits + self._misses
        hit_rate = round(self._hits / total_lookups, 4) if total_lookups > 0 else 0.0
        estimated_savings_usd = round(self._hits * 0.0015, 4)

        return {
            "enabled": self.settings.enable_response_cache,
            "cache_entries": count,
            "hits": self._hits,
            "misses": self._misses,
            "total_lookups": total_lookups,
            "hit_rate": hit_rate,
            "invalidations": self._invalidations,
            "corpus_fingerprint": self._corpus_fingerprint,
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
