"""Base classes and interfaces for text and document chunking."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from nexusai.ingestion.base import Document


class BaseChunker(ABC):
    """Abstract base class for chunking documents into smaller retrieval segments."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be strictly less than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @abstractmethod
    def split_text(self, text: str) -> List[str]:
        """Split a raw text string into a list of chunk strings."""
        pass

    def split_documents(self, documents: List[Document]) -> List[Document]:
        """Split a list of parent Documents into chunked Documents with metadata."""
        chunked_docs: List[Document] = []
        for doc in documents:
            chunks = self.split_text(doc.content)
            for idx, chunk in enumerate(chunks):
                chunk_meta = dict(doc.metadata)
                chunk_meta.update(
                    {
                        "parent_id": doc.id,
                        "chunk_index": idx,
                        "total_chunks": len(chunks),
                        "chunk_size": len(chunk),
                    }
                )
                chunked_docs.append(
                    Document(
                        id=f"{doc.id}-chunk-{idx}",
                        content=chunk,
                        metadata=chunk_meta,
                    )
                )
        return chunked_docs
