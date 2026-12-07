"""SQLite persistence repository for multi-user accounts, conversations, deduplicated documents, cache, and telemetry."""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from nexusai.auth.security import hash_password
from nexusai.config import get_settings
from nexusai.db.connection import DatabasePool, WrappedConnection

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ConversationRepository:
    """Manages SQLite storage for multi-user accounts, conversations, document deduplication, cache, and telemetry."""

    _instance: Optional[ConversationRepository] = None
    _lock = threading.Lock()

    def __init__(self, db_path: Optional[Path] = None, database_url: Optional[str] = None) -> None:
        settings = get_settings()
        self.db_path = Path(db_path or settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.database_url = database_url or settings.database_url
        self.pool = DatabasePool(database_url=self.database_url, db_path=self.db_path)
        self._init_db()

    def _get_connection(self) -> WrappedConnection:
        return self.pool.get_connection()

    def _init_db(self) -> None:
        """Create tables if they don't already exist."""
        conn = self._get_connection()
        with conn:
            # Users
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    hashed_password TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")

            # Revoked Tokens (Logout / Invalidation)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    jti TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    revoked_at TEXT NOT NULL
                )
            """)

            # Shared Processed Documents (Content Deduplication)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    content_hash TEXT UNIQUE NOT NULL,
                    storage_path TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL,
                    file_extension TEXT NOT NULL,
                    total_documents_parsed INTEGER NOT NULL,
                    total_chunks INTEGER NOT NULL,
                    extractor_version TEXT NOT NULL DEFAULT 'v1',
                    chunk_size INTEGER NOT NULL,
                    chunk_overlap INTEGER NOT NULL,
                    embedding_model TEXT NOT NULL,
                    indexed_status TEXT NOT NULL DEFAULT 'indexed',
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents(content_hash)")

            # User Document Ownership Associations (Access Isolation)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_documents (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    display_filename TEXT NOT NULL,
                    uploaded_at TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    UNIQUE(user_id, document_id)
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_documents_user ON user_documents(user_id)")

            # Conversations
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    is_archived INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_user_updated
                ON conversations(user_id, updated_at DESC)
            """)

            # Messages
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    attachments_json TEXT DEFAULT '[]',
                    citations_json TEXT DEFAULT '[]',
                    metadata_json TEXT DEFAULT '{}',
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_conv_created
                ON messages(conversation_id, created_at ASC)
            """)

            # Response Cache
            conn.execute("""
                CREATE TABLE IF NOT EXISTS response_cache (
                    cache_key TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL DEFAULT '',
                    query TEXT NOT NULL,
                    model TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT DEFAULT '[]',
                    verification_json TEXT DEFAULT '{}',
                    metadata_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
            """)

            conn.execute("CREATE INDEX IF NOT EXISTS idx_cache_user ON response_cache(user_id)")

            # Telemetry
            conn.execute("""
                CREATE TABLE IF NOT EXISTS telemetry_logs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    conversation_id TEXT,
                    request_type TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    cache_hit INTEGER DEFAULT 0,
                    ttft_ms REAL DEFAULT 0.0,
                    total_latency_ms REAL DEFAULT 0.0,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # Developer API Keys
            conn.execute("""
                CREATE TABLE IF NOT EXISTS api_keys (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    key_hash TEXT UNIQUE NOT NULL,
                    prefix TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_used_at TEXT,
                    revoked_at TEXT,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_api_keys_hash ON api_keys(key_hash)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_api_keys_user ON api_keys(user_id)")

            # Code Intelligence: Workspaces
            conn.execute("""
                CREATE TABLE IF NOT EXISTS code_workspaces (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    root_path TEXT NOT NULL,
                    total_files INTEGER DEFAULT 0,
                    total_symbols INTEGER DEFAULT 0,
                    indexing_status TEXT DEFAULT 'pending',
                    last_indexed_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_code_workspaces_user ON code_workspaces(user_id)")

            # Code Intelligence: Indexed Files
            conn.execute("""
                CREATE TABLE IF NOT EXISTS code_files (
                    id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL,
                    relative_path TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    language TEXT NOT NULL,
                    parser_version TEXT DEFAULT 'v1',
                    symbols_json TEXT DEFAULT '[]',
                    dependencies_json TEXT DEFAULT '[]',
                    file_size_bytes INTEGER DEFAULT 0,
                    line_count INTEGER DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (workspace_id) REFERENCES code_workspaces(id) ON DELETE CASCADE,
                    UNIQUE(workspace_id, relative_path)
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_code_files_ws ON code_files(workspace_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_code_files_hash ON code_files(content_hash)")

            # Code Intelligence: Proposed Patches
            conn.execute("""
                CREATE TABLE IF NOT EXISTS code_patches (
                    id TEXT PRIMARY KEY,
                    workspace_id TEXT,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    target_file TEXT NOT NULL,
                    original_content TEXT NOT NULL,
                    patched_content TEXT NOT NULL,
                    diff TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    applied_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_code_patches_user ON code_patches(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_code_patches_status ON code_patches(status)")

            # Phase 9 Nightly Evaluation Scores
            conn.execute("""
                CREATE TABLE IF NOT EXISTS eval_scores (
                    id TEXT PRIMARY KEY,
                    run_type TEXT NOT NULL DEFAULT 'nightly',
                    retrieval_recall_at_3 REAL NOT NULL,
                    faithfulness REAL NOT NULL,
                    abstention_accuracy REAL NOT NULL,
                    security_containment REAL NOT NULL,
                    total_queries INTEGER NOT NULL DEFAULT 0,
                    details_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eval_scores_created ON eval_scores(created_at DESC)")

            # Per-user external integrations (GitHub, Google Drive, Custom MCP servers)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_integrations (
                    user_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    config_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, provider)
                )
            """)

    # -------------------------------------------------------------------------
    # User Account Management
    # -------------------------------------------------------------------------

    def create_user(
        self,
        email: str,
        password: str,
        name: str,
        role: str = "user",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new user account with hashed password."""
        uid = user_id or str(uuid.uuid4())
        now = _utc_now_iso()
        clean_email = email.strip().lower()
        clean_name = name.strip()
        pwd_hash = hash_password(password)

        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO users (id, email, name, hashed_password, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, clean_email, clean_name, pwd_hash, role, now, now),
            )

        return {
            "id": uid,
            "email": clean_email,
            "name": clean_name,
            "role": role,
            "created_at": now,
            "updated_at": now,
        }

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Retrieve user account by email address."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT id, email, name, hashed_password, role, created_at, updated_at FROM users WHERE email = ?",
                (email.strip().lower(),),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str, include_password: bool = False) -> Optional[Dict[str, Any]]:
        """Retrieve user account by user ID."""
        fields = "id, email, name, role, created_at, updated_at"
        if include_password:
            fields += ", hashed_password"
        with self._get_connection() as conn:
            cursor = conn.execute(
                f"SELECT {fields} FROM users WHERE id = ?",
                (user_id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update user hashed password."""
        pwd_hash = hash_password(new_password)
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            cursor = conn.execute(
                "UPDATE users SET hashed_password = ?, updated_at = ? WHERE id = ?",
                (pwd_hash, now, user_id),
            )
            return cursor.rowcount > 0

    def update_user_profile(self, user_id: str, name: str) -> bool:
        """Update user display name."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            cursor = conn.execute(
                "UPDATE users SET name = ?, updated_at = ? WHERE id = ?",
                (name.strip(), now, user_id),
            )
            return cursor.rowcount > 0

    def ensure_admin_user(
        self,
        email: str,
        password: str,
        name: str = "System Administrator",
    ) -> Dict[str, Any]:
        """Bootstrap or update an administrator account securely."""
        clean_email = email.strip().lower()
        clean_name = name.strip()
        pwd_hash = hash_password(password)
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            cursor = conn.execute("SELECT id FROM users WHERE email = ?", (clean_email,))
            row = cursor.fetchone()
            if row:
                uid = row["id"]
                conn.execute(
                    "UPDATE users SET hashed_password = ?, role = 'admin', name = ?, updated_at = ? WHERE id = ?",
                    (pwd_hash, clean_name, now, uid),
                )
            else:
                uid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO users (id, email, name, hashed_password, role, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'admin', ?, ?)
                    """,
                    (uid, clean_email, clean_name, pwd_hash, now, now),
                )
        return {
            "id": uid,
            "email": clean_email,
            "name": clean_name,
            "role": "admin",
            "updated_at": now,
        }

    def list_users(self, limit: int = 100) -> List[Dict[str, Any]]:
        """List registered user accounts with administrative metadata (excluding password hashes)."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, email, name, role, created_at, updated_at
                FROM users
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def set_user_role(self, user_id: str, role: str) -> bool:
        """Update role for a user account (restricted to admin actions)."""
        if role not in ("user", "admin"):
            raise ValueError(f"Invalid role '{role}'. Must be 'user' or 'admin'.")
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            cursor = conn.execute(
                "UPDATE users SET role = ?, updated_at = ? WHERE id = ?",
                (role, now, user_id),
            )
            return cursor.rowcount > 0

    def delete_user_account(self, user_id: str) -> bool:
        """Completely delete user account, conversations, and unshare unreferenced documents."""
        # Find all documents owned by user
        user_docs = self.get_user_documents(user_id)
        with self._get_connection() as conn:
            # Delete user documents associations
            conn.execute("DELETE FROM user_documents WHERE user_id = ?", (user_id,))
            # Delete conversations & messages (cascaded by foreign key)
            conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            # Delete user cache entries
            conn.execute("DELETE FROM response_cache WHERE user_id = ?", (user_id,))
            # Delete user record
            cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            deleted = cursor.rowcount > 0

            # Prune documents that have 0 remaining references
            for doc in user_docs:
                doc_id = doc["document_id"]
                ref_cursor = conn.execute("SELECT COUNT(*) as count FROM user_documents WHERE document_id = ?", (doc_id,))
                count = ref_cursor.fetchone()["count"]
                if count == 0:
                    conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
                    logger.info(f"Pruned unreferenced document '{doc_id}' following user deletion.")

        return deleted

    def revoke_token(self, jti: str, user_id: str) -> None:
        """Record token revocation on logout."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO revoked_tokens (jti, user_id, revoked_at) VALUES (?, ?, ?)
                ON CONFLICT (jti) DO UPDATE SET user_id = EXCLUDED.user_id, revoked_at = EXCLUDED.revoked_at
                """,
                (jti, user_id, now),
            )

    def is_token_revoked(self, jti: str) -> bool:
        """Check if JWT JTI has been revoked."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,))
            return cursor.fetchone() is not None

    # -------------------------------------------------------------------------
    # Document Content & Deduplication Management
    # -------------------------------------------------------------------------

    def get_document_by_content_hash(self, content_hash: str) -> Optional[Dict[str, Any]]:
        """Look up shared processed document content by SHA-256 hash."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, content_hash, storage_path, file_size_bytes, file_extension,
                       total_documents_parsed, total_chunks, extractor_version,
                       chunk_size, chunk_overlap, embedding_model, indexed_status, created_at
                FROM documents
                WHERE content_hash = ?
                """,
                (content_hash,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        """Look up shared processed document content by primary ID."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, content_hash, storage_path, file_size_bytes, file_extension,
                       total_documents_parsed, total_chunks, extractor_version,
                       chunk_size, chunk_overlap, embedding_model, indexed_status, created_at
                FROM documents
                WHERE id = ?
                """,
                (document_id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def create_document(
        self,
        content_hash: str,
        storage_path: str,
        file_size_bytes: int,
        file_extension: str,
        total_documents_parsed: int,
        total_chunks: int,
        chunk_size: int,
        chunk_overlap: int,
        embedding_model: str,
        document_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record newly processed shared document content."""
        did = document_id or str(uuid.uuid4())
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, content_hash, storage_path, file_size_bytes, file_extension,
                    total_documents_parsed, total_chunks, extractor_version,
                    chunk_size, chunk_overlap, embedding_model, indexed_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'v1', ?, ?, ?, 'indexed', ?)
                """,
                (
                    did,
                    content_hash,
                    storage_path,
                    file_size_bytes,
                    file_extension,
                    total_documents_parsed,
                    total_chunks,
                    chunk_size,
                    chunk_overlap,
                    embedding_model,
                    now,
                ),
            )

        return {
            "id": did,
            "content_hash": content_hash,
            "storage_path": storage_path,
            "file_size_bytes": file_size_bytes,
            "file_extension": file_extension,
            "total_documents_parsed": total_documents_parsed,
            "total_chunks": total_chunks,
            "created_at": now,
        }

    def associate_user_document(
        self,
        user_id: str,
        document_id: str,
        display_filename: str,
    ) -> Dict[str, Any]:
        """Associate a processed shared document with a user account (idempotent)."""
        now = _utc_now_iso()
        with self._get_connection() as conn:
            u_check = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if not u_check:
                conn.execute(
                    """
                    INSERT INTO users (id, email, name, hashed_password, role, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'user', ?, ?)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (user_id, f"{user_id}@nexusai.local", "User", hash_password("default123"), now, now),
                )

            cursor = conn.execute(
                "SELECT id FROM user_documents WHERE user_id = ? AND document_id = ?",
                (user_id, document_id),
            )
            row = cursor.fetchone()
            if row:
                return {"id": row["id"], "user_id": user_id, "document_id": document_id, "status": "existing"}

            assoc_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO user_documents (id, user_id, document_id, display_filename, uploaded_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (assoc_id, user_id, document_id, display_filename, now),
            )

        return {
            "id": assoc_id,
            "user_id": user_id,
            "document_id": document_id,
            "display_filename": display_filename,
            "uploaded_at": now,
            "status": "associated",
        }

    def get_user_documents(self, user_id: str) -> List[Dict[str, Any]]:
        """List all documents accessible to a user with content metadata."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT ud.id as association_id, ud.document_id, ud.document_id as id,
                       ud.display_filename, ud.display_filename as filename, ud.uploaded_at,
                       d.content_hash, d.file_size_bytes, d.file_extension, d.total_chunks,
                       d.total_documents_parsed, d.indexed_status
                FROM user_documents ud
                JOIN documents d ON ud.document_id = d.id
                WHERE ud.user_id = ?
                ORDER BY ud.uploaded_at DESC
                """,
                (user_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Per-User External Integrations (GitHub, Google Drive, Custom MCP)
    # -------------------------------------------------------------------------

    def set_user_integration(self, user_id: str, provider: str, config: Dict[str, Any]) -> None:
        """Persist or update an external integration config for a user."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO user_integrations (user_id, provider, config_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, provider, json.dumps(config), now),
            )

    def get_user_integration(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's integration config for a provider, if connected."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["config_json"] or "{}")
        data["updated_at"] = row["updated_at"]
        return data

    def delete_user_integration(self, user_id: str, provider: str) -> bool:
        """Disconnect a user's integration for a provider."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "DELETE FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    def list_user_integrations(self, user_id: str) -> Dict[str, Any]:
        """Return all external integrations for a user keyed by provider."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT provider, config_json, updated_at FROM user_integrations WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        result: Dict[str, Any] = {}
        for r in rows:
            data = json.loads(r["config_json"] or "{}")
            data["updated_at"] = r["updated_at"]
            result[r["provider"]] = data
        return result

    def delete_all_conversations(self, user_id: str) -> int:
        """Delete all conversations and messages for a user."""
        conn = self._get_connection()
        with conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)",
                (user_id,),
            )
            cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            return cur.rowcount

    def update_user_email(self, user_id: str, new_email: str) -> bool:
        """Update a user's email address."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (new_email.strip().lower(), user_id),
            )
            return cur.rowcount > 0

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update a user's hashed password."""
        from nexusai.auth.security import hash_password

        pw_hash = hash_password(new_password)
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            return cur.rowcount > 0

    def get_user_document_association(self, user_id: str, document_id: str) -> Optional[Dict[str, Any]]:
        """Verify user authorization for a document ID."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT ud.id, ud.user_id, ud.document_id, ud.display_filename, ud.uploaded_at,
                       d.content_hash, d.storage_path
                FROM user_documents ud
                JOIN documents d ON ud.document_id = d.id
                WHERE ud.user_id = ? AND ud.document_id = ?
                """,
                (user_id, document_id),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_authorized_document_ids(self, user_id: str) -> List[str]:
        """Retrieve list of document IDs authorized for user scoped retrieval."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT document_id FROM user_documents WHERE user_id = ?",
                (user_id,),
            )
            return [r["document_id"] for r in cursor.fetchall()]

    def unlink_user_document(self, user_id: str, document_id: str) -> Dict[str, Any]:
        """Remove user access to a document; reports remaining references for reference-counted deletion."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM user_documents WHERE user_id = ? AND document_id = ?",
                (user_id, document_id),
            )
            deleted = cursor.rowcount > 0

            # Check how many users still reference this document
            ref_cursor = conn.execute(
                "SELECT COUNT(*) as count FROM user_documents WHERE document_id = ?",
                (document_id,),
            )
            remaining = ref_cursor.fetchone()["count"]

        return {
            "unlinked": deleted,
            "document_id": document_id,
            "remaining_references": remaining,
        }

    def delete_document_record(self, document_id: str) -> bool:
        """Delete underlying document record once all user references have been removed."""
        conn = self._get_connection()
        with conn:
            cursor = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            return cursor.rowcount > 0

    # -------------------------------------------------------------------------
    # User-Scoped Conversation CRUD
    # -------------------------------------------------------------------------

    def create_conversation(
        self,
        title: Optional[str] = None,
        user_id: str = "default_user",
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new persistent conversation for a specific user."""
        cid = conversation_id or str(uuid.uuid4())
        now = _utc_now_iso()
        conv_title = title.strip() if title and title.strip() else "New Conversation"

        # Ensure user exists (auto-create fallback user if running in guest/dev mode)
        conn = self._get_connection()
        with conn:
            u_check = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if not u_check:
                conn.execute(
                    """
                    INSERT INTO users (id, email, name, hashed_password, role, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'user', ?, ?)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (user_id, f"{user_id}@nexusai.local", "User", hash_password("default123"), now, now),
                )

            conn.execute(
                """
                INSERT INTO conversations (id, user_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (cid, user_id, conv_title, now, now),
            )

        return {
            "id": cid,
            "user_id": user_id,
            "title": conv_title,
            "created_at": now,
            "updated_at": now,
            "messages": [],
        }

    def list_conversations(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List conversations ordered by recency. If user_id is provided, strictly filter to that user."""
        with self._get_connection() as conn:
            if user_id:
                cursor = conn.execute(
                    """
                    SELECT c.id, c.user_id, c.title, c.created_at, c.updated_at,
                           (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) as message_count
                    FROM conversations c
                    WHERE c.user_id = ?
                    ORDER BY c.updated_at DESC
                    """,
                    (user_id,),
                )
            else:
                cursor = conn.execute(
                    """
                    SELECT c.id, c.user_id, c.title, c.created_at, c.updated_at,
                           (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) as message_count
                    FROM conversations c
                    ORDER BY c.updated_at DESC
                    """
                )
            return [dict(row) for row in cursor.fetchall()]

    def get_conversation(self, conversation_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieve conversation by ID along with its full ordered message history enforcing user ownership."""
        query = "SELECT id, user_id, title, created_at, updated_at FROM conversations WHERE id = ?"
        params: list[Any] = [conversation_id]
        if user_id:
            query += " AND user_id = ?"
            params.append(user_id)

        with self._get_connection() as conn:
            cursor = conn.execute(query, tuple(params))
            conv = cursor.fetchone()
            if not conv:
                return None

            conv_dict = dict(conv)
            msg_cursor = conn.execute(
                """
                SELECT id, conversation_id, role, content, created_at,
                       attachments_json, citations_json, metadata_json
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                """,
                (conversation_id,),
            )
            rows = msg_cursor.fetchall()

        messages = []
        for r in rows:
            messages.append(
                {
                    "id": r["id"],
                    "conversation_id": r["conversation_id"],
                    "role": r["role"],
                    "content": r["content"],
                    "created_at": r["created_at"],
                    "attachments": json.loads(r["attachments_json"] or "[]"),
                    "citations": json.loads(r["citations_json"] or "[]"),
                    "metadata": json.loads(r["metadata_json"] or "{}"),
                }
            )

        conv_dict["messages"] = messages
        return conv_dict

    def update_conversation_title(self, conversation_id: str, title: str, user_id: Optional[str] = None) -> bool:
        """Update conversation title enforcing ownership."""
        now = _utc_now_iso()
        query = "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?"
        params: list[Any] = [title.strip(), now, conversation_id]
        if user_id:
            query += " AND user_id = ?"
            params.append(user_id)

        with self._get_connection() as conn:
            cursor = conn.execute(query, tuple(params))
            return cursor.rowcount > 0

    def delete_conversation(self, conversation_id: str, user_id: Optional[str] = None) -> bool:
        """Delete conversation and messages enforcing user ownership."""
        with self._get_connection() as conn:
            if user_id:
                check = conn.execute(
                    "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?",
                    (conversation_id, user_id),
                ).fetchone()
                if not check:
                    return False

            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            cursor = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            return cursor.rowcount > 0

    # -------------------------------------------------------------------------
    # Message CRUD & Context Memory
    # -------------------------------------------------------------------------

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        attachments: Optional[List[Dict[str, Any]]] = None,
        citations: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        message_id: Optional[str] = None,
        user_id: str = "default_user",
    ) -> Dict[str, Any]:
        """Store a new message and touch conversation updated_at timestamp."""
        mid = message_id or str(uuid.uuid4())
        now = _utc_now_iso()
        att_json = json.dumps(attachments or [])
        cit_json = json.dumps(citations or [])
        meta_json = json.dumps(metadata or {})

        conn = self._get_connection()
        with conn:
            cursor = conn.execute("SELECT id FROM conversations WHERE id = ?", (conversation_id,))
            if not cursor.fetchone():
                title = content[:40].replace("\n", " ").strip() or "New Conversation"
                # Ensure user exists
                conn.execute(
                    """
                    INSERT INTO users (id, email, name, hashed_password, role, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'user', ?, ?)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (user_id, f"{user_id}@nexusai.local", "User", hash_password("default123"), now, now),
                )
                conn.execute(
                    "INSERT INTO conversations (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (conversation_id, user_id, title, now, now),
                )
            else:
                conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))

            conn.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, created_at, attachments_json, citations_json, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (mid, conversation_id, role, content, now, att_json, cit_json, meta_json),
            )

        return {
            "id": mid,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "created_at": now,
            "attachments": attachments or [],
            "citations": citations or [],
            "metadata": metadata or {},
        }

    def get_recent_messages(self, conversation_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve recent messages for contextual conversation memory."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, conversation_id, role, content, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (conversation_id, limit),
            )
            rows = cursor.fetchall()
        return [dict(r) for r in reversed(rows)]

    # -------------------------------------------------------------------------
    # Telemetry Logs
    # -------------------------------------------------------------------------

    def log_telemetry(
        self,
        conversation_id: Optional[str],
        request_type: str,
        provider: str,
        model: str,
        cache_hit: bool,
        ttft_ms: float,
        total_latency_ms: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        user_id: Optional[str] = None,
    ) -> None:
        """Record an operational generation log entry."""
        log_id = str(uuid.uuid4())
        now = _utc_now_iso()
        conn = self._get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO telemetry_logs (
                        id, user_id, conversation_id, request_type, provider, model,
                        cache_hit, ttft_ms, total_latency_ms, prompt_tokens,
                        completion_tokens, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        log_id,
                        user_id,
                        conversation_id,
                        request_type,
                        provider,
                        model,
                        1 if cache_hit else 0,
                        ttft_ms,
                        total_latency_ms,
                        prompt_tokens,
                        completion_tokens,
                        now,
                    ),
                )
        except Exception as e:
            logger.warning(f"Failed to record telemetry log: {e}")

    def get_telemetry_summary(self) -> Dict[str, Any]:
        """Aggregate performance and latency metrics across recorded requests."""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total_requests,
                    SUM(CASE WHEN cache_hit = 1 THEN 1 ELSE 0 END) as cache_hits,
                    AVG(CASE WHEN cache_hit = 0 AND ttft_ms > 0 THEN ttft_ms ELSE NULL END) as avg_model_ttft,
                    AVG(total_latency_ms) as avg_latency_ms,
                    SUM(prompt_tokens) as total_prompt_tokens,
                    SUM(completion_tokens) as total_completion_tokens
                FROM telemetry_logs
            """)
            row = dict(cursor.fetchone() or {})
            latencies = [
                r["total_latency_ms"]
                for r in conn.execute(
                    "SELECT total_latency_ms FROM telemetry_logs WHERE total_latency_ms > 0 ORDER BY total_latency_ms ASC"
                ).fetchall()
            ]
            ttfts = [
                r["ttft_ms"]
                for r in conn.execute(
                    "SELECT ttft_ms FROM telemetry_logs WHERE ttft_ms > 0 AND cache_hit = 0 ORDER BY ttft_ms ASC"
                ).fetchall()
            ]

        total = row.get("total_requests") or 0
        hits = row.get("cache_hits") or 0
        hit_rate = round(hits / total, 4) if total > 0 else 0.0
        p50 = latencies[len(latencies) // 2] if latencies else 0.0
        p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0.0
        ttft_p50 = ttfts[len(ttfts) // 2] if ttfts else 0.0
        ttft_p95 = ttfts[int(len(ttfts) * 0.95)] if ttfts else 0.0

        return {
            "total_requests": total,
            "cache_hits": hits,
            "cache_misses": total - hits,
            "cache_hit_rate": hit_rate,
            "avg_model_ttft_ms": round(row.get("avg_model_ttft") or 0.0, 2),
            "ttft_p50_ms": round(ttft_p50, 2),
            "ttft_p95_ms": round(ttft_p95, 2),
            "avg_latency_ms": round(row.get("avg_latency_ms") or 0.0, 2),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2),
            "total_prompt_tokens": row.get("total_prompt_tokens") or 0,
            "total_completion_tokens": row.get("total_completion_tokens") or 0,
        }

    def get_recent_telemetry_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieve recent operational telemetry logs."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, user_id, conversation_id, request_type, provider, model,
                       cache_hit, ttft_ms, total_latency_ms, prompt_tokens,
                       completion_tokens, created_at
                FROM telemetry_logs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Per-User External Integrations (GitHub, Google Drive, Custom MCP)
    # -------------------------------------------------------------------------

    def set_user_integration(self, user_id: str, provider: str, config: Dict[str, Any]) -> None:
        """Persist or update an external integration config for a user."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO user_integrations (user_id, provider, config_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, provider, json.dumps(config), now),
            )

    def get_user_integration(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's integration config for a provider, if connected."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["config_json"] or "{}")
        data["updated_at"] = row["updated_at"]
        return data

    def delete_user_integration(self, user_id: str, provider: str) -> bool:
        """Disconnect a user's integration for a provider."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "DELETE FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    def list_user_integrations(self, user_id: str) -> Dict[str, Any]:
        """Return all external integrations for a user keyed by provider."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT provider, config_json, updated_at FROM user_integrations WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        result: Dict[str, Any] = {}
        for r in rows:
            data = json.loads(r["config_json"] or "{}")
            data["updated_at"] = r["updated_at"]
            result[r["provider"]] = data
        return result

    def delete_all_conversations(self, user_id: str) -> int:
        """Delete all conversations and messages for a user."""
        conn = self._get_connection()
        with conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)",
                (user_id,),
            )
            cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            return cur.rowcount

    def update_user_email(self, user_id: str, new_email: str) -> bool:
        """Update a user's email address."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (new_email.strip().lower(), user_id),
            )
            return cur.rowcount > 0

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update a user's hashed password."""
        from nexusai.auth.security import hash_password

        pw_hash = hash_password(new_password)
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            return cur.rowcount > 0

    # -------------------------------------------------------------------------
    # Developer API Key Management
    # -------------------------------------------------------------------------

    def create_api_key(self, user_id: str, name: str) -> Tuple[Dict[str, Any], str]:
        """Generate a cryptographically secure API key and store its hashed representation."""
        raw_token = secrets.token_urlsafe(32)
        full_key = f"nx_live_{raw_token}"
        key_hash = hashlib.sha256(full_key.encode("utf-8")).hexdigest()
        prefix = full_key[:12] + "..."
        key_id = f"key_{uuid.uuid4().hex[:16]}"
        now = _utc_now_iso()

        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO api_keys (id, user_id, name, key_hash, prefix, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (key_id, user_id, name, key_hash, prefix, now),
            )

        meta = {
            "id": key_id,
            "user_id": user_id,
            "name": name,
            "prefix": prefix,
            "created_at": now,
            "last_used_at": None,
            "is_active": True,
        }
        return meta, full_key

    def list_api_keys(self, user_id: str) -> List[Dict[str, Any]]:
        """List active and revoked API keys for an authenticated user."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, user_id, name, prefix, created_at, last_used_at, revoked_at
                FROM api_keys
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
            rows = cursor.fetchall()
        results = []
        for r in rows:
            row = dict(r)
            row["is_active"] = row["revoked_at"] is None
            results.append(row)
        return results

    def revoke_api_key(self, user_id: str, key_id: str) -> bool:
        """Revoke an API key immediately."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            cursor = conn.execute(
                """
                UPDATE api_keys
                SET revoked_at = ?
                WHERE id = ? AND user_id = ? AND revoked_at IS NULL
                """,
                (now, key_id, user_id),
            )
            return cursor.rowcount > 0

    def verify_api_key(self, raw_key: str) -> Optional[Dict[str, Any]]:
        """Validate raw API key, update last_used_at, and return authenticated user context.

        An API key never grants administrator privileges.
        """
        if not raw_key:
            return None
        key_hash = hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT ak.id AS key_id, ak.name AS key_name, ak.user_id, ak.revoked_at,
                       u.email, u.name AS user_name, u.role
                FROM api_keys ak
                JOIN users u ON ak.user_id = u.id
                WHERE ak.key_hash = ?
                """,
                (key_hash,),
            )
            row = cursor.fetchone()
            if not row or row["revoked_at"] is not None:
                return None

            # Update last_used_at
            now = _utc_now_iso()
            conn.execute("UPDATE api_keys SET last_used_at = ? WHERE id = ?", (now, row["key_id"]))

        # Enforce rule: An API key must never grant administrator privileges
        return {
            "key_id": row["key_id"],
            "key_name": row["key_name"],
            "user_id": row["user_id"],
            "email": row["email"],
            "name": row["user_name"],
            "role": "user",  # Capped to standard user
            "auth_type": "api_key",
        }

    # -------------------------------------------------------------------------
    # Code Intelligence: Workspaces, Indexed Files & Patches
    # -------------------------------------------------------------------------

    def create_or_get_workspace(self, user_id: str, name: str, root_path: str) -> Dict[str, Any]:
        """Create or get a workspace for repository code intelligence."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM code_workspaces WHERE user_id = ? AND root_path = ?",
                (user_id, root_path),
            )
            existing = cursor.fetchone()
            if existing:
                return dict(existing)

            ws_id = f"ws_{uuid.uuid4().hex[:16]}"
            now = _utc_now_iso()
            conn.execute(
                """
                INSERT INTO code_workspaces (id, user_id, name, root_path, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (ws_id, user_id, name, root_path, now),
            )
        return {
            "id": ws_id,
            "user_id": user_id,
            "name": name,
            "root_path": root_path,
            "total_files": 0,
            "total_symbols": 0,
            "indexing_status": "pending",
            "last_indexed_at": None,
            "created_at": now,
        }

    def get_workspace(self, workspace_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieve workspace by ID with optional owner isolation check."""
        with self._get_connection() as conn:
            if user_id:
                cursor = conn.execute(
                    "SELECT * FROM code_workspaces WHERE id = ? AND user_id = ?",
                    (workspace_id, user_id),
                )
            else:
                cursor = conn.execute("SELECT * FROM code_workspaces WHERE id = ?", (workspace_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_workspaces(self, user_id: str) -> List[Dict[str, Any]]:
        """List workspaces for an authenticated user."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM code_workspaces WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Per-User External Integrations (GitHub, Google Drive, Custom MCP)
    # -------------------------------------------------------------------------

    def set_user_integration(self, user_id: str, provider: str, config: Dict[str, Any]) -> None:
        """Persist or update an external integration config for a user."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO user_integrations (user_id, provider, config_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, provider, json.dumps(config), now),
            )

    def get_user_integration(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's integration config for a provider, if connected."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["config_json"] or "{}")
        data["updated_at"] = row["updated_at"]
        return data

    def delete_user_integration(self, user_id: str, provider: str) -> bool:
        """Disconnect a user's integration for a provider."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "DELETE FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    def list_user_integrations(self, user_id: str) -> Dict[str, Any]:
        """Return all external integrations for a user keyed by provider."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT provider, config_json, updated_at FROM user_integrations WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        result: Dict[str, Any] = {}
        for r in rows:
            data = json.loads(r["config_json"] or "{}")
            data["updated_at"] = r["updated_at"]
            result[r["provider"]] = data
        return result

    def delete_all_conversations(self, user_id: str) -> int:
        """Delete all conversations and messages for a user."""
        conn = self._get_connection()
        with conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)",
                (user_id,),
            )
            cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            return cur.rowcount

    def update_user_email(self, user_id: str, new_email: str) -> bool:
        """Update a user's email address."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (new_email.strip().lower(), user_id),
            )
            return cur.rowcount > 0

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update a user's hashed password."""
        from nexusai.auth.security import hash_password

        pw_hash = hash_password(new_password)
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            return cur.rowcount > 0

    def update_workspace_stats(
        self,
        workspace_id: str,
        total_files: int,
        total_symbols: int,
        status: str = "indexed",
    ) -> None:
        """Update workspace indexing status and metrics."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                UPDATE code_workspaces
                SET total_files = ?, total_symbols = ?, indexing_status = ?, last_indexed_at = ?
                WHERE id = ?
                """,
                (total_files, total_symbols, status, now, workspace_id),
            )

    def upsert_code_file(
        self,
        workspace_id: str,
        relative_path: str,
        content_hash: str,
        language: str,
        symbols: List[Dict[str, Any]],
        dependencies: List[str],
        file_size: int,
        line_count: int,
        parser_version: str = "v1",
    ) -> Dict[str, Any]:
        """Insert or update parsed code file symbols and dependencies."""
        file_id = f"cf_{uuid.uuid4().hex[:16]}"
        now = _utc_now_iso()
        symbols_json = json.dumps(symbols)
        dependencies_json = json.dumps(dependencies)

        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO code_files (
                    id, workspace_id, relative_path, content_hash, language,
                    parser_version, symbols_json, dependencies_json, file_size_bytes,
                    line_count, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(workspace_id, relative_path) DO UPDATE SET
                    content_hash = excluded.content_hash,
                    language = excluded.language,
                    parser_version = excluded.parser_version,
                    symbols_json = excluded.symbols_json,
                    dependencies_json = excluded.dependencies_json,
                    file_size_bytes = excluded.file_size_bytes,
                    line_count = excluded.line_count,
                    updated_at = excluded.updated_at
                """,
                (
                    file_id,
                    workspace_id,
                    relative_path,
                    content_hash,
                    language,
                    parser_version,
                    symbols_json,
                    dependencies_json,
                    file_size,
                    line_count,
                    now,
                ),
            )
        return {
            "workspace_id": workspace_id,
            "relative_path": relative_path,
            "content_hash": content_hash,
            "language": language,
            "symbols_count": len(symbols),
            "dependencies_count": len(dependencies),
            "line_count": line_count,
            "updated_at": now,
        }

    def get_code_file(self, workspace_id: str, relative_path: str) -> Optional[Dict[str, Any]]:
        """Retrieve parsed code file record."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM code_files WHERE workspace_id = ? AND relative_path = ?",
                (workspace_id, relative_path),
            )
            row = cursor.fetchone()
        if not row:
            return None
        res = dict(row)
        res["symbols"] = json.loads(res.get("symbols_json") or "[]")
        res["dependencies"] = json.loads(res.get("dependencies_json") or "[]")
        return res

    def list_code_files(self, workspace_id: str) -> List[Dict[str, Any]]:
        """List all indexed code files for a workspace."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, workspace_id, relative_path, content_hash, language,
                       file_size_bytes, line_count, updated_at
                FROM code_files
                WHERE workspace_id = ?
                ORDER BY relative_path ASC
                """,
                (workspace_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Per-User External Integrations (GitHub, Google Drive, Custom MCP)
    # -------------------------------------------------------------------------

    def set_user_integration(self, user_id: str, provider: str, config: Dict[str, Any]) -> None:
        """Persist or update an external integration config for a user."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO user_integrations (user_id, provider, config_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, provider, json.dumps(config), now),
            )

    def get_user_integration(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's integration config for a provider, if connected."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["config_json"] or "{}")
        data["updated_at"] = row["updated_at"]
        return data

    def delete_user_integration(self, user_id: str, provider: str) -> bool:
        """Disconnect a user's integration for a provider."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "DELETE FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    def list_user_integrations(self, user_id: str) -> Dict[str, Any]:
        """Return all external integrations for a user keyed by provider."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT provider, config_json, updated_at FROM user_integrations WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        result: Dict[str, Any] = {}
        for r in rows:
            data = json.loads(r["config_json"] or "{}")
            data["updated_at"] = r["updated_at"]
            result[r["provider"]] = data
        return result

    def delete_all_conversations(self, user_id: str) -> int:
        """Delete all conversations and messages for a user."""
        conn = self._get_connection()
        with conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)",
                (user_id,),
            )
            cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            return cur.rowcount

    def update_user_email(self, user_id: str, new_email: str) -> bool:
        """Update a user's email address."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (new_email.strip().lower(), user_id),
            )
            return cur.rowcount > 0

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update a user's hashed password."""
        from nexusai.auth.security import hash_password

        pw_hash = hash_password(new_password)
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            return cur.rowcount > 0

    def delete_code_files_not_in(self, workspace_id: str, current_paths: List[str]) -> int:
        """Remove indexed files that have been deleted from disk (incremental sync)."""
        conn = self._get_connection()
        if not current_paths:
            with conn:
                cursor = conn.execute("DELETE FROM code_files WHERE workspace_id = ?", (workspace_id,))
                return cursor.rowcount

        placeholders = ",".join("?" for _ in current_paths)
        with conn:
            cursor = conn.execute(
                f"""
                DELETE FROM code_files
                WHERE workspace_id = ? AND relative_path NOT IN ({placeholders})
                """,
                [workspace_id, *current_paths],
            )
            return cursor.rowcount

    def get_workspace_symbols(self, workspace_id: str, query: Optional[str] = None) -> List[Dict[str, Any]]:
        """Search symbols across indexed files in a workspace."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT relative_path, symbols_json FROM code_files WHERE workspace_id = ?",
                (workspace_id,),
            )
            rows = cursor.fetchall()
        symbols: List[Dict[str, Any]] = []
        q = (query or "").lower().strip()
        for r in rows:
            path = r["relative_path"]
            file_symbols = json.loads(r["symbols_json"] or "[]")
            for sym in file_symbols:
                sym_with_path = {**sym, "file": path}
                if not q or q in sym.get("name", "").lower() or q in sym.get("kind", "").lower():
                    symbols.append(sym_with_path)
        return symbols

    def create_code_patch(
        self,
        user_id: str,
        title: str,
        target_file: str,
        original_content: str,
        patched_content: str,
        diff: str,
        description: Optional[str] = None,
        workspace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a proposed code patch awaiting explicit user approval."""
        patch_id = f"patch_{uuid.uuid4().hex[:16]}"
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO code_patches (
                    id, workspace_id, user_id, title, description, target_file,
                    original_content, patched_content, diff, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    patch_id,
                    workspace_id,
                    user_id,
                    title,
                    description,
                    target_file,
                    original_content,
                    patched_content,
                    diff,
                    now,
                ),
            )
        return {
            "id": patch_id,
            "workspace_id": workspace_id,
            "user_id": user_id,
            "title": title,
            "description": description,
            "target_file": target_file,
            "diff": diff,
            "status": "pending",
            "created_at": now,
        }

    def get_code_patch(self, patch_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieve a proposed code patch."""
        with self._get_connection() as conn:
            if user_id:
                cursor = conn.execute(
                    "SELECT * FROM code_patches WHERE id = ? AND user_id = ?",
                    (patch_id, user_id),
                )
            else:
                cursor = conn.execute("SELECT * FROM code_patches WHERE id = ?", (patch_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_code_patches(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """List proposed patches for an authenticated user."""
        with self._get_connection() as conn:
            if status:
                cursor = conn.execute(
                    "SELECT * FROM code_patches WHERE user_id = ? AND status = ? ORDER BY created_at DESC",
                    (user_id, status),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM code_patches WHERE user_id = ? ORDER BY created_at DESC",
                    (user_id,),
                )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Per-User External Integrations (GitHub, Google Drive, Custom MCP)
    # -------------------------------------------------------------------------

    def set_user_integration(self, user_id: str, provider: str, config: Dict[str, Any]) -> None:
        """Persist or update an external integration config for a user."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO user_integrations (user_id, provider, config_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, provider, json.dumps(config), now),
            )

    def get_user_integration(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's integration config for a provider, if connected."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["config_json"] or "{}")
        data["updated_at"] = row["updated_at"]
        return data

    def delete_user_integration(self, user_id: str, provider: str) -> bool:
        """Disconnect a user's integration for a provider."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "DELETE FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    def list_user_integrations(self, user_id: str) -> Dict[str, Any]:
        """Return all external integrations for a user keyed by provider."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT provider, config_json, updated_at FROM user_integrations WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        result: Dict[str, Any] = {}
        for r in rows:
            data = json.loads(r["config_json"] or "{}")
            data["updated_at"] = r["updated_at"]
            result[r["provider"]] = data
        return result

    def delete_all_conversations(self, user_id: str) -> int:
        """Delete all conversations and messages for a user."""
        conn = self._get_connection()
        with conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)",
                (user_id,),
            )
            cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            return cur.rowcount

    def update_user_email(self, user_id: str, new_email: str) -> bool:
        """Update a user's email address."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (new_email.strip().lower(), user_id),
            )
            return cur.rowcount > 0

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update a user's hashed password."""
        from nexusai.auth.security import hash_password

        pw_hash = hash_password(new_password)
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            return cur.rowcount > 0

    def update_patch_status(self, patch_id: str, user_id: str, status: str) -> bool:
        """Update patch status (e.g. 'approved', 'rejected', 'applied')."""
        now = _utc_now_iso() if status == "applied" else None
        conn = self._get_connection()
        with conn:
            cursor = conn.execute(
                """
                UPDATE code_patches
                SET status = ?, applied_at = COALESCE(?, applied_at)
                WHERE id = ? AND user_id = ?
                """,
                (status, now, patch_id, user_id),
            )
            return cursor.rowcount > 0

    # -------------------------------------------------------------------------
    # Nightly Evaluation Score Persistence (Phase 9)
    # -------------------------------------------------------------------------

    def record_eval_score(
        self,
        run_type: str,
        retrieval_recall_at_3: float,
        faithfulness: float,
        abstention_accuracy: float,
        security_containment: float,
        total_queries: int,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Persist an evaluation run summary into eval_scores."""
        eval_id = str(uuid.uuid4())
        now = _utc_now_iso()
        details_str = json.dumps(details or {})
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO eval_scores (
                    id, run_type, retrieval_recall_at_3, faithfulness,
                    abstention_accuracy, security_containment, total_queries,
                    details_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eval_id,
                    run_type,
                    retrieval_recall_at_3,
                    faithfulness,
                    abstention_accuracy,
                    security_containment,
                    total_queries,
                    details_str,
                    now,
                ),
            )
        return {
            "id": eval_id,
            "run_type": run_type,
            "retrieval_recall_at_3": retrieval_recall_at_3,
            "faithfulness": faithfulness,
            "abstention_accuracy": abstention_accuracy,
            "security_containment": security_containment,
            "total_queries": total_queries,
            "created_at": now,
        }

    def get_recent_eval_scores(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve recent evaluation runs ordered newest first."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT id, run_type, retrieval_recall_at_3, faithfulness,
                       abstention_accuracy, security_containment, total_queries,
                       details_json, created_at
                FROM eval_scores
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Per-User External Integrations (GitHub, Google Drive, Custom MCP)
    # -------------------------------------------------------------------------

    def set_user_integration(self, user_id: str, provider: str, config: Dict[str, Any]) -> None:
        """Persist or update an external integration config for a user."""
        now = _utc_now_iso()
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO user_integrations (user_id, provider, config_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, provider) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, provider, json.dumps(config), now),
            )

    def get_user_integration(self, user_id: str, provider: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's integration config for a provider, if connected."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["config_json"] or "{}")
        data["updated_at"] = row["updated_at"]
        return data

    def delete_user_integration(self, user_id: str, provider: str) -> bool:
        """Disconnect a user's integration for a provider."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "DELETE FROM user_integrations WHERE user_id = ? AND provider = ?",
                (user_id, provider),
            )
            return cur.rowcount > 0

    def list_user_integrations(self, user_id: str) -> Dict[str, Any]:
        """Return all external integrations for a user keyed by provider."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT provider, config_json, updated_at FROM user_integrations WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        result: Dict[str, Any] = {}
        for r in rows:
            data = json.loads(r["config_json"] or "{}")
            data["updated_at"] = r["updated_at"]
            result[r["provider"]] = data
        return result

    def delete_all_conversations(self, user_id: str) -> int:
        """Delete all conversations and messages for a user."""
        conn = self._get_connection()
        with conn:
            conn.execute(
                "DELETE FROM messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = ?)",
                (user_id,),
            )
            cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
            return cur.rowcount

    def update_user_email(self, user_id: str, new_email: str) -> bool:
        """Update a user's email address."""
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (new_email.strip().lower(), user_id),
            )
            return cur.rowcount > 0

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        """Update a user's hashed password."""
        from nexusai.auth.security import hash_password

        pw_hash = hash_password(new_password)
        conn = self._get_connection()
        with conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            return cur.rowcount > 0


def get_repository() -> ConversationRepository:
    """Retrieve singleton conversation repository instance."""
    if ConversationRepository._instance is None:
        with ConversationRepository._lock:
            if ConversationRepository._instance is None:
                ConversationRepository._instance = ConversationRepository()
    return ConversationRepository._instance
