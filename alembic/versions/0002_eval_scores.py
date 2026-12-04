"""Add eval_scores table for Phase 9 nightly evaluation regression tracking.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "eval_scores",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("run_type", sa.String(), nullable=False, server_default="nightly"),
        sa.Column("retrieval_recall_at_3", sa.Float(), nullable=False),
        sa.Column("faithfulness", sa.Float(), nullable=False),
        sa.Column("abstention_accuracy", sa.Float(), nullable=False),
        sa.Column("security_containment", sa.Float(), nullable=False),
        sa.Column("total_queries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("details_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.String(), nullable=False),
    )
    op.create_index("idx_eval_scores_created", "eval_scores", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_eval_scores_created", table_name="eval_scores")
    op.drop_table("eval_scores")
