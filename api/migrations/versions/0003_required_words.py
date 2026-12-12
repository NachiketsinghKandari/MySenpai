"""add question required_words

Revision ID: 0003_required_words
Revises: 0002_user_primary_language
Create Date: 2026-12-12

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_required_words"
down_revision: Union[str, Sequence[str], None] = "0002_user_primary_language"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "questions",
        sa.Column("required_words", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("questions", "required_words")
