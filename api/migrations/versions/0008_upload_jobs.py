"""background extract jobs and per-page chapter grouping

Revision ID: 0008_upload_jobs
Revises: 0007_textbook_source
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008_upload_jobs"
down_revision: Union[str, Sequence[str], None] = "0007_textbook_source"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "upload_jobs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("upload_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("stage", sa.String(length=40), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("upload_jobs", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_upload_jobs_user_id"), ["user_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_upload_jobs_upload_id"), ["upload_id"], unique=False
        )
    op.add_column(
        "material_images", sa.Column("chapter_key", sa.String(length=64), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("material_images", "chapter_key")
    with op.batch_alter_table("upload_jobs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_upload_jobs_upload_id"))
        batch_op.drop_index(batch_op.f("ix_upload_jobs_user_id"))
    op.drop_table("upload_jobs")
