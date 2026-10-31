"""Unit tests for the RAG pipeline, hybrid retrieval, and evidence verification."""

from typing import List

import pytest

from nexusai.embeddings import MockEmbeddings
from nexusai.models.providers import MockLLM, ModelGateway
from nexusai.models.router import ModelRouter
from nexusai.rag.pipeline import RAGPipeline
from nexusai.rag.verification import EvidenceVerifier
from nexusai.retrieval.hybrid_search import BM25Index, HybridRetriever
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.schemas import ChatMessage, Chunk, ModelProvider, ModelResponse


@pytest.fixture
def mock_gateway():
    gateway = ModelGateway()

    def mock_answer(messages: List[ChatMessage]) -> ModelResponse:
        # Check if context was passed in system prompt
        sys_msg = messages[0].content
        if "Context:" in sys_msg and "NexusAI supports autonomous reasoning" in sys_msg:
            return ModelResponse(
                content="NexusAI supports autonomous reasoning agents [Source 1].",
                model="mock-model",
                provider=ModelProvider.MOCK,
            )
        return ModelResponse(
            content="The available documents do not provide sufficient evidence to answer this question.",
            model="mock-model",
            provider=ModelProvider.MOCK,
        )

    mock_llm = MockLLM(custom_responder=mock_answer)
    gateway.register_provider(ModelProvider.MOCK, mock_llm)
    return gateway


@pytest.fixture
def sample_retriever():
    embeddings = MockEmbeddings(dimension=384)
    vstore = QdrantVectorStore(collection_name="rag_test", in_memory=True, embeddings=embeddings)
    bm25 = BM25Index()

    retriever = HybridRetriever(vector_store=vstore, bm25_index=bm25)
    chunks = [
        Chunk(
            document_id="doc-nexus",
            content="NexusAI supports autonomous reasoning agents with verification.",
            chunk_index=0,
            metadata={"source": "overview.pdf", "page": 1, "filename": "overview.pdf"},
        ),
        Chunk(
            document_id="doc-baking",
            content="Baking delicious brownies requires dark chocolate and butter.",
            chunk_index=0,
            metadata={"source": "recipes.txt", "page": None, "filename": "recipes.txt"},
        ),
    ]
    retriever.index_chunks(chunks)
    return retriever


def test_rag_pipeline_successful_answer_with_citations(sample_retriever, mock_gateway):
    pipeline = RAGPipeline(
        retriever=sample_retriever,
        gateway=mock_gateway,
        router=ModelRouter(default_provider=ModelProvider.MOCK),
    )

    response = pipeline.run("What does NexusAI support?", preferred_provider=ModelProvider.MOCK)

    assert not response.abstained
    assert "NexusAI supports autonomous reasoning" in response.answer
    assert len(response.citations) >= 1
    assert response.citations[0].source in ("overview.pdf", "Document")
    assert response.verification is not None
    assert response.verification.is_supported is True


def test_rag_pipeline_abstains_on_missing_evidence(sample_retriever, mock_gateway):
    pipeline = RAGPipeline(
        retriever=sample_retriever,
        gateway=mock_gateway,
        router=ModelRouter(default_provider=ModelProvider.MOCK),
    )

    # Query about completely unrelated domain not present in indexed chunks
    response = pipeline.run("What is the orbital velocity of Neptune?", preferred_provider=ModelProvider.MOCK)

    assert response.abstained is True
    assert "sufficient evidence" in response.answer.lower()
    assert len(response.citations) == 0


def test_evidence_verifier_grounded_vs_ungrounded():
    verifier = EvidenceVerifier(groundedness_threshold=0.5)
    evidence_chunks = [
        Chunk(
            document_id="doc-1",
            content="Quantum computers utilize superposition and entanglement to execute quantum algorithms.",
            chunk_index=0,
        )
    ]

    # Grounded answer
    res_grounded = verifier.verify("Quantum computers rely on superposition and entanglement.", evidence_chunks)
    assert res_grounded.is_supported is True
    assert res_grounded.confidence_score >= 0.5

    # Completely ungrounded hallucination
    res_hallucinated = verifier.verify("The stock market rose by 500 points on Wednesday afternoon.", evidence_chunks)
    assert res_hallucinated.is_supported is False
    assert len(res_hallucinated.unsupported_claims) >= 1
