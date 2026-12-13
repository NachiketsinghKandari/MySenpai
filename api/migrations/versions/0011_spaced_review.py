"""spaced review schedule, session kind, and per-session question position

Revision ID: 0011_spaced_review
Revises: 0009_chapter_submissions
Create Date: 2026-12-13

Renumbered from 0009 at the Dec 2026 rebase: main already applied its own
0009 (chapter submissions), so the spaced-review chain stacks after it
(0008 -> 0009_chapter_submissions -> 0011_spaced_review -> 0012).

Ships dark at introduction: the schedule table and the additive session
columns land here, but no review session can be created yet, so
`learning_sessions.chapter_id` stays NOT NULL for now (0012 relaxes it).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0011_spaced_review"
down_revision: Union[str, Sequence[str], None] = "0009_chapter_submissions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _backfill_positions() -> None:
    """0-based position per session, ordered by the question's number."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT question_progress.id AS progress_id, "
            "question_progress.session_id AS session_id "
            "FROM question_progress "
            "JOIN questions ON questions.id = question_progress.question_id "
            "ORDER BY question_progress.session_id, questions.number, "
            "question_progress.id"
        )
    ).fetchall()
    counters: dict[str, int] = {}
    for progress_id, session_id in rows:
        position = counters.get(session_id, 0)
        counters[session_id] = position + 1
        bind.execute(
            sa.text(
                "UPDATE question_progress SET position = :position "
                "WHERE id = :progress_id"
            ),
            {"position": position, "progress_id": progress_id},
        )


def upgrade() -> None:
    op.create_table(
        "question_review_states",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("student_id", sa.String(length=64), nullable=False),
        sa.Column("question_id", sa.String(length=64), nullable=False),
        sa.Column("next_due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False),
        sa.Column("repetitions", sa.Integer(), nullable=False),
        sa.Column("lapses", sa.Integer(), nullable=False),
        sa.Column("last_practised_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_clean_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_outcome", sa.String(length=20), nullable=False),
        sa.Column("last_session_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"],),
        sa.ForeignKeyConstraint(["last_session_id"], ["learning_sessions.id"],),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"],),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id", "question_id", name="uq_review_state_student_question"
        ),
    )
    with op.batch_alter_table("question_review_states", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_question_review_states_student_id"),
            ["student_id"], unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_question_review_states_question_id"),
            ["question_id"], unique=False,
        )
        batch_op.create_index(
            "ix_question_review_states_student_next_due",
            ["student_id", "next_due_at"], unique=False,
        )
    op.add_column(
        "learning_sessions",
        sa.Column("kind", sa.String(length=20), nullable=False, server_default="chapter"),
    )
    op.add_column(
        "learning_sessions",
        sa.Column("review_scope", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "learning_sessions",
        sa.Column("review_scope_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "learning_sessions",
        sa.Column("review_minutes", sa.Integer(), nullable=True),
    )
    op.add_column(
        "question_progress",
        sa.Column("position", sa.Integer(), nullable=True),
    )
    _backfill_positions()


def downgrade() -> None:
    op.drop_column("question_progress", "position")
    op.drop_column("learning_sessions", "review_minutes")
    op.drop_column("learning_sessions", "review_scope_id")
    op.drop_column("learning_sessions", "review_scope")
    op.drop_column("learning_sessions", "kind")
    with op.batch_alter_table("question_review_states", schema=None) as batch_op:
        batch_op.drop_index("ix_question_review_states_student_next_due")
        batch_op.drop_index(batch_op.f("ix_question_review_states_question_id"))
        batch_op.drop_index(batch_op.f("ix_question_review_states_student_id"))
    op.drop_table("question_review_states")
