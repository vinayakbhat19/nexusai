"""Tests for account actions: avatar, email/password change with OTP, export, and delete all conversations."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from nexusai.api.app import create_app
from nexusai.auth.dependencies import get_current_user


@pytest.fixture
def client():
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "test_user_acct",
        "email": "acct@example.com",
        "role": "free",
    }
    return TestClient(app)


def test_account_avatar_export_and_clear(client: TestClient):
    av = client.post("/api/account/avatar", json={"avatar_url": "data:image/png;base64,iVBORw0KGgo="})
    assert av.status_code == 200
    assert av.json()["avatar_url"].startswith("data:image/png")

    exp = client.get("/api/account/export")
    assert exp.status_code == 200
    assert "conversations" in exp.json()

    clr = client.delete("/api/account/conversations")
    assert clr.status_code == 200
    assert "deleted" in clr.json()


def test_account_email_and_password_require_valid_otp(client: TestClient):
    bad_email = client.post("/api/account/email", json={"new_email": "new@example.com", "otp": "000000"})
    assert bad_email.status_code == 400

    bad_pw = client.post("/api/account/password", json={"new_password": "NewPassword123!", "otp": "000000"})
    assert bad_pw.status_code == 400
