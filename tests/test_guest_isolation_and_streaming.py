"""Tests for unauthenticated guest session isolation and streaming error diagnostics."""

import json
import pytest
from fastapi.testclient import TestClient

from nexusai.api.app import app
from nexusai.chat.service import UnifiedChatService
from nexusai.db.repository import get_repository
from nexusai.embeddings.providers import MockEmbeddings
from nexusai.retrieval.vector_store import QdrantVectorStore
from nexusai.models.providers import ModelGateway, ModelProvider, ProviderError
from nexusai.models.router import ModelRouter
from nexusai.retrieval.hybrid_search import BM25Index, HybridRetriever
from nexusai.tools.registry import ToolRegistry


def test_unauthenticated_guest_chat_does_not_persist_history():
    """Guest/unauthenticated chats must stream tokens without persisting to the database."""
    client = TestClient(app)

    import uuid
    conv_id = f"guest-session-test-{uuid.uuid4().hex}"
    payload = {
        "conversation_id": conv_id,
        "query": "Hello Foxy AI! Tell me about Python.",
        "preferred_provider": "mock",
        "verify_grounding": False,
    }

    # Unauthenticated request (no Authorization header)
    resp = client.post("/api/chat/stream", json=payload)
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    text = resp.text

    assert '"event": "token"' in text
    assert '"event": "done"' in text

    # The conversation must NOT exist in the database for an unauthenticated guest
    repo = get_repository()
    conv = repo.get_conversation(conv_id)
    assert conv is None


def test_authenticated_user_chat_persists_history():
    """Authenticated user chats must persist to the database under their user_id."""
    client = TestClient(app)
    repo = get_repository()

    # Register or login user
    reg_res = client.post(
        "/api/auth/register",
        json={"email": "foxyuser@example.com", "password": "Password123!", "name": "Foxy User"},
    )
    if reg_res.status_code == 200:
        token = reg_res.json()["token"]
        user_id = reg_res.json()["user"]["id"]
    else:
        log_res = client.post(
            "/api/auth/login",
            json={"email": "foxyuser@example.com", "password": "Password123!"},
        )
        token = log_res.json()["token"]
        user_id = log_res.json()["user"]["id"]

    conv_id = f"user-session-test-{user_id}"
    payload = {
        "conversation_id": conv_id,
        "query": "Save this message for my account.",
        "preferred_provider": "mock",
        "verify_grounding": False,
    }

    resp = client.post(
        "/api/chat/stream",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200

    # The conversation MUST exist in the database for the authenticated user
    conv = repo.get_conversation(conv_id, user_id=user_id)
    assert conv is not None
    assert conv["user_id"] == user_id
    assert len(conv["messages"]) >= 2


@pytest.mark.anyio
async def test_stream_chat_emits_friendly_error_on_provider_failure(tmp_path):
    """Stream chat must yield a structured, user-friendly diagnostic error event if provider fails."""
    embeddings = MockEmbeddings(dimension=384)
    vstore = QdrantVectorStore(collection_name="test_err_coll", in_memory=True, embeddings=embeddings)
    bm25 = BM25Index()
    retriever = HybridRetriever(vector_store=vstore, bm25_index=bm25)

    class FailingGateway(ModelGateway):
        async def stream_chat(self, *args, **kwargs):
            raise ProviderError("Connection to Ollama failed at http://localhost:11434", ModelProvider.OLLAMA)
            yield ""

    service = UnifiedChatService(
        retriever=retriever,
        gateway=FailingGateway(),
        router=ModelRouter(),
        tool_registry=ToolRegistry(),
    )

    events = []
    async for chunk in service.stream_chat(
        conversation_id="err-conv-1",
        query="Hello",
        user_id="guest",
        preferred_provider="ollama",
        verify_grounding=False,
    ):
        events.append(chunk)

    full_output = "".join(events)
    assert '"event": "error"' in full_output
    assert "Ollama" in full_output
