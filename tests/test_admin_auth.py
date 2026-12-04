"""Acceptance tests for separate administrator authentication, role recognition, and RBAC authorization."""

from __future__ import annotations

import uuid

import pytest
from starlette.testclient import TestClient

from nexusai.api.app import app
from nexusai.db.repository import get_repository


@pytest.fixture
def client() -> TestClient:
    """Fixture providing FastAPI test client."""
    return TestClient(app)


def test_normal_user_registration_enforces_user_role(client: TestClient) -> None:
    """Acceptance Test 1 & 10: Normal user registration always assigns role='user'."""
    unique = uuid.uuid4().hex[:6]
    email = f"user_{unique}@nexusai.test"

    # Attempt privilege escalation via registration body
    payload = {
        "email": email,
        "password": "Password123!",
        "name": "Normal User",
        "role": "admin",  # Malicious escalation attempt
    }
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["user"]["role"] == "user"
    assert data["user"]["email"] == email

    # Verify database directly
    repo = get_repository()
    db_user = repo.get_user_by_email(email)
    assert db_user is not None
    assert db_user["role"] == "user"


def test_normal_user_profile_update_prevents_role_tampering(client: TestClient) -> None:
    """Acceptance Test 10: Profile updates cannot change user role to admin."""
    unique = uuid.uuid4().hex[:6]
    email = f"profile_user_{unique}@nexusai.test"

    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123!", "name": "Initial Name"},
    )
    assert reg.status_code == 200
    token = reg.json()["token"]

    # Attempt updating profile with role tampering
    headers = {"Authorization": f"Bearer {token}"}
    patch_resp = client.patch(
        "/api/auth/profile",
        json={"name": "Updated Name", "role": "admin"},
        headers=headers,
    )
    assert patch_resp.status_code == 200
    patched_data = patch_resp.json()
    assert patched_data["name"] == "Updated Name"
    assert patched_data["role"] == "user"

    # Verify me endpoint
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "user"


def test_normal_user_cannot_login_via_admin_login(client: TestClient) -> None:
    """Acceptance Test 4: Normal user cannot authenticate at /api/auth/admin/login."""
    unique = uuid.uuid4().hex[:6]
    email = f"standard_{unique}@nexusai.test"
    password = "UserSecurePass123!"

    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "name": "Standard Account"},
    )
    assert reg.status_code == 200

    # Attempt login through admin portal
    admin_login_resp = client.post(
        "/api/auth/admin/login",
        json={"email": email, "password": password},
    )
    # Must reject with HTTP 403 Forbidden
    assert admin_login_resp.status_code == 403, admin_login_resp.text
    err = admin_login_resp.json()
    assert "administrator privileges" in err["detail"].lower() or "access denied" in err["detail"].lower()


def test_normal_user_receives_403_on_admin_endpoints(client: TestClient) -> None:
    """Acceptance Test 5: Normal user receives HTTP 403 when directly calling protected admin APIs."""
    unique = uuid.uuid4().hex[:6]
    email = f"normal_{unique}@nexusai.test"
    password = "UserSecurePass123!"

    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "name": "Normal User"},
    )
    assert reg.status_code == 200
    token = reg.json()["token"]
    user_headers = {"Authorization": f"Bearer {token}"}

    admin_endpoints = [
        "/api/admin/overview",
        "/api/admin/system-health",
        "/api/admin/performance",
        "/api/admin/metrics",
        "/api/admin/caching",
        "/api/admin/cache-stats",
        "/api/admin/evaluation",
        "/api/admin/evaluations",
        "/api/admin/logs",
        "/api/admin/users",
    ]

    for ep in admin_endpoints:
        resp = client.get(ep, headers=user_headers)
        assert resp.status_code == 403, (
            f"Endpoint {ep} did not return 403 Forbidden for normal user! Got {resp.status_code}"
        )
        assert "forbidden" in resp.text.lower() or "administrative" in resp.text.lower()


def test_unauthenticated_request_receives_403_on_admin_endpoints(client: TestClient) -> None:
    """Acceptance Test 5: Unauthenticated requests cannot access admin endpoints."""
    admin_endpoints = [
        "/api/admin/overview",
        "/api/admin/system-health",
        "/api/admin/performance",
        "/api/admin/caching",
        "/api/admin/evaluation",
        "/api/admin/logs",
        "/api/admin/users",
    ]
    for ep in admin_endpoints:
        resp = client.get(ep)
        assert resp.status_code == 403, (
            f"Endpoint {ep} did not return 403 for unauthenticated call! Got {resp.status_code}"
        )


