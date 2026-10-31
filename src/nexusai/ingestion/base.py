"""Base classes and data models for document ingestion."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Document:
    """Represents a discrete unit of text data with associated metadata."""

    content: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert document to a serializable dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Document:
        """Create a Document instance from a dictionary."""
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            content=data.get("content", ""),
            metadata=data.get("metadata", {}),
        )


class BaseDocumentLoader(ABC):
    """Abstract interface for ingesting raw data into documents."""

    @abstractmethod
    def load(self) -> List[Document]:
        """Load data and return a list of Documents."""
        pass
