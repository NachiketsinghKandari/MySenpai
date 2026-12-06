from __future__ import annotations

from types import SimpleNamespace

from app.services.dialogue import (
    answer_matches_expected,
    answer_matches_question,
    build_summary,
    evaluate_answer,
    is_comparison_question,
    matched_labels,
    paired_points,
    silence_message,
    spoken_points,
)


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


# --- comparison questions --------------------------------------------------


PRIMARY_1 = "primary industry obtains a product directly from nature"
SECONDARY_1 = "secondary industry takes that product and makes something new"
PRIMARY_2 = "primary industry uses natural resources"
SECONDARY_2 = "secondary industry manufactures goods"


def comparison_chunks() -> list[dict]:
    """Extraction wrote both left points first, as a two-column table."""
    return [
        {
            "label": PRIMARY_1,
            "accepts": ["obtains a product directly from nature"],
            "spoken": "primary industry obtains a product directly from nature",
            "group": "Primary industry",
            "side": "left",
            "pair": 1,
        },
        {
            "label": PRIMARY_2,
            "accepts": ["uses natural resources"],
            "spoken": "primary industry uses natural resources",
            "group": "Primary industry",
            "side": "left",
            "pair": 2,
        },
        {
            "label": SECONDARY_1,
            "accepts": ["takes that product and makes something new"],
            "spoken": "secondary industry takes that product and makes something new",
            "group": "Secondary industry",
            "side": "right",
            "pair": 1,
        },
        {
            "label": SECONDARY_2,
            "accepts": ["manufactures goods"],
            "spoken": "secondary industry manufactures goods",
            "group": "Secondary industry",
            "side": "right",
            "pair": 2,
        },
    ]


def comparison_question():
    return SimpleNamespace(
        id="q-compare",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
        hint="Think about where the raw material first comes from.",
        follow_up=None,
        expected_answer=(
            "Primary industry obtains a product directly from nature. "
            "Secondary industry takes that product and makes something new."
        ),
        recall_chunks=comparison_chunks(),
        traps=[],
    )


def test_a_comparison_question_is_recognised_by_its_chunk_metadata():
    assert is_comparison_question(comparison_question()) is True
    assert is_comparison_question(
        SimpleNamespace(kind="recall", recall_chunks=[{"label": "one"}])
    ) is False
    assert is_comparison_question(
        SimpleNamespace(kind="", recall_chunks=[{"label": "one", "group": "A"}])
    ) is True
    assert is_comparison_question(
        SimpleNamespace(kind="", recall_chunks=[{"label": "one", "side": "left"}])
    ) is True


def test_paired_points_orders_left_and_right_within_each_pair():
    q = comparison_question()
    authored = [chunk["label"] for chunk in q.recall_chunks]
    assert authored == [PRIMARY_1, PRIMARY_2, SECONDARY_1, SECONDARY_2]

    points = paired_points(q)

    assert [chunk["label"] for chunk in points] == [
        PRIMARY_1,
        SECONDARY_1,
        PRIMARY_2,
        SECONDARY_2,
    ]
    # Preserve the source metadata and do not reorder the question in place.
    assert points[0]["group"] == "Primary industry"
    assert points[0]["side"] == "left"
    assert points[1]["side"] == "right"
    assert [chunk["label"] for chunk in q.recall_chunks] == authored
    # Deterministic for the same question.
    assert [chunk["label"] for chunk in paired_points(q)] == [
        PRIMARY_1,
        SECONDARY_1,
        PRIMARY_2,
        SECONDARY_2,
    ]


def test_normal_questions_keep_their_authored_point_order():
    q = question()
    assert paired_points(q) == q.recall_chunks
    assert spoken_points(q) == [
        chunk.get("spoken") or chunk["label"] for chunk in q.recall_chunks
    ]


def test_spoken_points_use_pair_order_only_for_comparisons():
    q = comparison_question()
    assert spoken_points(q) == [
        "primary industry obtains a product directly from nature",
        "secondary industry takes that product and makes something new",
        "primary industry uses natural resources",
        "secondary industry manufactures goods",
    ]


def test_comparison_matching_is_order_free():
    q = comparison_question()
    labels = [chunk["label"] for chunk in q.recall_chunks]

    left_first = (
        "Primary industry obtains a product directly from nature. "
        "Primary industry uses natural resources. "
        "Secondary industry takes that product and makes something new. "
        "Secondary industry manufactures goods."
    )
    right_first = (
        "Secondary industry manufactures goods. "
        "Secondary industry takes that product and makes something new. "
        "Primary industry uses natural resources. "
        "Primary industry obtains a product directly from nature."
    )
    interleaved = (
        "Primary industry obtains a product directly from nature. "
        "Secondary industry takes that product and makes something new. "
        "Primary industry uses natural resources. "
        "Secondary industry manufactures goods."
    )

    for text in (left_first, right_first, interleaved):
        assert matched_labels(q.recall_chunks, text) == labels, text


