from __future__ import annotations

from types import SimpleNamespace

from app.seed import QUESTIONS
from app.services.coaching import (
    BANNED_PHRASES,
    MAX_LINE_WORDS,
    advance_message,
    copy_violations,
    decide,
    find_repetition,
    is_explicit_help,
    is_stop_request,
    is_too_short,
    remaining_message,
    silence_may_advance,
    too_short_message,
)
from app.services.dialogue import evaluate_answer, silence_message
from app.services.text import count_words

PHOTOSYNTHESIS = QUESTIONS[0]


def question(data: dict = PHOTOSYNTHESIS) -> SimpleNamespace:
    return SimpleNamespace(
        id=data["id"],
        prompt=data["prompt"],
        hint=data["hint"],
        hint_hi=data.get("hint_hi"),
        hint_hinglish=data.get("hint_hinglish"),
        follow_up=data.get("follow_up"),
        expected_answer=data["expected_answer"],
        recall_chunks=data["recall_chunks"],
        traps=data["traps"],
    )


def labels(data: dict = PHOTOSYNTHESIS) -> list[str]:
    return [chunk["label"] for chunk in data["recall_chunks"]]


# --- signals ---------------------------------------------------------------


def test_two_landed_points_name_the_first_missing_term_and_its_cue():
    q = question()
    landed = ["plants make their own food", "uses sunlight", "takes in carbon dioxide"]
    decision = decide(
        q,
        landed=landed,
        missing=[label for label in labels() if label not in landed],
        stage="collect",
        step=0,
    )
    assert "sunlight" in decision.text
    assert "carbon dioxide" in decision.text
    assert "What about Water" in decision.text
    assert "What comes up from the roots?" in decision.text
    assert decision.step == 1
    assert not decision.awaiting_echo


def test_nothing_landed_uses_the_cue_form_without_a_you_have_clause():
    q = question()
    decision = decide(q, landed=[], missing=labels(), stage="collect", step=0)
    assert decision.text == "What do plants make for themselves?"
    assert "You have" not in decision.text


def test_ladder_is_one_rung_per_stalled_turn_then_the_model():
    q = question()
    missing = labels()

    first = decide(q, landed=[], missing=missing, stage="collect", step=0)
    second = decide(q, landed=[], missing=missing, stage="collect", step=first.step)
    third = decide(q, landed=[], missing=missing, stage="collect", step=second.step)

    assert first.step == 1
    assert second.step == 2
    assert second.text.startswith("What about")
    assert third.step == 3
    assert third.awaiting_echo is True
    assert third.advance is False
    assert "plants making their own food" in third.text
    assert q.expected_answer not in third.text


def test_explicit_help_goes_straight_to_the_model_and_readback():
    q = question()
    result = evaluate_answer(
        q,
        "I don't know",
        landed=[],
        stage="ask",
        attempts=0,
        coach_step=0,
    )
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.meta["coach_step"] == 3
    assert result.meta["awaiting_echo"] is True
    assert result.assistant_text.startswith("Say it with me")


def test_capped_ladder_stays_and_repeats_instead_of_moving_on():
    q = question()
    decision = decide(q, landed=[], missing=labels(), stage="collect", step=3)
    assert decision.advance is False
    assert decision.awaiting_echo is True
    assert decision.text.startswith("Say it with me")
    assert "plants making their own food" in decision.text
    assert q.expected_answer not in decision.text


def test_explicit_help_during_echo_opens_the_full_readback():
    """Saying "I don't know" while repeating must not skip the question."""
    q = question()
    result = evaluate_answer(
        q,
        "I don't know",
        landed=[],
        stage="collect",
        attempts=1,
        awaiting_echo=True,
    )
    assert result.assistant_text == ""
    assert result.meta["awaiting_echo"] is True
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.advance is False


def test_a_two_word_fragment_does_not_start_the_ladder():
    q = question()
    result = evaluate_answer(
        q,
        "blue sky",
        landed=[],
        stage="ask",
        attempts=0,
        coach_step=0,
    )
    assert result.meta["coach_step"] == 0
    assert result.meta.get("coach_reason") is None
    assert "still missing" not in result.assistant_text


