"""Open signup for students and teachers."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _signup_raw(client: TestClient, **payload):
    """Raw signup payload; asserts nothing, unlike factories.register."""
    body = {
        "name": "New Person",
        "email": "new.person@example.com",
        "password": "mysenpai123",
        "role": "student",
    }
    body.update(payload)
    return client.post("/api/auth/register", json=body)


def test_a_student_can_create_an_account_and_is_signed_in(client: TestClient):
    response = _signup_raw(
        client,
        name="Nisha",
        email="nisha.student@example.com",
        class_level="Class 7",
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["role"] == "student"
    assert body["user"]["name"] == "Nisha"
    assert body["user"]["class_level"] == "Class 7"
    assert body["access_token"]

    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "nisha.student@example.com"


def test_a_student_can_choose_and_change_a_primary_language(client: TestClient):
    response = _signup_raw(
        client,
        email="track.student@example.com",
        primary_language="hi",
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["primary_language"] == "hi"

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    changed = client.patch(
        "/api/auth/me",
        json={"primary_language": "mr"},
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["primary_language"] == "mr"

    me = client.get("/api/auth/me", headers=headers).json()
    assert me["primary_language"] == "mr"


def test_an_unknown_primary_language_is_rejected(client: TestClient):
    response = _signup_raw(
        client,
        email="bad.track@example.com",
        primary_language="fr",
    )
    assert response.status_code == 422


def test_a_teacher_can_create_an_account_without_a_code(client: TestClient):
    response = _signup_raw(
        client,
        name="Ravi",
        email="ravi.teacher@example.com",
        role="teacher",
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["role"] == "teacher"

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    overview = client.get("/api/teacher/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["classes"] == []
    assert overview.json()["students"] == []


def test_the_same_email_cannot_register_twice(client: TestClient):
    first = _signup_raw(client, email="duplicate@example.com")
    assert first.status_code == 201

    again = _signup_raw(
        client,
        email="DUPLICATE@example.com",
        name="Someone Else",
    )
    assert again.status_code == 409
    assert "already in use" in again.json()["detail"]


def test_a_short_password_is_rejected_with_a_sentence(client: TestClient):
    response = _signup_raw(client, email="short@example.com", password="1234567")
    assert response.status_code == 400
    assert "at least 8" in response.json()["detail"]


def test_a_blank_name_is_rejected(client: TestClient):
    response = _signup_raw(client, email="blank@example.com", name="   ")
    assert response.status_code == 400
    assert response.json()["detail"] == "Enter your name."


def test_an_invalid_email_is_rejected(client: TestClient):
    response = _signup_raw(client, email="not-an-email")
    assert response.status_code == 422
