"""Classrooms: create, invite, join, roster, assignments."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.database_models import Chapter, Classroom, Enrollment


def _person(client: TestClient, role: str) -> tuple[dict[str, str], dict]:
    handle = uuid4().hex[:8]
    response = client.post(
        "/api/auth/register",
        json={
            "name": f"Test {role.title()} {handle}",
            "email": f"{role}.{handle}@example.com",
            "password": "mysenpai123",
            "role": role,
            "class_level": "Class 7" if role == "student" else None,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _class(client: TestClient, teacher: dict[str, str]) -> dict:
    response = client.post(
        "/api/teacher/classes",
        headers=teacher,
        json={"name": "Test class", "class_level": "Class 7", "subject": "Science"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _token_from_path(invite_path: str) -> str:
    return invite_path.rsplit("/", 1)[-1]


def test_a_teacher_creates_a_class_with_a_code_and_link(client: TestClient):
    teacher, _ = _person(client, "teacher")
    created = _class(client, teacher)

    assert created["classroom"]["join_code"]
    assert created["invite_path"].startswith("/join/")
    assert len(_token_from_path(created["invite_path"])) >= 40

    student, _ = _person(client, "student")
    assert (
        client.post(
            "/api/teacher/classes",
            headers=student,
            json={"name": "Nope", "subject": "Science"},
        ).status_code
        == 403
    )


def test_a_student_joins_by_code_and_sees_the_class(client: TestClient):
    teacher, _ = _person(client, "teacher")
    created = _class(client, teacher)
    code = created["classroom"]["join_code"]
    student, _ = _person(client, "student")

    joined = client.post("/api/classes/join", headers=student, json={"code": code})
    assert joined.status_code == 200, joined.text
    assert joined.json()["classroom"]["id"] == created["classroom"]["id"]
    assert joined.json()["already_member"] is False

    mine = client.get("/api/classes/mine", headers=student)
    assert mine.status_code == 200
    assert [row["id"] for row in mine.json()] == [created["classroom"]["id"]]

    again = client.post("/api/classes/join", headers=student, json={"code": code})
    assert again.status_code == 200
    assert again.json()["already_member"] is True


def test_a_student_joins_by_link_token(client: TestClient):
    teacher, _ = _person(client, "teacher")
    created = _class(client, teacher)
    token = _token_from_path(created["invite_path"])
    student, _ = _person(client, "student")

    joined = client.post("/api/classes/join", headers=student, json={"token": token})
    assert joined.status_code == 200, joined.text
    assert joined.json()["classroom"]["name"] == "Test class"


def test_unknown_expired_and_revoked_invites_are_rejected(client: TestClient):
    student, _ = _person(client, "student")

    assert (
        client.post(
            "/api/classes/join", headers=student, json={"code": "NOPE-99"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/classes/join", headers=student, json={"code": "   "}
        ).status_code
        == 400
    )

    teacher, _ = _person(client, "teacher")
    created = _class(client, teacher)
    classroom_id = created["classroom"]["id"]
    token = _token_from_path(created["invite_path"])

    with SessionLocal() as db:
        classroom = db.get(Classroom, classroom_id)
        assert classroom is not None
        classroom.invite_expires_at = datetime.now(UTC) - timedelta(days=1)
        db.commit()

    assert (
        client.post(
            "/api/classes/join", headers=student, json={"token": token}
        ).status_code
        == 404
    )

    revoked = client.delete(
        f"/api/teacher/classes/{classroom_id}/invite", headers=teacher
    )
    assert revoked.status_code == 200
    assert revoked.json()["invite_path"] is None
    assert (
        client.post(
            "/api/classes/join", headers=student, json={"token": token}
        ).status_code
        == 404
    )


def test_a_teacher_cannot_join_a_class(client: TestClient):
    owner, _ = _person(client, "teacher")
    created = _class(client, owner)
    other, _ = _person(client, "teacher")
    response = client.post(
        "/api/classes/join",
        headers=other,
        json={"code": created["classroom"]["join_code"]},
    )
    assert response.status_code == 403


def test_removed_students_leave_and_can_rejoin(client: TestClient):
    teacher, _ = _person(client, "teacher")
    created = _class(client, teacher)
    classroom_id = created["classroom"]["id"]
    student, student_user = _person(client, "student")
    assert (
        client.post(
            "/api/classes/join",
            headers=student,
            json={"code": created["classroom"]["join_code"]},
        ).status_code
        == 200
    )

    removed = client.delete(
        f"/api/teacher/classes/{classroom_id}/students/{student_user['id']}",
        headers=teacher,
    )
    assert removed.status_code == 200
    assert removed.json()["removed"] == student_user["id"]
    assert client.get("/api/classes/mine", headers=student).json() == []

    rejoined = client.post(
        "/api/classes/join",
        headers=student,
        json={"code": created["classroom"]["join_code"]},
    )
    assert rejoined.status_code == 200
    assert rejoined.json()["already_member"] is False

    with SessionLocal() as db:
        rows = db.query(Enrollment).filter_by(
            classroom_id=classroom_id, student_id=student_user["id"]
        ).all()
        assert len(rows) == 1
        assert rows[0].status == "active"


def test_one_teacher_cannot_touch_another_teachers_class(client: TestClient):
    owner, _ = _person(client, "teacher")
    created = _class(client, owner)
    classroom_id = created["classroom"]["id"]
    other, _ = _person(client, "teacher")

    assert (
        client.post(
            f"/api/teacher/classes/{classroom_id}/rotate-code", headers=other
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/teacher/classes/{classroom_id}/invite",
            headers=other,
            json={},
        ).status_code
        == 404
    )
    assert (
        client.get("/api/teacher/classes/" + classroom_id, headers=other).status_code
        == 404
    )


def test_a_teacher_adds_a_student_by_email(client: TestClient):
    teacher, _ = _person(client, "teacher")
    created = _class(client, teacher)
    classroom_id = created["classroom"]["id"]
    student, student_user = _person(client, "student")

    added = client.post(
        f"/api/teacher/classes/{classroom_id}/students",
        headers=teacher,
        json={"email": student_user["email"]},
    )
    assert added.status_code == 201, added.text
    assert added.json()["student_id"] == student_user["id"]
    mine = client.get("/api/classes/mine", headers=student)
    assert mine.status_code == 200
    # A 200 alone is true for every signed-in student, even one who was never
    # enrolled. Assert the membership itself.
    assert classroom_id in {row["id"] for row in mine.json()}

    duplicate = client.post(
        f"/api/teacher/classes/{classroom_id}/students",
        headers=teacher,
        json={"email": student_user["email"]},
    )
    assert duplicate.status_code == 409

    missing = client.post(
        f"/api/teacher/classes/{classroom_id}/students",
        headers=teacher,
        json={"email": "nobody@example.com"},
    )
    assert missing.status_code == 404


def test_assignments_are_limited_to_owned_or_library_chapters(client: TestClient):
    teacher, teacher_user = _person(client, "teacher")
    created = _class(client, teacher)
    classroom_id = created["classroom"]["id"]

    other_chapter = client.post(
        f"/api/teacher/classes/{classroom_id}/assignments",
        headers=teacher,
        json={"chapter_id": "chp-nutrition"},
    )
    assert other_chapter.status_code == 404, "another teacher's chapter must be rejected"

    with SessionLocal() as db:
        chapter = Chapter(
            id=f"chp-{uuid4().hex[:10]}",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="Own chapter",
            language="en",
            published=True,
            teacher_id=teacher_user["id"],
            visibility="class",
        )
        db.add(chapter)
        db.commit()
        chapter_id = chapter.id

    own = client.post(
        f"/api/teacher/classes/{classroom_id}/assignments",
        headers=teacher,
        json={"chapter_id": chapter_id},
    )
    assert own.status_code == 201, own.text
    assignment_id = own.json()["id"]
    assert own.json()["active"] is True

    closed = client.patch(
        f"/api/teacher/assignments/{assignment_id}",
        headers=teacher,
        json={"active": False},
    )
    assert closed.status_code == 200
    assert closed.json()["active"] is False

    other_teacher, _ = _person(client, "teacher")
    assert (
        client.patch(
            f"/api/teacher/assignments/{assignment_id}",
            headers=other_teacher,
            json={"active": True},
        ).status_code
        == 404
    )
