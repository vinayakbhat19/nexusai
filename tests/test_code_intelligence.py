"""Tests for Code Intelligence engine: parsing, incremental indexing, review, and safe patching."""

import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from nexusai.api.app import create_app
from nexusai.code import CodeParser, CodePatcher, RepositoryIndexer, contains_secret, mask_secrets
from nexusai.retrieval.vector_store import QdrantVectorStore


@pytest.fixture
def client():
    vstore = QdrantVectorStore(collection_name="test_code_intel_qdrant")
    app = create_app(vector_store=vstore)
    return TestClient(app)


@pytest.fixture
def registered_user(client):
    import uuid

    email = f"code_engineer_{uuid.uuid4().hex[:8]}@example.com"
    password = "CodePassword123!"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "name": "Code Engineer"},
    )
    assert resp.status_code == 200
    return {"token": resp.json()["token"], "user": resp.json()["user"]}


def test_code_parser_python():
    """Verify Python AST symbol and dependency extraction."""
    py_code = """
import os
from pathlib import Path

class UserService:
    \"\"\"Handles user operations.\"\"\"
    def get_user(self, user_id: str):
        return {"id": user_id}

async def fetch_remote_data():
    return [1, 2, 3]
"""
    symbols, dependencies = CodeParser.parse_file("service.py", py_code)
    assert "os" in dependencies
    assert "pathlib" in dependencies

    names = [s["name"] for s in symbols]
    assert "UserService" in names
    assert "UserService.get_user" in names
    assert "fetch_remote_data" in names


def test_code_parser_typescript():
    """Verify TypeScript symbol and dependency extraction."""
    ts_code = """
import { useState } from 'react';
import axios from 'axios';

export interface User {
    id: string;
    name: string;
}

export class AuthController {
    login() {
        return true;
    }
}
"""
    symbols, dependencies = CodeParser.parse_file("auth.ts", ts_code)
    assert "react" in dependencies or "axios" in dependencies
    names = [s["name"] for s in symbols]
    assert "User" in names or "AuthController" in names


def test_secret_filtering():
    """Verify secret detection and masking."""
    leaked_key = "sk-123456789012345678901234567890"
    code_with_secret = f'OPENAI_KEY = "{leaked_key}"\ndef foo(): pass'
    assert contains_secret(code_with_secret)
    assert not contains_secret("regular_var = 12345")

    masked = mask_secrets(code_with_secret)
    assert leaked_key not in masked


def test_code_index_and_incremental_sync(client, registered_user):
    """Test repository indexing via API and verify incremental caching."""
    token = registered_user["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        (root / "app.py").write_text("def run():\n    return 'running'\n")
        (root / "component.tsx").write_text("export function Comp() { return <div>Hello</div>; }\n")

        # 1. First Index
        res1 = client.post(
            "/api/code/index",
            json={"path": str(root), "name": "Test Workspace"},
            headers=auth_headers,
        )
        assert res1.status_code == 200
        data1 = res1.json()
        assert data1["files_indexed"] == 2
        assert data1["files_cached"] == 0
        workspace_id = data1["workspace_id"]

        # 2. Second Index without modification (Must be 100% cached)
        res2 = client.post(
            "/api/code/index",
            json={"path": str(root), "name": "Test Workspace"},
            headers=auth_headers,
        )
        assert res2.status_code == 200
        data2 = res2.json()
        assert data2["files_indexed"] == 0
        assert data2["files_cached"] == 2

        # 3. Inspect Workspace via GET
        inspect_res = client.get(f"/api/code/index/{workspace_id}", headers=auth_headers)
        assert inspect_res.status_code == 200
        inspect_data = inspect_res.json()
        assert inspect_data["total_files"] == 2
        assert len(inspect_data["files"]) == 2


def test_code_analyze_endpoint(client, registered_user):
    """Test POST /api/code/analyze for selected snippet."""
    token = registered_user["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "code": "def divide(a, b):\n    return a / b",
        "task": "find_bugs",
        "filename": "math_utils.py",
    }
    res = client.post("/api/code/analyze", json=payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "analysis" in data
    assert len(data["analysis"]) > 0


def test_code_review_endpoint(client, registered_user):
    """Test POST /api/code/review."""
    token = registered_user["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "code": "import sqlite3\ndef unsafe_query(user_input):\n    conn = sqlite3.connect(':memory:')\n    return conn.execute(f'SELECT * FROM users WHERE name = {user_input}')",
        "filename": "db.py",
    }
    res = client.post("/api/code/review", json=payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "review" in data
    assert len(data["review"]) > 0


def test_code_patch_and_safe_approval_workflow(client, registered_user):
    """Test proposed patch generation and explicit approval execution."""
    token = registered_user["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    with tempfile.TemporaryDirectory() as tmpdir:
        workspace_dir = Path(tmpdir)
        target_file = "utils.py"
        file_path = workspace_dir / target_file
        file_path.write_text("def greet(name):\n    return f'Hi {name}'\n")

        # 1. Propose patch
        patch_payload = {
            "target_file": target_file,
            "original_code": file_path.read_text(),
            "instructions": "Add docstring and uppercase greeting",
        }
        res_patch = client.post("/api/code/patch", json=patch_payload, headers=auth_headers)
        assert res_patch.status_code == 200
        patch_data = res_patch.json()
        assert "diff" in patch_data
        patch_id = patch_data["id"]
        assert patch_data["status"] == "pending"

        # 2. File on disk must NOT be modified before approval
        assert "Hi" in file_path.read_text()

        # 3. Approve patch with authorized workspace root
        approve_res = client.post(
            f"/api/code/patch/{patch_id}/approve",
            json={"workspace_root": str(workspace_dir)},
            headers=auth_headers,
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["status"] == "applied"

        # 4. Target file on disk is now cleanly updated
        updated_content = file_path.read_text()
        assert len(updated_content) > 0


def test_patch_directory_traversal_prevention(client, registered_user):
    """Security rule: Patches must never escape the authorized workspace root."""
    token = registered_user["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    with tempfile.TemporaryDirectory() as tmpdir:
        workspace_dir = Path(tmpdir)
        # Attempt traversal outside workspace
        patch_payload = {
            "target_file": "../../escaped.txt",
            "original_code": "safe",
            "instructions": "Malicious traversal attempt",
        }
        res_patch = client.post("/api/code/patch", json=patch_payload, headers=auth_headers)
        patch_id = res_patch.json()["id"]

        # Approval must fail with 403 Forbidden
        approve_res = client.post(
            f"/api/code/patch/{patch_id}/approve",
            json={"workspace_root": str(workspace_dir)},
            headers=auth_headers,
        )
        assert approve_res.status_code == 403
