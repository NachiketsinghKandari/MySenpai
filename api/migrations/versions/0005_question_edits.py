"""question edits audit table

Revision ID: 0005_question_edits
Revises: 0004_drop_question_hints
Create Date: 2026-12-12

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_question_edits"
down_revision: Union[str, Sequence[str], None] = "0004_drop_question_hints"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "question_edits",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("question_id", sa.String(length=64), nullable=False),
        sa.Column("teacher_id", sa.String(length=64), nullable=False),
        sa.Column("instruction", sa.Text(), nullable=False),
        sa.Column("input_kind", sa.String(length=20), nullable=False),
        sa.Column("override", sa.Boolean(), nullable=False),
        sa.Column("override_claimed", sa.Boolean(), nullable=False),
        sa.Column("before", sa.JSON(), nullable=False),
        sa.Column("after", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"],),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"],),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("question_edits", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_question_edits_question_id"), ["question_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_question_edits_teacher_id"), ["teacher_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("question_edits", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_question_edits_teacher_id"))
        batch_op.drop_index(batch_op.f("ix_question_edits_question_id"))

    op.drop_table("question_edits")
