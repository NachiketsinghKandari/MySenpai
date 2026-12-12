"""Request ids, timings and query counts for one HTTP request.

The deployed app is one API container behind Caddy. Before this module the
access log said only ``GET /path 200``; a slow screen could not be tied to a
request, a duration, or a database count. This is the smallest seam that makes
that possible without a metrics backend:

* every response carries ``X-Request-ID`` and ``Server-Timing``;
* every request emits one JSON line with the path, duration and SQL count;
* the frontend can read the same id and send its timings back through
  ``POST /api/client-metrics``.

Query strings are never logged. The audio routes carry the JWT in the query
string, so the access log is filtered as well.
"""

from __future__ import annotations

import json
import logging
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import uuid4

from fastapi import Request, Response
from sqlalchemy import event
from sqlalchemy.engine import Engine

from .settings import get_settings

REQUEST_ID_HEADER = "X-Request-ID"
SERVER_TIMING_HEADER = "Server-Timing"
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")

logger = logging.getLogger("app.request")
_client_logger = logging.getLogger("app.client_metrics")


@dataclass
class RequestMetrics:
    """Mutable per-request counters shared with SQLAlchemy listeners."""

    request_id: str
    started_at: float
    db_ms: float = 0.0
    db_queries: int = 0

    def add_query(self, duration_ms: float) -> None:
        self.db_ms += max(0.0, duration_ms)
        self.db_queries += 1

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.started_at) * 1000.0


_request_metrics: ContextVar[RequestMetrics | None] = ContextVar(
    "mysenpai_request_metrics", default=None
)


def _metric(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}"


def _server_timing(metrics: RequestMetrics, duration_ms: float) -> str:
    return (
        f"app;dur={_metric(duration_ms)}, "
        f"db;dur={_metric(metrics.db_ms)};"
        f'desc="{metrics.db_queries} queries"'
    )


def _request_id(request: Request) -> str:
    supplied = (request.headers.get(REQUEST_ID_HEADER) or "").strip()
    if supplied and _REQUEST_ID_PATTERN.fullmatch(supplied):
        return supplied
    return uuid4().hex


def _log_request(
    request: Request,
    metrics: RequestMetrics,
    *,
    status: int,
    duration_ms: float,
) -> None:
    settings = get_settings()
    record = {
        "event": "http_request",
        "request_id": metrics.request_id,
        "method": request.method,
        "path": request.url.path,
        "status": status,
        "duration_ms": round(duration_ms, 2),
        "db_ms": round(metrics.db_ms, 2),
        "db_queries": metrics.db_queries,
        "user_id": getattr(request.state, "user_id", None),
        "app_version": getattr(settings, "app_version", "dev"),
    }
    logger.info(json.dumps(record, separators=(",", ":")))


async def observe_request(request: Request, call_next) -> Response:
    """Wrap one request with an id, a duration and a query count."""
    metrics = RequestMetrics(request_id=_request_id(request), started_at=time.perf_counter())
    token = _request_metrics.set(metrics)
    request.state.request_id = metrics.request_id
    try:
        try:
            response = await call_next(request)
        except Exception:
            _log_request(request, metrics, status=500, duration_ms=metrics.elapsed_ms())
            raise
    finally:
        _request_metrics.reset(token)

    duration_ms = metrics.elapsed_ms()
    response.headers[REQUEST_ID_HEADER] = metrics.request_id
    response.headers[SERVER_TIMING_HEADER] = _server_timing(metrics, duration_ms)
    _log_request(request, metrics, status=response.status_code, duration_ms=duration_ms)
    return response


def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany) -> None:
    conn.info.setdefault("_mysenpai_query_starts", []).append(time.perf_counter())


def _after_cursor_execute(conn, cursor, statement, parameters, context, executemany) -> None:
    starts = conn.info.get("_mysenpai_query_starts")
    if not starts:
        return
    started_at = starts.pop()
    metrics = _request_metrics.get()
    if metrics is not None:
        metrics.add_query((time.perf_counter() - started_at) * 1000.0)


def _handle_error(exception_context) -> None:
    connection = exception_context.connection
    if connection is None:
        return
    starts = connection.info.get("_mysenpai_query_starts")
    if starts:
        starts.clear()


def install_engine_timing(engine: Engine) -> None:
    """Count and time SQL statements for the current request."""
    if getattr(engine, "_mysenpai_timing_installed", False):
        return
    event.listen(engine, "before_cursor_execute", _before_cursor_execute)
    event.listen(engine, "after_cursor_execute", _after_cursor_execute)
    event.listen(engine, "handle_error", _handle_error)
    setattr(engine, "_mysenpai_timing_installed", True)


class RedactQueryFilter(logging.Filter):
    """Strip ``?query`` from uvicorn's access-log path argument.

    Uvicorn formats ``record.args`` as
    ``(client, method, path_with_query, http_version, status)``. The audio token
    and answer text live in that query string, so they must not reach a log
    file.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3:
            path = str(args[2])
            if "?" in path:
                cleaned = list(args)
                cleaned[2] = path.split("?", 1)[0]
                record.args = tuple(cleaned)
        return True


_access_filter_installed = False


def install_access_log_redaction() -> None:
    global _access_filter_installed
    if _access_filter_installed:
        return
    logging.getLogger("uvicorn.access").addFilter(RedactQueryFilter())
    _access_filter_installed = True


def log_client_metric(
    *,
    session_id: str | None,
    app_version: str | None,
    connection: str | None,
    sample: dict,
    ingest_request_id: str | None,
) -> None:
    """Emit one validated client sample as a JSON line.

    The router owns schema validation. Keeping the log shape here means the
    client and the API cannot drift into different field names.
    """
    record = {
        "event": "client_metric",
        "ingest_request_id": ingest_request_id,
        "session_id": session_id,
        "app_version": app_version,
        "connection": connection,
        "kind": sample.get("kind"),
        "name": sample.get("name"),
        "duration_ms": sample.get("duration_ms"),
        "status": sample.get("status"),
        "request_id": sample.get("request_id"),
        "detail": sample.get("detail"),
    }
    _client_logger.info(json.dumps(record, separators=(",", ":")))
