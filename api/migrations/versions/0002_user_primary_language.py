"""add user primary language

Revision ID: 0002_user_primary_language
Revises: 0001_baseline
Create Date: 2026-12-12

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_user_primary_language"
down_revision: Union[str, Sequence[str], None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("primary_language", sa.String(length=20), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "primary_language")
