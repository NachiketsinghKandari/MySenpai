"""The Hindi chapter is seeded with Devanagari prompts and answers.

A "hi" session runs Sarvam's HI_IN model, which returns Devanagari. The
recognition chunks therefore have to be Devanagari too or nothing lands.
"""

from __future__ import annotations


def test_hindi_chapter_is_published(client, headers):
    response = client.get("/api/chapters/chp-hindi-sangya", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["chapter"]["language"] == "hi"
    assert body["chapter"]["title"] == "संज्ञा और उसके भेद"
    assert body["subject"]["id"] == "sub-hindi-7"
    assert len(body["questions"]) == 4
    assert all(question["prompt_hi"] for question in body["questions"])


def test_hindi_study_page_carries_the_hindi_answer(client, headers):
    response = client.get("/api/chapters/chp-hindi-sangya/study", headers=headers)
    assert response.status_code == 200, response.text
    questions = response.json()["questions"]

    assert "संज्ञा" in questions[0]["answer"]
    assert "नाम" in questions[0]["points"][0]


def test_hindi_chapter_appears_on_the_student_home(client, headers):
    body = client.get("/api/home", headers=headers).json()
    ids = [item["chapter"]["id"] for item in body["chapters"]]
    assert "chp-hindi-sangya" in ids
