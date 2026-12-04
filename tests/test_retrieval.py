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


def test_reranker_enabled_by_default():
    from nexusai.retrieval.reranker import CrossEncoderReranker
    reranker = CrossEncoderReranker()
    assert reranker.enabled is True


def test_reranker_reorders_results():
    from nexusai.retrieval.reranker import CrossEncoderReranker
    from nexusai.schemas import Chunk, SearchResult

    chunk1 = Chunk(document_id="d1", content="Weather forecast in Mumbai is sunny today.", chunk_index=0)
    chunk2 = Chunk(document_id="d2", content="Python packaging uses pyproject.toml and setuptools build backends.", chunk_index=0)

    results = [
        SearchResult(chunk=chunk1, score=0.9, retrieval_type="dense"),
        SearchResult(chunk=chunk2, score=0.5, retrieval_type="dense"),
    ]

    reranker = CrossEncoderReranker(enabled=True)
    reranked = reranker.rerank(query="How does Python packaging work with pyproject.toml?", results=results)

    assert len(reranked) == 2
    assert reranked[0].chunk.document_id == "d2"
    assert reranked[0].score > reranked[1].score


def test_qdrant_server_client_initialization(monkeypatch, mock_embeddings):
    from unittest.mock import MagicMock
    import nexusai.retrieval.vector_store as vs_module

    mock_qdrant_client_cls = MagicMock()
    mock_instance = MagicMock()
    mock_instance.get_collections.return_value.collections = []
    mock_qdrant_client_cls.return_value = mock_instance
    monkeypatch.setattr(vs_module, "QdrantClient", mock_qdrant_client_cls)

    # Should accept url and api_key and pass them directly to QdrantClient
    vstore = vs_module.QdrantVectorStore(
        collection_name="remote_col",
        url="http://remote-qdrant:6333",
        api_key="remote-secret-key",
        embeddings=mock_embeddings,
    )

    mock_qdrant_client_cls.assert_called_with(
        url="http://remote-qdrant:6333",
        api_key="remote-secret-key",
    )
    assert vstore.client == mock_instance


def test_qdrant_credentials_masked_in_config():
    from nexusai.config import Settings

    settings = Settings(
        qdrant_api_key="super-secret-qdrant-key",
    )
    assert hasattr(settings, "qdrant_api_key")
    assert settings.qdrant_api_key == "super-secret-qdrant-key"
    masked = settings.masked_dict()
    assert masked.get("qdrant_api_key") == "sup...key"


def test_query_embedding_cache_and_bounded_reranker():
    from nexusai.embeddings.providers import CachedEmbeddings, MockEmbeddings
    from nexusai.retrieval.reranker import CrossEncoderReranker
    from nexusai.schemas import Chunk, SearchResult

    class CountingEmbeddings(MockEmbeddings):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        def embed_query(self, text: str) -> list[float]:
            self.calls += 1
            return super().embed_query(text)

    base = CountingEmbeddings()
    cached = CachedEmbeddings(base, max_size=64)
    v1 = cached.embed_query("how does rrf work?")
    v2 = cached.embed_query("how does rrf work?")
    assert v1 == v2
    assert base.calls == 1

    # Bounded reranker caps candidates scored before reranking
    candidates = [
        SearchResult(
            chunk=Chunk(document_id=f"d-{i}", content=f"Passage {i} about python.", chunk_index=0),
            score=1.0 / (i + 1),
            retrieval_type="dense",
        )
        for i in range(15)
    ]
    reranker = CrossEncoderReranker(enabled=True, max_candidates=5)
    reranked = reranker.rerank(query="python", results=candidates, top_k=10)
    assert len(reranked) <= 5


def test_qdrant_add_chunks_embeds_in_batches():
    from nexusai.embeddings.providers import MockEmbeddings

    batch_sizes_seen = []

    class RecordingEmbeddings(MockEmbeddings):
        def embed_documents(self, texts):
            batch_sizes_seen.append(len(texts))
            return super().embed_documents(texts)

    store = QdrantVectorStore(
        collection_name="test_batched_upsert",
        in_memory=True,
        embeddings=RecordingEmbeddings(dimension=64),
    )
    chunks = [
        Chunk(document_id="doc-batch", content=f"Chunk {i}", chunk_index=i)
        for i in range(25)
    ]
    added = store.add_chunks(chunks, batch_size=8)
    assert added == 25
    assert len(batch_sizes_seen) == 4
    assert max(batch_sizes_seen) <= 8


def test_local_embeddings_microbatches_fastembed():
    import numpy as np
    from nexusai.embeddings.providers import LocalEmbeddings

    emb = LocalEmbeddings.__new__(LocalEmbeddings)
    emb._dimension = 4
    emb._fallback = None
    calls = []

    class FakeFastEmbed:
        def embed(self, texts, batch_size=8):
            calls.append((len(texts), batch_size))
            return [np.array([0.1, 0.2, 0.3, 0.4]) for _ in texts]

    emb._model = FakeFastEmbed()
    vectors = emb.embed_documents([f"text-{i}" for i in range(20)])
    assert len(vectors) == 20
    assert len(calls) >= 2
    assert all(sz <= 8 for sz, _ in calls)


def test_vector_store_search_falls_back_on_404_query_points(monkeypatch):
    from qdrant_client.http.exceptions import UnexpectedResponse
    from nexusai.embeddings.providers import MockEmbeddings

    store = QdrantVectorStore(
        collection_name="test_404_fallback",
        in_memory=True,
        embeddings=MockEmbeddings(dimension=64),
    )
    store.settings.qdrant_url = "http://qdrant:6333"

    def _raise_404(*args, **kwargs):
        raise UnexpectedResponse(
            status_code=404,
            reason_phrase="Not Found",
            content=b"",
            headers={},
        )

    monkeypatch.setattr(store.client, "query_points", _raise_404)

    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "result": [
                    {
                        "id": "pt-1",
                        "score": 0.91,
                        "payload": {
                            "chunk_id": "chunk-1",
                            "document_id": "doc-1",
                            "content": "Speed = Distance / Time",
                            "chunk_index": 0,
                            "total_chunks": 1,
                            "metadata": {"source": "aptitude.pdf"},
                        },
                    }
                ]
            }

    import httpx

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: _FakeResp())
    results = store.search("train formula", top_k=3)
    assert len(results) == 1
    assert "Speed = Distance / Time" in results[0].chunk.content
    assert results[0].score == 0.91

