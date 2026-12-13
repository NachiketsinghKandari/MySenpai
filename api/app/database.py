from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .settings import get_settings

settings = get_settings()


class Base(DeclarativeBase):
    pass


def _database_url_and_args() -> tuple[str, dict]:
    if settings.turso_database_url:
        # Register and use the pure-Python HTTP dialect. The native libsql
        # extension is not required, which keeps Windows development simple.
        from . import turso_dialect  # noqa: F401  (registers the dialect)

        return (
            "sqlite+turso_serverless://",
            {
                "url": settings.turso_database_url.strip(),
                "auth_token": settings.turso_auth_token or "",
            },
        )

    url = settings.database_url
    connect_args: dict = {}
    if url.startswith("sqlite:///"):
        relative = url.removeprefix("sqlite:///")
        if not relative.startswith(":memory:"):
            path = Path(relative)
            if not path.is_absolute():
                path = Path.cwd() / path
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{path.as_posix()}"
        connect_args = {"check_same_thread": False}
    return url, connect_args


database_url, connect_args = _database_url_and_args()
engine_args: dict = {"pool_pre_ping": True}
if settings.turso_database_url:
    # Turso closes an idle stream after ~10 s and force-rolls-back a write
    # transaction after ~5 s. Recycle well below the stream deadline so a
    # pooled connection is never handed out already dead. The real fix for a
    # transaction that idles *during* a request is to keep it short and
    # synchronous; no pool setting can rescue that.
    engine_args["pool_recycle"] = 8
engine = create_engine(database_url, connect_args=connect_args, **engine_args)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """SQLite ignores ForeignKey declarations unless the pragma is on.

    Turso's HTTP dialect owns its connection lifecycle; the local sqlite3
    driver needs this on every new connection.
    """
    if settings.turso_database_url:
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _close_session(db: Session) -> None:
    """Close a session without racing a worker thread's commit.

    A live voice session runs its writes through a threading lock owned by
    ``SessionWriter``. That worker may outlive the websocket handler for one
    commit, so the request-scoped close has to wait on the same lock. Without
    this, SQLAlchemy can raise ``IllegalStateChangeError`` during teardown.
    """
    lock = db.info.get("mysenpai_db_lock")
    if lock is None:
        db.close()
        return
    with lock:
        db.close()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        _close_session(db)


ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


def _alembic_config():
    from alembic.config import Config

    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def _upgrade_schema() -> None:
    from alembic import command

    command.upgrade(_alembic_config(), "head")


def _stamp_schema() -> None:
    from alembic import command

    command.stamp(_alembic_config(), "head")


def _upgrade_legacy_schema() -> None:
    """Bring a pre-Alembic database to the baseline before stamping it.

    These helpers are the column additions older releases ran on every boot.
    They now run once, only when the database has no ``alembic_version`` row;
    after the stamp, migrations own the schema. ``create_all`` fills in any
    table the legacy database never had.
    """
    Base.metadata.create_all(bind=engine)
    _drop_obsolete_question_columns()
    _ensure_session_audio_columns()
    _ensure_chapter_language_column()
    _ensure_question_language_columns()
    _ensure_question_content_columns()
    _ensure_chapter_ownership_columns()
    _ensure_classroom_invite_columns()
    _ensure_enrollment_state_columns()
    _ensure_progress_chunk_columns()
    _ensure_session_cost_column()
    _ensure_spaced_review_columns()
    _ensure_user_primary_language_column()
    _ensure_tts_asset_marks_column()
    _backfill_activity_days()


def _backfill_activity_days() -> None:
    """Backfill activity_days for legacy databases adoption stamps at head.

    ``create_all`` creates the empty table, but adoption never runs 0014's
    upgrade, so completed sessions would not count toward the streak. Same
    conversion as the migration; minimal schemas and unknown students are
    skipped, and INSERT OR IGNORE keeps a re-run harmless.
    """
    from datetime import UTC, datetime

    from .time_utils import app_zone
    from .tutor.pedagogy.streak import to_local_date

    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.execute(
                text("PRAGMA table_info('learning_sessions')")
            ).all()
        }
        if not {"student_id", "status", "completed_at"} <= existing:
            return
        user_ids = {
            str(row[0]) for row in connection.execute(text("SELECT id FROM users")).all()
        }
        rows = connection.execute(
            text(
                "SELECT student_id, completed_at FROM learning_sessions "
                "WHERE status = 'completed' AND completed_at IS NOT NULL"
            )
        ).fetchall()
        zone = app_zone()
        seen: set[tuple[str, str]] = set()
        for student_id, completed_at in rows:
            if not student_id or str(student_id) not in user_ids:
                continue
            if isinstance(completed_at, str):
                parsed = completed_at.strip()
                completed_at = datetime.fromisoformat(
                    parsed.removesuffix("Z") + ("+00:00" if parsed.endswith("Z") else "")
                )
            if isinstance(completed_at, datetime):
                if completed_at.tzinfo is None:
                    completed_at = completed_at.replace(tzinfo=UTC)
                local_day = to_local_date(completed_at, zone).isoformat()
            else:
                continue
            key = (str(student_id), local_day)
            if key in seen:
                continue
            seen.add(key)
            connection.execute(
                text(
                    "INSERT OR IGNORE INTO activity_days (user_id, local_date) "
                    "VALUES (:user_id, :local_date)"
                ),
                {"user_id": key[0], "local_date": local_day},
            )


