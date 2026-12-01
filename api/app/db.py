from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

settings = get_settings()


class Base(DeclarativeBase):
    pass


def _database_url_and_args() -> tuple[str, dict]:
    if settings.turso_database_url:
        # Register and use the pure-Python HTTP dialect. The native libsql
        # extension is not required, which keeps Windows development simple.
        from . import turso_dbapi  # noqa: F401  (registers the dialect)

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
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (register tables)

    Base.metadata.create_all(bind=engine)
    _ensure_session_audio_columns()
    _ensure_chapter_language_column()
    _ensure_question_language_columns()


def _ensure_question_language_columns() -> None:
    """Add the Marathi prompt and hint to older databases.

    Like the chapter-language column, this is additive and there is no
    migration runner; Turso and SQLite both accept the idempotent ALTER.
    """
    additions = {
        "prompt_mr": "TEXT",
        "hint_mr": "TEXT",
    }
    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info('questions')")).all()
        }
        for column, ddl in additions.items():
            if column not in existing:
                connection.execute(
                    text(f"ALTER TABLE questions ADD COLUMN {column} {ddl}")
                )


def _ensure_chapter_language_column() -> None:
    """Add the chapter language to databases created before it.

    The language belongs to the chapter, not to the session: an English
    chapter is recited in English, a Hindi chapter in Hindi. Sessions keep the
    column for the tutor/TTS, but creation copies it from the chapter.
    """
    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info('chapters')")).all()
        }
        if "language" not in existing:
            connection.execute(
                text("ALTER TABLE chapters ADD COLUMN language VARCHAR(20) DEFAULT 'en'")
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
        existing = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info('session_audio')")).all()
        }
        for column, ddl in additions.items():
            if column not in existing:
                connection.execute(
                    text(f"ALTER TABLE session_audio ADD COLUMN {column} {ddl}")
                )
        # Older assistant recordings were inserted before the track column
        # existed; their object key still names the track.
        connection.execute(
            text(
                "UPDATE session_audio SET track = 'assistant' "
                "WHERE (track IS NULL OR track = 'mic') "
                "AND object_key LIKE '%-assistant.wav'"
            )
        )