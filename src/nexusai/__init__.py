"""NexusAI: Multi-Model RAG, Intelligent Routing, and Tool-Calling Platform."""

from __future__ import annotations

__version__ = "0.1.0"

from nexusai.config import Settings, get_settings
from nexusai.schemas import (
    ChatMessage,
    Chunk,
    Citation,
    Document,
    DocumentType,
    MessageRole,
    ModelProvider,
    ModelResponse,
    RAGResponse,
    RetrievalParams,
    RoutingDecision,
    SearchResult,
    TaskType,
    ToolCall,
    ToolResult,
    VerificationResult,
)

__all__ = [
    "__version__",
    "Settings",
    "get_settings",
    "Document",
    "DocumentType",
    "Chunk",
    "SearchResult",
    "RetrievalParams",
    "Citation",
    "ChatMessage",
    "MessageRole",
    "ModelProvider",
    "ModelResponse",
    "TaskType",
    "RoutingDecision",
    "ToolCall",
    "ToolResult",
    "VerificationResult",
    "RAGResponse",
]
