"""Unit tests for embedding providers and Qdrant vector retrieval."""

import pytest

from nexusai.embeddings import MockEmbeddings, get_embedding_provider
from nexusai.retrieval import QdrantVectorStore
from nexusai.schemas import Chunk


@pytest.fixture
def mock_embeddings():
    return MockEmbeddings(dimension=64)


@pytest.fixture
def vector_store(mock_embeddings):
    # Use isolated in-memory vector store for testing
    return QdrantVectorStore(
        collection_name="test_collection",
        in_memory=True,
        embeddings=mock_embeddings,
    )


def test_mock_embeddings_generation(mock_embeddings):
    docs = ["NexusAI platform", "Retrieval augmented generation"]
    vectors = mock_embeddings.embed_documents(docs)
    assert len(vectors) == 2
    assert len(vectors[0]) == 64
    assert len(vectors[1]) == 64

    q_vec = mock_embeddings.embed_query("NexusAI")
    assert len(q_vec) == 64
    assert mock_embeddings.dimension == 64


def test_embedding_factory():
    provider = get_embedding_provider("mock")
    assert isinstance(provider, MockEmbeddings)


def test_vector_store_add_and_search(vector_store):
    chunks = [
        Chunk(
            document_id="doc-1",
            content="NexusAI implements multi-model RAG with intelligent routing.",
            chunk_index=0,
            metadata={"topic": "ai", "source": "nexus.md"},
        ),
        Chunk(
            document_id="doc-2",
            content="A delicious apple pie requires fresh cinnamon and pastry flour.",
            chunk_index=0,
            metadata={"topic": "food", "source": "recipes.txt"},
        ),
    ]

    added = vector_store.add_chunks(chunks)
    assert added == 2
    assert vector_store.count() == 2

    # Query for AI topic
    results = vector_store.search("intelligent routing and multi-model RAG", top_k=1)
    assert len(results) == 1
    assert "NexusAI" in results[0].chunk.content
    assert results[0].score > 0.0
    assert results[0].chunk.metadata["topic"] == "ai"


def test_vector_store_idempotency(vector_store):
    chunk = Chunk(
        document_id="doc-repeat",
        content="Idempotent indexing test sentence.",
        chunk_index=0,
        metadata={"source": "repeat.txt"},
    )

    vector_store.add_chunks([chunk])
    assert vector_store.count() == 1

    # Adding the identical chunk again should upsert in place without increasing count
    vector_store.add_chunks([chunk])
    assert vector_store.count() == 1


def test_vector_store_metadata_filtering(vector_store):
    chunks = [
        Chunk(
            document_id="doc-a",
            content="Kubernetes cluster management.",
            chunk_index=0,
            metadata={"category": "devops"},
        ),
        Chunk(
            document_id="doc-b",
            content="React UI state management.",
            chunk_index=0,
            metadata={"category": "frontend"},
        ),
    ]
    vector_store.add_chunks(chunks)

    # Filter strictly for frontend
    res = vector_store.search("management", top_k=5, filters={"category": "frontend"})
    assert len(res) == 1
    assert "React" in res[0].chunk.content


def test_vector_store_deletion(vector_store):
    chunk1 = Chunk(document_id="doc-delete-me", content="Temporary data 1", chunk_index=0)
    chunk2 = Chunk(document_id="doc-keep-me", content="Permanent data 2", chunk_index=0)

    vector_store.add_chunks([chunk1, chunk2])
    assert vector_store.count() == 2

    vector_store.delete_document("doc-delete-me")
    assert vector_store.count() == 1

    remaining = vector_store.search("data", top_k=5)
    assert len(remaining) == 1
    assert remaining[0].chunk.document_id == "doc-keep-me"


def test_vector_store_clear(vector_store):
    chunk = Chunk(document_id="doc-temp", content="Clear test", chunk_index=0)
    vector_store.add_chunks([chunk])
    assert vector_store.count() == 1

    vector_store.clear()
    assert vector_store.count() == 0


def test_query_rewriter():
    from nexusai.retrieval.query_rewriter import QueryRewriter

    # Conversational cleaner
    cleaned = QueryRewriter.clean_conversational_query("Can you please tell me about Python packaging?")
    assert cleaned == "Python packaging"

    # Comparison expansion
    expanded = QueryRewriter.expand_comparison("Compare SQL and MySQL databases")
    assert len(expanded) >= 3
    assert any("SQL" in q for q in expanded)
    assert any("MySQL" in q for q in expanded)

    # General rewrite
    rewrites = QueryRewriter.rewrite("Could you explain differences between Docker and Kubernetes?")
    assert len(rewrites) >= 2


def test_vector_store_get_all_documents_and_sync(vector_store):
    from nexusai.retrieval.hybrid_search import BM25Index, HybridRetriever

    chunks = [
        Chunk(
            document_id="doc-100",
            content="Document 100 first passage.",
            chunk_index=0,
            metadata={"filename": "doc100.pdf", "doc_type": "pdf", "source": "path/doc100.pdf"},
        ),
        Chunk(
            document_id="doc-100",
            content="Document 100 second passage.",
            chunk_index=1,
            metadata={"filename": "doc100.pdf", "doc_type": "pdf", "source": "path/doc100.pdf"},
        ),
    ]
    vector_store.add_chunks(chunks)

    # Verify get_all_chunks
    all_chunks = vector_store.get_all_chunks()
    assert len(all_chunks) == 2

    # Verify get_all_documents aggregation
    all_docs = vector_store.get_all_documents()
    assert len(all_docs) == 1
    assert all_docs[0]["filename"] == "doc100.pdf"
    assert all_docs[0]["total_chunks"] == 2

    # Verify HybridRetriever auto-sync
    bm25 = BM25Index()
    retriever = HybridRetriever(vector_store=vector_store, bm25_index=bm25, auto_sync=True)
    assert bm25.count() == 2

    # Multi-query retrieve
    results = retriever.retrieve("compare Document 100 first and second passage", top_k=2, rewrite_query=True)
    assert len(results) >= 1

    # Delete document synced to BM25
    retriever.delete_document("doc-100")
    assert vector_store.count() == 0
    assert bm25.count() == 0
