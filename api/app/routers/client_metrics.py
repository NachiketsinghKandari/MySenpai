"""Ingest the browser's timing samples.

This is deliberately not a metrics backend. It validates a small batch, writes
one JSON line per sample, and returns 202. The API logs are the store until a
real drain is in place. The endpoint has no database dependency, so it cannot
become part of the latency it is measuring.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..observability import log_client_metric
from ..rate_limit import check_rate_limit, client_key

router = APIRouter(prefix="/api", tags=["metrics"])

MAX_BODY_BYTES = 64 * 1024
MAX_SAMPLES = 50
MAX_INGEST_PER_WINDOW = 240


class ClientMetricSample(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal[
        "api", "route", "screen", "navigation", "web-vital", "long-task", "tts", "error"
    ]
    name: str = Field(min_length=1, max_length=80)
    duration_ms: float | None = Field(default=None, ge=0, le=600_000)
    status: int | None = Field(default=None, ge=0, le=599)
    request_id: str | None = Field(default=None, max_length=64)
    detail: str | None = Field(default=None, max_length=200)


class ClientMetricsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    app_version: str = Field(default="dev", max_length=64)
    session_id: str | None = Field(default=None, max_length=64)
    connection: str | None = Field(default=None, max_length=24)
    samples: list[ClientMetricSample] = Field(default_factory=list, max_length=MAX_SAMPLES)


@router.post("/client-metrics", status_code=status.HTTP_202_ACCEPTED)
async def client_metrics(request: Request) -> dict:
    """Accept a batch of browser timings and log them.

    ``sendBeacon`` sends ``text/plain`` to avoid a preflight on page hide, so
    the body is parsed here instead of through FastAPI's JSON body dependency.
    """
    check_rate_limit("client_metrics", client_key(request), MAX_INGEST_PER_WINDOW)
    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Metrics payload is too large.",
        )
    try:
        payload = ClientMetricsPayload.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid metrics payload.",
        ) from exc

    ingest_request_id = getattr(request.state, "request_id", None)
    for sample in payload.samples:
        log_client_metric(
            session_id=payload.session_id,
            app_version=payload.app_version,
            connection=payload.connection,
            sample=sample.model_dump(),
            ingest_request_id=ingest_request_id,
        )
    return {"accepted": len(payload.samples)}


__all__ = ["ClientMetricSample", "ClientMetricsPayload", "router"]
