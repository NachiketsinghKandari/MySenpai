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
        assert version == "0014_activity_days"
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
            == "0014_activity_days"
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
            == "0014_activity_days"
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
            == "0014_activity_days"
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


def test_populated_upgrade_to_head_preserves_rows_with_foreign_keys_on(tmp_path, monkeypatch):
    """0012's batch rebuild must survive sessions that children reference.

    The app's own engine enables FKs on connect; this test's engine does the
    same, so the rebuild runs against enforcement exactly as production's
    startup migration does — not with it conveniently off.
    """
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'populated.db'}")

    @sa.event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        dbapi_connection.cursor().execute("PRAGMA foreign_keys=ON")

    monkeypatch.setattr(db_module, "engine", engine)
    command.upgrade(db_module._alembic_config(), "0011_spaced_review")

    # ORM inserts: the migrated tables have no server defaults, so the
    # models' Python defaults carry every NOT NULL column.
    from sqlalchemy.orm import Session

    from app.database_models import (
        Chapter,
        LearningSession,
        QuestionProgress,
        Subject,
        User,
    )

    with Session(engine) as session:
        session.add_all(
            [
                Subject(id="bio", name="Science", code="bio", class_level="Class 7"),
                User(id="usr-x", name="X", email="x@example.com", password_hash="h"),
            ]
        )
        session.flush()
        session.add(
            Chapter(
                id="chp-x",
                subject_id="bio",
                class_level="Class 7",
                title="X",
            )
        )
        session.flush()
        # The 0011 schema has no questions.section yet (it lands in 0013),
        # so insert the way an old-schema row actually looks: raw SQL with
        # only the columns that exist at this revision.
        present = {
            column["name"]
            for column in sa.inspect(engine).get_columns("questions")
        }
        values = {
            "id": "q-x",
            "chapter_id": "chp-x",
            "number": 1,
            "kind": "recall",
            "prompt": "Q?",
            "expected_answer": "A.",
            "recall_chunks": "[]",
            "key_points": "[]",
            "traps": "[]",
            "origin": "seed",
            "content_version": 0,
        }
        values = {k: v for k, v in values.items() if k in present}
        session.execute(
            sa.text(
                f"INSERT INTO questions ({', '.join(values)}) "
                f"VALUES ({', '.join(':' + k for k in values)})"
            ),
            values,
        )
        session.flush()
        session.add(
            LearningSession(id="ses-x", student_id="usr-x", chapter_id="chp-x")
        )
        session.flush()
        session.add(
            QuestionProgress(id="prg-x", session_id="ses-x", question_id="q-x")
        )
        session.commit()

    command.upgrade(db_module._alembic_config(), "head")

    with engine.connect() as connection:
        assert connection.execute(sa.text("PRAGMA foreign_keys")).scalar_one() == 1
        assert (
            connection.execute(
                sa.text("SELECT chapter_id FROM learning_sessions WHERE id = 'ses-x'")
            ).scalar_one()
            == "chp-x"
        )
        assert (
            connection.execute(
                sa.text(
                    "SELECT COUNT(*) FROM question_progress WHERE session_id = 'ses-x'"
                )
            ).scalar_one()
            == 1
        )
        chapter_id = next(
            row for row in connection.execute(sa.text("PRAGMA table_info(learning_sessions)"))
            if row[1] == "chapter_id"
        )
        assert chapter_id[3] == 0  # notnull = 0 after 0012
        assert (
            connection.execute(
                sa.text("SELECT section FROM questions WHERE id = 'q-x'")
            ).scalar_one()
            == "questions"  # backfilled by 0013
        )


def test_legacy_adoption_adds_spaced_review_columns(tmp_path, monkeypatch):
    """A pre-Alembic database stamped at head must still gain 0011/0012 columns.

    Adoption stamps head without running those migrations, and create_all
    cannot add columns to existing tables, so the legacy helpers must add
    kind/review fields and position themselves.
    """
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'legacy-review.db'}")
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "CREATE TABLE learning_sessions (id VARCHAR(64) PRIMARY KEY, "
                "student_id VARCHAR(64), chapter_id VARCHAR(64))"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO learning_sessions (id, student_id, chapter_id) "
                "VALUES ('ses-legacy', 'usr-x', 'chp-x')"
            )
        )
        connection.execute(
            sa.text(
                "CREATE TABLE question_progress (id VARCHAR(64) PRIMARY KEY, "
                "session_id VARCHAR(64), question_id VARCHAR(64))"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO question_progress (id, session_id, question_id) "
                "VALUES ('prg-legacy', 'ses-legacy', 'q-x')"
            )
        )
    monkeypatch.setattr(db_module, "engine", engine)

    init_db()

    with engine.connect() as connection:
        assert {
            "kind",
            "review_scope",
            "review_scope_id",
            "review_minutes",
        } <= _columns(connection, "learning_sessions")
        assert "position" in _columns(connection, "question_progress")
        assert (
            connection.execute(
                sa.text("SELECT kind FROM learning_sessions WHERE id = 'ses-legacy'")
            ).scalar_one()
            == "chapter"
        )


