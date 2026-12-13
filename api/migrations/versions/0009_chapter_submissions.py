"""student chapter submissions awaiting teacher review

Revision ID: 0009_chapter_submissions
Revises: 0008_upload_jobs
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_chapter_submissions"
down_revision: Union[str, Sequence[str], None] = "0008_upload_jobs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chapter_submissions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("chapter_id", sa.String(length=64), nullable=False),
        sa.Column("student_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"],),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"],),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("chapter_submissions", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_chapter_submissions_chapter_id"), ["chapter_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_chapter_submissions_student_id"), ["student_id"], unique=False
        )


def downgrade() -> None:
    op.drop_table("chapter_submissions")