def _drop_obsolete_question_columns() -> None:
    """Drop the hint columns migration 0004 removed from versioned databases.

    Legacy adoption stamps head without running 0004, so a pre-Alembic
    ``questions`` table keeps its former non-null ``hint`` and every insert
    through the hint-less model fails. Plain DROP COLUMN (no rebuild), same
    as the migration; Turso/libsql and SQLite both support it.
    """
    obsolete = ("hint", "hint_hi", "hint_hinglish", "hint_mr")
    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.execute(
                text("PRAGMA table_info('questions')")
            ).all()
        }
        for column in obsolete:
            if column in existing:
                connection.execute(text(f"ALTER TABLE questions DROP COLUMN {column}"))


def init_db() -> None:
    from sqlalchemy import inspect, text

    from . import database_models  # noqa: F401  (register tables)

    tables = set(inspect(engine).get_table_names())
    versioned = False
    if "alembic_version" in tables:
        # The table can exist without a row after a stamp that failed midway.
        # Treating that as migrated sends upgrade() at tables that already
        # exist ("subjects already exists").
        with engine.connect() as connection:
            versioned = (
                connection.execute(
                    text("SELECT 1 FROM alembic_version LIMIT 1")
                ).first()
                is not None
            )
    if not tables:
        _upgrade_schema()
    elif not versioned:
        # An existing deployment from before migrations, or a half-stamped
        # one. Adopt it exactly once; a half-stamped database would be worse
        # than the ALTERs.
        _upgrade_legacy_schema()
        _stamp_schema()
    else:
        _upgrade_schema()

    # Carry authored question changes into existing databases. This is
    # independent of SEED_DEMO: demo fixtures and the content those chapters
    # teach are different concerns.
    from .seed import sync_authored_questions

    sync_authored_questions()


def _add_columns(connection, table: str, additions: dict[str, str]) -> None:
    """Add the missing columns of one legacy table; the caller owns the txn."""
    existing = {
        row[1]
        for row in connection.execute(text(f"PRAGMA table_info('{table}')")).all()
    }
    for column, ddl in additions.items():
        if column not in existing:
            connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


def _ensure_spaced_review_columns() -> None:
    """Add review-session columns for the 0011/0012 schema on legacy DBs.

    ``create_all`` cannot add columns to existing tables, and adoption
    stamps head without running those migrations. ``kind`` carries a
    server default so pre-existing sessions read as chapter sessions.
    """
    with engine.begin() as connection:
        _add_columns(
            connection,
            "learning_sessions",
            {
                "kind": "VARCHAR(20) DEFAULT 'chapter'",
                "review_scope": "VARCHAR(20)",
                "review_scope_id": "VARCHAR(64)",
                "review_minutes": "INTEGER",
            },
        )
        _add_columns(connection, "question_progress", {"position": "INTEGER"})


def _ensure_user_primary_language_column() -> None:
    """Add the content-track preference to pre-Alembic user tables."""
    with engine.begin() as connection:
        _add_columns(connection, "users", {"primary_language": "VARCHAR(20)"})


def _ensure_tts_asset_marks_column() -> None:
    """Record where a clip's marks came from and which schema they use.

    Existing rows were compiled with the legacy ``[{i,w,s,e}]`` list, so they
    start at ``marks_schema = 1``. The data upgrade is a one-time CLI
    (``python -m app.backfill_word_marks --upgrade-marks``), not a full-table scan on
    every API start. The read path also upgrades a legacy list in memory.
    """
    with engine.begin() as connection:
        _add_columns(
            connection,
            "tts_assets",
            {
                "marks_source": "VARCHAR(32) DEFAULT 'envelope-v1'",
                "marks_schema": "INTEGER DEFAULT 1",
            },
        )
        connection.execute(
            text(
                "UPDATE tts_assets SET marks_source = 'envelope-v1' "
                "WHERE marks_source IS NULL OR marks_source = ''"
            )
        )
        connection.execute(
            text(
                "UPDATE tts_assets SET marks_schema = 1 "
                "WHERE marks_schema IS NULL"
            )
        )


def _ensure_question_content_columns() -> None:
    """Add ownership/version to question rows created before the content sync."""
    additions = {
        "origin": "TEXT DEFAULT 'seed'",
        "content_version": "INTEGER DEFAULT 0",
        "required_words": "JSON",
        "section": "VARCHAR(20) DEFAULT ''",
    }
    with engine.begin() as connection:
        _add_columns(connection, "questions", additions)
        connection.execute(
            text("UPDATE questions SET origin = 'seed' WHERE origin IS NULL OR origin = ''")
        )
        connection.execute(
            text("UPDATE questions SET content_version = 0 WHERE content_version IS NULL")
        )


