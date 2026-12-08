"""Local SQLite must enforce the ForeignKey declarations."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.database_models import LearningSession


def test_sqlite_foreign_keys_are_enabled(client):
    with SessionLocal() as db:
        assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_a_missing_parent_is_rejected(client):
    with SessionLocal() as db:
        db.add(
            LearningSession(
                student_id="missing-user",
                chapter_id="missing-chapter",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
