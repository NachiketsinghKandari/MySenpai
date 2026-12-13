"""tscheck: review due summary + session resume (acceptance C1/C2/C4).

Runs against the live server (real DB), using the seeded Aryan account whose
due review question is part of this feature's fixture data by design.
"""
from __future__ import annotations

import httpx

BASE = "http://localhost:8001"


def _login(email: str, password: str) -> str:
    resp = httpx.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_review_due_shows_seeded_aryan_question():
    token = _login("aryan@mysenpai.app", "mysenpai123")
    headers = {"Authorization": f"Bearer {token}"}

    due = httpx.get(f"{BASE}/api/review/due", headers=headers)
    assert due.status_code == 200, due.text
    due_body = due.json()
    assert due_body["due_count"] >= 1, due_body

    home = httpx.get(f"{BASE}/api/home", headers=headers)
    assert home.status_code == 200, home.text
    home_body = home.json()
    assert home_body["review"]["due_count"] >= 1, home_body


def test_review_session_resume_returns_same_session():
    token = _login("aryan@mysenpai.app", "mysenpai123")
    headers = {"Authorization": f"Bearer {token}"}

    first = httpx.post(f"{BASE}/api/review/sessions", headers=headers, json={})
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["chapter"]["id"] == "review" or first_body["chapter"].get("name")
    session_id = first_body["session_id"]

    second = httpx.post(f"{BASE}/api/review/sessions", headers=headers, json={})
    assert second.status_code == 200, second.text
    second_body = second.json()

    # Resuming an open review session must return the same session + question
    # set, not a freshly drawn one.
    assert second_body["session_id"] == session_id, (first_body, second_body)
    assert second_body["question"]["id"] == first_body["question"]["id"]
