"""The Hindi prose chapter is seeded with Devanagari prompts and answers.

A "hi" session runs Sarvam's HI_IN model, which returns Devanagari. The
recognition chunks therefore have to be Devanagari too or nothing lands.
"""

from __future__ import annotations

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _is_devanagari(text: str | None) -> bool:
    return bool(text) and bool(_DEVANAGARI.search(text))


def test_hindi_chapter_is_published(client, headers):
    response = client.get("/api/chapters/chp-hindi-eidgah", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["chapter"]["language"] == "hi"
    assert body["chapter"]["title"] == "ईदगाह"
    assert body["subject"]["id"] == "sub-hindi-7"
    assert len(body["questions"]) == 4
    assert all(question["prompt_hi"] for question in body["questions"])
    assert "ईदगाह" in body["questions"][0]["prompt_hi"]

    for question in body["questions"]:
        # The canonical fields are what the API and voice loop read, so they
        # must carry the Hindi text, not the old English authoring copy.
        assert question["prompt"] == question["prompt_hi"]
        assert question["hint"] == question["hint_hi"]
        assert _is_devanagari(question["prompt"])
        assert _is_devanagari(question["hint"])
        assert _is_devanagari(question["follow_up"])
        assert question["follow_up"].strip()


def test_hindi_study_page_carries_the_hindi_answer(client, headers):
    response = client.get("/api/chapters/chp-hindi-eidgah/study", headers=headers)
    assert response.status_code == 200, response.text
    questions = response.json()["questions"]

    assert "हामिद" in questions[0]["answer"]
    assert "हामिद" in questions[0]["points"][0]


def test_hindi_chapter_appears_on_the_student_home(client, headers):
    body = client.get("/api/home", headers=headers).json()
    ids = [item["chapter"]["id"] for item in body["chapters"]]
    assert "chp-hindi-eidgah" in ids


def test_hindi_greeting_is_hindi():
    from app.tutor.pedagogy.coaching import copy_for

    greet = copy_for("hi")["greet"].format(name="Aryan", tutor="Tara", chapter="ईदगाह")
    assert "नमस्ते" in greet
    assert "ईदगाह" in greet
