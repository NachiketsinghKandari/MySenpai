"""Additive migrations must upgrade a genuinely old database.

The old test called ``init_db()`` on a DB whose tables had just been created
from the current models, so every column already existed and none of the
ALTER/backfill branches ran. This test creates the pre-ownership schema first.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app import database as db_module
from app.database import Base, init_db


def _columns(connection, table: str) -> set[str]:
    return {
        row[1]
        for row in connection.execute(sa.text(f"PRAGMA table_info('{table}')")).all()
    }


def test_the_baseline_migration_matches_the_models(tmp_path, monkeypatch):
    """A fresh database is built by Alembic, not create_all, and has no drift.

    Without this check the baseline could silently omit a column while the
    tests keep passing because the app only ever writes the fields it touches.
    """
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    monkeypatch.setattr(db_module, "engine", engine)

    command.upgrade(db_module._alembic_config(), "head")

    with engine.connect() as connection:
        version = connection.execute(
            sa.text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        assert version == "0012_review_chapter_nullable"
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []


def test_an_empty_alembic_version_table_is_adopted(tmp_path, monkeypatch):
    """A failed stamp leaves the table behind with no row; do not upgrade over it."""
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'half-stamped.db'}")
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"
            )
        )

    monkeypatch.setattr(db_module, "engine", engine)
    init_db()

    with engine.connect() as connection:
        assert (
            connection.execute(
                sa.text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0012_review_chapter_nullable"
        )


def test_init_db_migrates_a_legacy_schema(tmp_path, monkeypatch):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            sa.text("CREATE TABLE chapters (id VARCHAR(64) PRIMARY KEY, title VARCHAR(200))")
        )
        connection.execute(
            sa.text("INSERT INTO chapters (id, title) VALUES ('chp-legacy', 'Legacy')")
        )
        connection.execute(
            sa.text("CREATE TABLE classrooms (id VARCHAR(64) PRIMARY KEY, name VARCHAR(200))")
        )
        connection.execute(
            sa.text(
                "INSERT INTO classrooms (id, name) VALUES ('cls-legacy', 'Legacy class')"
            )
        )
        connection.execute(
            sa.text(
                "CREATE TABLE enrollments (id VARCHAR(64) PRIMARY KEY, "
                "classroom_id VARCHAR(64), student_id VARCHAR(64))"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO enrollments (id, classroom_id, student_id) "
                "VALUES ('enr-legacy', 'cls-legacy', 'usr-x')"
            )
        )
        connection.execute(
            sa.text(
                "CREATE TABLE questions (id VARCHAR(64) PRIMARY KEY, "
                "chapter_id VARCHAR(64), prompt TEXT, "
                "hint TEXT NOT NULL, hint_hi TEXT, hint_hinglish TEXT, hint_mr TEXT)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO questions (id, chapter_id, prompt, hint) "
                "VALUES ('q-legacy', 'chp-legacy', 'Legacy?', 'old hint')"
            )
        )
        connection.execute(
            sa.text(
                "CREATE TABLE session_audio (id VARCHAR(64) PRIMARY KEY, "
                "session_id VARCHAR(64), object_key VARCHAR(255), status VARCHAR(20))"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO session_audio (id, session_id, object_key, status) "
                "VALUES ('aud-legacy', 'ses-x', "
                "'audio/2026/11/ses-x/aud-legacy-assistant.wav', 'stored')"
            )
        )
        connection.execute(
            sa.text(
                "CREATE TABLE tts_assets (id VARCHAR(64) PRIMARY KEY, "
                "cache_key VARCHAR(64), text TEXT)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO tts_assets (id, cache_key, text) "
                "VALUES ('tts-legacy', 'key', 'Legacy line')"
            )
        )

    monkeypatch.setattr(db_module, "engine", engine)
    init_db()
    init_db()  # idempotent on the upgraded schema

    with engine.connect() as connection:
        assert {"teacher_id", "created_by", "visibility"} <= _columns(
            connection, "chapters"
        )
        assert (
            connection.execute(
                sa.text("SELECT visibility FROM chapters WHERE id = 'chp-legacy'")
            ).scalar_one()
            == "library"
        )

        assert {"invite_token", "invite_expires_at"} <= _columns(
            connection, "classrooms"
        )

        assert {"status", "source", "removed_at"} <= _columns(connection, "enrollments")
        row = connection.execute(
            sa.text(
                "SELECT status, source FROM enrollments WHERE id = 'enr-legacy'"
            )
        ).one()
        assert row.status == "active"
        assert row.source == "join_code"

        assert {"question_id", "question_number", "track"} <= _columns(
            connection, "session_audio"
        )
        assert (
            connection.execute(
                sa.text("SELECT track FROM session_audio WHERE id = 'aud-legacy'")
            ).scalar_one()
            == "assistant"
        )

        assert {"prompt_mr", "required_words"} <= _columns(connection, "questions")
        assert {"hint", "hint_hi", "hint_hinglish", "hint_mr"}.isdisjoint(
            _columns(connection, "questions")
        )
        assert {"chunk_states", "correction_tries"} <= _columns(
            connection, "question_progress"
        )
        assert {"marks_source", "marks_schema"} <= _columns(connection, "tts_assets")
        assert (
            connection.execute(
                sa.text("SELECT marks_source FROM tts_assets WHERE id = 'tts-legacy'")
            ).scalar_one()
            == "envelope-v1"
        )
        assert (
            connection.execute(
                sa.text("SELECT marks_schema FROM tts_assets WHERE id = 'tts-legacy'")
            ).scalar_one()
            == 1
        )


def test_drop_question_hints_downgrade_then_upgrade_roundtrip(tmp_path, monkeypatch):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'roundtrip.db'}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()

    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO subjects (id, name, code, class_level, is_language, "
                "configurable, sort_order) VALUES ('sub-1', 'Science', 'SCI', '6', 0, 1, 1)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO chapters (id, subject_id, class_level, title, summary, "
                "language, emoji, published, visibility, sort_order) VALUES "
                "('chp-1', 'sub-1', '6', 'T', 'S', 'en', 'x', 1, 'library', 1)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO questions (id, chapter_id, number, kind, prompt, "
                "expected_answer, recall_chunks, key_points, traps, origin, "
                "content_version) VALUES ('q-1', 'chp-1', 1, 'recall', 'What?', "
                "'An answer.', '[]', '[]', '[]', 'seed', 6)"
            )
        )

    command.downgrade(config, "0003_required_words")

    with engine.connect() as connection:
        assert (
            connection.execute(
                sa.text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0003_required_words"
        )
        assert {"hint", "hint_hi", "hint_hinglish", "hint_mr"} <= _columns(
            connection, "questions"
        )
        assert (
            connection.execute(
                sa.text("SELECT hint FROM questions WHERE id = 'q-1'")
            ).scalar_one()
            == ""
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert (
            connection.execute(
                sa.text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0012_review_chapter_nullable"
        )
        assert {"hint", "hint_hi", "hint_hinglish", "hint_mr"}.isdisjoint(
            _columns(connection, "questions")
        )


def test_question_edits_downgrade_then_upgrade_roundtrip(tmp_path, monkeypatch):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'edits-roundtrip.db'}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()

    def _tables(connection) -> set[str]:
        return {
            row[0]
            for row in connection.execute(
                sa.text("SELECT name FROM sqlite_master WHERE type = 'table'")
            ).all()
        }

    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO users (id, name, email, password_hash, role, "
                "avatar_tone, streak, xp, created_at) VALUES ('usr-1', 'Meera', "
                "'meera@test', 'hash', 'teacher', 'teal', 0, 0, '2026-12-12 00:00:00')"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO subjects (id, name, code, class_level, is_language, "
                "configurable, sort_order) VALUES ('sub-1', 'Science', 'SCI', '6', 0, 1, 1)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO chapters (id, subject_id, class_level, title, summary, "
                "language, emoji, published, visibility, sort_order) VALUES "
                "('chp-1', 'sub-1', '6', 'T', 'S', 'en', 'x', 1, 'library', 1)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO questions (id, chapter_id, number, kind, prompt, "
                "expected_answer, recall_chunks, key_points, traps, origin, "
                "content_version) VALUES ('q-1', 'chp-1', 1, 'recall', 'What?', "
                "'An answer.', '[]', '[]', '[]', 'seed', 6)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO question_edits (id, question_id, teacher_id, "
                "instruction, input_kind, override, override_claimed, before, "
                "after, created_at) VALUES ('qed-1', 'q-1', 'usr-1', "
                "'Make it shorter.', 'text', 0, 0, '{}', '{}', "
                "'2026-12-12 00:00:00')"
            )
        )

    command.downgrade(config, "0004_drop_question_hints")

    with engine.connect() as connection:
        assert (
            connection.execute(
                sa.text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0004_drop_question_hints"
        )
        assert "question_edits" not in _tables(connection)

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert (
            connection.execute(
                sa.text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0012_review_chapter_nullable"
        )
        assert "question_edits" in _tables(connection)
        assert {
            "id",
            "question_id",
            "teacher_id",
            "instruction",
            "input_kind",
            "override",
            "override_claimed",
            "before",
            "after",
            "created_at",
        } <= _columns(connection, "question_edits")
