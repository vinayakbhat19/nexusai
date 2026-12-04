"""Unit tests for Alembic database migrations."""

from pathlib import Path
import pytest


def test_alembic_upgrade_to_head(tmp_path):
    """Test Alembic can apply all migrations from base to head on a fresh database."""
    from alembic import command
    from alembic.config import Config

    db_file = tmp_path / "migration_test.db"
    ini_path = Path(__file__).resolve().parent.parent / "alembic.ini"

    assert ini_path.exists(), f"Expected alembic.ini to exist at {ini_path}"

    alembic_cfg = Config(str(ini_path))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")

    command.upgrade(alembic_cfg, "head")


def test_alembic_schema_matches_repository_operations(tmp_path):
    """Test Alembic-migrated DB supports repository CRUD for documents, messages, and patches."""
    from alembic import command
    from alembic.config import Config
    from nexusai.db.repository import ConversationRepository

    db_file = tmp_path / "repo_compat.db"
    ini_path = Path(__file__).resolve().parent.parent / "alembic.ini"
    alembic_cfg = Config(str(ini_path))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(alembic_cfg, "head")

    repo = ConversationRepository(db_path=db_file)
    user = repo.create_user(email="migr@example.com", password="Password123!", name="Migr User")
    doc = repo.create_document(
        content_hash="abc123hash",
        storage_path="/tmp/test.txt",
        file_size_bytes=12,
        file_extension=".txt",
        total_documents_parsed=1,
        total_chunks=1,
        chunk_size=500,
        chunk_overlap=50,
        embedding_model="mock",
    )
    repo.associate_user_document(user["id"], doc["id"], "test.txt")
    conv = repo.create_conversation(title="Test", user_id=user["id"])
    repo.add_message(conv["id"], role="user", content="hi", attachments=[{"filename": "test.txt"}])
    patch = repo.create_code_patch(
        user_id=user["id"],
        title="Fix",
        target_file="app.py",
        original_content="x=1",
        patched_content="x=2",
        diff="-x=1\n+x=2",
    )
    assert patch["status"] == "pending"
