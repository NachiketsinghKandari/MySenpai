"""tscheck: review session creation rejects a student with nothing due (C7).

Uses a freshly registered tscheck- student with no enrollments/review state,
so the 409 path is exercised without touching any seeded rows.
"""
from __future__ import annotations

import uuid

import httpx

BASE = "http://localhost:8001"


def _register_student() -> str:
    email = f"tscheck-noreview-{uuid.uuid4().hex[:10]}@example.com"
    resp = httpx.post(
        f"{BASE}/api/auth/register",
        json={
            "name": "TEST_NoReview",
            "email": email,
            "password": "tscheckpass123",
            "role": "student",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def test_review_sessions_409_when_nothing_due():
    token = _register_student()
    headers = {"Authorization": f"Bearer {token}"}

    due = httpx.get(f"{BASE}/api/review/due", headers=headers)
    assert due.status_code == 200, due.text
    assert due.json()["due_count"] == 0, due.json()

    resp = httpx.post(f"{BASE}/api/review/sessions", headers=headers, json={})
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"] == "Nothing is due for review yet."

    home = httpx.get(f"{BASE}/api/home", headers=headers)
    assert home.status_code == 200, home.text
    assert home.json()["review"]["due_count"] == 0, home.json()
