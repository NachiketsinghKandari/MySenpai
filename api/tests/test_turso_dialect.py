from __future__ import annotations

import pytest

turso_serverless = pytest.importorskip("turso_serverless")

from app.turso_dialect import TursoDialect  # noqa: E402


def test_expired_stream_is_treated_as_disconnect():
    dialect = TursoDialect()
    error = turso_serverless.OperationalError(
        "HTTP status 404: stream not found: a472dfa3:1ffbd94"
    )
    assert dialect.is_disconnect(error, None, None) is True


def test_ordinary_sql_error_is_not_a_disconnect():
    dialect = TursoDialect()
    error = turso_serverless.OperationalError("no such table: nope")
    assert dialect.is_disconnect(error, None, None) is False
