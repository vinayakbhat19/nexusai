"""Tests for per-user GitHub, Google Drive, and external MCP plugin connections."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from nexusai.api.app import create_app
from nexusai.auth.dependencies import get_current_user


@pytest.fixture
def client(tmp_path):
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "test_user_plugins",
        "email": "plugintest@example.com",
        "role": "free",
    }
    return TestClient(app)


def _auth_headers(client: TestClient) -> dict[str, str]:
    return {"Authorization": "Bearer test-token"}


def test_mcp_custom_server_lifecycle(client: TestClient):
    headers = _auth_headers(client)
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("urllib.request.urlopen", return_value=mock_resp):
        add_resp = client.post(
            "/api/plugins/mcp",
            headers=headers,
            json={"name": "My Custom MCP", "url": "https://mcp.example.com/sse", "api_key": "secret-key"},
        )
    assert add_resp.status_code == 200
    server_id = add_resp.json()["server"]["id"]

    status_resp = client.get("/api/plugins/status", headers=headers)
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert any(s["id"] == server_id and s["name"] == "My Custom MCP" for s in data["mcp_servers"])

    del_resp = client.delete(f"/api/plugins/mcp/{server_id}", headers=headers)
    assert del_resp.status_code == 200


def test_github_connect_and_disconnect(client: TestClient):
    headers = _auth_headers(client)
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({"login": "octocat"}).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("urllib.request.urlopen", return_value=mock_resp):
        conn = client.post("/api/plugins/github", headers=headers, json={"token": "ghp_test123"})
    assert conn.status_code == 200
    assert conn.json()["username"] == "octocat"

    status_resp = client.get("/api/plugins/status", headers=headers)
    assert status_resp.json()["github"] is True
    assert status_resp.json()["github_username"] == "octocat"

    disc = client.delete("/api/plugins/github", headers=headers)
    assert disc.status_code == 200
    assert client.get("/api/plugins/status", headers=headers).json()["github"] is False


def test_gdrive_connect_and_disconnect(client: TestClient):
    headers = _auth_headers(client)
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({"email": "drive@example.com"}).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("urllib.request.urlopen", return_value=mock_resp):
        conn = client.post("/api/plugins/gdrive", headers=headers, json={"access_token": "ya29.test"})
    assert conn.status_code == 200
    assert conn.json()["email"] == "drive@example.com"

    status_resp = client.get("/api/plugins/status", headers=headers)
    assert status_resp.json()["gdrive"] is True

    disc = client.delete("/api/plugins/gdrive", headers=headers)
    assert disc.status_code == 200
    assert client.get("/api/plugins/status", headers=headers).json()["gdrive"] is False


def test_github_oauth_start_unconfigured(client: TestClient, monkeypatch):
    monkeypatch.delenv("GITHUB_CLIENT_ID", raising=False)
    resp = client.get("/api/plugins/github/oauth/start", headers=_auth_headers(client), follow_redirects=False)
    assert resp.status_code == 400


def test_github_oauth_start_redirects(client: TestClient, monkeypatch):
    monkeypatch.setenv("GITHUB_CLIENT_ID", "gh_client_123")
    resp = client.get("/api/plugins/github/oauth/start", headers=_auth_headers(client), follow_redirects=False)
    assert resp.status_code in (302, 307)
    assert "github.com/login/oauth/authorize" in resp.headers["location"]
