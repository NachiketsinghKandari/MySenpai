"""one activity row per user per local day, for the weekly streak

Revision ID: 0014_activity_days
Revises: 0013_question_section
Create Date: 2026-12-13

The streak is computed from these rows (tutor/pedagogy/streak.py); the
legacy ``users.streak`` column is no longer read. Backfill is the distinct
(local day of ``completed_at``) per student over already-completed
sessions, so an existing student's streak survives the switch. Stored
timestamps are UTC (naive ones are read as UTC) and rendered into the
configured app timezone before the date is taken. The zone is the same
resolved ``Settings.app_timezone`` the app itself uses (process env, then
``api/.env``, then the default), so backfilled days and newly recorded
days can never disagree near midnight.
"""
from datetime import UTC, datetime
from typing import Sequence, Union
from zoneinfo import ZoneInfo

from alembic import op
import sqlalchemy as sa


revision: str = "0014_activity_days"
down_revision: Union[str, Sequence[str], None] = "0013_question_section"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _zone() -> ZoneInfo:
    from app.settings import get_settings

    return ZoneInfo(get_settings().app_timezone)


def _local_date(completed_at, zone: ZoneInfo):
    if isinstance(completed_at, str):
        text = completed_at.strip().removesuffix("Z") + (
            "+00:00" if completed_at.strip().endswith("Z") else ""
        )
        completed_at = datetime.fromisoformat(text)
    if completed_at.tzinfo is None:
        completed_at = completed_at.replace(tzinfo=UTC)
    return completed_at.astimezone(zone).date()


def upgrade() -> None:
    op.create_table(
        "activity_days",
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],),
        sa.PrimaryKeyConstraint("user_id", "local_date"),
    )
    bind = op.get_bind()
    zone = _zone()
    rows = bind.execute(
        sa.text(
            "SELECT student_id, completed_at FROM learning_sessions "
            "WHERE status = 'completed' AND completed_at IS NOT NULL"
        )
    ).fetchall()
    seen: set[tuple[str, str]] = set()
    for student_id, completed_at in rows:
        if not student_id or completed_at is None:
            continue
        local_day = _local_date(completed_at, zone).isoformat()
        key = (str(student_id), local_day)
        if key in seen:
            continue
        seen.add(key)
        bind.execute(
            sa.text(
                "INSERT OR IGNORE INTO activity_days (user_id, local_date) "
                "VALUES (:user_id, :local_date)"
            ),
            {"user_id": key[0], "local_date": local_day},
        )


def downgrade() -> None:
    op.drop_table("activity_days")