def test_a_comparison_point_not_yet_said_is_missing_not_wrong():
    q = comparison_question()
    left_side = (
        "Primary industry obtains a product directly from nature. "
        "Primary industry uses natural resources."
    )

    partial = evaluate_answer(q, left_side, landed=[], stage="collect", attempts=0)

    assert partial.landed == [PRIMARY_1, PRIMARY_2]
    assert partial.missing == [SECONDARY_1, SECONDARY_2]
    assert partial.complete is False
    assert partial.trap is None

    full = (
        "Primary industry obtains a product directly from nature. "
        "Secondary industry takes that product and makes something new. "
        "Primary industry uses natural resources. "
        "Secondary industry manufactures goods."
    )
    complete = evaluate_answer(q, full, landed=[], stage="collect", attempts=0)

    assert complete.missing == []
    assert complete.complete is True


def test_comparison_summary_keeps_pair_order():
    q = comparison_question()
    summary = build_summary(
        [q],
        {
            q.id: {
                "landed": [SECONDARY_2, PRIMARY_1, SECONDARY_1, PRIMARY_2],
                "missing": [],
                "complete": True,
            }
        },
    )

    assert summary["questions"][0]["landed"] == [
        PRIMARY_1,
        SECONDARY_1,
        PRIMARY_2,
        SECONDARY_2,
    ]
    assert summary["strengths"] == [
        PRIMARY_1,
        SECONDARY_1,
        PRIMARY_2,
        SECONDARY_2,
    ]
    assert summary["completed_questions"] == 1


# --- side-aware comparison matching ---------------------------------------


INDUSTRY_L1 = "Primary industry obtains a product directly from nature"
INDUSTRY_L2 = "Primary industry can employ many people"
INDUSTRY_L3 = "Primary industry invests a lot of capital"
INDUSTRY_R1 = "Secondary industry takes that product and makes something new"
INDUSTRY_R2 = "Secondary industry does not employ many people"
INDUSTRY_R3 = "Secondary industry invests less capital"

INDUSTRY_LEFT_ALL = (
    "Primary industry: obtains a product directly from nature. "
    "It can employ many people. It invests a lot of capital."
)
INDUSTRY_RIGHT_ALL = (
    "Secondary industry: takes that product and makes something new. "
    "It does not employ many people. It invests less capital."
)
INDUSTRY_LEFT_THEN_RIGHT = f"{INDUSTRY_LEFT_ALL} {INDUSTRY_RIGHT_ALL}"
INDUSTRY_INTERLEAVED = (
    "Primary industry: obtains a product directly from nature. "
    "Secondary industry: takes that product and makes something new. "
    "Primary industry: can employ many people. "
    "Secondary industry: does not employ many people. "
    "Primary industry: invests a lot of capital. "
    "Secondary industry: invests less capital."
)
INDUSTRY_ONE_SIDE_EXPECTED = (
    "Primary industry obtains a product directly from nature. "
    "It can employ many people. It invests a lot of capital."
)
INDUSTRY_FULL_EXPECTED = (
    f"{INDUSTRY_ONE_SIDE_EXPECTED} "
    "Secondary industry takes that product and makes something new. "
    "It does not employ many people. It invests less capital."
)


def industry_chunks() -> list[dict]:
    return [
        {
            "label": INDUSTRY_L1,
            "accepts": [],
            "spoken": "obtains a product directly from nature",
            "group": "Primary industry",
            "side": "left",
            "pair": 1,
        },
        {
            "label": INDUSTRY_R1,
            "accepts": [],
            "spoken": "takes that product and makes something new",
            "group": "Secondary industry",
            "side": "right",
            "pair": 1,
        },
        {
            "label": INDUSTRY_L2,
            "accepts": [],
            "spoken": "employ many people",
            "group": "Primary industry",
            "side": "left",
            "pair": 2,
        },
        {
            "label": INDUSTRY_R2,
            "accepts": [],
            "spoken": "does not employ many people",
            "group": "Secondary industry",
            "side": "right",
            "pair": 2,
        },
        {
            "label": INDUSTRY_L3,
            "accepts": [],
            "spoken": "invests a lot of capital",
            "group": "Primary industry",
            "side": "left",
            "pair": 3,
        },
        {
            "label": INDUSTRY_R3,
            "accepts": [],
            "spoken": "invests less capital",
            "group": "Secondary industry",
            "side": "right",
            "pair": 3,
        },
    ]


def industry_question(*, expected_answer: str = INDUSTRY_FULL_EXPECTED):
    return SimpleNamespace(
        id="q-industry",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
        hint="",
        follow_up=None,
        expected_answer=expected_answer,
        recall_chunks=industry_chunks(),
        traps=[],
    )


