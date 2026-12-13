"""A teacher can read and correct her own chapter, and only her own."""

from __future__ import annotations

from factories import login
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.database_models import Chapter, Question

HI_ANSWER = "जो भाग नहीं बदलता।"
HI_POINT = "नहीं बदलता"


def _temp_chapter(
    teacher_id: str | None,
    *,
    visibility: str = "class",
    language: str = "en",
    prompt: str = "What is a control?",
    prompt_hi: str | None = None,
    prompt_hinglish: str | None = None,
    prompt_mr: str | None = None,
    answer: str = "The part that does not change.",
    key_points: list[str] | None = None,
) -> Chapter:
    with SessionLocal() as db:
        chapter = Chapter(
            id="chp-teacher-edit-test",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="A chapter to correct",
            summary="Three questions from the notes.",
            language=language,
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
                prompt=prompt,
                prompt_hi=prompt_hi,
                prompt_hinglish=prompt_hinglish,
                prompt_mr=prompt_mr,
                expected_answer=answer,
                recall_chunks=[
                    {
                        "label": "does not change",
                        "accepts": ["does not change"],
                        "spoken": "does not change",
                    }
                ],
                key_points=key_points or ["does not change"],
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
    headers = login(client, "meera@mysenpai.app")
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
    meera = login(client, "meera@mysenpai.app")
    lata = login(client, "lata@mysenpai.app")
    assert (
        client.get("/api/teacher/chapters/chp-hindi-eidgah", headers=meera).status_code
        == 404
    )
    assert (
        client.get("/api/teacher/chapters/chp-hindi-eidgah", headers=lata).status_code
        == 200
    )


def test_students_cannot_open_the_teacher_chapter_view(client: TestClient):
    headers = login(client, "aryan@mysenpai.app")
    assert (
        client.get("/api/teacher/chapters/chp-nutrition", headers=headers).status_code
        == 403
    )


def test_a_shared_library_chapter_can_be_read_but_not_edited(client: TestClient):
    _temp_chapter(None, visibility="library")
    try:
        headers = login(client, "meera@mysenpai.app")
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
        headers = login(client, "meera@mysenpai.app")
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
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"title": "  "},
        )
        assert response.status_code == 400
    finally:
        _remove_temp_chapter()


HI_PROMPT = "नियंत्रक क्या होता है प्रयोग में?"
MR_PROMPT = "प्रयोगातील नियंत्रक म्हणजे काय आहे?"


def test_cross_script_language_change_without_target_prompts_is_refused(
    client: TestClient,
):
    _temp_chapter("usr-meera")
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "hi"},
        )
        assert response.status_code == 400, response.text
        assert "Hindi" in response.json()["detail"]
        with SessionLocal() as db:
            chapter = db.get(Chapter, "chp-teacher-edit-test")
            assert chapter is not None
            assert chapter.language == "en"
    finally:
        _remove_temp_chapter()


def test_english_to_hindi_is_allowed_when_every_question_has_a_hindi_prompt(
    client: TestClient,
):
    _temp_chapter(
        "usr-meera",
        prompt_hi=HI_PROMPT,
        answer=HI_ANSWER,
        key_points=[HI_POINT],
    )
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "hi"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["language"] == "hi"
        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.prompt == HI_PROMPT
    finally:
        _remove_temp_chapter()


def test_cross_script_change_with_only_some_hindi_prompts_is_refused(
    client: TestClient,
):
    _temp_chapter("usr-meera", prompt_hi=HI_PROMPT)
    try:
        with SessionLocal() as db:
            db.add(
                Question(
                    id="q-teacher-edit-test-2",
                    chapter_id="chp-teacher-edit-test",
                    number=2,
                    kind="recall",
                    prompt="What is a variable?",
                    expected_answer="The part that changes.",
                    recall_chunks=[
                        {"label": "changes", "accepts": ["changes"], "spoken": "changes"}
                    ],
                    key_points=["changes"],
                    traps=[],
                )
            )
            db.commit()
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "hi"},
        )
        assert response.status_code == 400, response.text
        with SessionLocal() as db:
            assert db.get(Chapter, "chp-teacher-edit-test").language == "en"
    finally:
        _remove_temp_chapter()


def test_hindi_to_marathi_uses_the_marathi_prompt_when_present(client: TestClient):
    _temp_chapter(
        "usr-meera",
        language="hi",
        prompt=HI_PROMPT,
        prompt_hi=HI_PROMPT,
        prompt_mr=MR_PROMPT,
        answer=HI_ANSWER,
        key_points=[HI_POINT],
    )
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "mr"},
        )
        assert response.status_code == 200, response.text
        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.prompt == MR_PROMPT
    finally:
        _remove_temp_chapter()


