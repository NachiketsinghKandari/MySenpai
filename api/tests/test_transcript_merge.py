from __future__ import annotations

from app.tutor.text_utils import merge_transcript


def test_keeps_the_final_when_the_partial_is_older():
    assert merge_transcript("plants use sunlight", "plants use") == "plants use sunlight"


def test_takes_the_partial_when_it_repeats_and_continues():
    assert (
        merge_transcript(
            "plants use sunlight",
            "Plants use sunlight and water.",
        )
        == "Plants use sunlight and water."
    )


def test_appends_a_new_segment_the_final_never_carried():
    assert (
        merge_transcript(
            "plants use sunlight and carbon dioxide.",
            "Chlorophyll helps the leaf",
        )
        == "plants use sunlight and carbon dioxide. Chlorophyll helps the leaf"
    )


def test_ignores_empty_inputs():
    assert merge_transcript("", "") == ""
    assert merge_transcript("", "hello") == "hello"
    assert merge_transcript("hello", "") == "hello"
    assert merge_transcript("hello there", "hello there") == "hello there"
