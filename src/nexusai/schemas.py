"""Domain schemas and data contracts for NexusAI."""

from __future__ import annotations

import uuid
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    PDF = "pdf"
    TXT = "txt"
    MD = "md"
    DOCX = "docx"
    CSV = "csv"
    EXCEL = "excel"
    IMAGE = "image"
    AUDIO = "audio"
    ARCHIVE = "archive"
    UNKNOWN = "unknown"

    @classmethod
    def from_extension(cls, ext: str) -> DocumentType:
        clean = ext.lower().lstrip(".")
        mapping = {
            "pdf": cls.PDF,
            "txt": cls.TXT,
            "text": cls.TXT,
            "log": cls.TXT,
            "rtf": cls.TXT,
            "py": cls.TXT,
            "js": cls.TXT,
            "jsx": cls.TXT,
            "ts": cls.TXT,
            "tsx": cls.TXT,
            "json": cls.TXT,
            "yaml": cls.TXT,
            "yml": cls.TXT,
            "xml": cls.TXT,
            "html": cls.TXT,
            "htm": cls.TXT,
            "css": cls.TXT,
            "sql": cls.TXT,
            "sh": cls.TXT,
            "ini": cls.TXT,
            "toml": cls.TXT,
            "md": cls.MD,
            "markdown": cls.MD,
            "docx": cls.DOCX,
            "csv": cls.CSV,
            "tsv": cls.CSV,
            "xlsx": cls.EXCEL,
            "xls": cls.EXCEL,
            "png": cls.IMAGE,
            "jpg": cls.IMAGE,
            "jpeg": cls.IMAGE,
            "webp": cls.IMAGE,
            "gif": cls.IMAGE,
            "bmp": cls.IMAGE,
            "tif": cls.IMAGE,
            "tiff": cls.IMAGE,
            "svg": cls.IMAGE,
            "mp3": cls.AUDIO,
            "wav": cls.AUDIO,
            "m4a": cls.AUDIO,
            "aac": cls.AUDIO,
            "ogg": cls.AUDIO,
            "flac": cls.AUDIO,
            "webm": cls.AUDIO,
            "opus": cls.AUDIO,
            "zip": cls.ARCHIVE,
        }
        return mapping.get(clean, cls.UNKNOWN)


class Document(BaseModel):
    """Normalized ingested document."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str = Field(description="Document text content")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Document metadata")
    doc_type: DocumentType = Field(default=DocumentType.UNKNOWN, description="Detected document format")


class Chunk(BaseModel):
    """Discrete text chunk produced by document splitting."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str = Field(description="Parent document identifier")
    content: str = Field(description="Chunk textual passage")
    chunk_index: int = Field(default=0, ge=0, description="Sequential index within parent document")
    total_chunks: int = Field(default=1, ge=1, description="Total chunks for parent document")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata with source and page details")
    embedding: Optional[List[float]] = Field(default=None, description="Dense vector embedding")


class RetrievalParams(BaseModel):
    """Parameters governing search and retrieval execution."""

    query: str = Field(description="Search query string")
    top_k: int = Field(default=5, ge=1, le=50, description="Number of results to retrieve")
    min_score: float = Field(default=0.0, ge=-1.0, le=1.0, description="Minimum acceptable similarity score")
    alpha: float = Field(default=0.6, ge=0.0, le=1.0, description="Dense vs sparse weight (1.0 = pure vector)")
    use_hybrid: bool = Field(default=True, description="Enable hybrid dense + BM25 search")
    use_reranking: bool = Field(default=False, description="Enable cross-encoder reranking")
    filters: Dict[str, Any] = Field(default_factory=dict, description="Metadata filters (e.g. source, doc_id)")


class SearchResult(BaseModel):
    """Retrieved search result with score and lineage."""

    chunk: Chunk = Field(description="Retrieved chunk payload")
    score: float = Field(description="Retrieval relevance score")
    retrieval_type: str = Field(
        default="vector", description="Retrieval source: 'vector', 'bm25', 'hybrid', 'reranked'"
    )


class Citation(BaseModel):
    """Traceable citation pointing to evidence."""

    source: str = Field(description="Source file path or identifier")
    chunk_id: str = Field(description="Referenced chunk ID")
    page: Optional[int] = Field(default=None, description="Page number if available")
    snippet: str = Field(description="Extracted evidence snippet")


class MessageRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ChatMessage(BaseModel):
    """Normalized chat message."""

    role: MessageRole = Field(description="Role of message sender")
    content: str = Field(description="Text content of message")
    name: Optional[str] = Field(default=None, description="Optional name identifier for tool calls")
    tool_calls: Optional[List[Dict[str, Any]]] = Field(default=None, description="Tool invocation requests")


class ModelProvider(str, Enum):
    OLLAMA = "ollama"
    GEMINI = "gemini"
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    MOCK = "mock"


class ModelResponse(BaseModel):
    """Standardized response from an LLM invocation."""

    content: str = Field(description="Generated textual response")
    model: str = Field(description="Model identifier invoked")
    provider: ModelProvider = Field(description="LLM provider name")
    usage: Dict[str, int] = Field(default_factory=dict, description="Token consumption metrics")
    latency_ms: float = Field(default=0.0, description="Inference latency in milliseconds")
    tool_calls: Optional[List[Dict[str, Any]]] = Field(default=None, description="Requested tool executions")
    raw: Optional[Dict[str, Any]] = Field(default=None, description="Raw provider response payload")


class TaskType(str, Enum):
    SUMMARIZATION = "summarization"
    DOCUMENT_QA = "document_qa"
    RESEARCH = "research"
    TOOL_CALL = "tool_call"
    CODE_ANALYSIS = "code_analysis"
    GENERAL = "general"


class RoutingDecision(BaseModel):
    """Explainable decision made by the model router."""

    task_type: TaskType = Field(description="Inferred or specified task category")
    selected_provider: ModelProvider = Field(description="Target provider for execution")
    selected_model: str = Field(description="Target model identifier")
    reason: str = Field(description="Human-readable explanation of the routing policy choice")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Routing classification confidence")


class ToolCall(BaseModel):
    """Model-generated request to execute a tool."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = Field(description="Tool identifier")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Validated argument dictionary")


class ToolResult(BaseModel):
    """Execution outcome of a tool invocation."""

    tool_name: str = Field(description="Executed tool name")
    success: bool = Field(description="Whether execution completed without error")
    output: Any = Field(default=None, description="Structured or string tool output")
    error: Optional[str] = Field(default=None, description="Error message if execution failed")
    execution_time_ms: float = Field(default=0.0, description="Execution duration in milliseconds")


class VerificationResult(BaseModel):
    """Verification assessment of answer against retrieved evidence."""

    is_supported: bool = Field(description="Whether the response is grounded in evidence")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Groundedness confidence score")
    explanation: str = Field(description="Explanation of evidence verification")
    supported_claims: List[str] = Field(default_factory=list, description="Claims substantiated by context")
    unsupported_claims: List[str] = Field(default_factory=list, description="Claims lacking context evidence")


class AgentStep(BaseModel):
    """A discrete step in an agent reasoning trajectory."""

    thought: Optional[str] = Field(default=None, description="Internal reasoning thought")
    action: Optional[str] = Field(default=None, description="Invoked tool name")
    action_input: Optional[Any] = Field(default=None, description="Arguments supplied to tool")
    observation: Optional[str] = Field(default=None, description="Output returned by tool")


class AgentResponse(BaseModel):
    """Structured outcome returned by an autonomous agent execution."""

    output: str = Field(description="Final answer or output synthesized by the agent")
    steps: List[AgentStep] = Field(default_factory=list, description="Reasoning trace steps")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Execution metadata and metrics")


class RAGResponse(BaseModel):
    """Complete RAG pipeline result with evidence, citations, and metadata."""

    query: str = Field(description="Original user query")
    answer: str = Field(description="Generated answer or abstention message")
    citations: List[Citation] = Field(default_factory=list, description="Source citations")
    retrieved_chunks: List[SearchResult] = Field(default_factory=list, description="Retrieved passages used")
    verification: Optional[VerificationResult] = Field(default=None, description="Evidence verification result")
    routing: Optional[RoutingDecision] = Field(default=None, description="Routing decision record")
    latency_ms: float = Field(default=0.0, description="Total pipeline latency in milliseconds")
    abstained: bool = Field(default=False, description="True if evidence was insufficient and system abstained")
