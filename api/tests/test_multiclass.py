"""One student can sit in several teachers' classes at once.

These tests build their own teachers and chapters so they never change the
seeded demo roster that other tests assert on.
"""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.database_models import Chapter, Question


def _register(
    client: TestClient, role: str
) -> tuple[dict[str, str], dict]:
    handle = uuid4().hex[:8]
    response = client.post(
        "/api/auth/register",
        json={
            "name": f"Multi {role.title()} {handle}",
            "email": f"multi.{handle}@example.com",
            "password": "mysenpai123",
            "role": role,
            "class_level": "Class 7" if role == "student" else None,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _class_for(
    client: TestClient, teacher: dict[str, str], subject: str
) -> dict:
    response = client.post(
        "/api/teacher/classes",
        headers=teacher,
        json={"name": f"{subject} class", "class_level": "Class 7", "subject": subject},
    )
    assert response.status_code == 201, response.text
    return response.json()["classroom"]


def _chapter_for(teacher_id: str, label: str) -> str:
    chapter_id = f"chp-multi-{uuid4().hex[:10]}"
    with SessionLocal() as db:
        db.add(
            Chapter(
                id=chapter_id,
                subject_id="sub-science-7",
                class_level="Class 7",
                title=f"{label} chapter",
                summary="A test chapter.",
                language="en",
                published=True,
                teacher_id=teacher_id,
                visibility="class",
                sort_order=95,
            )
        )
        db.add(
            Question(
                id=f"q-{chapter_id}",
                chapter_id=chapter_id,
                number=1,
                kind="recall",
                prompt="What is the answer?",
                hint="Say the answer.",
                expected_answer="The answer.",
                recall_chunks=[
                    {
                        "label": "the answer",
                        "accepts": ["the answer"],
                        "spoken": "the answer",
                    }
                ],
                key_points=["the answer"],
                traps=[],
            )
        )
        db.commit()
    return chapter_id


def _assign(
    client: TestClient,
    teacher: dict[str, str],
    class_id: str,
    chapter_id: str,
    title: str,
) -> dict:
    response = client.post(
        f"/api/teacher/classes/{class_id}/assignments",
        headers=teacher,
        json={"chapter_id": chapter_id, "title": title},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_a_student_sees_two_teachers_classes_and_both_assignments(
    client: TestClient,
):
    science_teacher, science_user = _register(client, "teacher")
    language_teacher, language_user = _register(client, "teacher")

    science = _class_for(client, science_teacher, "Science")
    language = _class_for(client, language_teacher, "Hindi")

    science_chapter = _chapter_for(science_user["id"], "Science")
    language_chapter = _chapter_for(language_user["id"], "Hindi")

    science_work = _assign(
        client, science_teacher, science["id"], science_chapter, "Science work"
    )
    language_work = _assign(
        client, language_teacher, language["id"], language_chapter, "Language work"
    )

    student, _ = _register(client, "student")
    for classroom in (science, language):
        joined = client.post(
            "/api/classes/join",
            headers=student,
            json={"code": classroom["join_code"]},
        )
        assert joined.status_code == 200, joined.text

    body = client.get("/api/home", headers=student).json()

    assert {room["id"] for room in body["classrooms"]} == {
        science["id"],
        language["id"],
    }
    assert {room["teacher_name"] for room in body["classrooms"]} == {
        science_user["name"],
        language_user["name"],
    }

    # The newest assignment across classes is the focus.
    assert body["focus"]["chapter"]["id"] == language_chapter
    assert body["focus"]["assignment"]["id"] == language_work["id"]
    assert body["focus"]["assignment"]["classroom_id"] == language["id"]

    # Every chapter keeps its own assignment, not just the focus one.
    by_chapter = {
        row["chapter"]["id"]: row["assignment"] for row in body["chapters"]
    }
    assert by_chapter[science_chapter]["id"] == science_work["id"]
    assert by_chapter[science_chapter]["classroom_id"] == science["id"]
    assert by_chapter[language_chapter]["id"] == language_work["id"]


def test_a_recitation_stays_with_the_teacher_who_owns_the_chapter(
    client: TestClient,
):
    """The multi-class student still cannot leak work across teachers."""
    science_teacher, science_user = _register(client, "teacher")
    language_teacher, language_user = _register(client, "teacher")

    science = _class_for(client, science_teacher, "Science")
    language = _class_for(client, language_teacher, "Hindi")
    language_chapter = _chapter_for(language_user["id"], "Hindi")
    _chapter_for(science_user["id"], "Science")

    student, _ = _register(client, "student")
    for classroom in (science, language):
        joined = client.post(
            "/api/classes/join",
            headers=student,
            json={"code": classroom["join_code"]},
        )
        assert joined.status_code == 200, joined.text

    created = client.post(
        "/api/sessions",
        headers=student,
        json={"chapter_id": language_chapter, "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    ended = client.post(f"/api/sessions/{session_id}/end", headers=student)
    assert ended.status_code == 200, ended.text

    assert (
        client.get(
            f"/api/teacher/sessions/{session_id}", headers=language_teacher
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/teacher/sessions/{session_id}", headers=science_teacher
        ).status_code
        == 404
    )
