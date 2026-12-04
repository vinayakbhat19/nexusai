"""Align Alembic schema columns with ConversationRepository CRUD queries.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_cols(table_name: str) -> set[str]:
    bind = op.get_bind()
    return {col["name"] for col in sa.inspect(bind).get_columns(table_name)}


def upgrade() -> None:
    # 1. documents: make updated_at optional when repository inserts without it
    doc_cols = _existing_cols("documents")
    if "updated_at" in doc_cols:
        with op.batch_alter_table("documents") as batch_op:
            batch_op.alter_column("updated_at", existing_type=sa.String(), nullable=True, server_default="")

    # 2. user_documents: add display_filename & uploaded_at and relax unused legacy columns
    ud_cols = _existing_cols("user_documents")
    with op.batch_alter_table("user_documents") as batch_op:
        if "display_filename" not in ud_cols:
            batch_op.add_column(sa.Column("display_filename", sa.String(), nullable=False, server_default=""))
        if "uploaded_at" not in ud_cols:
            batch_op.add_column(sa.Column("uploaded_at", sa.String(), nullable=False, server_default=""))
        for legacy_col in ("original_filename", "display_name", "created_at", "updated_at"):
            if legacy_col in ud_cols:
                batch_op.alter_column(legacy_col, existing_type=sa.String(), nullable=True, server_default="")

    # 3. conversations: add is_archived
    conv_cols = _existing_cols("conversations")
    if "is_archived" not in conv_cols:
        with op.batch_alter_table("conversations") as batch_op:
            batch_op.add_column(sa.Column("is_archived", sa.Integer(), nullable=True, server_default="0"))

    # 4. messages: add attachments_json
    msg_cols = _existing_cols("messages")
    if "attachments_json" not in msg_cols:
        with op.batch_alter_table("messages") as batch_op:
            batch_op.add_column(sa.Column("attachments_json", sa.Text(), nullable=True, server_default="[]"))

    # 5. code_patches: align columns & status index
    cp_cols = _existing_cols("code_patches")
    with op.batch_alter_table("code_patches") as batch_op:
        if "target_file" not in cp_cols:
            batch_op.add_column(sa.Column("target_file", sa.String(), nullable=False, server_default=""))
        if "original_content" not in cp_cols:
            batch_op.add_column(sa.Column("original_content", sa.Text(), nullable=False, server_default=""))
        if "patched_content" not in cp_cols:
            batch_op.add_column(sa.Column("patched_content", sa.Text(), nullable=False, server_default=""))
        if "diff" not in cp_cols:
            batch_op.add_column(sa.Column("diff", sa.Text(), nullable=False, server_default=""))
        if "status" not in cp_cols:
            batch_op.add_column(sa.Column("status", sa.String(), nullable=False, server_default="pending"))
        for legacy_col in ("original_code", "modified_code", "patch_diff"):
            if legacy_col in cp_cols:
                batch_op.alter_column(legacy_col, existing_type=sa.Text(), nullable=True, server_default="")


def downgrade() -> None:
    pass
