"""Unit tests for persistent conversation history and contextual memory."""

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