def test_hindi_to_marathi_without_a_marathi_prompt_keeps_the_current_prompt(
    client: TestClient,
):
    _temp_chapter(
        "usr-meera",
        language="hi",
        prompt=HI_PROMPT,
        prompt_hi=HI_PROMPT,
        answer=HI_ANSWER,
        key_points=[HI_POINT],
    )
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "mr"},
        )
        assert response.status_code == 200, response.text
        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.prompt == HI_PROMPT
    finally:
        _remove_temp_chapter()


def test_marathi_to_hindi_uses_the_hindi_prompt_when_present(client: TestClient):
    _temp_chapter(
        "usr-meera",
        language="mr",
        prompt=MR_PROMPT,
        prompt_hi=HI_PROMPT,
        prompt_mr=MR_PROMPT,
        answer=HI_ANSWER,
        key_points=[HI_POINT],
    )
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "hi"},
        )
        assert response.status_code == 200, response.text
        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.prompt == HI_PROMPT
    finally:
        _remove_temp_chapter()


def test_hindi_to_english_is_refused_without_english_prompts(client: TestClient):
    _temp_chapter("usr-meera", language="hi", prompt=HI_PROMPT, prompt_hi=HI_PROMPT)
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "en"},
        )
        assert response.status_code == 400, response.text
        with SessionLocal() as db:
            assert db.get(Chapter, "chp-teacher-edit-test").language == "hi"
    finally:
        _remove_temp_chapter()


def test_english_to_hinglish_uses_the_hinglish_prompt_when_present(
    client: TestClient,
):
    _temp_chapter("usr-meera", prompt_hinglish="Control kya hota hai?")
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={"language": "hinglish"},
        )
        assert response.status_code == 200, response.text
        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.prompt == "Control kya hota hai?"
    finally:
        _remove_temp_chapter()


