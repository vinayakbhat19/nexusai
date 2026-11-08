"""Tests for OpenAI-compatible developer API, API key management, and security constraints."""

import json
import pytest
from fastapi.testclient import TestClient

from nexusai.api.app import create_app
from nexusai.db.repository import get_repository
from nexusai.retrieval.vector_store import QdrantVectorStore


@pytest.fixture
def client(tmp_path):
    vstore = QdrantVectorStore(collection_name="test_dev_api_qdrant")
    app = create_app(vector_store=vstore)
    return TestClient(app)


@pytest.fixture
def registered_user(client):
    import uuid

    email = f"dev_user_{uuid.uuid4().hex[:8]}@example.com"
    password = "DevPassword123!"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "name": "Dev User"},
    )
    assert resp.status_code == 200
    token = resp.json()["token"]
    user_id = resp.json()["user"]["id"]
    return {"email": email, "password": password, "token": token, "id": user_id}


def test_api_key_lifecycle(client, registered_user):
    """Test generating, listing, and revoking developer API keys."""
    auth_headers = {"Authorization": f"Bearer {registered_user['token']}"}

    # 1. Create API key
    res = client.post("/api/auth/api-keys", json={"name": "VS Code Key"}, headers=auth_headers)
    assert res.status_code == 200
    key_data = res.json()
    assert "key" in key_data
    assert key_data["key"].startswith("nx_live_")
    assert key_data["name"] == "VS Code Key"
    raw_key = key_data["key"]
    key_id = key_data["id"]

    # 2. List API keys
    list_res = client.get("/api/auth/api-keys", headers=auth_headers)
    assert list_res.status_code == 200
    keys = list_res.json()
    assert len(keys) == 1
    assert keys[0]["id"] == key_id
    assert keys[0]["is_active"] is True
    # Raw key is never stored or returned in list
    assert "key" not in keys[0]

    # 3. Authenticate with raw API key against a user endpoint
    api_headers = {"Authorization": f"Bearer {raw_key}"}
    me_res = client.get("/api/auth/me", headers=api_headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == registered_user["email"]

    # 4. Revoke API key
    del_res = client.delete(f"/api/auth/api-keys/{key_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "revoked"

    # 5. Revoked key must fail authentication
    fail_res = client.get("/api/auth/me", headers=api_headers)
    assert fail_res.status_code == 401


def test_api_key_cannot_access_admin_endpoints(client, registered_user):
    """Rule 5 & Section 14: An API key must never grant administrator privileges."""
    auth_headers = {"Authorization": f"Bearer {registered_user['token']}"}
    key_res = client.post("/api/auth/api-keys", json={"name": "Security Test Key"}, headers=auth_headers)
    raw_key = key_res.json()["key"]

    api_headers = {"Authorization": f"Bearer {raw_key}"}
    admin_res = client.get("/api/admin/overview", headers=api_headers)
    assert admin_res.status_code == 403


def test_v1_models_endpoint(client, registered_user):
    """Test GET /v1/models returns public foxy-3.8b alias."""
    api_headers = {"Authorization": f"Bearer {registered_user['token']}"}
    res = client.get("/v1/models", headers=api_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["object"] == "list"
    ids = [m["id"] for m in data["data"]]
    assert "foxy-3.8b" in ids
    assert "foxy" in ids


def test_v1_chat_completions_non_streaming(client, registered_user):
    """Test POST /v1/chat/completions non-streaming response."""
    # Create API key
    auth_headers = {"Authorization": f"Bearer {registered_user['token']}"}
    key_res = client.post("/api/auth/api-keys", json={"name": "Client Key"}, headers=auth_headers)
    raw_key = key_res.json()["key"]

    api_headers = {"Authorization": f"Bearer {raw_key}"}
    payload = {
        "model": "foxy-3.8b",
        "messages": [
            {"role": "system", "content": "You are Foxy."},
            {"role": "user", "content": "Hello world!"},
        ],
        "stream": False,
    }
    res = client.post("/v1/chat/completions", json=payload, headers=api_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["object"] == "chat.completion"
    assert data["model"] == "foxy-3.8b"
    assert len(data["choices"]) == 1
    assert data["choices"][0]["message"]["role"] == "assistant"
    assert len(data["choices"][0]["message"]["content"]) > 0


def test_v1_chat_completions_streaming(client, registered_user):
    """Test POST /v1/chat/completions SSE streaming format."""
    api_headers = {"Authorization": f"Bearer {registered_user['token']}"}
    payload = {
        "model": "foxy-3.8b",
        "messages": [
            {"role": "user", "content": "Stream a greeting."},
        ],
        "stream": True,
    }
    res = client.post("/v1/chat/completions", json=payload, headers=api_headers)
    assert res.status_code == 200
    assert "text/event-stream" in res.headers["content-type"]

    lines = res.text.strip().split("\n")
    data_lines = [line for line in lines if line.startswith("data: ")]
    assert len(data_lines) >= 2
    assert data_lines[-1] == "data: [DONE]"

    # Verify first chunk JSON schema
    first_chunk = json.loads(data_lines[0][6:])
    assert first_chunk["object"] == "chat.completion.chunk"
    assert first_chunk["model"] == "foxy-3.8b"


def test_v1_embeddings_endpoint(client, registered_user):
    """Test POST /v1/embeddings returns valid vectors."""
    api_headers = {"Authorization": f"Bearer {registered_user['token']}"}
    payload = {
        "input": ["Hello world", "Vector test"],
        "model": "bge-small-en-v1.5",
    }
    res = client.post("/v1/embeddings", json=payload, headers=api_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["object"] == "list"
    assert len(data["data"]) == 2
    assert "embedding" in data["data"][0]
    assert len(data["data"][0]["embedding"]) > 0
