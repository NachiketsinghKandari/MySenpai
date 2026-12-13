"""make learning_sessions.chapter_id nullable for review sessions

Revision ID: 0010_review_chapter_nullable
Revises: 0009_spaced_review
Create Date: 2026-12-13

A review session snapshots questions from many chapters, so it has no single
chapter (0009 added the kind/scope columns but kept the column NOT NULL).
Relaxing the column is a batch recreate on SQLite/Turso, the same pattern
0009 uses for its index changes here.

Downgrade restores NOT NULL, which a review session (chapter_id IS NULL)
cannot satisfy. Review sessions cannot exist in the 0009 schema, so the
downgrade removes them and their dependent rows before tightening the
column; chapter sessions are untouched.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_review_chapter_nullable"
down_revision: str | Sequence[str] | None = "0009_spaced_review"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_REVIEW_SESSIONS = "id IN (SELECT id FROM learning_sessions WHERE chapter_id IS NULL)"


def _delete_review_sessions() -> None:
    # Dependents first so the delete holds with foreign keys enforced.
    for table, column in (
        ("question_review_states", "last_session_id"),
        ("question_progress", "session_id"),
        ("turns", "session_id"),
        ("session_audio", "session_id"),
        ("session_artifacts", "session_id"),
        ("observations", "session_id"),
    ):
        op.execute(
            sa.text(
                f"DELETE FROM {table} WHERE {column} IN "
                f"(SELECT id FROM learning_sessions WHERE chapter_id IS NULL)"
            )
        )
    op.execute(
        sa.text("DELETE FROM learning_sessions WHERE chapter_id IS NULL")
    )


def upgrade() -> None:
    with op.batch_alter_table("learning_sessions", schema=None) as batch_op:
        batch_op.alter_column(
            "chapter_id", existing_type=sa.String(length=64), nullable=True
        )


def downgrade() -> None:
    _delete_review_sessions()
    with op.batch_alter_table("learning_sessions", schema=None) as batch_op:
        batch_op.alter_column(
            "chapter_id", existing_type=sa.String(length=64), nullable=False
        )
