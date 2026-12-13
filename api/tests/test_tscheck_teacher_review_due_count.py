"""tscheck: teacher sees the student's due-review count (C6, API side).

Reads Aryan's record as Meera (both seeded accounts) -- GET only, no writes
to seeded rows.
"""
from __future__ import annotations

import httpx

BASE = "http://localhost:8001"


def _login(email: str, password: str) -> str:
    resp = httpx.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_teacher_student_detail_carries_review_due_count():
    teacher_token = _login("meera@mysenpai.app", "mysenpai123")
    headers = {"Authorization": f"Bearer {teacher_token}"}

    resp = httpx.get(f"{BASE}/api/teacher/students/usr-aryan", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["review_due_count"] >= 1, body
    assert body["student"]["email"] == "aryan@mysenpai.app"
