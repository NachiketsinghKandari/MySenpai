from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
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
    # Remote HTTP streams expire while idle; recycle before that happens.
    engine_args["pool_recycle"] = 60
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