def materials_ambiguous_chunks() -> list[dict]:
    """The real two-column row from the materials tests."""
    return [
        {
            "label": "Co-operative Society: Formed by at least 10 persons",
            "accepts": [
                "Formed by at least 10 persons",
                "Co-operative Society Formed by at least 10 persons",
            ],
            "spoken": "Formed by at least 10 persons",
            "group": "Co-operative Society",
            "side": "left",
            "pair": 1,
        },
        {
            "label": "Joint Stock Company: Formed by at least 10 persons",
            "accepts": [
                "Formed by at least 10 persons",
                "Joint Stock Company Formed by at least 10 persons",
            ],
            "spoken": "Formed by at least 10 persons",
            "group": "Joint Stock Company",
            "side": "right",
            "pair": 1,
        },
    ]


def test_a_wrong_side_statement_does_not_credit_the_other_point():
    labels = matched_labels(
        industry_chunks(),
        "Secondary industry obtains a product directly from nature.",
    )

    assert labels == []
    assert INDUSTRY_L1 not in labels


def test_a_wrong_side_semantic_hit_does_not_credit_the_other_point():
    """The LLM must not cross the column either."""
    result = evaluate_answer(
        industry_question(),
        "Secondary industry obtains a product directly from nature.",
        landed=[],
        stage="collect",
        attempts=0,
        semantic_landed=[INDUSTRY_L1],
    )

    assert result.landed == []
    assert INDUSTRY_L1 in result.missing
    assert result.complete is False


def test_a_correct_bare_semantic_hit_still_credits_a_unique_point():
    result = evaluate_answer(
        industry_question(),
        "It gets the product straight from nature.",
        landed=[],
        stage="collect",
        attempts=0,
        semantic_landed=[INDUSTRY_L1],
    )

    assert result.landed == [INDUSTRY_L1]


def test_the_whole_answer_gate_keeps_normal_recall_behavior():
    q = question()

    assert answer_matches_question(q, q.expected_answer) is True
    assert answer_matches_question(q, "Plants use sunlight.") is False


def test_an_ambiguous_bare_point_requires_its_group():
    chunks = materials_ambiguous_chunks()
    left = "Co-operative Society: Formed by at least 10 persons"
    right = "Joint Stock Company: Formed by at least 10 persons"

    # The bare point belongs to both columns, so it credits neither.
    assert matched_labels(chunks, "Formed by at least 10 persons only.") == []

    assert matched_labels(
        chunks, "Co-operative Society formed by at least 10 persons."
    ) == [left]
    assert matched_labels(
        chunks, "Joint Stock Company formed by at least 10 persons."
    ) == [right]


def test_identical_points_credit_each_side_when_both_groups_are_named():
    chunks = materials_ambiguous_chunks()
    left = "Co-operative Society: Formed by at least 10 persons"
    right = "Joint Stock Company: Formed by at least 10 persons"

    text = (
        "Co-operative Society formed by at least 10 persons. "
        "Joint Stock Company formed by at least 10 persons."
    )
    assert matched_labels(chunks, text) == [left, right]


def test_the_nearest_preceding_group_carries_forward():
    labels = matched_labels(industry_chunks(), INDUSTRY_LEFT_ALL)

    assert labels == [INDUSTRY_L1, INDUSTRY_L2, INDUSTRY_L3]
    assert INDUSTRY_R1 not in labels
    assert INDUSTRY_R2 not in labels
    assert INDUSTRY_R3 not in labels


def test_interleaved_and_left_then_right_comparisons_credit_every_point():
    all_labels = [chunk["label"] for chunk in industry_chunks()]

    assert matched_labels(industry_chunks(), INDUSTRY_INTERLEAVED) == all_labels
    assert matched_labels(industry_chunks(), INDUSTRY_LEFT_THEN_RIGHT) == all_labels


def test_a_bare_unique_point_still_credits_without_a_group():
    assert matched_labels(
        industry_chunks(), "It obtains a product directly from nature."
    ) == [INDUSTRY_L1]


def test_one_side_does_not_satisfy_the_whole_answer_shortcut():
    q = industry_question(expected_answer=INDUSTRY_ONE_SIDE_EXPECTED)

    # The old 85% guard would fire on a one-sided expected answer...
    assert answer_matches_expected(
        INDUSTRY_LEFT_ALL, q.expected_answer
    ) is True
    # ...but a comparison must name both columns.
    assert answer_matches_question(q, INDUSTRY_LEFT_ALL) is False

    result = evaluate_answer(
        q, INDUSTRY_LEFT_ALL, landed=[], stage="collect", attempts=0
    )

    assert result.landed == [INDUSTRY_L1, INDUSTRY_L2, INDUSTRY_L3]
    assert result.missing == [INDUSTRY_R1, INDUSTRY_R2, INDUSTRY_R3]
    assert result.complete is False


def test_a_full_comparison_naming_both_groups_completes():
    q = industry_question()
    all_labels = [chunk["label"] for chunk in q.recall_chunks]

    assert answer_matches_question(q, INDUSTRY_LEFT_THEN_RIGHT) is True

    result = evaluate_answer(
        q, INDUSTRY_LEFT_THEN_RIGHT, landed=[], stage="collect", attempts=0
    )

    assert result.landed == all_labels
    assert result.missing == []
    assert result.complete is True
