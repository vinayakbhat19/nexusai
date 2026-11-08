"""Hybrid retrieval combining dense vector search and BM25 keyword search with Reciprocal Rank Fusion."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi

from nexusai.config import get_settings
from nexusai.retrieval.query_rewriter import QueryRewriter
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.schemas import Chunk, SearchResult

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> List[str]:
    """Basic word tokenizer for keyword BM25 indexing."""
    return re.findall(r"\b\w+\b", text.lower())


class BM25Index:
    """Keyword search index powered by BM25Okapi with incremental updates."""

    def __init__(self) -> None:
        self._chunks_by_id: Dict[str, Chunk] = {}
        self._ordered_chunks: List[Chunk] = []
        self._bm25: Optional[BM25Okapi] = None

    @property
    def chunks(self) -> List[Chunk]:
        return list(self._chunks_by_id.values())

    def index_chunks(self, chunks: List[Chunk]) -> None:
        """Add or update chunks in the BM25 index."""
        if not chunks:
            return
        for c in chunks:
            self._chunks_by_id[c.id] = c

        self._rebuild_index()

    def remove_document(self, document_id: str) -> None:
        """Remove all chunks associated with a parent document ID."""
        to_delete = [
            cid
            for cid, c in self._chunks_by_id.items()
            if c.document_id == document_id or c.metadata.get("parent_doc_id") == document_id
        ]
        if to_delete:
            for cid in to_delete:
                self._chunks_by_id.pop(cid, None)
            self._rebuild_index()

    def _rebuild_index(self) -> None:
        self._ordered_chunks = list(self._chunks_by_id.values())
        if not self._ordered_chunks:
            self._bm25 = None
            return

        tokenized_corpus = [_tokenize(c.content) for c in self._ordered_chunks]
        self._bm25 = BM25Okapi(tokenized_corpus)

    def search(
        self,
        query: str,
        top_k: int = 5,
        allowed_document_ids: Optional[List[str]] = None,
    ) -> List[SearchResult]:
        """Perform sparse keyword retrieval with optional document isolation."""
        if allowed_document_ids is not None and len(allowed_document_ids) == 0:
            return []
        if not self._bm25 or not self._ordered_chunks:
            return []

        tokens = _tokenize(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)

        # Pair chunks with scores
        scored: List[SearchResult] = []
        for chunk, score in zip(self._ordered_chunks, scores):
            if allowed_document_ids is not None:
                doc_id = chunk.document_id or chunk.metadata.get("parent_doc_id")
                if doc_id not in allowed_document_ids:
                    continue
            if score > 0.0:
                scored.append(SearchResult(chunk=chunk, score=float(score), retrieval_type="bm25"))

        scored.sort(key=lambda s: s.score, reverse=True)
        return scored[:top_k]

    def count(self) -> int:
        return len(self._chunks_by_id)

    def clear(self) -> None:
        self._chunks_by_id.clear()
        self._ordered_chunks.clear()
        self._bm25 = None


class HybridRetriever:
    """Combines dense vector retrieval and BM25 keyword search using Reciprocal Rank Fusion (RRF)."""

    def __init__(
        self,
        vector_store: Optional[QdrantVectorStore] = None,
        bm25_index: Optional[BM25Index] = None,
        alpha: Optional[float] = None,
        rrf_k: Optional[int] = None,
        auto_sync: bool = True,
    ) -> None:
        settings = get_settings()
        self.vector_store = vector_store or QdrantVectorStore()
        self.bm25_index = bm25_index or BM25Index()
        self.alpha = alpha if alpha is not None else settings.hybrid_alpha
        self.rrf_k = rrf_k if rrf_k is not None else settings.rrf_k

        if auto_sync and self.bm25_index.count() == 0:
            self.sync_from_vector_store()

    def sync_from_vector_store(self) -> int:
        """Hydrate BM25 index with existing chunks stored in Qdrant."""
        try:
            chunks = self.vector_store.get_all_chunks()
            if chunks:
                self.bm25_index.index_chunks(chunks)
                logger.info(f"Synchronized {len(chunks)} chunks from vector store into BM25 index.")
            return len(chunks)
        except Exception as e:
            logger.debug(f"BM25 sync from vector store bypassed: {e}")
            return 0

    def index_chunks(self, chunks: List[Chunk]) -> None:
        """Index chunks into both vector store and keyword index."""
        if not chunks:
            return
        self.vector_store.add_chunks(chunks)
        self.bm25_index.index_chunks(chunks)

    def delete_document(self, document_id: str) -> None:
        """Delete all chunks for a document from both vector store and keyword index."""
        self.vector_store.delete_document(document_id)
        self.bm25_index.remove_document(document_id)

    def _single_query_retrieve(
        self,
        query: str,
        top_k: int,
        min_score: float,
        use_hybrid: bool,
        filters: Optional[Dict[str, Any]],
        allowed_document_ids: Optional[List[str]] = None,
    ) -> List[SearchResult]:
        if allowed_document_ids is not None and len(allowed_document_ids) == 0:
            return []

        dense_results = self.vector_store.search(
            query=query,
            top_k=top_k * 2,
            min_score=min_score,
            filters=filters,
            allowed_document_ids=allowed_document_ids,
        )

        if not use_hybrid or self.bm25_index.count() == 0:
            return dense_results[:top_k]

        sparse_results = self.bm25_index.search(
            query=query,
            top_k=top_k * 2,
            allowed_document_ids=allowed_document_ids,
        )

        rrf_scores: Dict[str, float] = {}
        chunk_map: Dict[str, Chunk] = {}

        dense_weight = self.alpha
        sparse_weight = 1.0 - self.alpha

        for rank, res in enumerate(dense_results, start=1):
            cid = res.chunk.id
            chunk_map[cid] = res.chunk
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (dense_weight / (self.rrf_k + rank))

        for rank, res in enumerate(sparse_results, start=1):
            cid = res.chunk.id
            chunk_map[cid] = res.chunk
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (sparse_weight / (self.rrf_k + rank))

        fused: List[SearchResult] = []
        for cid, score in rrf_scores.items():
            fused.append(
                SearchResult(
                    chunk=chunk_map[cid],
                    score=round(score, 6),
                    retrieval_type="hybrid",
                )
            )

        fused.sort(key=lambda s: s.score, reverse=True)
        return fused[:top_k]

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
        use_hybrid: bool = True,
        rewrite_query: bool = True,
        filters: Optional[Dict[str, Any]] = None,
        allowed_document_ids: Optional[List[str]] = None,
    ) -> List[SearchResult]:
        """Perform hybrid or pure vector search with optional multi-query expansion and RRF."""
        if not query.strip():
            return []
        if allowed_document_ids is not None and len(allowed_document_ids) == 0:
            return []

        queries = QueryRewriter.rewrite(query) if rewrite_query else [query]

        if len(queries) == 1:
            return self._single_query_retrieve(
                query=queries[0],
                top_k=top_k,
                min_score=min_score,
                use_hybrid=use_hybrid,
                filters=filters,
                allowed_document_ids=allowed_document_ids,
            )

        # Multi-query fusion across query variants
        aggregated_scores: Dict[str, float] = {}
        chunk_map: Dict[str, Chunk] = {}

        for q in queries:
            sub_results = self._single_query_retrieve(
                query=q,
                top_k=top_k * 2,
                min_score=min_score,
                use_hybrid=use_hybrid,
                filters=filters,
                allowed_document_ids=allowed_document_ids,
            )
            for rank, sr in enumerate(sub_results, start=1):
                cid = sr.chunk.id
                chunk_map[cid] = sr.chunk
                aggregated_scores[cid] = aggregated_scores.get(cid, 0.0) + (1.0 / (self.rrf_k + rank))

        final_results: List[SearchResult] = []
        for cid, score in aggregated_scores.items():
            final_results.append(
                SearchResult(
                    chunk=chunk_map[cid],
                    score=round(score, 6),
                    retrieval_type="hybrid_multiquery",
                )
            )

        final_results.sort(key=lambda s: s.score, reverse=True)
        return final_results[:top_k]