def test_a_landed_point_resets_the_ladder():
    q = question()
    # The child was two rungs deep, then added a new idea.
    result = evaluate_answer(
        q,
        "Plants use sunlight.",
        landed=[],
        stage="collect",
        attempts=2,
        coach_step=2,
    )
    assert result.landed == ["uses sunlight"]
    assert result.meta["coach_step"] == 1
    assert result.assistant_text.startswith("You have")


# --- repetition ------------------------------------------------------------


def test_repetition_catches_a_stuttered_word():
    assert find_repetition("the the leaf makes food") == "that"
    assert find_repetition("plants plants use sunlight") == "plants"


def test_repetition_catches_a_word_three_times_in_one_turn():
    assert find_repetition("sunlight sunlight sunlight makes food") == "sunlight"


def test_repetition_catches_the_same_sentence_twice():
    sentence = "photosynthesis is when plants use sunlight and water"
    assert find_repetition(sentence, sentence) is not None


def test_a_repeat_gets_one_line_then_the_next_rung():
    q = question()
    sentence = "plants use sunlight to make food"
    landed = ["plants make their own food", "uses sunlight", "makes glucose or food"]
    repeat = evaluate_answer(
        q,
        sentence,
        landed=landed,
        stage="collect",
        attempts=1,
        coach_step=0,
        previous_text=sentence,
    )
    assert repeat.meta["coach_reason"] == "repeated"
    assert repeat.assistant_text.startswith("You said")
    assert repeat.meta["coach_step"] == 1

    again = evaluate_answer(
        q,
        sentence,
        landed=repeat.landed,
        stage="collect",
        attempts=2,
        coach_step=repeat.meta["coach_step"],
        previous_text=sentence,
    )
    assert again.assistant_text.startswith("What about")


# --- echo ------------------------------------------------------------------


def test_echo_that_covers_the_answer_completes_the_question():
    q = question()
    result = evaluate_answer(
        q,
        q.expected_answer,
        landed=labels(),
        stage="collect",
        attempts=3,
        coach_step=3,
        awaiting_echo=True,
    )
    assert result.complete is True
    assert result.advance is True


def test_echo_with_a_gap_advances_and_records_what_is_missing():
    q = question()
    result = evaluate_answer(
        q,
        "Plants use sunlight and water.",
        landed=["plants make their own food", "uses sunlight", "takes in water"],
        stage="collect",
        attempts=3,
        coach_step=3,
        awaiting_echo=True,
    )
    assert result.complete is False
    assert result.advance is True
    assert "carbon dioxide" in result.assistant_text
    assert "Say it with me:" in result.assistant_text


# --- retell ----------------------------------------------------------------


def test_retell_has_to_contain_the_points_on_its_own():
    q = question()
    result = evaluate_answer(
        q,
        "I cannot remember now.",
        landed=labels(),
        stage="retell",
        attempts=2,
        coach_step=0,
    )
    assert result.stage == "retell"
    assert result.complete is False
    assert result.advance is False
    assert "Say the whole answer" in result.assistant_text


def test_second_stalled_retell_closes_the_question():
    q = question()
    result = evaluate_answer(
        q,
        "I cannot remember now.",
        landed=labels(),
        stage="retell",
        attempts=3,
        coach_step=1,
    )
    assert result.complete is True
    assert result.advance is True


# --- silence ---------------------------------------------------------------


def test_silence_offers_the_same_ladder():
    q = question()
    first = silence_message(q, landed=[], stage="ask", step=0)
    second = silence_message(q, landed=[], stage="ask", step=1)
    assert first == "What do plants make for themselves?"
    assert second.startswith("What about")


# --- copy ------------------------------------------------------------------


def test_spoken_lines_stay_under_the_word_cap_and_free_of_banned_copy():
    q = question()
    lines = [
        decide(q, landed=[], missing=labels(), stage="collect", step=0).text,
        decide(q, landed=["uses sunlight"], missing=labels()[2:], stage="collect", step=0).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=1).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=2).text.replace(
            q.expected_answer, ""
        ),
        decide(q, landed=["uses sunlight"], missing=labels()[1:], stage="collect", step=0, repeated="sunlight").text,
        decide(q, landed=labels(), missing=["takes in water"], stage="retell", step=0).text,
        decide(q, landed=labels(), missing=["takes in water"], stage="retell", step=1).text,
        decide(q, landed=[], missing=labels(), stage="collect", step=3).text,
        too_short_message(q, missing=labels()),
        advance_message(q, missing=labels()[2:]),
    ]
    for line in lines:
        assert line, "a spoken line must not be empty"
        assert count_words(line) <= MAX_LINE_WORDS, line
        assert copy_violations(line) == [], line


