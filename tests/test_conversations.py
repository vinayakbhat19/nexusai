"""Unit tests for persistent conversation history and contextual memory."""

import pytest

from nexusai.db.repository import ConversationRepository


def test_conversation_crud(tmp_path):
    repo = ConversationRepository(db_path=tmp_path / "test_chat.db")

    # Create conversation
    conv = repo.create_conversation(title="Architecture Discussion")
    conv_id = conv["id"]
    assert conv["title"] == "Architecture Discussion"

    # List conversations
    convs = repo.list_conversations()
    assert len(convs) == 1
    assert convs[0]["id"] == conv_id

    # Add messages
    m1 = repo.add_message(conversation_id=conv_id, role="user", content="Hello NexusAI!")
    m2 = repo.add_message(
        conversation_id=conv_id,
        role="assistant",
        content="Hello! How can I assist you with your research?",
        citations=[{"source": "overview.pdf", "snippet": "intro"}],
    )
    assert m1["role"] == "user"
    assert m2["role"] == "assistant"

    # Get conversation with messages
    fetched = repo.get_conversation(conv_id)
    assert fetched is not None
    assert len(fetched["messages"]) == 2
    assert fetched["messages"][0]["content"] == "Hello NexusAI!"

    # Contextual memory retrieval
    recent = repo.get_recent_messages(conv_id, limit=1)
    assert len(recent) == 1
    assert recent[0]["role"] == "assistant"

    # Update title
    repo.update_conversation_title(conv_id, "Updated Architecture Plan")
    updated = repo.get_conversation(conv_id)
    assert updated["title"] == "Updated Architecture Plan"

    # Delete conversation
    deleted = repo.delete_conversation(conv_id)
    assert deleted is True
    assert repo.get_conversation(conv_id) is None


def test_telemetry_recording(tmp_path):
    repo = ConversationRepository(db_path=tmp_path / "test_telemetry.db")

    repo.log_telemetry(
        conversation_id="conv-1",
        request_type="document_qa",
        provider="ollama",
        model="llama3.1:8b",
        cache_hit=False,
        ttft_ms=145.2,
        total_latency_ms=520.4,
        prompt_tokens=150,
        completion_tokens=85,
    )

    repo.log_telemetry(
        conversation_id="conv-1",
        request_type="document_qa",
        provider="ollama",
        model="llama3.1:8b",
        cache_hit=True,
        ttft_ms=5.0,
        total_latency_ms=8.5,
        prompt_tokens=150,
        completion_tokens=85,
    )

    summary = repo.get_telemetry_summary()
    assert summary["total_requests"] == 2
    assert summary["cache_hits"] == 1
    assert summary["cache_hit_rate"] == 0.5
    assert summary["avg_model_ttft_ms"] == 145.2
    assert summary["p50_latency_ms"] > 0


def test_message_attachments_persist_in_history(tmp_path):
    repo = ConversationRepository(db_path=tmp_path / "test_attachments.db")
    conv = repo.create_conversation(title="Doc Tag Persistence")
    conv_id = conv["id"]

    repo.add_message(
        conversation_id=conv_id,
        role="user",
        content="Summarize this uploaded paper",
        attachments=[
            {
                "document_id": "doc-abc-123",
                "type": "document",
                "filename": "rag_paper.pdf",
                "file_size": 2048,
            }
        ],
    )

    fetched = repo.get_conversation(conv_id)
    assert fetched is not None
    assert len(fetched["messages"]) == 1
    atts = fetched["messages"][0]["attachments"]
    assert len(atts) == 1
    assert atts[0]["document_id"] == "doc-abc-123"
    assert atts[0]["filename"] == "rag_paper.pdf"


@pytest.mark.anyio
async def test_stream_chat_runs_web_search_without_calculator_on_hyphen():
    from nexusai.chat.service import UnifiedChatService
    from nexusai.embeddings.providers import MockEmbeddings
    from nexusai.models.providers import ModelGateway
    from nexusai.models.router import ModelRouter
    from nexusai.retrieval.hybrid_search import BM25Index, HybridRetriever
    from nexusai.retrieval.vector_store import QdrantVectorStore
    from nexusai.tools.registry import BaseTool, ToolRegistry

    class StubWebSearchTool(BaseTool):
        name = "web_search"
        description = "stub"
        parameters = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}

        def run(self, query: str):
            return [
                {
                    "title": "What is RAG?",
                    "url": "https://example.org/rag",
                    "snippet": "Retrieval-Augmented Generation combines search with LLMs.",
                }
            ]

    captured_messages = []

    class CapturingGateway(ModelGateway):
        async def stream_chat(self, messages, **kwargs):
            captured_messages.extend(messages)
            yield "RAG stands for Retrieval-Augmented Generation."

    registry = ToolRegistry()
    registry.register(StubWebSearchTool())

    vstore = QdrantVectorStore(
        collection_name="test_ws_coll",
        in_memory=True,
        embeddings=MockEmbeddings(dimension=384),
    )
    retriever = HybridRetriever(vector_store=vstore, bm25_index=BM25Index())
    service = UnifiedChatService(
        retriever=retriever,
        gateway=CapturingGateway(),
        router=ModelRouter(),
        tool_registry=registry,
    )
    service.tool_registry.register(StubWebSearchTool())

    events = []
    async for chunk in service.stream_chat(
        conversation_id="ws-conv-1",
        query="search the web for: rag-based ai",
        user_id="guest",
        preferred_provider="mock",
        verify_grounding=False,
    ):
        events.append(chunk)

    joined = "".join(events)
    assert '"tool": "web_search"' in joined
    assert '"tool": "calculator"' not in joined
    assert any("Retrieval-Augmented Generation combines search with LLMs." in m.content for m in captured_messages)
