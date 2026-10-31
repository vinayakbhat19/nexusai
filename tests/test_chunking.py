"""Unit tests for document chunking."""

import pytest

from nexusai.chunking import DocumentChunker
from nexusai.schemas import Document, DocumentType


def test_chunker_basic_split():
    chunker = DocumentChunker(chunk_size=100, chunk_overlap=20)
    text = (
        "NexusAI is an advanced multi-model RAG and agentic AI platform. "
        "It supports dense vector search, BM25 keyword search, hybrid rank fusion, "
        "and controlled tool calling in bounded LangGraph workflows."
    )
    chunks = chunker.split_text(text)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c) <= 100


def test_chunker_document_metadata_preservation():
    doc = Document(
        content="First paragraph with key information.\n\nSecond paragraph with supporting evidence.",
        metadata={"source": "report.pdf", "page": 3},
        doc_type=DocumentType.PDF,
    )
    chunker = DocumentChunker(chunk_size=60, chunk_overlap=10)
    chunks = chunker.split_document(doc)

    assert len(chunks) >= 2
    for idx, c in enumerate(chunks):
        assert c.document_id == doc.id
        assert c.metadata["source"] == "report.pdf"
        assert c.metadata["page"] == 3
        assert c.metadata["parent_doc_id"] == doc.id
        assert c.chunk_index == idx
        assert c.total_chunks == len(chunks)


def test_chunker_empty_text():
    chunker = DocumentChunker()
    assert chunker.split_text("") == []
    assert chunker.split_text("   ") == []


def test_chunker_overlap_validation():
    with pytest.raises(ValueError, match="must be strictly less than chunk_size"):
        DocumentChunker(chunk_size=100, chunk_overlap=100)

    with pytest.raises(ValueError, match="must be strictly less than chunk_size"):
        DocumentChunker(chunk_size=50, chunk_overlap=80)
