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

Foreign keys: batch mode rebuilds learning_sessions create-copy-drop-
rename, and the DROP fails with PRAGMA foreign_keys=ON while
question_progress / turns / question_review_states (and the audio,
artifact, and observation tables) reference populated sessions. The
toggle therefore lives in migrations/env.py, outside Alembic's
transaction, where SQLite honours it; toggling from inside a migration
is a no-op once a transaction has begun, and re-enabling in-transaction
would leave the pooled connection unenforced. This migration verifies
the rebuild with PRAGMA foreign_key_check over learning_sessions and
its dependents before returning. The env toggle is local-SQLite only:
on Turso/libsql the server owns enforcement and cannot be toggled
mid-transaction this way, so a populated Turso rebuild remains the
limitation migration 0004 already documents for batch drops.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_review_chapter_nullable"
down_revision: str | Sequence[str] | None = "0009_spaced_review"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_REVIEW_SESSIONS = "id IN (SELECT id FROM learning_sessions WHERE chapter_id IS NULL)"

# learning_sessions plus every table whose foreign keys reference it.
_FK_CHECKED_TABLES = (
    "learning_sessions",
    "question_progress",
    "turns",
    "question_review_states",
    "session_audio",
    "session_artifacts",
    "observations",
)


def _assert_foreign_keys_intact() -> None:
    """Fail the migration if the batch rebuild orphaned any session row.

    Runs while enforcement is toggled off by migrations/env.py; the check
    reports violations regardless of the enforcement setting. Local SQLite
    only, matching the env toggle -- see the module docstring.
    """
    bind = op.get_bind()
    if bind.dialect.name != "sqlite" or "turso" in bind.engine.url.drivername:
        return
    violations = []
    for table in _FK_CHECKED_TABLES:
        violations.extend(
            bind.execute(sa.text(f"PRAGMA foreign_key_check({table})")).fetchall()
        )
    if violations:
        raise RuntimeError(
            f"foreign_key_check failed after rebuilding learning_sessions: {violations}"
        )


def _drop_stale_batch_tmp() -> None:
    """Clear a batch-rebuild leftover from an interrupted earlier attempt.

    Alembic's sqlite batch mode copies to `_alembic_tmp_<table>` before the
    rename; a crash mid-rebuild (as the pre-fix 0010 produced) leaves that
    table behind and every retry then fails creating it. Dropping the stale
    copy is safe: the rebuild is restartable and the copy is never read.
    """
    bind = op.get_bind()
    if bind.dialect.name != "sqlite" or "turso" in bind.engine.url.drivername:
        return
    op.execute("DROP TABLE IF EXISTS _alembic_tmp_learning_sessions")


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
    _drop_stale_batch_tmp()
    with op.batch_alter_table("learning_sessions", schema=None) as batch_op:
        batch_op.alter_column(
            "chapter_id", existing_type=sa.String(length=64), nullable=True
        )
    _assert_foreign_keys_intact()


def downgrade() -> None:
    _drop_stale_batch_tmp()
    _delete_review_sessions()
    with op.batch_alter_table("learning_sessions", schema=None) as batch_op:
        batch_op.alter_column(
            "chapter_id", existing_type=sa.String(length=64), nullable=False
        )
    _assert_foreign_keys_intact()
