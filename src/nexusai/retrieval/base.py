"""Base classes and data models for document retrieval and vector stores."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List

from nexusai.ingestion.base import Document


@dataclass
class SearchResult:
    """Represents a retrieved document paired with its relevance score."""

    document: Document
    score: float

    def to_dict(self) -> dict:
        return {
            "document": self.document.to_dict(),
            "score": self.score,
        }


class BaseRetriever(ABC):
    """Abstract interface for knowledge retrieval components."""

    @abstractmethod
    def add_documents(self, documents: List[Document]) -> None:
        """Index a list of documents into the store."""
        pass

    @abstractmethod
    def retrieve(self, query: str, top_k: int = 5) -> List[SearchResult]:
        """Search and retrieve the top-k most relevant documents for a query."""
        pass
