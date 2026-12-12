"""Request ids, timings, redacted access logs and client metric ingestion."""

from __future__ import annotations

import json
import logging

from app.observability import RedactQueryFilter
from app.routers.client_metrics import MAX_BODY_BYTES


def _request_records(caplog) -> list[dict]:
    records = []
    for record in caplog.records:
        if record.name != "app.request":
            continue
        try:
            records.append(json.loads(record.getMessage()))
        except json.JSONDecodeError:
            continue
    return records


def test_every_response_carries_a_request_id_and_server_timing(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    request_id = response.headers["x-request-id"]
    assert request_id
    timing = response.headers["server-timing"]
    # Measurements are comma-separated; parameters within one are semicolons.
    measurements = [part.strip() for part in timing.split(",")]
    assert measurements[0].startswith("app;dur=")
    assert measurements[1].startswith("db;dur=")
    assert "queries" in measurements[1]


def test_inbound_request_id_is_preserved_and_invalid_values_are_replaced(client):
    kept = client.get("/api/health", headers={"X-Request-ID": "client-abc_123"})
    assert kept.headers["x-request-id"] == "client-abc_123"

    replaced = client.get("/api/health", headers={"X-Request-ID": "bad value\nwith newline"})
    assert replaced.headers["x-request-id"] != "bad value\nwith newline"
    assert " " not in replaced.headers["x-request-id"]


def test_request_log_counts_queries_and_attributes_the_user(client, headers, caplog):
    caplog.set_level(logging.INFO, logger="app.request")
    response = client.get("/api/home", headers=headers)
    assert response.status_code == 200

    records = _request_records(caplog)
    home = next(item for item in records if item["path"] == "/api/home")
    assert home["event"] == "http_request"
    assert home["status"] == 200
    assert home["user_id"] == "usr-aryan"
    assert home["db_queries"] > 0
    assert home["duration_ms"] >= 0
    assert home["db_ms"] >= 0
    assert home["request_id"] == response.headers["x-request-id"]


def test_request_log_never_contains_the_query_string(client, caplog):
    caplog.set_level(logging.INFO, logger="app.request")
    response = client.get("/api/does-not-exist?token=secret-token&text=private-answer")
    assert response.status_code == 404

    messages = [record.getMessage() for record in caplog.records]
    assert any('"path":"/api/does-not-exist"' in message for message in messages)
    assert all("secret-token" not in message for message in messages)
    assert all("private-answer" not in message for message in messages)


def test_access_log_filter_strips_the_query_string():
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %s',
        (
            "203.0.113.4:1234",
            "GET",
            "/api/voice/tts?text=private-answer&token=secret-token",
            "1.1",
            200,
        ),
        None,
    )
    assert RedactQueryFilter().filter(record) is True
    assert record.args[2] == "/api/voice/tts"
    message = record.getMessage()
    assert "secret-token" not in message
    assert "private-answer" not in message


def test_client_metrics_accepts_text_plain_and_logs_each_sample(client, caplog):
    caplog.set_level(logging.INFO, logger="app.client_metrics")
    payload = {
        "app_version": "test-sha",
        "session_id": "page-1",
        "connection": "4g",
        "samples": [
            {
                "kind": "api",
                "name": "/api/home",
                "duration_ms": 812.4,
                "status": 200,
                "request_id": "req-123",
            },
            {"kind": "tts", "name": "learn.hear_answer", "duration_ms": 5700, "detail": "playing"},
            {"kind": "error", "name": "TypeError", "detail": "boom @ /learn"},
        ],
    }
    response = client.post(
        "/api/client-metrics",
        content=json.dumps(payload),
        headers={"Content-Type": "text/plain;charset=UTF-8"},
    )
    assert response.status_code == 202, response.text
    assert response.json() == {"accepted": 3}

    messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "app.client_metrics"
    ]
    parsed = [json.loads(message) for message in messages]
    assert {item["kind"] for item in parsed} == {"api", "tts", "error"}
    assert all(item["session_id"] == "page-1" for item in parsed)
    assert all(item["app_version"] == "test-sha" for item in parsed)
    assert all(item["ingest_request_id"] for item in parsed)


def test_client_metrics_rejects_invalid_and_oversized_payloads(client):
    invalid = client.post(
        "/api/client-metrics",
        content="{not json",
        headers={"Content-Type": "text/plain"},
    )
    assert invalid.status_code == 400

    oversized = client.post(
        "/api/client-metrics",
        content=b"x" * (MAX_BODY_BYTES + 1),
        headers={"Content-Type": "text/plain"},
    )
    assert oversized.status_code == 413

    too_many = client.post(
        "/api/client-metrics",
        content=json.dumps(
            {"samples": [{"kind": "api", "name": "/api/home"}] * 51}
        ),
        headers={"Content-Type": "text/plain"},
    )
    assert too_many.status_code == 400
