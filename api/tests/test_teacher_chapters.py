"""A teacher can read and correct her own chapter, and only her own."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.database_models import Chapter, Question


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _temp_chapter(teacher_id: str, *, visibility: str = "class") -> Chapter:
    with SessionLocal() as db:
        chapter = Chapter(
            id="chp-teacher-edit-test",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="A chapter to correct",
            summary="Three questions from the notes.",
            language="en",
            published=True,
            teacher_id=teacher_id,
            visibility=visibility,
            sort_order=95,
        )
        db.add(chapter)
        db.add(
            Question(
                id="q-teacher-edit-test",
                chapter_id=chapter.id,
                number=1,
                kind="recall",
                prompt="What is a control?",
                hint="The part that does not change.",
                expected_answer="The part that does not change.",
                recall_chunks=[
                    {
                        "label": "does not change",
                        "accepts": ["does not change"],
                        "spoken": "does not change",
                    }
                ],
                key_points=["does not change"],
                traps=[],
            )
        )
        db.commit()
        db.refresh(chapter)
        return chapter


def _remove_temp_chapter() -> None:
    with SessionLocal() as db:
        chapter = db.get(Chapter, "chp-teacher-edit-test")
        if chapter:
            db.delete(chapter)
            db.commit()


def test_a_teacher_reads_her_chapter_with_full_answers(client: TestClient):
    headers = _login(client, "meera@mysenpai.app")
    response = client.get("/api/teacher/chapters/chp-nutrition", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "Nutrition in Plants"
    assert body["subject_name"] == "Science"
    assert body["can_edit"] is True
    assert body["question_count"] == 6
    assert len(body["questions"]) == 6
    assert all(question["answer"].strip() for question in body["questions"])
    assert body["questions"][0]["key_points"]


def test_a_teacher_cannot_read_another_teachers_class_chapter(client: TestClient):
    meera = _login(client, "meera@mysenpai.app")
    lata = _login(client, "lata@mysenpai.app")
    assert (
        client.get("/api/teacher/chapters/chp-hindi-eidgah", headers=meera).status_code
        == 404
    )
    assert (
        client.get("/api/teacher/chapters/chp-hindi-eidgah", headers=lata).status_code
        == 200
    )


def test_students_cannot_open_the_teacher_chapter_view(client: TestClient):
    headers = _login(client, "aryan@mysenpai.app")
    assert (
        client.get("/api/teacher/chapters/chp-nutrition", headers=headers).status_code
        == 403
    )


def test_a_shared_library_chapter_can_be_read_but_not_edited(client: TestClient):
    _temp_chapter(None, visibility="library")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.get(
            "/api/teacher/chapters/chp-teacher-edit-test", headers=headers
        )
        assert response.status_code == 200, response.text
        assert response.json()["can_edit"] is False
        patched = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"title": "Someone else's title"},
        )
        assert patched.status_code == 403
    finally:
        _remove_temp_chapter()


def test_a_teacher_renames_her_chapter(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"title": "A corrected chapter"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["title"] == "A corrected chapter"
        reread = client.get(
            "/api/teacher/chapters/chp-teacher-edit-test", headers=headers
        )
        assert reread.json()["title"] == "A corrected chapter"
    finally:
        _remove_temp_chapter()


def test_blank_title_is_rejected(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"title": "  "},
        )
        assert response.status_code == 400
    finally:
        _remove_temp_chapter()


def test_a_teacher_changes_the_chapter_language(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "hi"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["language"] == "hi"
        with SessionLocal() as db:
            chapter = db.get(Chapter, "chp-teacher-edit-test")
            assert chapter is not None
            assert chapter.language == "hi"
    finally:
        _remove_temp_chapter()


def test_an_unknown_language_is_rejected(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "fr"},
        )
        assert response.status_code == 400
    finally:
        _remove_temp_chapter()


def test_a_corrected_answer_rebuilds_the_grader_chunks(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.put(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
            json={
                "prompt": "What is a control?",
                "answer": "The part that stays the same in an experiment.",
                "key_points": ["stays the same", "in an experiment"],
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["answer"] == "The part that stays the same in an experiment."
        assert body["key_points"] == ["stays the same", "in an experiment"]

        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.prompt == "What is a control?"
            assert question.expected_answer.startswith("The part that stays")
            spoken = [chunk["spoken"] for chunk in question.recall_chunks]
            assert spoken == ["stays the same", "in an experiment"]
    finally:
        _remove_temp_chapter()


def test_a_comparison_question_round_trips_both_sides(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.put(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
            json={
                "prompt": "Distinguish between a control and a variable.",
                "answer": "Control: stays the same. Variable: changes.",
                "key_points": ["stays the same", "changes"],
                "comparison": {
                    "left": {"label": "Control", "points": ["stays the same"]},
                    "right": {"label": "Variable", "points": ["changes"]},
                },
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["kind"] == "compare"
        assert body["comparison"]["left"] == {
            "label": "Control",
            "points": ["stays the same"],
        }
        assert body["comparison"]["right"] == {
            "label": "Variable",
            "points": ["changes"],
        }

        reread = client.get(
            "/api/teacher/chapters/chp-teacher-edit-test", headers=headers
        ).json()
        assert reread["questions"][0]["comparison"]["right"]["points"] == ["changes"]
    finally:
        _remove_temp_chapter()


def test_a_one_sided_comparison_is_rejected(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.put(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
            json={
                "prompt": "Distinguish between a control and a variable.",
                "answer": "Control: stays the same.",
                "key_points": ["stays the same"],
                "comparison": {
                    "left": {"label": "Control", "points": ["stays the same"]},
                    "right": {"label": "", "points": []},
                },
            },
        )
        assert response.status_code == 400
    finally:
        _remove_temp_chapter()


def test_a_question_from_another_chapter_cannot_be_edited(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = _login(client, "meera@mysenpai.app")
        response = client.put(
            "/api/teacher/chapters/chp-nutrition/questions/q-teacher-edit-test",
            headers=headers,
            json={
                "prompt": "What is a control?",
                "answer": "The part that stays the same.",
                "key_points": ["stays the same"],
            },
        )
        assert response.status_code == 404
    finally:
        _remove_temp_chapter()
