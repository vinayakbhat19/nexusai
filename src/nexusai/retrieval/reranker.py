"""Configurable reranker for secondary precision ranking."""

from __future__ import annotations

import asyncio
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, ClassVar, List, Optional

from nexusai.config import get_settings
from nexusai.schemas import SearchResult

logger = logging.getLogger(__name__)


class BaseReranker(ABC):
    """Abstract interface for passage reranking."""

    @abstractmethod
    def rerank(self, query: str, results: List[SearchResult], top_k: Optional[int] = None) -> List[SearchResult]:
        pass


class CrossEncoderReranker(BaseReranker):
    """Cross-encoder reranker with lazy-loaded sentence-transformers model and lexical fallback."""

    _semaphore: ClassVar[Optional[asyncio.Semaphore]] = None

    @classmethod
    def get_semaphore(cls, max_concurrency: int = 4) -> asyncio.Semaphore:
        """Get or initialize singleton asyncio.Semaphore guarding cross-encoder execution."""
        if cls._semaphore is None:
            cls._semaphore = asyncio.Semaphore(max_concurrency)
        return cls._semaphore

    def __init__(
        self,
        enabled: Optional[bool] = None,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        max_candidates: Optional[int] = None,
    ) -> None:
        settings = get_settings()
        self.enabled = enabled if enabled is not None else settings.enable_reranker
        self.model_name = model_name
        self.max_candidates = max_candidates if max_candidates is not None else settings.reranker_max_candidates
        self._model: Optional[Any] = None
        self._model_load_attempted: bool = False

    async def rerank_async(
        self, query: str, results: List[SearchResult], top_k: Optional[int] = None
    ) -> List[SearchResult]:
        """Perform reranking guarded by an asyncio.Semaphore to prevent neural model thread saturation."""
        import anyio

        sem = self.get_semaphore()
        async with sem:
            return await anyio.to_thread.run_sync(lambda: self.rerank(query=query, results=results, top_k=top_k))

    def _get_model(self) -> Optional[Any]:
        """Lazy-load sentence_transformers CrossEncoder model on first call."""
        if not self._model_load_attempted:
            self._model_load_attempted = True
            try:
                from sentence_transformers import CrossEncoder

                self._model = CrossEncoder(self.model_name)
                logger.info(f"Loaded CrossEncoder model '{self.model_name}'")
            except Exception as e:
                logger.warning(
                    f"CrossEncoder '{self.model_name}' unavailable ({e}). Using lexical reranking fallback."
                )
                self._model = None
        return self._model

    def rerank(self, query: str, results: List[SearchResult], top_k: Optional[int] = None) -> List[SearchResult]:
        if not results:
            return []

        limit = top_k or len(results)
        candidates = results[: self.max_candidates]
        if not self.enabled:
            return candidates[:limit]

        # 1. Attempt neural cross-encoder scoring if dependency and model are available
        model = self._get_model()
        if model is not None:
            try:
                pairs = [(query, res.chunk.content) for res in candidates]
                scores = model.predict(pairs)
                scored = list(zip(candidates, scores))
                scored.sort(key=lambda item: float(item[1]), reverse=True)
                return [
                    SearchResult(
                        chunk=res.chunk,
                        score=round(float(score), 4),
                        retrieval_type="cross_encoder",
                    )
                    for res, score in scored[:limit]
                ]
            except Exception as e:
                logger.error(f"CrossEncoder inference failed: {e}. Falling back to lexical scoring.")

        # 2. Lexical relevance fallback when sentence-transformers is absent or model load fails
        query_words = set(re.findall(r"\w+", query.lower()))
        stopwords = {
            "is", "in", "the", "a", "an", "and", "or", "of", "to", "for",
            "with", "on", "at", "by", "from", "how", "does", "work", "what",
        }
        meaningful_query_words = query_words - stopwords or query_words

        reranked: List[SearchResult] = []
        for res in candidates:
            content_words = set(re.findall(r"\w+", res.chunk.content.lower()))
            overlap_ratio = len(meaningful_query_words.intersection(content_words)) / max(len(meaningful_query_words), 1)

            # Rerank score prioritizes query-content relevance over initial dense/sparse score
            new_score = round(overlap_ratio * 0.7 + res.score * 0.3, 4)
            reranked.append(
                SearchResult(
                    chunk=res.chunk,
                    score=new_score,
                    retrieval_type="reranked",
                )
            )

        reranked.sort(key=lambda s: s.score, reverse=True)
        return reranked[:limit]
