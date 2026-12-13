from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy.coaching import decide
from app.tutor.pedagogy.grading import (
    answer_matches_question,
    build_summary,
    evaluate_answer,
    has_negated_chunk,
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
    labels = matched_labels(
        question().recall_chunks, "Paani aur suraj ki roshni se khaana banate hain"
    )
    assert "uses sunlight" in labels
    assert "uses water" in labels
    assert "makes food" in labels


def test_trap_corrects_the_wrong_claim_and_keeps_the_right_point():
    result = evaluate_answer(
        question(),
        "Plants get food from soil and use sunlight.",
        landed=[],
        stage="ask",
        attempts=0,
    )
    assert result.trap is not None
    assert result.complete is False
    # The correct half of the turn is real progress; only the wrong claim is
    # corrected, in place. It does not erase a point the child did say.
    assert result.landed == ["uses sunlight"]
    # "food" inside "plants get food from soil" must not credit the separate
    # "makes food" point.
    assert "makes food" in result.missing
    assert result.chunk_states["makes food"] == "wrong"


def test_a_trap_with_a_grammar_slip_is_still_caught():
    result = evaluate_answer(
        question(),
        "Plants gets foods from soils and use sunlight.",
        landed=[],
        stage="ask",
        attempts=0,
    )

    assert result.trap is not None
    assert "uses sunlight" in result.landed
    assert "makes food" in result.missing
    assert result.chunk_states["makes food"] == "wrong"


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
    assert result.assistant_text == "use sunlight, carbon dioxide"
    assert q.expected_answer not in result.assistant_text


def test_an_umbrella_point_is_credited_when_its_parts_land():
    """`gas exchange` is covered by saying both gas directions."""
    q = SimpleNamespace(
        id="q-stomata",
        prompt="What are stomata?",
        follow_up=None,
        expected_answer=(
            "Stomata are tiny pores. They allow gas exchange: carbon dioxide "
            "goes in, oxygen goes out."
        ),
        recall_chunks=[
            {"label": "tiny pores", "accepts": ["pores", "stomata"]},
            {
                "label": "gas exchange",
                "accepts": ["gas exchange"],
                "implied_by": ["carbon dioxide in", "oxygen out"],
            },
            {"label": "carbon dioxide in", "accepts": ["carbon dioxide in"]},
            {"label": "oxygen out", "accepts": ["oxygen out"]},
        ],
        traps=[],
    )

    result = evaluate_answer(
        q,
        "Stomata are tiny pores. Carbon dioxide goes in and oxygen goes out.",
        landed=[],
        stage="ask",
        attempts=0,
    )

    assert "gas exchange" in result.landed
    assert "gas exchange" not in result.missing


def test_naming_every_point_in_one_terse_turn_succeeds_within_budget():
    terse = "Sunlight, carbon dioxide, water, food, oxygen."
    first = evaluate_answer(question(), terse, landed=[], stage="ask", attempts=0)
    assert first.stage == "complete"
    assert first.complete is True
    assert first.advance is True
    assert first.assistant_text == "That's right — you explained it fully."
    assert first.landed == [
        "uses sunlight",
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]
    assert first.missing == []
    assert first.completion is not None
    assert first.completion.reason == "complete"
    assert first.completion.missing == ()


def light_question():
    return SimpleNamespace(
        id="q-light",
        prompt="What are luminous objects?",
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


def test_a_paraphrase_is_corrected_in_place_not_credited():
    """Rote recitation: "glow and produce light" is a near miss, not exact."""
    q = light_question()
    answer = (
        "Luminous objects are objects which glow and produce light. "
        "Examples are candles, bulbs and the sun."
    )

    result = evaluate_answer(q, answer, landed=[], stage="collect", attempts=0)
    assert result.landed == ["examples are candles, bulbs and the sun"]
    assert result.missing == ["objects that give out light"]
    assert result.chunk_states["objects that give out light"] == "near"
    # Echo the child's "objects", then nudge only the next words. No
    # "almost", no "say it exactly", and not the whole point.
    assert result.assistant_text == "Objects give out light."

    fixed = evaluate_answer(
        q,
        "objects that give out light",
        landed=result.landed,
        stage=result.stage,
        attempts=1,
        chunk_states=result.chunk_states,
        correction_tries=result.meta["correction_tries"],
    )
    # Both points covered in collect within budget: success, shown once.
    assert fixed.stage == "complete"
    assert fixed.complete is True
    assert fixed.advance is True
    assert fixed.assistant_text == "That's right — you explained it fully."
    assert fixed.landed == [
        "objects that give out light",
        "examples are candles, bulbs and the sun",
    ]
    assert fixed.missing == []
    assert fixed.completion is not None
    assert fixed.completion.reason == "complete"
    assert fixed.completion.missing == ()


def test_a_full_recital_succeeds_within_budget_without_the_model():
    """A completed recitation within budget succeeds; the plan shows it once."""
    q = question()
    result = evaluate_answer(q, q.expected_answer, landed=[], stage="collect", attempts=0)
    assert result.missing == []
    assert result.stage == "complete"
    assert result.complete is True
    assert result.advance is True
    assert result.assistant_text == "That's right — you explained it fully."
    assert result.landed == [
        "uses sunlight",
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]
    assert result.completion is not None
    assert result.completion.reason == "complete"
    assert result.completion.answer == q.expected_answer
    assert result.completion.missing == ()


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


def test_silence_after_an_attempt_gives_the_prompt_without_advancing():
    text = silence_message(question(), landed=["uses sunlight"], stage="collect")
    assert text == "What is photosynthesis?"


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


def test_summary_uses_the_sessions_language_prompt():
    q = question()
    q.prompt_hi = "प्रकाश संश्लेषण क्या है?"
    summary = build_summary(
        [q],
        {
            q.id: {
                "landed": [chunk["label"] for chunk in q.recall_chunks],
                "missing": [],
                "complete": False,
            }
        },
        language="hi",
    )

    assert summary["questions"][0]["prompt"] == "प्रकाश संश्लेषण क्या है?"
    assert summary["questions"][0]["prompt"] != q.prompt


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
    assert (
        is_comparison_question(SimpleNamespace(kind="recall", recall_chunks=[{"label": "one"}]))
        is False
    )
    assert (
        is_comparison_question(
            SimpleNamespace(kind="", recall_chunks=[{"label": "one", "group": "A"}])
        )
        is True
    )
    assert (
        is_comparison_question(
            SimpleNamespace(kind="", recall_chunks=[{"label": "one", "side": "left"}])
        )
        is True
    )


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
    assert spoken_points(q) == [chunk.get("spoken") or chunk["label"] for chunk in q.recall_chunks]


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
    assert complete.stage == "complete"
    assert complete.assistant_text == "That's right — you explained it fully."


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

    assert matched_labels(chunks, "Co-operative Society formed by at least 10 persons.") == [left]
    assert matched_labels(chunks, "Joint Stock Company formed by at least 10 persons.") == [right]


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
    assert matched_labels(industry_chunks(), "It obtains a product directly from nature.") == [
        INDUSTRY_L1
    ]


def test_one_side_does_not_satisfy_the_whole_answer_shortcut():
    q = industry_question(expected_answer=INDUSTRY_ONE_SIDE_EXPECTED)

    # One side is not the whole comparison, even when it is written fluently.
    assert answer_matches_question(q, INDUSTRY_LEFT_ALL) is False

    result = evaluate_answer(q, INDUSTRY_LEFT_ALL, landed=[], stage="collect", attempts=0)

    assert result.landed == [INDUSTRY_L1, INDUSTRY_L2, INDUSTRY_L3]
    assert result.missing == [INDUSTRY_R1, INDUSTRY_R2, INDUSTRY_R3]
    assert result.complete is False


def test_a_full_comparison_naming_both_groups_succeeds():
    q = industry_question()
    all_labels = [chunk["label"] for chunk in q.recall_chunks]

    assert answer_matches_question(q, INDUSTRY_LEFT_THEN_RIGHT) is True

    result = evaluate_answer(q, INDUSTRY_LEFT_THEN_RIGHT, landed=[], stage="collect", attempts=0)

    assert result.landed == all_labels
    assert result.missing == []
    assert result.complete is True
    assert result.stage == "complete"


def test_a_wholly_wrong_comparison_turn_gets_no_verdict():
    result = evaluate_answer(
        industry_question(),
        "purple elephant",
        landed=[],
        stage="collect",
        attempts=1,
        coach_step=1,
    )
    assert "That is not the right answer." not in result.assistant_text
    assert result.meta["coach_reason"] != "super_wrong"


# --- in-place chunk correction --------------------------------------------


def industry_home_question():
    return SimpleNamespace(
        id="q-home-industry",
        prompt="Why are small industries important?",
        follow_up=None,
        expected_answer=("Small industries are attached to home and provide work in villages."),
        recall_chunks=[
            {
                "label": "small industries are attached to home",
                "accepts": [],
                "spoken": "small industries are attached to home",
            },
            {
                "label": "provide work in villages",
                "accepts": ["give work in villages"],
                "spoken": "provide work in villages",
            },
        ],
        traps=[],
    )


def test_a_near_miss_is_corrected_in_place_and_then_lands():
    q = industry_home_question()
    first = evaluate_answer(q, "industries are near home", landed=[], stage="collect", attempts=0)

    assert first.landed == []
    assert first.chunk_states["small industries are attached to home"] == "near"
    # The first divergence is the missing "small", so the correction is the
    # full point once. A partial "Industries are attached…" would leave the
    # child yellow and force a second loop.
    assert first.assistant_text == "Small industries are attached to home."
    assert q.expected_answer not in first.assistant_text
    assert "Say the whole answer" not in first.assistant_text
    assert "Almost" not in first.assistant_text
    assert "exactly" not in first.assistant_text.lower()

    fixed = evaluate_answer(
        q,
        "small industries are attached to home",
        landed=first.landed,
        stage=first.stage,
        attempts=1,
        chunk_states=first.chunk_states,
        correction_tries=first.meta["correction_tries"],
    )
    assert fixed.landed == ["small industries are attached to home"]
    assert fixed.chunk_states["small industries are attached to home"] == "correct"
    # The continuation gives two content words, then the child supplies the
    # rest of the point ("in villages").
    assert "provide work" in fixed.assistant_text
    assert "Say the whole answer" not in fixed.assistant_text

    done = evaluate_answer(
        q,
        "give work in villages",
        landed=fixed.landed,
        stage=fixed.stage,
        attempts=2,
        chunk_states=fixed.chunk_states,
        correction_tries=fixed.meta["correction_tries"],
    )
    # Both points covered in collect within budget: success.
    assert done.stage == "complete"
    assert done.complete is True
    assert done.missing == []
    assert done.assistant_text == "That's right — you explained it fully."


def test_a_near_miss_at_step_one_is_corrected_in_place_without_the_verdict():
    q = industry_home_question()
    result = evaluate_answer(
        q,
        "industries are near home",
        landed=[],
        stage="collect",
        attempts=1,
        coach_step=1,
    )
    assert result.assistant_text == "Small industries are attached to home."
    assert result.chunk_states["small industries are attached to home"] == "near"
    assert result.meta["coach_reason"] == "correct_in_place"
    assert "That is not the right answer." not in result.assistant_text


def test_a_repeated_near_miss_gets_a_stronger_line_not_silence():
    """A child who says the same wrong words twice still hears the point.

    The correction is the point's own words, so the retry is the same line.
    The tutor allows that one repeat instead of treating it as a loop.
    """
    q = industry_home_question()
    label = "small industries are attached to home"
    first = evaluate_answer(q, "industries are near home", landed=[], stage="collect", attempts=0)
    second = evaluate_answer(
        q,
        "industries are near home",
        landed=first.landed,
        stage=first.stage,
        attempts=1,
        chunk_states=first.chunk_states,
        correction_tries=first.meta["correction_tries"],
    )

    assert first.assistant_text == "Small industries are attached to home."
    assert second.assistant_text == "small industries are attached to home"
    assert second.chunk_states[label] == "near"
    assert second.meta["correction_tries"][label] == 2


def test_fillers_and_small_grammar_slips_still_count_as_recitation():
    """Umms, ahs and "industry/industries" are not content errors."""
    q = industry_home_question()
    label = "small industries are attached to home"
    result = evaluate_answer(
        q,
        "um small industry, uh, are attach to home",
        landed=[],
        stage="collect",
        attempts=0,
    )

    assert result.landed == [label]
    assert result.chunk_states[label] == "correct"
    assert label not in result.missing


def test_a_grammar_slip_does_not_credit_a_different_content_word():
    """Leniency on inflection must not reopen the "near home" hole."""
    q = industry_home_question()
    label = "small industries are attached to home"
    result = evaluate_answer(
        q,
        "small industry are near home",
        landed=[],
        stage="collect",
        attempts=0,
    )

    assert result.landed == []
    assert result.chunk_states[label] == "near"
    assert "Small industries are attached to home." in result.assistant_text


def test_a_negated_point_is_wrong_not_near():
    q = industry_home_question()
    result = evaluate_answer(
        q,
        "small industry are not attach to home",
        landed=[],
        stage="collect",
        attempts=0,
    )

    label = "small industries are attached to home"
    assert result.chunk_states[label] == "wrong"
    # A negation is a contradiction, so the recast gives the point from its
    # start rather than echoing a phrase that contains the wrong "not".
    assert result.assistant_text == "Small industries are attached to home."


def test_the_correction_budget_ends_in_practice_not_a_loop():
    q = industry_home_question()
    label = "small industries are attached to home"
    landed: list[str] = []
    states: dict[str, str] = {}
    tries: dict[str, int] = {}
    result = None
    for attempt in range(3):
        result = evaluate_answer(
            q,
            "industries are near home",
            landed=landed,
            stage="collect",
            attempts=attempt,
            chunk_states=states,
            correction_tries=tries,
        )
        landed = result.landed
        states = result.chunk_states
        tries = result.meta["correction_tries"]

    assert result is not None
    assert result.advance is False
    assert result.complete is False
    assert result.chunk_states[label] == "wrong"
    assert label in result.missing
    assert result.assistant_text == "to home and provide work"

    # The remaining point landing does not rescue the capped point: the
    # question closes for practice with the capped point still red.
    finished = evaluate_answer(
        q,
        "provide work in villages",
        landed=result.landed,
        stage=result.stage,
        attempts=3,
        chunk_states=result.chunk_states,
        correction_tries=result.meta["correction_tries"],
    )
    assert finished.advance is True
    assert finished.complete is False
    assert finished.assistant_text == ("Let's keep this point for practice. Next question.")
    assert finished.completion is not None
    assert finished.completion.reason == "practice"
    assert finished.completion.missing == ("small industries are attached to home",)


def test_points_built_up_over_turns_succeed_not_a_retell():
    labels = [
        "uses sunlight",
        "takes carbon dioxide",
        "takes water",
        "makes food",
        "releases oxygen",
        "happens in leaves",
        "needs chlorophyll",
        "happens in daylight",
    ]
    q = SimpleNamespace(
        id="q-many-points",
        prompt="Explain photosynthesis.",
        follow_up=None,
        expected_answer=" ".join(labels),
        recall_chunks=[{"label": label, "accepts": [], "spoken": label} for label in labels],
        traps=[],
    )

    partial = evaluate_answer(q, " ".join(labels[:6]), landed=[], stage="collect", attempts=0)
    assert partial.landed == labels[:6]
    assert partial.missing == labels[6:]
    assert partial.advance is False
    assert "Say the whole answer" not in partial.assistant_text

    complete = evaluate_answer(
        q,
        " ".join(labels[6:]),
        landed=partial.landed,
        stage=partial.stage,
        attempts=1,
        chunk_states=partial.chunk_states,
        correction_tries=partial.meta["correction_tries"],
    )
    assert complete.complete is True
    assert complete.stage == "complete"
    assert complete.missing == []
    assert complete.landed == labels
    assert complete.assistant_text == "That's right — you explained it fully."


def test_progress_exposes_each_chunk_state_for_the_live_rail():
    from app.api_serializers import progress_out
    from app.database_models import QuestionProgress

    q = industry_home_question()
    progress = QuestionProgress(
        id="prg-rail",
        session_id="ses-rail",
        question_id=q.id,
        stage="collect",
        attempts=1,
        landed_labels=["provide work in villages"],
        missing_labels=["small industries are attached to home"],
        chunk_states={
            "small industries are attached to home": "near",
            "provide work in villages": "correct",
        },
        complete=False,
    )

    payload = progress_out(progress, q)

    assert [(chunk.label, chunk.text, chunk.state) for chunk in payload.chunks] == [
        (
            "small industries are attached to home",
            "small industries are attached to home",
            "near",
        ),
        ("provide work in villages", "provide work in villages", "correct"),
    ]


def test_a_short_alias_does_not_credit_a_second_point_inside_one_phrase():
    from app.seed import QUESTIONS

    data = next(item for item in QUESTIONS if item["id"] == "q-photosynthesis")
    labels = matched_labels(data["recall_chunks"], "plants making their own food")

    assert labels == ["plants make their own food"]


# --- budget outcomes: success within budget, practice when spent ------------


def six_point_question():
    labels = [f"point {index}" for index in range(6)]
    return SimpleNamespace(
        id="q-six",
        prompt="Name the six points.",
        follow_up=None,
        expected_answer=" ".join(f"word{index}" for index in range(6)),
        recall_chunks=[
            {"label": label, "accepts": [f"word{index}"], "spoken": f"word{index}"}
            for index, label in enumerate(labels)
        ],
        traps=[
            {
                "wrong_claim": "word9 mistake",
                "accepts": ["word9 mistake"],
                "correction": "That wrong claim is not the answer.",
            }
        ],
    )


def test_guided_completion_within_budget_keeps_the_assisted_trace():
    result = evaluate_answer(
        six_point_question(),
        "word0 word1 word2 word3 word4 word5",
        landed=[],
        stage="collect",
        attempts=1,
        coach_step=1,
    )
    assert result.stage == "complete"
    assert result.complete is True
    assert result.advance is True
    assert result.landed == ["point 0", "point 1", "point 2", "point 3", "point 4", "point 5"]
    assert result.missing == []
    # The coach helped before this turn, so the stored states keep the
    # assisted trace: the review ladder reads it as a partial and keeps the
    # question due today, instead of pushing the next due date out.
    assert result.chunk_states == {
        "point 0": "assisted",
        "point 1": "assisted",
        "point 2": "assisted",
        "point 3": "assisted",
        "point 4": "assisted",
        "point 5": "assisted",
    }
    assert result.assistant_text == "That's right — you explained it fully."
    assert result.completion is not None
    assert result.completion.reason == "complete"
    assert result.completion.missing == ()


def test_spent_budget_at_completion_goes_to_practice_with_pre_assist_credit():
    q = question()
    result = evaluate_answer(
        q,
        q.expected_answer,
        landed=["uses sunlight"],
        stage="collect",
        attempts=3,
        coach_step=3,
        chunk_states={"uses sunlight": "correct"},
    )

    assert result.stage == "complete"
    assert result.complete is False
    assert result.advance is True
    assert result.landed == ["uses sunlight"]
    assert result.missing == [
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]
    assert result.chunk_states == {
        "uses sunlight": "correct",
        "takes in carbon dioxide": "assisted",
        "uses water": "assisted",
        "makes food": "assisted",
        "releases oxygen": "assisted",
    }
    assert result.meta["coach_reason"] == "capped"
    assert result.assistant_text == q.expected_answer
    assert result.completion is not None
    assert result.completion.reason == "practice"
    assert result.completion.missing == (
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    )


def test_spent_budget_with_nothing_landed_keeps_assisted_states():
    result = evaluate_answer(
        six_point_question(),
        "word0 word1 word2 word3 word4 word5",
        landed=[],
        stage="collect",
        attempts=3,
        coach_step=3,
    )

    assert result.stage == "complete"
    assert result.complete is False
    assert result.advance is True
    assert result.landed == []
    assert result.missing == ["point 0", "point 1", "point 2", "point 3", "point 4", "point 5"]
    assert result.chunk_states == {
        "point 0": "assisted",
        "point 1": "assisted",
        "point 2": "assisted",
        "point 3": "assisted",
        "point 4": "assisted",
        "point 5": "assisted",
    }
    assert result.meta["coach_reason"] == "capped"
    assert result.completion is not None
    assert result.completion.reason == "practice"
    assert result.completion.missing == (
        "point 0",
        "point 1",
        "point 2",
        "point 3",
        "point 4",
        "point 5",
    )


def test_summary_credit_matches_success_and_practice_outcomes():
    q = question()
    success = evaluate_answer(
        q, q.expected_answer, landed=[], stage="collect", attempts=0, coach_step=0
    )
    success_summary = build_summary(
        [q],
        {
            q.id: {
                "landed": success.landed,
                "missing": success.missing,
                "chunk_states": success.chunk_states,
                "complete": success.complete,
            }
        },
    )
    assert success_summary["completed_questions"] == 1
    assert success_summary["strengths"] == [
        "uses sunlight",
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]
    assert success_summary["grow"] == []
    assert success_summary["questions"][0]["complete"] is True
    assert success_summary["questions"][0]["landed"] == [
        "uses sunlight",
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]
    assert success_summary["questions"][0]["missing"] == []

    capped = evaluate_answer(
        q,
        q.expected_answer,
        landed=["uses sunlight"],
        stage="collect",
        attempts=3,
        coach_step=3,
        chunk_states={"uses sunlight": "correct"},
    )
    capped_summary = build_summary(
        [q],
        {
            q.id: {
                "landed": capped.landed,
                "missing": capped.missing,
                "chunk_states": capped.chunk_states,
                "complete": capped.complete,
            }
        },
    )
    assert capped_summary["completed_questions"] == 0
    assert capped_summary["strengths"] == ["uses sunlight"]
    assert capped_summary["grow"] == [
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]
    assert capped_summary["questions"][0]["complete"] is False
    assert capped_summary["questions"][0]["landed"] == ["uses sunlight"]
    assert capped_summary["questions"][0]["missing"] == [
        "takes in carbon dioxide",
        "uses water",
        "makes food",
        "releases oxygen",
    ]


def test_has_negated_chunk_true_for_negated_point():
    chunks = [
        {"label": "uses sunlight", "spoken": "use sunlight"},
        {"label": "glucose", "spoken": "glucose"},
    ]
    assert has_negated_chunk(chunks, "Plants do not use sunlight") is True


def test_has_negated_chunk_false_for_affirmative_point():
    chunks = [{"label": "uses sunlight", "spoken": "use sunlight"}]
    assert has_negated_chunk(chunks, "Plants use sunlight") is False


def test_has_negated_chunk_false_for_one_token_point():
    chunks = [{"label": "glucose", "spoken": "glucose"}]
    assert has_negated_chunk(chunks, "not glucose") is False


def test_force_practice_closes_as_practice_with_next_question_reason():
    result = evaluate_answer(
        question(),
        "next question",
        landed=["uses sunlight"],
        stage="collect",
        attempts=0,
        chunk_states={"uses sunlight": "correct"},
        force_practice=True,
    )
    assert result.meta["coach_reason"] == "next_question"
    assert result.meta["attempts"] == 1
    assert result.landed == ["uses sunlight"]
    assert result.complete is False
    assert result.completion is not None
    assert result.completion.reason == "practice"


def test_explicit_help_without_force_practice_keeps_explicit_help_reason():
    result = evaluate_answer(
        question(),
        "I don't know",
        landed=[],
        stage="collect",
        attempts=0,
        force_practice=False,
    )
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.completion is not None
    assert result.completion.reason == "practice"


def test_comparison_stall_evaluate_uses_ladder_not_continuation():
    heard = "Primary industry obtains a product directly from nature"
    result = evaluate_answer(
        industry_question(), heard, landed=[], stage="collect", attempts=0
    )
    # The frontier would continue "that product and makes something new.";
    # a comparison must get the stall ladder (the prompt at step 0) instead.
    assert result.assistant_text == "Distinguish between primary and secondary industry."
    decided = decide(
        industry_question(),
        landed=result.landed,
        missing=result.missing,
        stage="collect",
        step=0,
        heard=heard,
        comparison=True,
    )
    assert decided.text == "Distinguish between primary and secondary industry."
    # Non-comparison control: the same frontier lane continues on-track text.
    control = decide(
        question(),
        landed=[],
        missing=[chunk["label"] for chunk in question().recall_chunks],
        stage="collect",
        step=0,
        heard="Plants use sunlight, carbon dioxide",
        comparison=False,
    )
    assert control.text != ""
