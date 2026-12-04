"""Initial canonical database schema for NexusAI platform.

Revision ID: 0001
Revises: None
Create Date: 2026-11-28
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Users
    op.create_table(
        "users",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("email", sa.String(), unique=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False, server_default="user"),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )
    op.create_index("idx_users_email", "users", ["email"])

    # Revoked Tokens
    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("revoked_at", sa.String(), nullable=False),
    )

    # Documents
    op.create_table(
        "documents",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("content_hash", sa.String(), unique=True, nullable=False),
        sa.Column("storage_path", sa.String(), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_extension", sa.String(), nullable=False),
        sa.Column("total_documents_parsed", sa.Integer(), nullable=False),
        sa.Column("total_chunks", sa.Integer(), nullable=False),
        sa.Column("extractor_version", sa.String(), nullable=False, server_default="v1"),
        sa.Column("chunk_size", sa.Integer(), nullable=False),
        sa.Column("chunk_overlap", sa.Integer(), nullable=False),
        sa.Column("embedding_model", sa.String(), nullable=False),
        sa.Column("indexed_status", sa.String(), nullable=False, server_default="indexed"),
        sa.Column("error_message", sa.String(), nullable=True),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )
    op.create_index("idx_documents_hash", "documents", ["content_hash"])

    # User Documents
    op.create_table(
        "user_documents",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_id", sa.String(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(), nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.UniqueConstraint("user_id", "document_id", name="uq_user_document"),
    )
    op.create_index("idx_user_documents_user", "user_documents", ["user_id"])
    op.create_index("idx_user_documents_doc", "user_documents", ["document_id"])

    # Document Chunks
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("document_id", sa.String(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("metadata_json", sa.Text(), server_default="{}"),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_doc_chunk_idx"),
    )
    op.create_index("idx_chunks_doc_id", "document_chunks", ["document_id"])

    # Conversations
    op.create_table(
        "conversations",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, server_default="default_user"),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )
    op.create_index("idx_conversations_user", "conversations", ["user_id"])

    # Messages
    op.create_table(
        "messages",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("conversation_id", sa.String(), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("model", sa.String(), nullable=True),
        sa.Column("citations_json", sa.Text(), server_default="[]"),
        sa.Column("verification_json", sa.Text(), server_default="{}"),
        sa.Column("metadata_json", sa.Text(), server_default="{}"),
        sa.Column("created_at", sa.String(), nullable=False),
    )
    op.create_index("idx_messages_conv_created", "messages", ["conversation_id", "created_at"])

    # Response Cache
    op.create_table(
        "response_cache",
        sa.Column("cache_key", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), nullable=False, server_default=""),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("citations_json", sa.Text(), server_default="[]"),
        sa.Column("verification_json", sa.Text(), server_default="{}"),
        sa.Column("metadata_json", sa.Text(), server_default="{}"),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("expires_at", sa.String(), nullable=False),
    )
    op.create_index("idx_cache_user", "response_cache", ["user_id"])

    # Telemetry
    op.create_table(
        "telemetry_logs",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), nullable=True),
        sa.Column("conversation_id", sa.String(), nullable=True),
        sa.Column("request_type", sa.String(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("cache_hit", sa.Integer(), server_default="0"),
        sa.Column("ttft_ms", sa.Float(), server_default="0.0"),
        sa.Column("total_latency_ms", sa.Float(), server_default="0.0"),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.String(), nullable=False),
    )

    # Developer API Keys
    op.create_table(
        "api_keys",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("key_hash", sa.String(), unique=True, nullable=False),
        sa.Column("prefix", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("last_used_at", sa.String(), nullable=True),
        sa.Column("revoked_at", sa.String(), nullable=True),
    )
    op.create_index("idx_api_keys_hash", "api_keys", ["key_hash"])
    op.create_index("idx_api_keys_user", "api_keys", ["user_id"])

    # Daily Token Usage
    op.create_table(
        "daily_token_usage",
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.String(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), server_default="0"),
        sa.Column("total_tokens", sa.Integer(), server_default="0"),
        sa.Column("request_count", sa.Integer(), server_default="0"),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "date"),
    )

    # Code Intelligence
    op.create_table(
        "code_workspaces",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("root_path", sa.String(), nullable=False),
        sa.Column("total_files", sa.Integer(), server_default="0"),
        sa.Column("total_symbols", sa.Integer(), server_default="0"),
        sa.Column("indexing_status", sa.String(), server_default="pending"),
        sa.Column("last_indexed_at", sa.String(), nullable=True),
        sa.Column("created_at", sa.String(), nullable=False),
    )
    op.create_index("idx_code_workspaces_user", "code_workspaces", ["user_id"])

    op.create_table(
        "code_files",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("workspace_id", sa.String(), sa.ForeignKey("code_workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relative_path", sa.String(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("parser_version", sa.String(), server_default="v1"),
        sa.Column("symbols_json", sa.Text(), server_default="[]"),
        sa.Column("dependencies_json", sa.Text(), server_default="[]"),
        sa.Column("file_size_bytes", sa.Integer(), server_default="0"),
        sa.Column("line_count", sa.Integer(), server_default="0"),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.UniqueConstraint("workspace_id", "relative_path", name="uq_ws_relpath"),
    )
    op.create_index("idx_code_files_ws", "code_files", ["workspace_id"])
    op.create_index("idx_code_files_hash", "code_files", ["content_hash"])

    op.create_table(
        "code_patches",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("workspace_id", sa.String(), nullable=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("original_code", sa.Text(), nullable=False),
        sa.Column("modified_code", sa.Text(), nullable=False),
        sa.Column("patch_diff", sa.Text(), nullable=False),
        sa.Column("files_affected_json", sa.Text(), server_default="[]"),
        sa.Column("applied_status", sa.String(), server_default="pending"),
        sa.Column("applied_at", sa.String(), nullable=True),
        sa.Column("created_at", sa.String(), nullable=False),
    )
    op.create_index("idx_code_patches_user", "code_patches", ["user_id"])


def downgrade() -> None:
    op.drop_table("code_patches")
    op.drop_table("code_files")
    op.drop_table("code_workspaces")
    op.drop_table("daily_token_usage")
    op.drop_table("api_keys")
    op.drop_table("telemetry_logs")
    op.drop_table("response_cache")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("document_chunks")
    op.drop_table("user_documents")
    op.drop_table("documents")
    op.drop_table("revoked_tokens")
    op.drop_table("users")
