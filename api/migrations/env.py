"""Alembic environment for the MySenpai API.

The app opens its own engine (including the Turso HTTP dialect and the local
SQLite pragmas), so the online path reuses that engine instead of parsing a
second URL from alembic.ini. Autogenerate imports the models to compare the
live schema against the metadata.
"""

from __future__ import annotations

from alembic import context

from app.database import Base, engine
from app import database_models as models  # noqa: F401  (register every table on Base.metadata)

config = context.config
# Deliberately no fileConfig(): the app and its tests configure logging
# themselves, and re-running the ini's logging section inside a request would
# replace handlers that callers (including caplog) are holding.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=str(engine.url),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # SQLite cannot drop or alter most columns in place. Batch mode
            # rebuilds the table, which keeps future migrations portable to
            # both SQLite and Turso.
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
