"""Unit tests for token-bucket and daily window rate limiting."""

import uuid
import pytest
from fastapi.testclient import TestClient

from nexusai.api.app import app
from nexusai.auth.rate_limit import RateLimiter, get_rate_limiter


def test_exceeding_limit_returns_429():
    """Ensure exceeding rate limits returns HTTP 429 with Retry-After and X-Quota headers."""
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]
    email = f"ratelimit_{uid}@nexusai.dev"

    # Register user
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123!", "name": "Rate Limited User"},
    )
    assert r.status_code == 200
    token = r.json()["token"]
    user_id = r.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    conv = client.post("/api/conversations", json={"title": "Rate Limit Chat"}, headers=headers).json()
    conv_id = conv["id"]

    limiter = get_rate_limiter()
    # Set tight test limit for this specific user (e.g. max 2 requests per hour)
    limiter.set_user_override(user_id=user_id, requests_per_hour=2, requests_per_day=5)

    payload = {
        "conversation_id": conv_id,
        "query": "Hello Foxy",
        "preferred_provider": "mock",
    }

    # Request 1 -> 200 OK with quota headers
    resp1 = client.post("/api/chat/stream", json=payload, headers=headers)
    assert resp1.status_code == 200
    assert "X-Quota-Remaining" in resp1.headers
    assert int(resp1.headers["X-Quota-Remaining"]) == 1

    # Request 2 -> 200 OK with quota headers
    resp2 = client.post("/api/chat/stream", json=payload, headers=headers)
    assert resp2.status_code == 200
    assert "X-Quota-Remaining" in resp2.headers
    assert int(resp2.headers["X-Quota-Remaining"]) == 0

    # Request 3 -> 429 Too Many Requests
    resp3 = client.post("/api/chat/stream", json=payload, headers=headers)
    assert resp3.status_code == 429
    assert "Retry-After" in resp3.headers
    assert resp3.headers["X-Quota-Remaining"] == "0"
    assert "Rate limit exceeded" in resp3.json()["detail"]
