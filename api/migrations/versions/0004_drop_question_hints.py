"""drop question hints

Revision ID: 0004_drop_question_hints
Revises: 0003_required_words
Create Date: 2026-12-12

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_drop_question_hints"
down_revision: Union[str, Sequence[str], None] = "0003_required_words"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Plain DROP COLUMN, not a batch rebuild: questions is referenced by
    # child foreign keys, and rebuilding it (create-copy-drop) fails on the
    # Turso dialect when the old table is dropped. Native DROP COLUMN
    # (SQLite >= 3.35 / libsql) needs no rebuild.
    op.drop_column("questions", "hint")
    op.drop_column("questions", "hint_hi")
    op.drop_column("questions", "hint_hinglish")
    op.drop_column("questions", "hint_mr")


def downgrade() -> None:
    op.add_column(
        "questions", sa.Column("hint", sa.Text(), nullable=False, server_default="")
    )
    op.add_column("questions", sa.Column("hint_hi", sa.Text(), nullable=True))
    op.add_column("questions", sa.Column("hint_hinglish", sa.Text(), nullable=True))
    op.add_column("questions", sa.Column("hint_mr", sa.Text(), nullable=True))
