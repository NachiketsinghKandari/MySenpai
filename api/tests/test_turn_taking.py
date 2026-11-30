from __future__ import annotations

from app.services.pipecat_tutor import same_turn_text, transcript_looks_complete


def test_finished_thought_is_complete():
    assert transcript_looks_complete(
        "photosynthesis is the process in which plants make food"
    )
    assert transcript_looks_complete("it is responsible for making food.")


def test_mid_clause_is_not_complete():
    assert not transcript_looks_complete("it is a process in which plants")
    assert not transcript_looks_complete("the green pigment is present in the")
    assert not transcript_looks_complete("plants make food and")
    # Deepgram punctuates every segment, including one cut at a comma pause,
    # so a full stop must not be enough to call the thought finished.
    assert not transcript_looks_complete("it is a process in which plants.")


def test_short_partial_is_not_complete():
    assert not transcript_looks_complete("plants make food")
    assert not transcript_looks_complete("")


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
