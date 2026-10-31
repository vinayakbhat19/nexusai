"""Unit tests for domain schemas and data contracts."""

import pytest
from pydantic import ValidationError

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
    VerificationResult,
)


def test_document_and_chunk():
    doc = Document(content="Sample document content", metadata={"author": "Alice"}, doc_type=DocumentType.TXT)
    assert doc.id is not None
    assert doc.content == "Sample document content"
    assert doc.doc_type == DocumentType.TXT

    chunk = Chunk(
        document_id=doc.id,
        content="Sample chunk",
        chunk_index=0,
        total_chunks=1,
        metadata={"source": "test.txt", "page": 1},
        embedding=[0.1, 0.2, 0.3],
    )
    assert chunk.document_id == doc.id
    assert chunk.embedding == [0.1, 0.2, 0.3]


def test_document_type_detection():
    assert DocumentType.from_extension(".pdf") == DocumentType.PDF
    assert DocumentType.from_extension("txt") == DocumentType.TXT
    assert DocumentType.from_extension(".docx") == DocumentType.DOCX
    assert DocumentType.from_extension("md") == DocumentType.MD
    assert DocumentType.from_extension(".csv") == DocumentType.CSV
    assert DocumentType.from_extension(".unknown_xyz") == DocumentType.UNKNOWN


def test_retrieval_params_validation():
    params = RetrievalParams(query="test query", top_k=10, alpha=0.7)
    assert params.top_k == 10
    assert params.alpha == 0.7

    with pytest.raises(ValidationError):
        RetrievalParams(query="test", top_k=0)  # top_k ge=1


def test_chat_message_and_model_response():
    msg = ChatMessage(role=MessageRole.USER, content="Hello")
    assert msg.role == MessageRole.USER
    assert msg.content == "Hello"

    resp = ModelResponse(
        content="Hi there!",
        model="llama3.2:latest",
        provider=ModelProvider.OLLAMA,
        latency_ms=120.5,
    )
    assert resp.provider == ModelProvider.OLLAMA
    assert resp.latency_ms == 120.5


def test_routing_and_verification():
    decision = RoutingDecision(
        task_type=TaskType.DOCUMENT_QA,
        selected_provider=ModelProvider.OLLAMA,
        selected_model="llama3.2:latest",
        reason="Document QA matches default local model with RAG",
        confidence=0.95,
    )
    assert decision.task_type == TaskType.DOCUMENT_QA
    assert decision.confidence == 0.95

    verification = VerificationResult(
        is_supported=True,
        confidence_score=0.88,
        explanation="Claims match retrieved passages.",
        supported_claims=["System uses RAG"],
    )
    assert verification.is_supported is True


def test_rag_response_contract():
    citation = Citation(source="doc.pdf", chunk_id="chk-1", page=2, snippet="RAG is effective")
    chunk = Chunk(document_id="doc-1", content="RAG is effective", metadata={"source": "doc.pdf"})
    search_res = SearchResult(chunk=chunk, score=0.89)

    rag_resp = RAGResponse(
        query="What is RAG?",
        answer="RAG combines retrieval and generation.",
        citations=[citation],
        retrieved_chunks=[search_res],
        abstained=False,
    )
    assert rag_resp.answer.startswith("RAG")
    assert len(rag_resp.citations) == 1
    assert rag_resp.citations[0].page == 2
