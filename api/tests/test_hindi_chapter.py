"""The Hindi prose chapter is seeded with Devanagari prompts and answers.

A "hi" session runs Sarvam's HI_IN model, which returns Devanagari. The
recognition chunks therefore have to be Devanagari too or nothing lands.
"""

from __future__ import annotations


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
    from app.services.coaching import copy_for

    greet = copy_for("hi")["greet"].format(name="Aryan", tutor="Tara", chapter="ईदगाह")
    assert "नमस्ते" in greet
    assert "ईदगाह" in greet
