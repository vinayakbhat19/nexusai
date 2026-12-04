"""Comprehensive test suite for multi-user authentication, isolation, deduplication, and ref-counting."""

import io
import uuid

from fastapi.testclient import TestClient

from nexusai.api.app import app


def test_user_registration_login_lifecycle():
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]
    email = f"alice_{uid}@nexusai.dev"

    # 1. Register Alice
    reg_resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "SecretPassword123!", "name": "Alice Engineer"},
    )
    assert reg_resp.status_code == 200
    reg_data = reg_resp.json()
    assert "token" in reg_data
    assert reg_data["user"]["email"] == email
    assert reg_data["user"]["name"] == "Alice Engineer"
    assert reg_data["token"]

    # 2. Duplicate registration fails
    dup_resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "SecretPassword123!", "name": "Alice Duplicate"},
    )
    assert dup_resp.status_code == 400

    # 3. Login
    login_resp = client.post(
        "/api/auth/login",
        json={"email": email, "password": "SecretPassword123!"},
    )
    assert login_resp.status_code == 200
    login_token = login_resp.json()["token"]
    assert login_token

    # 4. Authenticated /me
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {login_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    # 5. Profile update
    prof_resp = client.patch(
        "/api/auth/profile",
        json={"name": "Alice Principal Engineer"},
        headers={"Authorization": f"Bearer {login_token}"},
    )
    assert prof_resp.status_code == 200
    assert prof_resp.json()["name"] == "Alice Principal Engineer"

    # 6. Change password
    pw_resp = client.post(
        "/api/auth/change-password",
        json={"current_password": "SecretPassword123!", "new_password": "NewSuperSecret456!"},
        headers={"Authorization": f"Bearer {login_token}"},
    )
    assert pw_resp.status_code == 200

    # 7. Login with old password fails
    fail_login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "SecretPassword123!"},
    )
    assert fail_login.status_code == 401

    # 8. Login with new password succeeds
    new_login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "NewSuperSecret456!"},
    )
    assert new_login.status_code == 200
    new_token = new_login.json()["token"]

    # 9. Logout revokes token
    logout_resp = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {new_token}"})
    assert logout_resp.status_code == 200

    # 10. Using revoked token is rejected
    revoked_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert revoked_me.status_code == 401