def _ensure_question_language_columns() -> None:
    """Add the Marathi prompt to older databases.

    Like the chapter-language column, this is additive and there is no
    migration runner; Turso and SQLite both accept the idempotent ALTER.
    """
    additions = {
        "prompt_mr": "TEXT",
        "prompt_en": "TEXT",
    }
    with engine.begin() as connection:
        _add_columns(connection, "questions", additions)


def _ensure_chapter_language_column() -> None:
    """Add the chapter language to databases created before it.

    The language belongs to the chapter, not to the session: an English
    chapter is recited in English, a Hindi chapter in Hindi. Sessions keep the
    column for the tutor/TTS, but creation copies it from the chapter.
    """
    with engine.begin() as connection:
        _add_columns(
            connection, "chapters", {"language": "VARCHAR(20) DEFAULT 'en'"}
        )
        connection.execute(
            text("UPDATE chapters SET language = 'en' WHERE language IS NULL OR language = ''")
        )


def _ensure_session_audio_columns() -> None:
    """Add per-question audio columns to databases created before them.

    There is no migration runner in this project; the table is small and the
    change is additive, so an idempotent ALTER is enough. Turso and SQLite
    both implement PRAGMA table_info and ALTER TABLE ADD COLUMN.
    """
    additions = {
        "question_id": "VARCHAR(64)",
        "question_number": "INTEGER",
        "track": "VARCHAR(20) DEFAULT 'mic'",
    }
    with engine.begin() as connection:
        _add_columns(connection, "session_audio", additions)
        # Older assistant recordings were inserted before the track column
        # existed; their object key still names the track.
        connection.execute(
            text(
                "UPDATE session_audio SET track = 'assistant' "
                "WHERE (track IS NULL OR track = 'mic') "
                "AND object_key LIKE '%-assistant.wav'"
            )
        )


def _ensure_chapter_ownership_columns() -> None:
    """Add the content owner to chapters created before ownership existed.

    Existing rows become library content, which is what they were: visible to
    every signed-in student. New uploads are stamped by ``materials.import``.
    ``ALTER TABLE ... ADD COLUMN`` cannot carry a UNIQUE constraint on SQLite,
    which is why no index is declared here; these columns are never unique.
    """
    additions = {
        "teacher_id": "VARCHAR(64)",
        "created_by": "VARCHAR(64)",
        "visibility": "VARCHAR(20) DEFAULT 'library'",
    }
    with engine.begin() as connection:
        _add_columns(connection, "chapters", additions)
        connection.execute(
            text(
                "UPDATE chapters SET visibility = 'library' "
                "WHERE visibility IS NULL OR visibility = ''"
            )
        )


def _ensure_classroom_invite_columns() -> None:
    """Add the copyable invite link to classrooms created before it.

    The unique index is created separately because SQLite cannot add a UNIQUE
    column. Multiple NULLs are allowed in a SQLite unique index, so the
    "no invite yet" state is fine.
    """
    additions = {
        "invite_token": "VARCHAR(64)",
        "invite_expires_at": "DATETIME",
    }
    with engine.begin() as connection:
        _add_columns(connection, "classrooms", additions)
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_classrooms_invite_token "
                "ON classrooms (invite_token)"
            )
        )


def _ensure_enrollment_state_columns() -> None:
    """Add soft-removal state to enrollments created before it.

    Rows are kept when a student leaves a class so the sessions and audio they
    produced stay explainable. Roster queries filter on ``status``.
    """
    additions = {
        "status": "VARCHAR(20) DEFAULT 'active'",
        "source": "VARCHAR(20) DEFAULT 'join_code'",
        "removed_at": "DATETIME",
    }
    with engine.begin() as connection:
        _add_columns(connection, "enrollments", additions)
        connection.execute(
            text(
                "UPDATE enrollments SET status = 'active' "
                "WHERE status IS NULL OR status = ''"
            )
        )
        connection.execute(
            text(
                "UPDATE enrollments SET source = 'join_code' "
                "WHERE source IS NULL OR source = ''"
            )
        )


def _ensure_session_cost_column() -> None:
    """Add the measured session cost to older databases.

    Written once when the voice socket closes. Null means the session has not
    been priced yet, not "free".
    """
    with engine.begin() as connection:
        _add_columns(connection, "learning_sessions", {"cost": "JSON"})


def _ensure_progress_chunk_columns() -> None:
    """Add per-point state to question_progress on older databases.

    The JSON columns default to an empty object. ``init_db`` also runs on a
    fresh database, where the columns already exist, so the PRAGMA guard is the
    only branch that matters.
    """
    additions = {
        "chunk_states": "JSON DEFAULT '{}'",
        "correction_tries": "JSON DEFAULT '{}'",
    }
    with engine.begin() as connection:
        _add_columns(connection, "question_progress", additions)
        for column in additions:
            connection.execute(
                text(
                    f"UPDATE question_progress SET {column} = '{{}}' "
                    f"WHERE {column} IS NULL OR {column} = ''"
                )
            )