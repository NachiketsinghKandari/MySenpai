"""The Marathi prose chapter carries Marathi prompts, answers and points.

A "mr" session runs Sarvam's MR_IN model, which returns Devanagari, so the
recognition chunks have to be Devanagari too.
"""

from __future__ import annotations

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _is_devanagari(text: str | None) -> bool:
    return bool(text) and bool(_DEVANAGARI.search(text))


def test_marathi_chapter_is_published(client, headers):
    response = client.get("/api/chapters/chp-marathi-bhitra-kutra", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["chapter"]["language"] == "mr"
    assert body["chapter"]["title"] == "भित्रा कुत्रा"
    assert body["subject"]["id"] == "sub-marathi-7"
    assert len(body["questions"]) == 4
    assert all(question["prompt_mr"] for question in body["questions"])
    assert "कुत्र्याचे" in body["questions"][0]["prompt_mr"]

    for question in body["questions"]:
        # The canonical fields are what the API and voice loop read, so they
        # must carry the Marathi text, not the old English authoring copy.
        assert question["prompt"] == question["prompt_mr"]
        assert question["hint"] == question["hint_mr"]
        assert _is_devanagari(question["prompt"])
        assert _is_devanagari(question["hint"])
        assert _is_devanagari(question["follow_up"])
        assert question["follow_up"].strip()


def test_marathi_study_page_carries_the_marathi_answer(client, headers):
    response = client.get(
        "/api/chapters/chp-marathi-bhitra-kutra/study", headers=headers
    )
    assert response.status_code == 200, response.text
    first = response.json()["questions"][0]

    assert "भुलू" in first["answer"]
    assert "भुलू" in first["points"][0]


def test_marathi_chapter_appears_on_the_student_home(client, headers):
    body = client.get("/api/home", headers=headers).json()
    ids = [item["chapter"]["id"] for item in body["chapters"]]
    assert "chp-marathi-bhitra-kutra" in ids


def test_marathi_prompt_and_hint_are_selected_over_english():
    from types import SimpleNamespace

    from app.tutor.pedagogy.dialogue import hint_text, question_text

    question = SimpleNamespace(
        prompt="What is it?",
        prompt_hi="यह क्या है?",
        prompt_hinglish="Ye kya hai?",
        prompt_mr="हे काय आहे?",
        hint="Think.",
        hint_hi="सोचो।",
        hint_hinglish="Socho.",
        hint_mr="विचार करा.",
    )
    assert question_text(question, "mr") == "हे काय आहे?"
    assert hint_text(question, "mr") == "विचार करा."
    assert question_text(question, "en") == "What is it?"


def test_marathi_greeting_is_marathi():
    from app.tutor.pedagogy.coaching import copy_for

    greet = copy_for("mr")["greet"].format(
        name="Aryan", tutor="Tara", chapter="भित्रा कुत्रा"
    )
    assert "नमस्कार" in greet
    assert "भित्रा कुत्रा" in greet