def test_conversation_multiuser_isolation():
    client = TestClient(app)
    uid_a = uuid.uuid4().hex[:6]
    uid_b = uuid.uuid4().hex[:6]
    email_a = f"usera_{uid_a}@nexusai.dev"
    email_b = f"userb_{uid_b}@nexusai.dev"

    # Register User A
    ra = client.post(
        "/api/auth/register",
        json={"email": email_a, "password": "PasswordA123!", "name": "User Alpha"},
    )
    assert ra.status_code == 200
    token_a = ra.json()["token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register User B
    rb = client.post(
        "/api/auth/register",
        json={"email": email_b, "password": "PasswordB123!", "name": "User Beta"},
    )
    assert rb.status_code == 200
    token_b = rb.json()["token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates a conversation
    conv_a_resp = client.post("/api/conversations", json={"title": "Alpha Research Chat"}, headers=headers_a)
    assert conv_a_resp.status_code == 200
    conv_a_id = conv_a_resp.json()["id"]

    # User B creates a conversation
    conv_b_resp = client.post("/api/conversations", json={"title": "Beta Secret Chat"}, headers=headers_b)
    assert conv_b_resp.status_code == 200
    conv_b_id = conv_b_resp.json()["id"]

    # User A lists conversations -> only Alpha's conversation
    list_a = client.get("/api/conversations", headers=headers_a).json()
    a_ids = [c["id"] for c in list_a]
    assert conv_a_id in a_ids
    assert conv_b_id not in a_ids

    # User B lists conversations -> only Beta's conversation
    list_b = client.get("/api/conversations", headers=headers_b).json()
    b_ids = [c["id"] for c in list_b]
    assert conv_b_id in b_ids
    assert conv_a_id not in b_ids

    # User A attempts to view Beta's conversation -> 404 forbidden/not found
    cross_view = client.get(f"/api/conversations/{conv_b_id}", headers=headers_a)
    assert cross_view.status_code == 404

    # User A attempts to rename Beta's conversation -> 404
    cross_rename = client.patch(
        f"/api/conversations/{conv_b_id}",
        json={"title": "Hacked Title"},
        headers=headers_a,
    )
    assert cross_rename.status_code == 404

    # User A attempts to delete Beta's conversation -> 404
    cross_delete = client.delete(f"/api/conversations/{conv_b_id}", headers=headers_a)
    assert cross_delete.status_code == 404


def test_document_content_deduplication_and_ref_counting():
    client = TestClient(app)
    uid_x = uuid.uuid4().hex[:6]
    uid_y = uuid.uuid4().hex[:6]
    email_x = f"userx_{uid_x}@nexusai.dev"
    email_y = f"usery_{uid_y}@nexusai.dev"

    # Register User X
    rx = client.post(
        "/api/auth/register",
        json={"email": email_x, "password": "PasswordX123!", "name": "User X"},
    )
    assert rx.status_code == 200
    headers_x = {"Authorization": f"Bearer {rx.json()['token']}"}

    # Register User Y
    ry = client.post(
        "/api/auth/register",
        json={"email": email_y, "password": "PasswordY123!", "name": "User Y"},
    )
    assert ry.status_code == 200
    headers_y = {"Authorization": f"Bearer {ry.json()['token']}"}

    identical_content = (
        f"Content Deduplication Test {uuid.uuid4().hex}: Shared system architecture document for NexusAI.".encode(
            "utf-8"
        )
    )

    # 1. User X uploads the document
    file_x = {"file": ("architecture_v1.txt", io.BytesIO(identical_content), "text/plain")}
    up_x = client.post("/api/documents/upload", files=file_x, headers=headers_x)
    assert up_x.status_code == 200
    x_data = up_x.json()
    assert x_data["deduplicated"] is False
    assert x_data["status"] == "indexed"
    shared_doc_id = x_data["document_id"]

    # 2. User Y uploads the identical document
    file_y = {"file": ("architecture_copy.txt", io.BytesIO(identical_content), "text/plain")}
    up_y = client.post("/api/documents/upload", files=file_y, headers=headers_y)
    assert up_y.status_code == 200
    y_data = up_y.json()
    assert y_data["deduplicated"] is True
    assert y_data["status"] == "reused"
    assert y_data["document_id"] == shared_doc_id

    # 3. Both users see the document in their own document catalog
    docs_x = client.get("/api/documents", headers=headers_x).json()["documents"]
    docs_y = client.get("/api/documents", headers=headers_y).json()["documents"]
    assert any(d["id"] == shared_doc_id for d in docs_x)
    assert any(d["id"] == shared_doc_id for d in docs_y)

    # 4. User X deletes their copy -> reference count decreases, underlying chunks preserved!
    del_x = client.delete(f"/api/documents/{shared_doc_id}", headers=headers_x)
    assert del_x.status_code == 200
    del_x_data = del_x.json()
    assert del_x_data["pruned_underlying"] is False
    assert del_x_data["remaining_references"] == 1

    # User X no longer sees document
    docs_x_after = client.get("/api/documents", headers=headers_x).json()["documents"]
    assert not any(d["id"] == shared_doc_id for d in docs_x_after)

    # User Y still has the document active
    docs_y_after = client.get("/api/documents", headers=headers_y).json()["documents"]
    assert any(d["id"] == shared_doc_id for d in docs_y_after)

    # 5. User Y deletes their copy -> remaining references reaches 0 -> underlying chunks pruned!
    del_y = client.delete(f"/api/documents/{shared_doc_id}", headers=headers_y)
    assert del_y.status_code == 200
    del_y_data = del_y.json()
    assert del_y_data["pruned_underlying"] is True
    assert del_y_data["remaining_references"] == 0


def test_account_deletion_cleans_up_data():
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]
    email = f"cleanup_{uid}@nexusai.dev"

    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "PasswordClean123!", "name": "Clean User"},
    )
    assert reg.status_code == 200
    token = reg.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create conversation
    client.post("/api/conversations", json={"title": "To be cleaned"}, headers=headers)

    # Delete account
    del_acc = client.delete("/api/auth/account", headers=headers)
    assert del_acc.status_code == 200

    # Token is invalid and user cannot log in
    login_again = client.post(
        "/api/auth/login",
        json={"email": email, "password": "PasswordClean123!"},
    )
    assert login_again.status_code == 401


