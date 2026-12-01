from __future__ import annotations

from types import SimpleNamespace

from app.services.dialogue import build_summary, evaluate_answer, matched_labels, silence_message


def question():
    return SimpleNamespace(
        id="q1",
        prompt="What is photosynthesis?",
        hint="Think of a leaf as a kitchen.",
        follow_up="Which gas is released?",
        expected_answer=(
            "Plants use sunlight, carbon dioxide and water to make food and release oxygen."
        ),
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
    q = question()
    result = evaluate_answer(
        q,
        "Plants use sunlight.",
        landed=[],
        stage="ask",
        attempts=0,
    )
    assert result.landed == ["uses sunlight"]
    assert result.complete is False
    assert "carbon dioxide" in result.assistant_text
    assert q.expected_answer not in result.assistant_text


def test_full_answer_asks_for_independent_retell_then_follow_up():
    terse = "Sunlight, carbon dioxide, water, food, oxygen."
    first = evaluate_answer(question(), terse, landed=[], stage="ask", attempts=0)
    assert first.stage == "retell"
    assert first.complete is False

    full = "Plants use sunlight, carbon dioxide and water to make food and release oxygen."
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


def light_question():
    return SimpleNamespace(
        id="q-light",
        prompt="What are luminous objects?",
        hint="Think of a candle.",
        follow_up=None,
        expected_answer=(
            "Luminous objects give out light, for example candles, bulbs and the sun."
        ),
        recall_chunks=[
            {"label": "objects that give out light", "accepts": []},
            {"label": "examples are candles, bulbs and the sun", "accepts": []},
        ],
        traps=[],
    )


def test_meaning_matches_when_the_words_differ():
    """The reported loop: "glow and produce light" covers "give out light"."""
    q = light_question()
    answer = (
        "Luminous objects are objects which glow and produce light. "
        "Examples are candles, bulbs and the sun."
    )

    words_only = evaluate_answer(q, answer, landed=[], stage="collect", attempts=0)
    assert "objects that give out light" in words_only.missing

    result = evaluate_answer(
        q,
        answer,
        landed=[],
        stage="collect",
        attempts=0,
        semantic_landed=["objects that give out light"],
    )
    assert result.landed == [
        "objects that give out light",
        "examples are candles, bulbs and the sun",
    ]
    assert result.complete is True
    assert result.assistant_text == "That's right — you explained it fully."


def test_written_answer_is_accepted_by_recall_without_the_model():
    """Exact recital must advance even when the semantic model is off."""
    q = question()
    result = evaluate_answer(q, q.expected_answer, landed=[], stage="collect", attempts=0)
    assert result.missing == []
    assert result.stage == "followup"
    assert "One more question: Which gas is released?" in result.assistant_text


def test_unrelated_answer_is_not_accepted_by_recall():
    result = evaluate_answer(
        question(),
        "Plants eat soil and sleep at night.",
        landed=[],
        stage="collect",
        attempts=0,
    )
    assert result.complete is False
    assert result.missing


def test_fluent_full_answer_closes_without_a_retell():
    q = question()
    full = "Plants use sunlight, carbon dioxide and water to make food and release oxygen."
    result = evaluate_answer(q, full, landed=[], stage="collect", attempts=0)
    assert result.stage == "followup"
    assert "One more question" in result.assistant_text


def test_semantic_hit_must_be_a_question_label():
    result = evaluate_answer(
        light_question(),
        "A candle gives light.",
        landed=[],
        stage="collect",
        attempts=0,
        semantic_landed=["an invented point"],
    )
    assert "an invented point" not in result.landed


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