def test_an_unknown_language_is_rejected(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = login(client, "meera@mysenpai.app")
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
        headers = login(client, "meera@mysenpai.app")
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
        headers = login(client, "meera@mysenpai.app")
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
        headers = login(client, "meera@mysenpai.app")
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
        headers = login(client, "meera@mysenpai.app")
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


def test_editing_a_seeded_question_preserves_authored_accepts(client: TestClient):
    headers = login(client, "meera@mysenpai.app")
    detail = client.get("/api/teacher/chapters/chp-nutrition", headers=headers).json()
    question = detail["questions"][0]
    assert question["id"] == "q-photosynthesis"

    response = client.put(
        "/api/teacher/chapters/chp-nutrition/questions/q-photosynthesis",
        headers=headers,
        json={
            "prompt": question["prompt"],
            "answer": question["answer"],
            "key_points": question["key_points"],
        },
    )

    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        stored = db.get(Question, "q-photosynthesis")
        assert stored is not None
        chunk = next(c for c in stored.recall_chunks if c["label"] == "uses sunlight")
        assert chunk["spoken"] == "sunlight"
        assert {"dhoop", "suraj ki roshni"} <= set(chunk["accepts"])


def test_editing_a_question_without_key_points_is_rejected(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.put(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
            json={
                "prompt": "What is a control?",
                "answer": "The part that does not change.",
                "key_points": [],
            },
        )
        assert response.status_code == 400, response.text
        with SessionLocal() as db:
            question = db.get(Question, "q-teacher-edit-test")
            assert question is not None
            assert question.key_points == ["does not change"]
    finally:
        _remove_temp_chapter()


def test_editing_a_question_with_a_repeated_key_point_is_rejected(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.put(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
            json={
                "prompt": "What is a control?",
                "answer": "The part that stays the same in an experiment.",
                "key_points": ["stays the same", "Stays The Same"],
            },
        )
        assert response.status_code == 400, response.text
    finally:
        _remove_temp_chapter()


def test_teacher_edits_textbook_and_glossary_sections(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = login(client, "meera@mysenpai.app")
        response = client.patch(
            "/api/teacher/chapters/chp-teacher-edit-test",
            headers=headers,
            json={
                "textbook_text": "Plants make food in their leaves.",
                "content_kind": "prose",
                "glossary": [{"word": "chlorophyll", "meaning": "green pigment"}],
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["textbook_text"] == "Plants make food in their leaves."
        assert body["content_kind"] == "prose"
        assert body["glossary"] == [{"word": "chlorophyll", "meaning": "green pigment"}]
    finally:
        _remove_temp_chapter()


def test_teacher_adds_and_deletes_a_question_in_a_section(client: TestClient):
    _temp_chapter("usr-meera")
    try:
        headers = login(client, "meera@mysenpai.app")
        created = client.post(
            "/api/teacher/chapters/chp-teacher-edit-test/questions",
            headers=headers,
            json={
                "prompt": "The plant is dash the sun.",
                "answer": "in",
                "key_points": ["in"],
                "kind": "cloze",
                "accepts": ["on"],
            },
        )
        assert created.status_code == 200, created.text
        assert created.json()["kind"] == "cloze"
        assert created.json()["number"] == 2
        with SessionLocal() as db:
            stored = db.get(Question, created.json()["id"])
            assert stored is not None
            assert stored.recall_chunks[0]["accepts"] == ["in", "on"]
        deleted = client.delete(
            f"/api/teacher/chapters/chp-teacher-edit-test/questions/{created.json()['id']}",
            headers=headers,
        )
        assert deleted.status_code == 200, deleted.text
        detail = client.get(
            "/api/teacher/chapters/chp-teacher-edit-test", headers=headers
        )
        assert detail.json()["question_count"] == 1
    finally:
        _remove_temp_chapter()


def test_teacher_deletes_a_practised_question(client: TestClient):
    from sqlalchemy import select

    from app.database_models import (
        LearningSession,
        Observation,
        QuestionProgress,
        Turn,
    )

    _temp_chapter("usr-meera")
    session_id = "ses-teacher-delete-test"
    try:
        with SessionLocal() as db:
            db.add(
                LearningSession(
                    id=session_id,
                    student_id="usr-aryan",
                    chapter_id="chp-teacher-edit-test",
                )
            )
            db.flush()
            db.add(
                QuestionProgress(
                    session_id=session_id, question_id="q-teacher-edit-test"
                )
            )
            db.add(
                Turn(
                    session_id=session_id,
                    question_id="q-teacher-edit-test",
                    speaker="student",
                    text="The part that does not change.",
                )
            )
            db.add(
                Observation(
                    session_id=session_id,
                    question_id="q-teacher-edit-test",
                    kind="landed",
                    label="does not change",
                )
            )
            db.commit()
        headers = login(client, "meera@mysenpai.app")
        deleted = client.delete(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
        )
        assert deleted.status_code == 200, deleted.text
        with SessionLocal() as db:
            assert db.get(Question, "q-teacher-edit-test") is None
            assert (
                db.scalars(
                    select(QuestionProgress).where(
                        QuestionProgress.session_id == session_id
                    )
                ).all()
                == []
            )
            turn = db.scalar(
                select(Turn).where(Turn.session_id == session_id)
            )
            assert turn is not None and turn.question_id is None
            observation = db.scalar(
                select(Observation).where(Observation.session_id == session_id)
            )
            assert observation is not None and observation.question_id is None
    finally:
        from sqlalchemy import delete

        with SessionLocal() as db:
            for model in (QuestionProgress, Turn, Observation):
                db.execute(
                    delete(model).where(model.session_id == session_id)
                )
            session = db.get(LearningSession, session_id)
            if session:
                db.delete(session)
            db.commit()
        _remove_temp_chapter()


def test_deleting_a_question_stops_and_remaps_active_lessons(client: TestClient):
    from sqlalchemy import delete

    from app.database_models import LearningSession, QuestionProgress

    _temp_chapter("usr-meera")
    session_ids = ["ses-delete-remap-a", "ses-delete-remap-b"]
    try:
        with SessionLocal() as db:
            db.add(
                Question(
                    id="q-teacher-edit-test-2",
                    chapter_id="chp-teacher-edit-test",
                    number=2,
                    kind="recall",
                    prompt="What is a variable?",
                    expected_answer="The part that changes.",
                    recall_chunks=[],
                    key_points=[],
                    traps=[],
                )
            )
            db.add(
                LearningSession(
                    id=session_ids[0],
                    student_id="usr-aryan",
                    chapter_id="chp-teacher-edit-test",
                    current_question_index=0,
                )
            )
            db.add(
                LearningSession(
                    id=session_ids[1],
                    student_id="usr-aryan",
                    chapter_id="chp-teacher-edit-test",
                    current_question_index=1,
                )
            )
            db.commit()
        headers = login(client, "meera@mysenpai.app")
        deleted = client.delete(
            "/api/teacher/chapters/chp-teacher-edit-test/questions/q-teacher-edit-test",
            headers=headers,
        )
        assert deleted.status_code == 200, deleted.text
        with SessionLocal() as db:
            stopped = db.get(LearningSession, session_ids[0])
            shifted = db.get(LearningSession, session_ids[1])
            assert stopped is not None and stopped.status == "completed"
            assert shifted is not None and shifted.status == "completed"
            # The second lesson sat on question 2; after the deletion that
            # question is first, so its index must not skip past it.
            assert shifted.current_question_index == 0
            remaining = db.get(Question, "q-teacher-edit-test-2")
            assert remaining is not None and remaining.number == 1
    finally:
        with SessionLocal() as db:
            for session_id in session_ids:
                db.execute(
                    delete(QuestionProgress).where(
                        QuestionProgress.session_id == session_id
                    )
                )
                session = db.get(LearningSession, session_id)
                if session:
                    db.delete(session)
            db.commit()
        _remove_temp_chapter()