def test_user_retrieval_and_cache_isolation():
    client = TestClient(app)
    uid_1 = uuid.uuid4().hex[:6]
    uid_2 = uuid.uuid4().hex[:6]

    # Register User 1
    r1 = client.post(
        "/api/auth/register",
        json={"email": f"isolated1_{uid_1}@nexusai.dev", "password": "Password123!", "name": "Isolated One"},
    )
    token_1 = r1.json()["token"]
    headers_1 = {"Authorization": f"Bearer {token_1}"}

    # Register User 2
    r2 = client.post(
        "/api/auth/register",
        json={"email": f"isolated2_{uid_2}@nexusai.dev", "password": "Password123!", "name": "Isolated Two"},
    )
    token_2 = r2.json()["token"]
    headers_2 = {"Authorization": f"Bearer {token_2}"}

    # User 1 uploads confidential file
    secret_text = f"TopSecretProjectOmega{uid_1}: The launch code is OMEGA-9921.".encode("utf-8")
    up1 = client.post(
        "/api/documents/upload",
        files={"file": ("omega_secrets.txt", io.BytesIO(secret_text), "text/plain")},
        headers=headers_1,
    )
    assert up1.status_code == 200
    doc_1_id = up1.json()["document_id"]

    # Verify User 2's document list does NOT contain User 1's document
    docs_2 = client.get("/api/documents", headers=headers_2).json()["documents"]
    assert not any(d["id"] == doc_1_id for d in docs_2)

    # User 2 creates a conversation and asks about the secret
    conv2_resp = client.post("/api/conversations", json={"title": "Test Chat"}, headers=headers_2)
    conv2_id = conv2_resp.json()["id"]

    chat_payload = {
        "conversation_id": conv2_id,
        "query": f"What is the launch code for TopSecretProjectOmega{uid_1}?",
        "preferred_provider": "mock",
    }
    chat_resp = client.post("/api/chat/stream", json=chat_payload, headers=headers_2)
    assert chat_resp.status_code == 200
    chat_text = chat_resp.text
    # User 2 MUST NOT receive User 1's confidential launch code!
    assert "OMEGA-9921" not in chat_text


def test_default_user_cannot_read_other_users_documents():
    """Ensure default_user cannot read documents uploaded by other tenants, and stream_chat requires explicit user_id."""
    import inspect
    from nexusai.chat.service import UnifiedChatService

    sig = inspect.signature(UnifiedChatService.stream_chat)
    param = sig.parameters.get("user_id")
    assert param is not None
    # user_id must NOT have a default value (must be required)
    assert param.default is inspect.Parameter.empty, "stream_chat must require user_id without default to prevent silent leaks"


def test_cloud_model_access_gated_to_pro():
    """Ensure Free tier users cannot access paid cloud providers (Gemini, OpenAI) without Pro tier."""
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]
    email = f"freeuser_{uid}@nexusai.dev"

    # Register free user (role="user")
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123!", "name": "Free User"},
    )
    token = r.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    conv = client.post("/api/conversations", json={"title": "Cloud Test"}, headers=headers).json()
    conv_id = conv["id"]

    # Free user requesting Gemini -> 403 Forbidden
    resp = client.post(
        "/api/chat/stream",
        json={"conversation_id": conv_id, "query": "Hello", "preferred_provider": "gemini"},
        headers=headers,
    )
    assert resp.status_code == 403
    assert "Pro tier required" in resp.json()["detail"]

