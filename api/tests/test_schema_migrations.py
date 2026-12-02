"""The additive ALTER helpers must be safe to run on every boot."""

from __future__ import annotations

from sqlalchemy import text

from app.db import engine, init_db


def _columns(connection, table: str) -> set[str]:
    return {
        row[1] for row in connection.execute(text(f"PRAGMA table_info('{table}')")).all()
    }


def test_init_db_is_idempotent_and_adds_scope_columns():
    init_db()
    init_db()

    with engine.connect() as connection:
        chapter_columns = _columns(connection, "chapters")
        classroom_columns = _columns(connection, "classrooms")
        enrollment_columns = _columns(connection, "enrollments")

    assert {"teacher_id", "created_by", "visibility"} <= chapter_columns
    assert {"invite_token", "invite_expires_at"} <= classroom_columns
    assert {"status", "source", "removed_at"} <= enrollment_columns
