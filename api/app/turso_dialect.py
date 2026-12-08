"""SQLAlchemy dialect for Turso's serverless HTTP driver.

Why this exists: the official `sqlalchemy-libsql` dialect depends on a native
Rust extension that does not build on every Windows/Python combination. The
`turso_serverless` package is a pure-Python DB-API 2.0 client over Turso's HTTP
protocol, and it is close enough to sqlite3 for SQLAlchemy's SQLite dialect to
drive it unchanged.

The app uses this only when TURSO_DATABASE_URL is set. Local development uses
the standard sqlite3 driver.
"""

from __future__ import annotations

from typing import Any

import turso_serverless
from sqlalchemy.dialects import registry
from sqlalchemy.dialects.sqlite.pysqlite import SQLiteDialect_pysqlite

from sqlalchemy.engine.url import URL


class _TursoDBAPI:
    """Module-like DB-API facade expected by SQLAlchemy's pysqlite dialect."""

    paramstyle = turso_serverless.paramstyle
    apilevel = turso_serverless.apilevel
    threadsafety = turso_serverless.threadsafety
    sqlite_version_info = (3, 45, 0)
    sqlite_version = "3.45.0"

    Error = turso_serverless.Error
    InterfaceError = turso_serverless.InterfaceError
    DatabaseError = turso_serverless.DatabaseError
    DataError = turso_serverless.DataError
    OperationalError = turso_serverless.OperationalError
    IntegrityError = turso_serverless.IntegrityError
    InternalError = turso_serverless.InternalError
    ProgrammingError = turso_serverless.ProgrammingError
    NotSupportedError = turso_serverless.NotSupportedError
    Warning = turso_serverless.Warning

    @staticmethod
    def connect(*args: Any, **kwargs: Any):
        return turso_serverless.connect(*args, **kwargs)


class TursoDialect(SQLiteDialect_pysqlite):
    driver = "turso_serverless"
    supports_statement_cache = True
    default_paramstyle = "qmark"

    @classmethod
    def import_dbapi(cls):
        return _TursoDBAPI

    @classmethod
    def get_pool_class(cls, url: URL):
        # Remote HTTP connections are cheap; a normal pool is enough.
        from sqlalchemy.pool import QueuePool

        return QueuePool

    def create_connect_args(self, url: URL):
        # The remote URL and token are passed through create_engine(connect_args=...).
        return ([], {})

    def on_connect(self):
        """Skip pysqlite's create_function setup.

        The Turso serverless DB-API does not expose create_function(). MySenpai
        does not use SQLite's regexp()/floor() helpers, so the default connect
        hook can be a no-op.
        """

        def connect(conn):
            return None

        return connect

    def is_disconnect(self, e, connection, cursor):
        """Treat an expired Turso HTTP stream as a dead connection.

        Turso's serverless protocol keeps a per-connection stream. After an idle
        period the server drops it and the next statement fails with
        "HTTP status 404: stream not found". Without this hook SQLAlchemy's
        pool would surface that as a 500 instead of recycling the connection.
        """
        message = str(e).lower()
        return any(
            marker in message
            for marker in (
                "stream not found",
                # The server already rolled the transaction back; the
                # connection is unusable for the next write.
                "stream was idle",
                "interactive transaction was rolled back",
                "connection is closed",
                "connection closed",
                "connection reset",
                "broken pipe",
                "http status 502",
                "http status 503",
                "http status 504",
            )
        )


registry.register("sqlite.turso_serverless", "app.turso_dialect", "TursoDialect")
