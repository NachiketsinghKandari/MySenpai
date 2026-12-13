"""Literal continuation windows: hard-coded spans into the authored answer.

Expected strings and indices below are written out in full. They are never
computed by calling the code under test.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.tutor.pedagogy.continuation import (
    advances_answer,
    answer_position,
    continuation_span,
    expected_continuation,
)

ANSWER = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make their own food, which is glucose, "
    "and release oxygen."
)
# Token indices in ANSWER:
#   0 Photosynthesis  1 is        2 the         3 process    4 in
#   5 which           6 green     7 plants      8 use        9 sunlight,
#  10 carbon         11 dioxide  12 and       13 water     14 to
#  15 make           16 their     17 own       18 food,     19 which
#  20 is             21 glucose,  22 and       23 release   24 oxygen.


def _question(answer: str = ANSWER) -> SimpleNamespace:
    return SimpleNamespace(id="q-photosynthesis", expected_answer=answer)


@pytest.mark.parametrize(
    ("heard", "start", "end", "text"),
    [
        (
            "Photosynthesis is the process",
            2,
            8,
            "the process in which green plants",
        ),
        (
            "Photosynthesis is the process in which green plants use sunlight",
            8,
            12,
            "use sunlight, carbon dioxide",
        ),
        (
            "is a process in which green plants use sunlight",
            8,
            12,
            "use sunlight, carbon dioxide",
        ),
        (
            "Photosynthesis is a process green plants use sunlight",
            8,
            12,
            "use sunlight, carbon dioxide",
        ),
        (
            (
                "Photosynthesis is the process in which green plants use sunlight, "
                "carbon dioxide and water"
            ),
            12,
            19,
            "and water to make their own food,",
        ),
        (
            (
                "Photosynthesis is the process in which green plants use sunlight, "
                "carbon dioxide and water to make their own"
            ),
            16,
            22,
            "their own food, which is glucose,",
        ),
        (
            "green plants use sunlight",
            8,
            12,
            "use sunlight, carbon dioxide",
        ),
        (
            "green use sunlight",
            8,
            12,
            "use sunlight, carbon dioxide",
        ),
        (
            "green houses use sunlight",
            8,
            12,
            "use sunlight, carbon dioxide",
        ),
    ],
)
def test_continuation_windows(heard: str, start: int, end: int, text: str) -> None:
    span = continuation_span(_question(), heard)

    assert span is not None
    assert (span.start, span.end, span.text) == (start, end, text)
    assert expected_continuation(_question(), heard) == text


def test_frontier_after_glucose_gets_the_terminal_window() -> None:
    heard = (
        "Photosynthesis is the process in which green plants use sunlight, "
        "carbon dioxide and water to make their own food, which is glucose,"
    )

    span = continuation_span(_question(), heard)

    assert span is not None
    assert (span.start, span.end, span.text) == (20, 25, "is glucose, and release oxygen.")
    assert expected_continuation(_question(), heard) == span.text


def test_frontier_at_the_last_clause_continues_despite_a_wrong_tail() -> None:
    heard = (
        "Photosynthesis is the process in which green plants use sunlight, "
        "carbon dioxide and water to make their own food. "
        "You send, like, carbon dioxide and water."
    )

    span = continuation_span(_question(), heard)

    assert span is not None
    assert span.text == "own food, which is glucose, and release oxygen."


def test_comma_terminated_glue_can_end_a_window() -> None:
    # Regression (13 Dec audit): the window used to reject a comma-ended
    # glue token ("in,") as dangling, so this on-track prefix fell back to
    # the full prompt despite two landed points.
    question = SimpleNamespace(
        id="q-stomata",
        expected_answer=(
            "Stomata are tiny pores on the leaves of plants. "
            "They allow gas exchange: carbon dioxide in, and oxygen out."
        ),
    )
    heard = (
        "Stomata are tiny pores on the leaves of plants. "
        "They allow gas exchange: carbon"
    )

    span = continuation_span(question, heard)

    assert span is not None
    assert (span.start, span.end, span.text) == (
        12,
        19,
        "exchange: carbon dioxide in, and oxygen out.",
    )


def test_unrelated_text_has_no_continuation() -> None:
    assert continuation_span(_question(), "I like pizza and football") is None
    assert answer_position(_question(), "I like pizza and football") == -1


def test_a_large_jump_is_not_a_reliable_frontier() -> None:
    assert continuation_span(_question(), "Photosynthesis oxygen") is None


def test_a_single_matched_word_is_not_enough() -> None:
    assert continuation_span(_question(), "Photosynthesis") is None
    assert answer_position(_question(), "Photosynthesis") == -1


def test_answer_position_reports_the_literal_frontier() -> None:
    question = _question()

    assert answer_position(question, "Photosynthesis is the process") == 3
    assert answer_position(question, "is a process in which green plants use sunlight") == 9
    assert (
        answer_position(
            question,
            "Photosynthesis is the process in which green plants use sunlight, "
            "carbon dioxide and water",
        )
        == 13
    )
    assert (
        answer_position(
            question,
            "Photosynthesis is the process in which green plants use sunlight, "
            "carbon dioxide and water to make their own",
        )
        == 17
    )
    assert (
        answer_position(
            question,
            "Photosynthesis is the process in which green plants use sunlight, "
            "carbon dioxide and water to make their own food, which is glucose,",
        )
        == 21
    )


def test_advances_answer_uses_the_same_frontier() -> None:
    question = _question()

    assert not advances_answer(
        question,
        "Photosynthesis is the process",
        "Photosynthesis is the process, uh, in which",
    )
    assert advances_answer(
        question,
        "Photosynthesis is the process",
        "Photosynthesis is the process in which green plants",
    )
    assert advances_answer(
        question,
        "Photosynthesis is the process",
        "green plants use sunlight",
    )


def test_sentence_boundary_span_is_next_sentence_only() -> None:
    question = _question(
        "Stomata are tiny pores on leaves. They allow gas exchange: "
        "carbon dioxide goes in, oxygen goes out, and water vapour is released."
    )

    span = continuation_span(question, "Stomata are tiny pores on leaves.")

    assert span is not None
    assert (span.start, span.end, span.text) == (6, 9, "They allow gas")
    assert "." not in span.text


def test_hindi_window_ends_on_a_noun_not_dangling_glue() -> None:
    question = _question("पौधे सूर्य के प्रकाश से अपना भोजन बनाते हैं।")

    span = continuation_span(question, "पौधे सूर्य के प्रकाश से", language="hi")

    assert span is not None
    assert (span.start, span.end, span.text) == (3, 7, "प्रकाश से अपना भोजन")
