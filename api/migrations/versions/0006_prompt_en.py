"""preserve the English prompt across language switches

Revision ID: 0006_prompt_en
Revises: 0005_question_edits
Create Date: 2026-12-13

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_prompt_en"
down_revision: Union[str, Sequence[str], None] = "0005_question_edits"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("prompt_en", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("questions", "prompt_en")