def test_banned_phrases_cover_the_old_silence_copy():
    assert "no rush" in BANNED_PHRASES
    assert copy_violations("No rush. You've got this.") == ["no rush", "you've got this"]
    assert "build it together" in copy_violations("Let's build it together.")


def test_pause_nudge_names_only_the_next_missing_part():
    q = question()
    line = remaining_message(q, landed=[labels()[0]], missing=labels()[1:])
    assert line.startswith("You have")
    assert "What about" in line
    assert "build it" not in line.lower()
    assert count_words(line) <= MAX_LINE_WORDS


# --- authored data ---------------------------------------------------------


def test_every_seeded_point_has_a_spoken_form_and_a_cue():
    for data in QUESTIONS:
        for chunk in data["recall_chunks"]:
            assert chunk.get("spoken"), (data["id"], chunk["label"])
            assert chunk.get("cue"), (data["id"], chunk["label"])
            assert count_words(chunk["cue"]) <= 12, chunk["cue"]


def test_signals_are_cheap_and_explicit():
    assert is_too_short("water") is True
    assert is_too_short("plants use sunlight") is False
    assert is_explicit_help("I don't know") is True
    assert is_explicit_help("yaad nahi") is True
    assert is_explicit_help("मला माहीत नाही") is True
    assert is_explicit_help("मला आठवत नाही") is True
    assert is_explicit_help("plants use sunlight") is False


def test_stop_request_is_not_confused_with_content():
    assert is_stop_request("Can we stop?") is True
    assert is_stop_request("stop") is True
    assert is_stop_request("I want to end the session") is True
    assert is_stop_request("okay, let's finish now") is True
    assert is_stop_request("plants stop growing") is False
    assert is_stop_request("the leaf has stopped making food") is False


def test_silence_alone_cannot_close_a_question():
    assert silence_may_advance(0) is False
    assert silence_may_advance(1) is True


def test_uploaded_chapter_without_a_cue_does_not_repeat_the_term():
    """Uploaded chapters have no cue and hint == key_points[0]; do not stutter."""
    chunk = {
        "label": "do not produce light",
        "accepts": ["do not produce light"],
        "spoken": "do not produce light",
        "cue": "",
    }
    q = SimpleNamespace(
        id="q-upload",
        prompt="What are non-luminous objects?",
        hint="do not produce light",
        hint_hi=None,
        hint_hinglish=None,
        follow_up=None,
        expected_answer="They do not produce light.",
        recall_chunks=[chunk],
        traps=[],
    )

    decision = decide(
        q,
        landed=["non-luminous objects"],
        missing=["do not produce light"],
        stage="collect",
        step=0,
        reason="silence",
        default_cue=q.hint,
    )
    line = decision.text.lower()

    assert line.count("do not produce light") == 1
    assert line == "you have non-luminous objects. what about do not produce light?"


def test_the_hint_is_not_attached_to_a_later_missing_point():
    """The hint describes key point 1; do not append it to key point 2."""
    chunks = [
        {"label": "do not produce light", "accepts": [], "spoken": "do not produce light", "cue": ""},
        {"label": "no light of their own", "accepts": [], "spoken": "no light of their own", "cue": ""},
    ]
    q = SimpleNamespace(
        id="q-upload-2",
        prompt="What are non-luminous objects?",
        hint="do not produce light",
        hint_hi=None,
        hint_hinglish=None,
        follow_up=None,
        expected_answer="They do not produce light.",
        recall_chunks=chunks,
        traps=[],
    )
    decision = decide(
        q,
        landed=["do not produce light"],
        missing=["no light of their own"],
        stage="collect",
        step=0,
        reason="silence",
        default_cue=q.hint,
    )
    assert decision.text.lower().count("do not produce light") == 1
    assert decision.text == (
        "You have do not produce light. What about No light of their own?"
    )
