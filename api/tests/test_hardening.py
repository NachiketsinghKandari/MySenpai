"""Abuse limits and response headers for the open signup/join surfaces."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def _signup_fresh(client: TestClient, index: int):
    """Raw signup with a fresh email; asserts nothing, unlike factories.register."""
    return client.post(
        "/api/auth/register",
        json={
            "name": f"Limit {index}",
            "email": f"limit.{index}.{uuid4().hex[:6]}@example.com",
            "password": "mysenpai123",
            "role": "student",
        },
    )


def test_registration_is_rate_limited(client: TestClient):
    for index in range(30):
        response = _signup_fresh(client, index)
        assert response.status_code == 201, response.text

    blocked = _signup_fresh(client, 99)
    assert blocked.status_code == 429
    assert "Too many attempts" in blocked.json()["detail"]
    assert int(blocked.headers["retry-after"]) > 0


def test_login_is_rate_limited_so_passwords_cannot_be_brute_forced(
    client: TestClient,
):
    for _ in range(10):
        response = client.post(
            "/api/auth/login",
            json={"email": "aryan@mysenpai.app", "password": "wrong"},
        )
        assert response.status_code == 401, response.text

    blocked = client.post(
        "/api/auth/login",
        json={"email": "aryan@mysenpai.app", "password": "wrong"},
    )
    assert blocked.status_code == 429
    assert "Too many attempts" in blocked.json()["detail"]
    assert int(blocked.headers["retry-after"]) > 0

    # The bucket is per email, not a global IP lock. A different account
    # behind the same classroom NAT can still sign in.
    other = client.post(
        "/api/auth/login",
        json={"email": "meera@mysenpai.app", "password": "wrong"},
    )
    assert other.status_code == 401, other.text


def test_joining_is_rate_limited_so_codes_cannot_be_brute_forced(
    client: TestClient,
):
    student = _signup_fresh(client, 0)
    assert student.status_code == 201
    headers = {"Authorization": f"Bearer {student.json()['access_token']}"}

    for _ in range(10):
        attempt = client.post(
            "/api/classes/join", headers=headers, json={"code": "ZZZ-999"}
        )
        assert attempt.status_code == 404, attempt.text

    blocked = client.post(
        "/api/classes/join", headers=headers, json={"code": "ZZZ-999"}
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0


def test_responses_carry_no_referrer_and_nosniff(client: TestClient):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-content-type-options"] == "nosniff"
