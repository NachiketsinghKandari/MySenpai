"""The chapter's script decides which voice reads it."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.models import Chapter
from app.services.materials import detect_language


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_detect_language_reads_the_script_not_the_title():
    assert detect_language("सूरदास के पदों में भक्ति और प्रेम का वर्णन है।") == "hi"
    assert (
        detect_language("हा धडा मराठीत आहे आणि त्यात एक सुंदर कविता आहे.") == "mr"
    )
    assert detect_language("Photosynthesis is the process plants use.") == "en"
    # One quoted Hindi word does not turn an English chapter into Hindi.
    assert detect_language("The chapter explains भक्ति in detail.") == "en"
    assert detect_language("") == "en"


def test_import_stamps_a_hindi_chapter_as_hindi(client: TestClient):
    headers = _login(client, "meera@mysenpai.app")
    response = client.post(
        "/api/materials/import",
        headers=headers,
        json={
            "title": "Hindi language routing test",
            "class_level": "Class 7",
            "subject_id": "sub-hindi-7",
            "questions": [
                {
                    "question": "सूरदास के पदों में भक्ति किस प्रकार प्रकट हुई है?",
                    "answer": "सूरदास के पदों में भक्ति और प्रेम का सुंदर वर्णन मिलता है।",
                    "key_points": ["भक्ति", "प्रेम"],
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    chapter_id = response.json()["chapter_id"]
    try:
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            assert chapter is not None
            assert chapter.language == "hi"
    finally:
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            if chapter:
                db.delete(chapter)
                db.commit()


def test_import_keeps_an_english_chapter_english(client: TestClient):
    headers = _login(client, "meera@mysenpai.app")
    response = client.post(
        "/api/materials/import",
        headers=headers,
        json={
            "title": "English language routing test",
            "class_level": "Class 7",
            "subject_id": "sub-science-7",
            "questions": [
                {
                    "question": "What is a control?",
                    "answer": "The part of an experiment that does not change.",
                    "key_points": ["does not change"],
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    chapter_id = response.json()["chapter_id"]
    try:
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            assert chapter is not None
            assert chapter.language == "en"
    finally:
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            if chapter:
                db.delete(chapter)
                db.commit()


def test_a_hindi_chapter_runs_in_hindi_even_if_the_client_asks_english(
    client: TestClient,
):
    headers = _login(client, "aryan@mysenpai.app")
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-hindi-eidgah", "language": "en"},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["language"] == "hi"
    client.post(f"/api/sessions/{body['session_id']}/end", headers=headers)
