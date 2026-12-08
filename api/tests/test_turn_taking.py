from __future__ import annotations

from app.tutor.engine.tutor_processor import same_turn_text


def test_same_turn_handles_punctuation_and_filler():
    assert same_turn_text("photosynthesis.", "Photosynthesis")
    assert same_turn_text(
        "so photosynthesis is the process in which plants make food",
        "Photosynthesis is the process in which plants make food.",
    )


def test_same_turn_keeps_new_information():
    assert not same_turn_text(
        "and they release oxygen",
        "photosynthesis is the process in which plants make food",
    )
    assert not same_turn_text("oxygen", "carbon dioxide and water")


def test_same_turn_ignores_empty():
    assert not same_turn_text("", "photosynthesis")
    assert not same_turn_text("photosynthesis", "")
