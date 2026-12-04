"""Persistent and in-memory vector storage powered by Qdrant."""

from __future__ import annotations

import atexit
import logging
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchAny, MatchValue, PointStruct, VectorParams

from nexusai.config import get_settings
from nexusai.embeddings.base import BaseEmbeddings
from nexusai.embeddings.providers import get_embedding_provider
from nexusai.schemas import Chunk, SearchResult

logger = logging.getLogger(__name__)

# Namespace for deterministic chunk UUIDs
NAMESPACE_NEXUS = uuid.UUID("aeeab0d1-462c-4429-9811-ae5f61eae5f5")

# Process-level client cache to avoid lock collisions on local embedded storage
_CLIENT_CACHE: Dict[str, QdrantClient] = {}


def _cleanup_clients() -> None:
    for client in list(_CLIENT_CACHE.values()):
        try:
            client.close()
        except Exception:
            pass
    _CLIENT_CACHE.clear()


atexit.register(_cleanup_clients)


class QdrantVectorStore:
    """Manages dense vector storage and semantic search operations using Qdrant."""

    def __init__(
        self,
        collection_name: Optional[str] = None,
        storage_path: Optional[str | Path] = None,
        in_memory: bool = False,
        embeddings: Optional[BaseEmbeddings] = None,
        url: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        self.settings = get_settings()
        self.collection_name = collection_name or self.settings.collection_name
        self.embeddings = embeddings or get_embedding_provider()
        self._remote_url: Optional[str] = None
        self._remote_api_key: Optional[str] = None

        if in_memory:
            self.client = QdrantClient(":memory:")
        elif url or self.settings.qdrant_url:
            target_url = url or self.settings.qdrant_url
            target_key = api_key or self.settings.qdrant_api_key
            self._remote_url = target_url
            self._remote_api_key = target_key
            cache_key = f"remote:{target_url}"
            if cache_key not in _CLIENT_CACHE:
                _CLIENT_CACHE[cache_key] = QdrantClient(url=target_url, api_key=target_key)
            self.client = _CLIENT_CACHE[cache_key]
        elif self.settings.vector_store_backend == "in_memory":
            self.client = QdrantClient(":memory:")
        else:
            path_str = str(Path(storage_path or self.settings.vector_store_path).resolve())
            Path(path_str).mkdir(parents=True, exist_ok=True)
            if path_str not in _CLIENT_CACHE:
                _CLIENT_CACHE[path_str] = QdrantClient(path=path_str)
            self.client = _CLIENT_CACHE[path_str]

        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Create collection if it does not yet exist."""
        collections = self.client.get_collections().collections
        existing_names = [c.name for c in collections]

        if self.collection_name not in existing_names:
            logger.info(
                f"Creating Qdrant collection '{self.collection_name}' "
                f"(dim={self.embeddings.dimension}, distance=COSINE)"
            )
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embeddings.dimension,
                    distance=Distance.COSINE,
                ),
            )

    @staticmethod
    def _deterministic_point_id(chunk: Chunk) -> str:
        """Compute an idempotent UUIDv5 from parent document ID and chunk index."""
        seed = f"{chunk.document_id}:{chunk.chunk_index}"
        return str(uuid.uuid5(NAMESPACE_NEXUS, seed))

    def add_chunks(self, chunks: List[Chunk], batch_size: int = 16) -> int:
        """Embed and upsert chunks into the collection idempotently in bounded memory batches."""
        if not chunks:
            return 0

        total_upserted = 0
        step = max(1, batch_size)
        for start in range(0, len(chunks), step):
            chunk_batch = chunks[start : start + step]
            unembedded_indices = [i for i, c in enumerate(chunk_batch) if not c.embedding]
            if unembedded_indices:
                unembedded_texts = [chunk_batch[i].content for i in unembedded_indices]
                computed_vectors = self.embeddings.embed_documents(unembedded_texts)
                for idx, vec in zip(unembedded_indices, computed_vectors):
                    chunk_batch[idx].embedding = vec

            points: List[PointStruct] = []
            for c in chunk_batch:
                point_id = self._deterministic_point_id(c)
                payload = {
                    "chunk_id": c.id,
                    "document_id": c.document_id,
                    "parent_doc_id": c.metadata.get("parent_doc_id", c.document_id),
                    "content": c.content,
                    "chunk_index": c.chunk_index,
                    "total_chunks": c.total_chunks,
                    "metadata": c.metadata,
                }
                points.append(PointStruct(id=point_id, vector=c.embedding, payload=payload))

            self.client.upsert(collection_name=self.collection_name, points=points)
            total_upserted += len(points)

        logger.debug(f"Upserted {total_upserted} chunks into collection '{self.collection_name}'")
        return total_upserted

    def search(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
        filters: Optional[Dict[str, Any]] = None,
        allowed_document_ids: Optional[List[str]] = None,
    ) -> List[SearchResult]:
        """Perform semantic dense search over indexed chunks with optional multi-user document isolation."""
        if allowed_document_ids is not None and len(allowed_document_ids) == 0:
            return []

        query_vector = self.embeddings.embed_query(query)

        # Build Qdrant metadata filter if specified
        must_conditions = []
        if filters:
            for k, v in filters.items():
                must_conditions.append(FieldCondition(key=f"metadata.{k}", match=MatchValue(value=v)))

        if allowed_document_ids is not None:
            must_conditions.append(FieldCondition(key="document_id", match=MatchAny(any=allowed_document_ids)))

        qdrant_filter = Filter(must=must_conditions) if must_conditions else None

        try:
            res = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=top_k,
                query_filter=qdrant_filter,
                score_threshold=min_score if min_score > 0.0 else None,
            )
            raw_points = res.points
        except Exception as exc:
            from qdrant_client.http.exceptions import UnexpectedResponse

            remote_base = self._remote_url or self.settings.qdrant_url
            if isinstance(exc, UnexpectedResponse) and exc.status_code == 404 and remote_base:
                import httpx

                body: Dict[str, Any] = {
                    "vector": query_vector,
                    "limit": top_k,
                    "with_payload": True,
                }
                if qdrant_filter is not None:
                    body["filter"] = qdrant_filter.model_dump(exclude_none=True)
                if min_score > 0.0:
                    body["score_threshold"] = min_score
                headers = {}
                if self._remote_api_key or self.settings.qdrant_api_key:
                    headers["api-key"] = self._remote_api_key or self.settings.qdrant_api_key
                resp = httpx.post(
                    f"{remote_base.rstrip('/')}/collections/{self.collection_name}/points/search",
                    json=body,
                    headers=headers,
                    timeout=15.0,
                )
                resp.raise_for_status()
                raw_points = resp.json().get("result", [])
            else:
                raise

        results: List[SearchResult] = []
        for pt in raw_points:
            if isinstance(pt, dict):
                pt_score = pt.get("score")
                payload = pt.get("payload") or {}
                pt_id = pt.get("id")
            else:
                pt_score = pt.score
                payload = pt.payload or {}
                pt_id = pt.id
            score = float(pt_score) if pt_score is not None else 0.0
            chunk = Chunk(
                id=payload.get("chunk_id", str(pt_id)),
                document_id=payload.get("document_id", ""),
                content=payload.get("content", ""),
                chunk_index=payload.get("chunk_index", 0),
                total_chunks=payload.get("total_chunks", 1),
                metadata=payload.get("metadata", {}),
            )
            results.append(SearchResult(chunk=chunk, score=score, retrieval_type="vector"))

        return results

    def delete_document(self, document_id: str) -> None:
        """Delete all chunk points belonging to a specific parent document ID."""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                should=[
                    FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    FieldCondition(key="metadata.parent_doc_id", match=MatchValue(value=document_id)),
                ]
            ),
        )

    def get_all_chunks(self, limit: int = 10000) -> List[Chunk]:
        """Scroll and retrieve all indexed chunks from the collection."""
        try:
            scroll_res = self.client.scroll(
                collection_name=self.collection_name,
                limit=limit,
                with_payload=True,
                with_vectors=False,
            )
            points = scroll_res[0] if scroll_res else []
        except Exception as e:
            logger.warning(f"Failed to scroll points from collection '{self.collection_name}': {e}")
            return []

        chunks: List[Chunk] = []
        for pt in points:
            payload = pt.payload or {}
            chunks.append(
                Chunk(
                    id=payload.get("chunk_id", str(pt.id)),
                    document_id=payload.get("document_id", ""),
                    content=payload.get("content", ""),
                    chunk_index=payload.get("chunk_index", 0),
                    total_chunks=payload.get("total_chunks", 1),
                    metadata=payload.get("metadata", {}),
                )
            )
        return chunks

    def get_all_documents(self) -> List[Dict[str, Any]]:
        """Return aggregated summary metadata for all distinct documents indexed."""
        chunks = self.get_all_chunks()
        doc_groups: Dict[str, Dict[str, Any]] = {}

        for c in chunks:
            doc_id = c.metadata.get("parent_doc_id") or c.document_id or c.id
            if doc_id not in doc_groups:
                filename = c.metadata.get("filename") or Path(c.metadata.get("source", "document")).name
                doc_groups[doc_id] = {
                    "document_id": doc_id,
                    "filename": filename,
                    "doc_type": c.metadata.get("doc_type") or c.metadata.get("file_extension", "txt").lstrip("."),
                    "source": c.metadata.get("source", ""),
                    "total_chunks": 0,
                    "total_chars": 0,
                    "sample_content": c.content[:200],
                }
            doc_groups[doc_id]["total_chunks"] += 1
            doc_groups[doc_id]["total_chars"] += len(c.content)

        return list(doc_groups.values())

    def count(self) -> int:
        """Return total indexed vectors in collection."""
        res = self.client.count(collection_name=self.collection_name)
        return res.count

    def clear(self) -> None:
        """Drop and recreate the collection."""
        self.client.delete_collection(collection_name=self.collection_name)
        self._ensure_collection()
