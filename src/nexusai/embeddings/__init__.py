"""Embeddings package for NexusAI."""

from __future__ import annotations

from nexusai.embeddings.base import BaseEmbeddings
from nexusai.embeddings.providers import (
    LocalEmbeddings,
    MockEmbeddings,
    OpenAIEmbeddings,
    get_embedding_provider,
)

__all__ = [
    "BaseEmbeddings",
    "MockEmbeddings",
    "LocalEmbeddings",
    "OpenAIEmbeddings",
    "get_embedding_provider",
]
