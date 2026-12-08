"""The scope rule: a teacher reads only her own chapters, for her own students."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.database_models import Chapter, Enrollment, LearningSession, Question, User
from app.auth_security import hash_password


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _start_and_end(
    client: TestClient, headers: dict[str, str], chapter_id: str, **extra
) -> str:
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": chapter_id, "language": "en", **extra},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    return session_id


def test_teacher_reads_her_chapter_and_not_the_other_teachers(client: TestClient):
    meera = _login(client, "meera@mysenpai.app")
    lata = _login(client, "lata@mysenpai.app")
    aryan = _login(client, "aryan@mysenpai.app")

    session_id = _start_and_end(client, aryan, "chp-hindi-eidgah")

    # Lata owns the Hindi chapter.
    assert (
        client.get(f"/api/teacher/sessions/{session_id}", headers=lata).status_code
        == 200
    )
    # Meera owns Science; she must not see a Hindi recitation, even though the
    # same student is on her roster.
    assert (
        client.get(f"/api/teacher/sessions/{session_id}", headers=meera).status_code
        == 404
    )

    meera_recent = [
        row["session_id"]
        for row in client.get("/api/teacher/overview", headers=meera).json()[
            "recent_sessions"
        ]
    ]
    lata_recent = [
        row["session_id"]
        for row in client.get("/api/teacher/overview", headers=lata).json()[
            "recent_sessions"
        ]
    ]
    assert session_id not in meera_recent
    assert session_id in lata_recent

    # The student detail is scoped too.
    assert (
        client.get("/api/teacher/students/usr-aryan", headers=meera).status_code
        == 200
    )
    meera_student_chapters = {
        row["chapter_id"]
        for row in client.get(
            "/api/teacher/students/usr-aryan", headers=meera
        ).json()["sessions"]
    }
    assert "chp-hindi-eidgah" not in meera_student_chapters


def test_a_teacher_cannot_open_a_student_outside_her_roster(client: TestClient):
    meera = _login(client, "meera@mysenpai.app")
    lata = _login(client, "lata@mysenpai.app")

    with SessionLocal() as db:
        if not db.get(User, "usr-lata-only"):
            db.add(
                User(
                    id="usr-lata-only",
                    name="Lata only student",
                    email="lata-only@mysenpai.app",
                    password_hash=hash_password("mysenpai123"),
                    role="student",
                    avatar_tone="coral",
                    class_level="Class 7",
                )
            )
            # Flush the user before the enrollment: with raw ForeignKeys and
            # no relationships, SQLAlchemy does not infer the insert order.
            db.flush()
            db.add(
                Enrollment(
                    id="enr-lata-only",
                    classroom_id="cls-7b-hindi",
                    student_id="usr-lata-only",
                    status="active",
                    source="seed",
                )
            )
            db.commit()

    assert (
        client.get(
            "/api/teacher/students/usr-lata-only", headers=meera
        ).status_code
        == 404
    )
    assert (
        client.get("/api/teacher/students/usr-lata-only", headers=lata).status_code
        == 200
    )


def test_a_library_recital_is_not_visible_to_any_teacher(client: TestClient):
    meera = _login(client, "meera@mysenpai.app")
    lata = _login(client, "lata@mysenpai.app")
    aryan = _login(client, "aryan@mysenpai.app")

    with SessionLocal() as db:
        chapter = db.get(Chapter, "chp-library-scope-test")
        if not chapter:
            chapter = Chapter(
                id="chp-library-scope-test",
                subject_id="sub-science-7",
                class_level="Class 7",
                title="A library chapter",
                summary="No teacher owns this.",
                language="en",
                published=True,
                visibility="library",
                sort_order=90,
            )
            db.add(chapter)
            db.add(
                Question(
                    id="q-library-scope-test",
                    chapter_id=chapter.id,
                    number=1,
                    kind="recall",
                    prompt="What is a control?",
                    hint="The part that does not change.",
                    expected_answer="The part that does not change.",
                    recall_chunks=[
                        {
                            "label": "does not change",
                            "accepts": ["control", "does not change"],
                            "spoken": "does not change",
                        }
                    ],
                    key_points=["does not change"],
                    traps=[],
                )
            )
            db.commit()

    try:
        session_id = _start_and_end(client, aryan, "chp-library-scope-test")
        assert (
            client.get(
                f"/api/teacher/sessions/{session_id}", headers=meera
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/teacher/sessions/{session_id}", headers=lata
            ).status_code
            == 404
        )
    finally:
        with SessionLocal() as db:
            chapter = db.get(Chapter, "chp-library-scope-test")
            if chapter:
                chapter.published = False
                db.commit()


def test_removing_a_student_hides_her_from_the_roster(client: TestClient):
    lata = _login(client, "lata@mysenpai.app")

    with SessionLocal() as db:
        enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.classroom_id == "cls-7b-hindi",
                Enrollment.student_id == "usr-aryan",
            )
        )
        assert enrollment is not None
        enrollment.status = "removed"
        db.commit()

    try:
        overview = client.get("/api/teacher/overview", headers=lata).json()
        assert "usr-aryan" not in {row["id"] for row in overview["students"]}
        assert (
            client.get(
                "/api/teacher/students/usr-aryan", headers=lata
            ).status_code
            == 404
        )
    finally:
        with SessionLocal() as db:
            enrollment = db.scalar(
                select(Enrollment).where(
                    Enrollment.classroom_id == "cls-7b-hindi",
                    Enrollment.student_id == "usr-aryan",
                )
            )
            assert enrollment is not None
            enrollment.status = "active"
            db.commit()


def test_session_rejects_an_assignment_from_another_class(client: TestClient):
    aryan = _login(client, "aryan@mysenpai.app")
    response = client.post(
        "/api/sessions",
        headers=aryan,
        json={
            "chapter_id": "chp-hindi-eidgah",
            "language": "hi",
            "assignment_id": "asg-nutrition-7b",
        },
    )
    assert response.status_code == 404, response.text


def test_a_recitation_is_attributed_to_the_chapter_owners_class(client: TestClient):
    aryan = _login(client, "aryan@mysenpai.app")
    session_id = _start_and_end(client, aryan, "chp-hindi-eidgah")

    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session is not None
        assert session.classroom_id == "cls-7b-hindi"


def test_a_recitation_from_an_assignment_keeps_that_class(client: TestClient):
    aryan = _login(client, "aryan@mysenpai.app")
    session_id = _start_and_end(
        client,
        aryan,
        "chp-nutrition",
        assignment_id="asg-nutrition-7b",
    )

    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session is not None
        assert session.assignment_id == "asg-nutrition-7b"
        assert session.classroom_id == "cls-7b"


def test_a_student_without_a_class_sees_no_class_chapters(client: TestClient):
    with SessionLocal() as db:
        if not db.get(User, "usr-no-class"):
            db.add(
                User(
                    id="usr-no-class",
                    name="No class student",
                    email="no-class@mysenpai.app",
                    password_hash=hash_password("mysenpai123"),
                    role="student",
                    avatar_tone="sage",
                    class_level="Class 7",
                )
            )
            db.commit()

    headers = _login(client, "no-class@mysenpai.app")
    body = client.get("/api/home", headers=headers).json()
    ids = {row["chapter"]["id"] for row in body["chapters"]}
    assert "chp-nutrition" not in ids
    assert "chp-hindi-eidgah" not in ids
    assert "chp-marathi-bhitra-kutra" not in ids