def test_upgrade_clears_stale_batch_tmp_table(tmp_path, monkeypatch):
    """An interrupted 0012 attempt must not block every retry.

    Production hit this: Turso held an empty `_alembic_tmp_learning_sessions`
    (nullable chapter_id, zero rows) from an earlier partial attempt, and
    each deploy failed creating the batch scratch table again. The upgrade
    drops the stale copy first; the original table is untouched.
    """
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'stale-tmp.db'}")
    monkeypatch.setattr(db_module, "engine", engine)
    command.upgrade(db_module._alembic_config(), "0011_spaced_review")

    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "CREATE TABLE _alembic_tmp_learning_sessions "
                "(id VARCHAR(64) PRIMARY KEY, chapter_id VARCHAR(64))"
            )
        )

    command.upgrade(db_module._alembic_config(), "head")

    with engine.connect() as connection:
        assert (
            connection.execute(
                sa.text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0014_activity_days"
        )
        tables = {
            row[0]
            for row in connection.execute(
                sa.text("SELECT name FROM sqlite_master WHERE type='table'")
            )
        }
        assert "_alembic_tmp_learning_sessions" not in tables
# -- 0012 on a populated database with foreign keys enforced -------------------
#
# The roundtrips above build engines with sa.create_engine(...) and no
# connect listener, so their connections run with SQLite's default
# PRAGMA foreign_keys=OFF -- and none of them seeds a learning_sessions row
# with dependents before 0012 runs. Migration 0012 batch-rebuilds
# learning_sessions (create-copy-drop-rename); with FKs enforced and child
# rows present, the DROP fails. Production boots with FKs on
# (app/database.py _enable_sqlite_foreign_keys), so these tests mirror that
# listener on a single-connection pool: the pool then reuses the migration
# connection, which also catches a fix that leaves it with FKs switched off.


def _fk_engine(path):
    """An engine whose connections enforce FKs, mirroring app/database.py."""
    engine = sa.create_engine(
        f"sqlite:///{path}", pool_size=1, max_overflow=0
    )

    @sa.event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def _seed_populated(connection, *, at_0011: bool) -> None:
    """One chapter session with progress, a turn, and (at 0011) a review state."""
    connection.execute(sa.text(
        "INSERT INTO users (id, name, email, password_hash, role, avatar_tone, "
        "streak, xp, created_at) VALUES ('usr-1', 'Kid', 'kid@test', 'hash', "
        "'student', 'teal', 0, 0, '2026-12-12 00:00:00')"))
    connection.execute(sa.text(
        "INSERT INTO subjects (id, name, code, class_level, is_language, "
        "configurable, sort_order) VALUES ('sub-1', 'Science', 'SCI', '7', 0, 1, 1)"))
    connection.execute(sa.text(
        "INSERT INTO chapters (id, subject_id, class_level, title, summary, "
        "language, emoji, published, visibility, sort_order) VALUES "
        "('chp-1', 'sub-1', '7', 'T', 'S', 'en', 'x', 1, 'library', 1)"))
    connection.execute(sa.text(
        "INSERT INTO questions (id, chapter_id, number, kind, prompt, "
        "expected_answer, recall_chunks, key_points, traps, origin, "
        "content_version) VALUES ('q-1', 'chp-1', 1, 'recall', 'What?', "
        "'An answer.', '[]', '[]', '[]', 'seed', 1)"))
    session_columns = (
        "id, student_id, chapter_id, status, language, current_question_index, "
        "xp_earned, started_at"
    )
    session_values = "'ses-1', 'usr-1', 'chp-1', 'active', 'en', 0, 0, '2026-12-12 00:00:00'"
    if at_0011:
        session_columns += ", kind"
        session_values += ", 'chapter'"
    connection.execute(sa.text(
        f"INSERT INTO learning_sessions ({session_columns}) VALUES ({session_values})"))
    progress_columns = (
        "id, session_id, question_id, stage, attempts, landed_labels, "
        "missing_labels, chunk_states, correction_tries, complete, updated_at"
    )
    progress_values = (
        "'prg-1', 'ses-1', 'q-1', 'ask', 0, '[]', '[]', '{}', '{}', 0, "
        "'2026-12-12 00:00:00'"
    )
    if at_0011:
        progress_columns += ", position"
        progress_values += ", 0"
    connection.execute(sa.text(
        f"INSERT INTO question_progress ({progress_columns}) "
        f"VALUES ({progress_values})"))
    connection.execute(sa.text(
        "INSERT INTO turns (id, session_id, question_id, speaker, kind, text, "
        "created_at) VALUES ('trn-1', 'ses-1', 'q-1', 'student', 'final', "
        "'my words', '2026-12-12 00:00:00')"))
    if at_0011:
        connection.execute(sa.text(
            "INSERT INTO question_review_states (id, student_id, question_id, "
            "next_due_at, interval_days, repetitions, lapses, last_practised_at, "
            "last_clean_at, last_outcome, last_session_id, created_at, updated_at) "
            "VALUES ('rev-1', 'usr-1', 'q-1', '2026-12-20 00:00:00', 1, 1, 0, "
            "'2026-12-12 00:00:00', NULL, 'clean', 'ses-1', "
            "'2026-12-12 00:00:00', '2026-12-12 00:00:00')"))


def _seed_review_session(connection) -> None:
    """A NULL-chapter review session (only possible at head) with dependents."""
    connection.execute(sa.text(
        "INSERT INTO questions (id, chapter_id, number, kind, prompt, "
        "expected_answer, recall_chunks, key_points, traps, origin, "
        "content_version) VALUES ('q-2', 'chp-1', 2, 'recall', 'Why?', "
        "'A reason.', '[]', '[]', '[]', 'seed', 1)"))
    connection.execute(sa.text(
        "INSERT INTO learning_sessions (id, student_id, chapter_id, status, "
        "language, current_question_index, xp_earned, started_at, kind, "
        "review_scope) VALUES ('ses-rev', 'usr-1', NULL, 'active', 'en', 0, 0, "
        "'2026-12-12 00:00:00', 'review', 'mix')"))
    connection.execute(sa.text(
        "INSERT INTO question_progress (id, session_id, question_id, stage, "
        "attempts, landed_labels, missing_labels, chunk_states, "
        "correction_tries, complete, updated_at, position) VALUES ('prg-rev', "
        "'ses-rev', 'q-2', 'ask', 0, '[]', '[]', '{}', '{}', 0, "
        "'2026-12-12 00:00:00', 0)"))
    connection.execute(sa.text(
        "INSERT INTO question_review_states (id, student_id, question_id, "
        "next_due_at, interval_days, repetitions, lapses, last_practised_at, "
        "last_clean_at, last_outcome, last_session_id, created_at, updated_at) "
        "VALUES ('rev-2', 'usr-1', 'q-2', '2026-12-20 00:00:00', 1, 1, 0, "
        "'2026-12-12 00:00:00', NULL, 'clean', 'ses-rev', "
        "'2026-12-12 00:00:00', '2026-12-12 00:00:00')"))


def _chapter_id_notnull(connection) -> int:
    for row in connection.execute(sa.text("PRAGMA table_info('learning_sessions')")):
        if row[1] == "chapter_id":
            return row[3]
    raise AssertionError("learning_sessions.chapter_id missing")


def _assert_chapter_session_intact(connection, *, with_review_state: bool) -> None:
    assert connection.execute(sa.text(
        "SELECT chapter_id FROM learning_sessions WHERE id = 'ses-1'"
    )).scalar_one() == "chp-1"
    for table in ("question_progress", "turns"):
        assert connection.execute(sa.text(
            f"SELECT COUNT(*) FROM {table} WHERE session_id = 'ses-1'"
        )).scalar_one() == 1
    if with_review_state:
        assert connection.execute(sa.text(
            "SELECT COUNT(*) FROM question_review_states "
            "WHERE last_session_id = 'ses-1'"
        )).scalar_one() == 1


def _assert_fk_clean_and_enforced(engine) -> None:
    with engine.connect() as connection:
        assert connection.execute(
            sa.text("PRAGMA foreign_key_check")
        ).fetchall() == []
        # The migration connection goes back to this one-connection pool; it
        # must not come back with enforcement switched off.
        assert connection.execute(sa.text("PRAGMA foreign_keys")).scalar() == 1


def test_0012_upgrade_populated_0011_database_with_foreign_keys_on(tmp_path, monkeypatch):
    engine = _fk_engine(tmp_path / "populated-0011.db")
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()

    command.upgrade(config, "0011_spaced_review")
    with engine.begin() as connection:
        assert connection.execute(sa.text("PRAGMA foreign_keys")).scalar() == 1
        _seed_populated(connection, at_0011=True)

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert connection.execute(
            sa.text("SELECT version_num FROM alembic_version")
        ).scalar_one() == "0012_review_chapter_nullable"
        assert _chapter_id_notnull(connection) == 0
        _assert_chapter_session_intact(connection, with_review_state=True)
    _assert_fk_clean_and_enforced(engine)


def test_0012_upgrade_populated_0008_database_in_one_run_with_foreign_keys_on(
    tmp_path, monkeypatch
):
    """0011 and 0012 in a single alembic transaction: 0011's backfill UPDATEs
    run before 0012, so a pragma toggled inside 0012's upgrade() would already
    be inside a begun transaction."""
    engine = _fk_engine(tmp_path / "populated-0008.db")
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()

    command.upgrade(config, "0008_upload_jobs")
    with engine.begin() as connection:
        _seed_populated(connection, at_0011=False)

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert connection.execute(
            sa.text("SELECT version_num FROM alembic_version")
        ).scalar_one() == "0012_review_chapter_nullable"
        assert _chapter_id_notnull(connection) == 0
        _assert_chapter_session_intact(connection, with_review_state=False)
        assert connection.execute(sa.text(
            "SELECT position FROM question_progress WHERE id = 'prg-1'"
        )).scalar_one() == 0
    _assert_fk_clean_and_enforced(engine)


def test_0012_downgrade_populated_head_with_foreign_keys_on(tmp_path, monkeypatch):
    path = tmp_path / "populated-head.db"
    # Build the populated head database on a plain FK-off engine so this test
    # isolates the downgrade itself, then reopen it the way production does.
    plain = sa.create_engine(f"sqlite:///{path}")
    monkeypatch.setattr(db_module, "engine", plain)
    command.upgrade(db_module._alembic_config(), "head")
    with plain.begin() as connection:
        _seed_populated(connection, at_0011=True)
        _seed_review_session(connection)
    plain.dispose()

    engine = _fk_engine(path)
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()

    command.downgrade(config, "0011_spaced_review")

    with engine.connect() as connection:
        assert connection.execute(
            sa.text("SELECT version_num FROM alembic_version")
        ).scalar_one() == "0011_spaced_review"
        assert _chapter_id_notnull(connection) == 1
        _assert_chapter_session_intact(connection, with_review_state=True)
        # The downgrade removes review sessions and their dependents only.
        assert connection.execute(sa.text(
            "SELECT COUNT(*) FROM learning_sessions WHERE id = 'ses-rev'"
        )).scalar_one() == 0
        assert connection.execute(sa.text(
            "SELECT COUNT(*) FROM question_progress WHERE session_id = 'ses-rev'"
        )).scalar_one() == 0
        assert connection.execute(sa.text(
            "SELECT COUNT(*) FROM question_review_states "
            "WHERE last_session_id = 'ses-rev'"
        )).scalar_one() == 0
    _assert_fk_clean_and_enforced(engine)

    # 0011's downgrade on the same populated database (FKs on): it drops
    # columns and batch-rebuilds only question_review_states, which no table
    # references, so it must survive too.
    command.downgrade(config, "0008_upload_jobs")
    with engine.connect() as connection:
        assert connection.execute(
            sa.text("SELECT version_num FROM alembic_version")
        ).scalar_one() == "0008_upload_jobs"
        assert "question_review_states" not in {
            row[0]
            for row in connection.execute(
                sa.text("SELECT name FROM sqlite_master WHERE type = 'table'")
            )
        }
        _assert_chapter_session_intact(connection, with_review_state=False)
    _assert_fk_clean_and_enforced(engine)
