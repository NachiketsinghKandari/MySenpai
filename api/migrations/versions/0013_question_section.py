"""record which chapter section each question belongs to

Revision ID: 0013_question_section
Revises: 0012_review_chapter_nullable
Create Date: 2026-12-13

Sections (questions, recitation units, curveball, speech) share Question.kind
values, so per-section replace needs its own provenance column. This column
was first drafted as 0010 between 0009 and 0011, but databases already
applied through 0012 would have skipped it, so it lands here, after the
existing head, on every database. Legacy rows are backfilled from kind (and
the "Recite " prompt prefix units carry); rows the app still creates
without a section (seed data) derive the same way at read time.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0013_question_section"
down_revision: Union[str, Sequence[str], None] = "0012_review_chapter_nullable"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "questions",
        sa.Column("section", sa.String(length=20), nullable=False, server_default=""),
    )
    op.execute(
        "UPDATE questions SET section = 'speech' WHERE kind = 'speech'"
    )
    op.execute(
        "UPDATE questions SET section = 'units' "
        "WHERE kind = 'recite' AND prompt LIKE 'Recite %'"
    )
    op.execute(
        "UPDATE questions SET section = 'curveball' "
        "WHERE kind = 'recite' AND section = ''"
    )
    op.execute("UPDATE questions SET section = 'questions' WHERE section = ''")


def downgrade() -> None:
    op.drop_column("questions", "section")
