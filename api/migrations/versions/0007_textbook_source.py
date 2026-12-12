"""store the textbook source of truth, glossary, and per-page segregation

Revision ID: 0007_textbook_source
Revises: 0006_prompt_en
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_textbook_source"
down_revision: Union[str, Sequence[str], None] = "0006_prompt_en"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("chapters", sa.Column("textbook_text", sa.Text(), nullable=True))
    op.add_column(
        "chapters", sa.Column("content_kind", sa.String(length=20), nullable=True)
    )
    op.add_column(
        "chapters",
        sa.Column("glossary", sa.JSON(), nullable=True, server_default="[]"),
    )
    op.add_column("material_images", sa.Column("page_index", sa.Integer(), nullable=True, server_default="0"))
    op.add_column("material_images", sa.Column("transcript", sa.Text(), nullable=True))
    op.add_column(
        "material_images",
        sa.Column("page_kind", sa.String(length=20), nullable=True, server_default="unknown"),
    )
    op.add_column(
        "material_images",
        sa.Column("discarded", sa.Boolean(), nullable=True, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("material_images", "discarded")
    op.drop_column("material_images", "page_kind")
    op.drop_column("material_images", "transcript")
    op.drop_column("material_images", "page_index")
    op.drop_column("chapters", "glossary")
    op.drop_column("chapters", "content_kind")
    op.drop_column("chapters", "textbook_text")
