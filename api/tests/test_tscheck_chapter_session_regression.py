"""tscheck: chapter recitation session still works unchanged (C8, API side).

A fresh tscheck- student joins Meera's seeded class with its public join
code, starts a chapter session for chp-nutrition, and ends it -- verifying
the session/report contract untouched by the review feature. No seeded rows
are mutated; the student and its session are entirely new.
"""
from __future__ import annotations

import uuid

import httpx

BASE = "http://localhost:8001"
CLASS_JOIN_CODE = "SUN-7B-24"
CHAPTER_ID = "chp-nutrition"


def _register_student() -> str:
    email = f"tscheck-chapterflow-{uuid.uuid4().hex[:10]}@example.com"
    resp = httpx.post(
        f"{BASE}/api/auth/register",
        json={
            "name": "TEST_ChapterFlow",
            "email": email,
            "password": "tscheckpass123",
            "role": "student",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def test_chapter_session_create_and_end_contract():
    token = _register_student()
    headers = {"Authorization": f"Bearer {token}"}

    join = httpx.post(
        f"{BASE}/api/classes/join", headers=headers, json={"code": CLASS_JOIN_CODE}
    )
    assert join.status_code == 200, join.text

    created = httpx.post(
        f"{BASE}/api/sessions",
        headers=headers,
        json={"chapter_id": CHAPTER_ID, "language": "en"},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["chapter"]["id"] == CHAPTER_ID, body
    assert body["question"]["prompt"], body
    session_id = body["session_id"]

    ended = httpx.post(f"{BASE}/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    report = ended.json()
    assert report["status"] == "completed", report
    assert report["chapter"]["id"] == CHAPTER_ID, report
