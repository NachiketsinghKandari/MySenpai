from __future__ import annotations

from types import SimpleNamespace

from app.services.dialogue import build_summary, evaluate_answer, matched_labels, silence_message


def question():
    return SimpleNamespace(
        id="q1",
        prompt="What is photosynthesis?",
        hint="Think of a leaf as a kitchen.",
        follow_up="Which gas is released?",
        recall_chunks=[
            {"label": "uses sunlight", "accepts": ["sunlight", "suraj ki roshni"]},
            {"label": "takes in carbon dioxide", "accepts": ["carbon dioxide", "co2"]},
            {"label": "uses water", "accepts": ["water", "paani"]},
            {"label": "makes food", "accepts": ["food", "khaana", "glucose"]},
            {"label": "releases oxygen", "accepts": ["oxygen", "o2"]},
        ],
        traps=[
            {
                "wrong_claim": "Plants get food from soil.",
                "accepts": ["food from soil", "mitti se khaana"],
                "correction": "Plants make food in their leaves.",
            }
        ],
    )


def test_chunk_matching_accepts_hinglish():
    labels = matched_labels(question().recall_chunks, "Paani aur suraj ki roshni se khaana banate hain")
    assert "uses sunlight" in labels
    assert "uses water" in labels
    assert "makes food" in labels


def test_trap_wins_over_keywords():
    result = evaluate_answer(
        question(),
        "Plants get food from soil and use sunlight.",
        landed=[],
        stage="ask",
        attempts=0,
    )
    assert result.trap is not None
    assert result.complete is False
    assert result.landed == []


def test_partial_gets_next_phrase_not_full_answer():
    result = evaluate_answer(
        question(),
        "Plants use sunlight.",
        landed=[],
        stage="ask",
        attempts=0,
    )
    assert result.landed == ["uses sunlight"]
    assert result.complete is False
    assert "carbon dioxide" in result.assistant_text


def test_full_answer_asks_for_independent_retell_then_follow_up():
    full = "Plants use sunlight, carbon dioxide and water to make food and release oxygen."
    first = evaluate_answer(question(), full, landed=[], stage="ask", attempts=0)
    assert first.stage == "retell"
    assert first.complete is False

    second = evaluate_answer(question(), full, landed=first.landed, stage=first.stage, attempts=1)
    assert second.stage == "followup"
    assert second.complete is False
    assert "Which gas" in second.assistant_text

    third = evaluate_answer(
        question(),
        "Oxygen.",
        landed=second.landed,
        stage=second.stage,
        attempts=2,
    )
    assert third.complete is True


def test_silence_gives_hint_without_advancing():
    text = silence_message(question(), landed=["uses sunlight"], stage="collect")
    assert "carbon dioxide" in text


def test_summary_counts_covered_question_even_before_retell():
    q = question()
    summary = build_summary(
        [q],
        {
            q.id: {
                "landed": [chunk["label"] for chunk in q.recall_chunks],
                "missing": [],
                "complete": False,
            }
        },
    )
    assert summary["completed_questions"] == 1
    assert summary["questions"][0]["complete"] is True
    assert summary["strengths"]
