"""Unit tests for database connection pooling and PostgreSQL / SQLite abstraction."""

import uuid
import pytest

from nexusai.db.connection import get_db_pool, DatabasePool
from nexusai.db.repository import ConversationRepository


def test_database_pool_connection_abstraction(tmp_path):
    """Test connection pool provides uniform execution, transaction, and dict row access."""
    db_file = tmp_path / "test_pool.db"
    pool = DatabasePool(database_url=f"sqlite:///{db_file}")

    with pool.connection() as conn:
        conn.execute("""
            CREATE TABLE test_items (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                val INTEGER NOT NULL
            )
        """)
        conn.execute(
            "INSERT INTO test_items (id, name, val) VALUES (%s, %s, %s)",
            ("item-1", "First Item", 42),
        )

    with pool.connection() as conn:
        row = conn.fetchone("SELECT id, name, val FROM test_items WHERE id = %s", ("item-1",))
        assert row is not None
        assert row["id"] == "item-1"
        assert row["name"] == "First Item"
        assert row["val"] == 42


def test_database_pool_user_lifecycle(tmp_path):
    """Test repository user operations using the connection pool."""
    db_file = tmp_path / "test_repo.db"
    repo = ConversationRepository(db_path=db_file)

    email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    user = repo.create_user(email=email, password="password123", name="Test User", role="user")

    assert user["id"] is not None
    assert user["email"] == email
    assert user["name"] == "Test User"
    assert user["role"] == "user"

    fetched = repo.get_user_by_email(email)
    assert fetched is not None
    assert fetched["id"] == user["id"]


def test_repository_uses_postgres_compatible_sql():
    from pathlib import Path

    repo_src = (
        Path(__file__).resolve().parent.parent / "src" / "nexusai" / "db" / "repository.py"
    ).read_text(encoding="utf-8")
    assert "rowid" not in repo_src.lower()


def test_wrapped_connection_releases_to_pool_on_exit_and_guest_doc_assoc(tmp_path):
    from nexusai.db.connection import WrappedConnection

    class DummyRawConn:
        def commit(self) -> None:
            pass

        def rollback(self) -> None:
            pass

    class BoundedDummyPool:
        def __init__(self, max_size: int = 2) -> None:
            self.available = [DummyRawConn() for _ in range(max_size)]

        def getconn(self):
            if not self.available:
                raise RuntimeError("Pool exhausted!")
            return self.available.pop()

        def putconn(self, conn) -> None:
            self.available.append(conn)

    pool = BoundedDummyPool(max_size=2)
    for _ in range(10):
        with WrappedConnection(pool.getconn(), is_sqlite=False, pool=pool):
            pass
    assert len(pool.available) == 2

    # Verify guest document association auto-creates default_user so FK constraint succeeds
    repo = ConversationRepository(db_path=tmp_path / "guest_doc.db")
    doc = repo.create_document(
        content_hash="guestdoc123",
        storage_path="/tmp/guest.txt",
        file_size_bytes=10,
        file_extension=".txt",
        total_documents_parsed=1,
        total_chunks=1,
        chunk_size=500,
        chunk_overlap=50,
        embedding_model="mock",
    )
    assoc = repo.associate_user_document("default_user", doc["id"], "guest.txt")
    assert assoc["user_id"] == "default_user"
    assert repo.get_user_by_id("default_user") is not None
