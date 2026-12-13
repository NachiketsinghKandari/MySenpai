"""The three-question demo must keep its three endings.

A live walkthrough depends on each scripted answer landing on a different
outcome: a clean complete, a partial that earns a cue, and a misconception
that is corrected. If a point or an accepted form changes, this test fails
before the rehearsal does.
"""

from __future__ import annotations

import pytest
from factories import seeded_question

from app.seed_demo_questions import DEMO_QUESTIONS
from app.tutor.pedagogy.grading import evaluate_answer

BY_ID = {question["id"]: question for question in DEMO_QUESTIONS}

PHOTOSYNTHESIS = (
    "Photosynthesis is the process in which green plants use sunlight, carbon dioxide "
    "and water to make their own food and release oxygen."
)
CHLOROPLAST_PARTIAL = "Chloroplast is the green part of the cell that has chlorophyll."
WRONG_GAS = "Carbon dioxide is released during photosynthesis."


def _turn(question_id: str, text: str, *, attempts: int = 0, coach: int = 0, states=None):
    question = seeded_question(data=BY_ID[question_id])
    return evaluate_answer(
        question,
        text,
        landed=[],
        stage="collect",
        attempts=attempts,
        coach_step=coach,
        chunk_states=states,
    )


def test_the_demo_chapter_has_three_questions_one_per_ending():
    assert [question["number"] for question in DEMO_QUESTIONS] == [1, 2, 3]
    assert BY_ID["q-demo-photosynthesis"]["prompt"] == "What is photosynthesis?"
    assert BY_ID["q-demo-chloroplast"]["prompt"] == "What is chloroplast?"
    assert BY_ID["q-demo-oxygen"]["prompt"] == "What is released during photosynthesis?"


def test_photosynthesis_answer_completes_and_only_shows_the_answer():
    result = _turn("q-demo-photosynthesis", PHOTOSYNTHESIS)
    assert result.complete is True
    assert result.missing == []
    assert result.completion is not None
    assert result.completion.reason == "complete"


def test_chloroplast_half_answer_cues_then_practises_on_help():
    first = _turn("q-demo-chloroplast", CHLOROPLAST_PARTIAL)
    assert first.complete is False
    assert first.completion is None, "a partial answer earns a cue, not a reveal"
    assert first.missing == ["captures sunlight"]

    second = _turn(
        "q-demo-chloroplast",
        "I don't know",
        attempts=1,
        coach=1,
        states=first.chunk_states,
    )
    assert second.completion is not None
    assert second.completion.reason == "practice"


def test_wrong_gas_is_corrected_then_practises_on_help():
    first = _turn("q-demo-oxygen", WRONG_GAS)
    assert first.complete is False
    assert first.completion is None
    assert first.trap is not None
    assert "oxygen" in first.assistant_text.lower()

    second = _turn(
        "q-demo-oxygen",
        "I don't know",
        attempts=1,
        coach=1,
        states=first.chunk_states,
    )
    assert second.completion is not None
    assert second.completion.reason == "practice"
    assert second.completion.answer.startswith("Oxygen")


@pytest.mark.parametrize("question_id", list(BY_ID))
def test_no_demo_question_is_empty(question_id):
    question = BY_ID[question_id]
    assert question["expected_answer"].strip()
    assert question["recall_chunks"]
