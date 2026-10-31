"""Configurable reranker for secondary precision ranking."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List, Optional

from nexusai.config import get_settings
from nexusai.schemas import SearchResult

logger = logging.getLogger(__name__)


class BaseReranker(ABC):
    """Abstract interface for passage reranking."""

    @abstractmethod
    def rerank(self, query: str, results: List[SearchResult], top_k: Optional[int] = None) -> List[SearchResult]:
        pass


class CrossEncoderReranker(BaseReranker):
    """Lightweight cross-encoder reranker with configurable pass-through mode."""

    def __init__(self, enabled: Optional[bool] = None) -> None:
        settings = get_settings()
        self.enabled = enabled if enabled is not None else settings.enable_reranker
        self._model = None

    def rerank(self, query: str, results: List[SearchResult], top_k: Optional[int] = None) -> List[SearchResult]:
        if not results:
            return []

        limit = top_k or len(results)
        if not self.enabled:
            return results[:limit]

        # In production with sentence-transformers or cross-encoder installed, compute cross-attention score
        # In baseline mode, compute token co-occurrence boost
        query_words = set(query.lower().split())

        reranked: List[SearchResult] = []
        for res in results:
            content_words = set(res.chunk.content.lower().split())
            overlap_ratio = len(query_words.intersection(content_words)) / max(len(query_words), 1)

            # Boost initial retrieval score with lexical density
            new_score = round(res.score * 0.7 + overlap_ratio * 0.3, 4)
            reranked.append(
                SearchResult(
                    chunk=res.chunk,
                    score=new_score,
                    retrieval_type="reranked",
                )
            )

        reranked.sort(key=lambda s: s.score, reverse=True)
        return reranked[:limit]
