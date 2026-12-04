"""Unit and integration tests for FastAPI backend endpoints."""

import io
import uuid

import pytest
from starlette.testclient import TestClient

from nexusai.api.app import app


@pytest.fixture
def client():
    return TestClient(app)


def test_api_health(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "vector_store" in data


def test_api_serves_frontend(client: TestClient):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Foxy" in resp.text or 'id="root"' in resp.text


def test_api_config(client: TestClient):
    resp = client.get("/config")
    assert resp.status_code == 200
    data = resp.json()
    assert "app_name" in data
    assert "chunk_size" in data


def test_api_upload_document(client: TestClient):
    file_content = b"NexusAI FastAPI integration test document."
    files = {"file": ("test_doc.txt", io.BytesIO(file_content), "text/plain")}

    resp = client.post("/api/documents/upload", files=files)
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "test_doc.txt"
    assert data["chunks_indexed"] >= 1
    assert data["status"] in ("indexed", "reused")


def test_api_list_documents(client: TestClient):
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_vectors" in data


def test_api_rag_query(client: TestClient):
    payload = {
        "query": "What is NexusAI?",
        "top_k": 3,
        "verify_evidence": True,
        "preferred_provider": "mock",
    }
    resp = client.post("/api/rag/query", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "citations" in data
    assert "abstained" in data


def test_api_agent_run(client: TestClient):
    payload = {"task": "Calculate 15 * 3", "max_iterations": 3}
    resp = client.post("/api/agent/run", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "output" in data
    assert "steps" in data


def test_api_tools_list_and_execute(client: TestClient):
    # List tools
    resp_list = client.get("/api/tools")
    assert resp_list.status_code == 200
    tools = resp_list.json()
    assert len(tools) >= 4
    tool_names = [t["function"]["name"] for t in tools]
    assert "calculator" in tool_names

    # Execute calculator
    exec_payload = {"name": "calculator", "arguments": {"expression": "20 + 30"}}
    resp_exec = client.post("/api/tools/execute", json=exec_payload)
    assert resp_exec.status_code == 200
    result = resp_exec.json()
    assert result["success"] is True
    assert result["output"] == 50


def test_api_models_route(client: TestClient):
    resp = client.get("/api/models/route?task=Summarize%20the%20quarterly%20financials")
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_type"] == "summarization"
    assert "selected_provider" in data
    assert "reason" in data


def test_api_eval(client: TestClient):
    resp = client.get("/api/eval?top_k=2")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_samples" in data
    assert "mean_recall" in data
    assert "abstention_accuracy" in data


def test_api_stream_rag(client: TestClient):
    payload = {
        "query": "What is NexusAI?",
        "top_k": 2,
        "preferred_provider": "mock",
    }
    resp = client.post("/api/rag/stream", json=payload)
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    text = resp.text
    assert "data:" in text
    assert '"event": "done"' in text


def test_api_stream_agent(client: TestClient):
    payload = {"task": "Calculate 10 + 20", "max_iterations": 2}
    resp = client.post("/api/agent/stream", json=payload)
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    text = resp.text
    assert "data:" in text
    assert '"event": "final"' in text


def test_api_documents_list_details_and_delete(client: TestClient):
    # Upload doc
    files = {"file": ("stream_doc.txt", io.BytesIO(b"Document content for deletion test."), "text/plain")}
    up_resp = client.post("/api/documents/upload", files=files)
    assert up_resp.status_code == 200

    # List documents
    list_resp = client.get("/api/documents")
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert "total_documents" in data
    assert "documents" in data
    assert len(data["documents"]) >= 1

    doc_id = data["documents"][0]["document_id"]

    # Inspect document chunks
    chunks_resp = client.get(f"/api/documents/{doc_id}/chunks")
    assert chunks_resp.status_code == 200
    assert isinstance(chunks_resp.json(), list)

    # Delete document
    del_resp = client.delete(f"/api/documents/{doc_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"


def test_api_view_document_inline(client: TestClient):
    content = b"Mock document content for in-app preview window without re-downloading."
    files = {"file": ("preview_sample.txt", io.BytesIO(content), "text/plain")}
    up_resp = client.post("/api/documents/upload", files=files)
    assert up_resp.status_code == 200
    doc_id = up_resp.json()["document_id"]

    view_resp = client.get(f"/api/documents/{doc_id}/view")
    assert view_resp.status_code == 200
    assert view_resp.content == content
    assert "inline" in view_resp.headers.get("content-disposition", "")


def test_api_retrieval_explore(client: TestClient):
    resp = client.get("/api/retrieval/explore?query=NexusAI&top_k=3&mode=hybrid")
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"] == "NexusAI"
    assert "results" in data
    assert "latency_ms" in data


def test_api_benchmark_report(client: TestClient):
    resp = client.get("/api/benchmark/report")
    assert resp.status_code == 200
    data = resp.json()
    assert "1_retrieval_quality" in data
    assert "meta" in data


def test_api_conversations_lifecycle(client: TestClient):
    reg = client.post("/api/auth/register", json={"email": "lifecycle@example.com", "password": "Password123!", "name": "Lifecycle"})
    token = reg.json().get("token") or client.post("/api/auth/login", json={"email": "lifecycle@example.com", "password": "Password123!"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create conversation
    create_resp = client.post("/api/conversations", json={"title": "Test Chat Conversation"}, headers=headers)
    assert create_resp.status_code == 200
    conv = create_resp.json()
    conv_id = conv["id"]
    assert conv["title"] == "Test Chat Conversation"

    # List conversations
    list_resp = client.get("/api/conversations", headers=headers)
    assert list_resp.status_code == 200
    convs = list_resp.json()
    assert any(c["id"] == conv_id for c in convs)

    # Get conversation details
    get_resp = client.get(f"/api/conversations/{conv_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == conv_id

    # Rename conversation
    patch_resp = client.patch(f"/api/conversations/{conv_id}", json={"title": "Updated Title"}, headers=headers)
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Updated Title"

    # Delete conversation
    del_resp = client.delete(f"/api/conversations/{conv_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"


def test_api_chat_stream_unified(client: TestClient):
    # Test streaming through unified assistant endpoint
    payload = {
        "conversation_id": "test-stream-conv-1",
        "query": "What is NexusAI platform?",
        "preferred_provider": "mock",
        "verify_grounding": False,
    }
    resp = client.post("/api/chat/stream", json=payload)
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    text = resp.text
    assert "data:" in text
    assert '"event": "start"' in text
    assert '"event": "token"' in text
    assert '"event": "done"' in text


def test_api_admin_authorization(client: TestClient):
    from nexusai.config import get_settings

    settings = get_settings()

    # 1. Without admin key -> 403 Forbidden
    resp_unauth = client.get("/api/admin/overview")
    assert resp_unauth.status_code == 403

    # 2. With wrong admin key -> 403 Forbidden
    resp_bad = client.get("/api/admin/overview", headers={"X-Admin-Key": "wrong-key"})
    assert resp_bad.status_code == 403

    # 3. With valid admin key -> 200 OK
    headers = {"X-Admin-Key": settings.admin_api_key}
    resp_ok = client.get("/api/admin/overview", headers=headers)
    assert resp_ok.status_code == 200
    data = resp_ok.json()
    assert data["system_status"] == "operational"

    # Performance endpoint
    resp_perf = client.get("/api/admin/performance", headers=headers)
    assert resp_perf.status_code == 200
    assert "total_requests" in resp_perf.json()

    # Caching endpoint
    resp_cache = client.get("/api/admin/caching", headers=headers)
    assert resp_cache.status_code == 200
    assert "hit_rate" in resp_cache.json()


def test_welcome_screen_suggestions_pipeline(client: TestClient):
    """Verify that all four starter suggestions stream through the genuine chat pipeline and persist for authenticated users."""
    reg = client.post("/api/auth/register", json={"email": "sugpipe@example.com", "password": "Password123!", "name": "SugPipe"})
    token = reg.json().get("token") or client.post("/api/auth/login", json={"email": "sugpipe@example.com", "password": "Password123!"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    suggestions = [
        "Explain the difference between SQL and NoSQL databases.",
        "Calculate sqrt(256) * 5 + 40 and show the steps.",
        "Explain the architecture of this project.",
        "Compare the main concepts in my uploaded documents.",
    ]

    for prompt in suggestions:
        conv_id = f"conv-sug-{uuid.uuid4().hex[:8]}"
        payload = {
            "conversation_id": conv_id,
            "query": prompt,
            "preferred_provider": "mock",
            "verify_grounding": False,
        }
        resp = client.post("/api/chat/stream", json=payload, headers=headers)
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        text = resp.text
        assert '"event": "start"' in text
        assert '"event": "token"' in text
        assert '"event": "done"' in text

        # Verify conversation and messages are persisted in DB
        conv_resp = client.get(f"/api/conversations/{conv_id}", headers=headers)
        assert conv_resp.status_code == 200
        conv_data = conv_resp.json()
        assert len(conv_data["messages"]) == 2
        assert conv_data["messages"][0]["role"] == "user"
        assert conv_data["messages"][0]["content"] == prompt
        assert conv_data["messages"][1]["role"] == "assistant"
        assert len(conv_data["messages"][1]["content"]) > 10


def test_prometheus_metrics_exposes_queue_depth(client: TestClient):
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers.get("content-type", "")
    assert "nexusai_ingestion_queue_depth" in resp.text


def test_audio_transcribe_endpoint(client: TestClient, monkeypatch):
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    buf.seek(0)

    from nexusai.ingestion.loaders import AudioLoader

    monkeypatch.setattr(
        AudioLoader,
        "transcribe_audio_bytes",
        classmethod(lambda cls, audio_bytes, mime_type="audio/wav", suffix=".wav": ("Hello from voice test", "whisper_local")),
    )
    resp = client.post(
        "/api/audio/transcribe",
        files={"file": ("voice_note.wav", buf, "audio/wav")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["text"] == "Hello from voice test"
    assert data["engine"] == "whisper_local"