def test_admin_bootstrap_and_login_success(client: TestClient) -> None:
    """Acceptance Test 6 & 7: Provisioned administrator logs in and accesses admin panel."""
    repo = get_repository()
    unique = uuid.uuid4().hex[:6]
    admin_email = f"admin_{unique}@nexusai.test"
    admin_password = "AdminSuperPass2026!"

    # Provision administrator securely
    admin = repo.ensure_admin_user(
        email=admin_email,
        password=admin_password,
        name="Lead Administrator",
    )
    assert admin["role"] == "admin"

    # Authenticate via /api/auth/admin/login
    login_resp = client.post(
        "/api/auth/admin/login",
        json={"email": admin_email, "password": admin_password},
    )
    assert login_resp.status_code == 200, login_resp.text
    data = login_resp.json()
    assert "token" in data
    assert data["user"]["role"] == "admin"
    assert data["user"]["email"] == admin_email

    admin_token = data["token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Verify admin can access all admin endpoints
    overview_resp = client.get("/api/admin/overview", headers=admin_headers)
    assert overview_resp.status_code == 200
    assert overview_resp.json()["system_status"] == "operational"

    perf_resp = client.get("/api/admin/performance", headers=admin_headers)
    assert perf_resp.status_code == 200

    cache_resp = client.get("/api/admin/caching", headers=admin_headers)
    assert cache_resp.status_code == 200

    users_resp = client.get("/api/admin/users", headers=admin_headers)
    assert users_resp.status_code == 200
    users_list = users_resp.json()
    assert any(u["email"] == admin_email for u in users_list)


def test_admin_can_use_chat_application(client: TestClient) -> None:
    """Acceptance Test 8: Administrator can use standard chat workspace alongside admin panel."""
    repo = get_repository()
    unique = uuid.uuid4().hex[:6]
    admin_email = f"chat_admin_{unique}@nexusai.test"
    admin_password = "AdminPass123!"

    repo.ensure_admin_user(email=admin_email, password=admin_password, name="Chat Admin")

    login_resp = client.post(
        "/api/auth/admin/login",
        json={"email": admin_email, "password": admin_password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["token"]
    admin_headers = {"Authorization": f"Bearer {token}"}

    # Admin creates conversation
    create_conv = client.post(
        "/api/conversations",
        json={"title": "Admin Research Thread"},
        headers=admin_headers,
    )
    assert create_conv.status_code == 200
    conv_id = create_conv.json()["id"]

    # Admin lists conversations
    list_conv = client.get("/api/conversations", headers=admin_headers)
    assert list_conv.status_code == 200
    assert any(c["id"] == conv_id for c in list_conv.json())


def test_admin_logout_revokes_session(client: TestClient) -> None:
    """Acceptance Test 9: Admin logout revokes session; subsequent requests return 401."""
    repo = get_repository()
    unique = uuid.uuid4().hex[:6]
    admin_email = f"logout_admin_{unique}@nexusai.test"
    admin_password = "AdminLogoutPass123!"

    repo.ensure_admin_user(email=admin_email, password=admin_password, name="Logout Admin")

    login_resp = client.post(
        "/api/auth/admin/login",
        json={"email": admin_email, "password": admin_password},
    )
    token = login_resp.json()["token"]
    admin_headers = {"Authorization": f"Bearer {token}"}

    # Verify working before logout
    check_before = client.get("/api/admin/overview", headers=admin_headers)
    assert check_before.status_code == 200

    # Logout
    logout_resp = client.post("/api/auth/logout", headers=admin_headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["status"] == "logged_out"

    # Subsequent request with revoked token must return 401 Unauthorized
    check_after = client.get("/api/admin/overview", headers=admin_headers)
    assert check_after.status_code == 401
    assert "revoked" in check_after.text.lower() or "logged out" in check_after.text.lower()


def test_x_admin_key_programmatic_access(client: TestClient) -> None:
    """Acceptance Test: Direct machine/CLI access via X-Admin-Key still succeeds."""
    from nexusai.config import get_settings

    headers = {"X-Admin-Key": get_settings().admin_api_key}
    resp = client.get("/api/admin/overview", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["system_status"] == "operational"


def test_admin_bootstrap_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    """Acceptance Test 2: Provision admin through bootstrap module."""
    from nexusai.auth.bootstrap import bootstrap_admin

    unique = uuid.uuid4().hex[:6]
    email = f"bootstrap_{unique}@nexusai.test"
    bootstrap_admin(email=email, password="CliPassword123!", name="CLI Admin")

    repo = get_repository()
    admin = repo.get_user_by_email(email)
    assert admin is not None
    assert admin["role"] == "admin"


def test_admin_update_user_role_and_privilege_boundary(client: TestClient) -> None:
    """Acceptance Test 10: Role updates are restricted to admin; normal users receive 403."""
    repo = get_repository()
    unique = uuid.uuid4().hex[:6]

    # Create target user
    user = repo.create_user(email=f"target_{unique}@nexusai.test", password="Pass", name="Target")
    user_token = client.post("/api/auth/login", json={"email": user["email"], "password": "Pass"}).json()["token"]

    # Target user attempts to promote themselves -> 403 Forbidden
    self_promote = client.post(
        f"/api/admin/users/{user['id']}/role",
        json={"role": "admin"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert self_promote.status_code == 403

    # Admin promotes target user -> 200 OK
    admin = repo.ensure_admin_user(email=f"op_{unique}@nexusai.test", password="AdminPass2026!", name="Operator")
    admin_token = client.post(
        "/api/auth/admin/login",
        json={"email": admin["email"], "password": "AdminPass2026!"},
    ).json()["token"]

    promote_resp = client.post(
        f"/api/admin/users/{user['id']}/role",
        json={"role": "admin"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert promote_resp.status_code == 200
    assert promote_resp.json()["user"]["role"] == "admin"
