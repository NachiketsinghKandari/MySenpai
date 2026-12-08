from __future__ import annotations

import array
import hashlib
import math

import pytest

from app.providers.deepgram.word_alignment import ALIGNMENT_VERSION, map_words
from app.voice.speech_assets import SAMPLE_RATE, clip_duration_ms
from app.voice.word_marks import (
    MarksError,
    WordMark,
    WordMarks,
    normalise_marks,
    normalize_text,
    text_sha256,
)
from app.voice.word_timing import word_spans


def _legacy(words: list[str], *, duration_ms: int = 1000) -> list[dict]:
    step = duration_ms // len(words)
    return [
        {
            "i": index,
            "w": word,
            "s": index * step,
            "e": (index + 1) * step,
        }
        for index, word in enumerate(words)
    ]


def _tone(seconds: float) -> array.array:
    count = int(SAMPLE_RATE * seconds)
    return array.array(
        "h",
        [
            int(11000 * math.sin(2 * math.pi * 190 * index / SAMPLE_RATE))
            for index in range(count)
        ],
    )


def test_envelope_round_trips_through_storage():
    text = "What is photosynthesis?"
    marks = WordMarks.build(
        ["What", "is", "photosynthesis?"],
        [120, 318, 560],
        text=text,
        duration_ms=4310,
        source="envelope-v1",
        ends_ms=[318, 560, 1596],
    )

    envelope = marks.as_dict()
    assert envelope == {
        "schema": 2,
        "unit": "ms",
        "epoch": "clip",
        "end": "exclusive",
        "duration_ms": 4310,
        "text_sha256": hashlib.sha256(
            normalize_text(text).encode("utf-8")
        ).hexdigest(),
        "token_count": 3,
        "words": [
            {"index": 0, "text": "What", "start_ms": 120, "end_ms": 318},
            {"index": 1, "text": "is", "start_ms": 318, "end_ms": 560},
            {
                "index": 2,
                "text": "photosynthesis?",
                "start_ms": 560,
                "end_ms": 1596,
            },
        ],
    }

    again = WordMarks.from_storage(
        envelope, text=text, duration_ms=4310, source="envelope-v1"
    )
    assert again.as_dict() == envelope
    assert again.words[1] == WordMark(1, "is", 318, 560)


def test_legacy_list_upgrades_totally_and_idempotently():
    text = "Plants make food."
    words = ["Plants", "make", "food."]
    legacy = _legacy(words)

    upgraded = WordMarks.from_storage(
        legacy, text=text, duration_ms=1200, source=ALIGNMENT_VERSION
    )
    assert [word.text for word in upgraded.words] == words
    assert [word.index for word in upgraded.words] == [0, 1, 2]
    assert upgraded.source == ALIGNMENT_VERSION
    assert upgraded.duration_ms == 1200
    assert upgraded.text_sha256 == text_sha256(text)

    twice = WordMarks.from_storage(
        upgraded.as_dict(), text=text, duration_ms=1200, source=ALIGNMENT_VERSION
    )
    assert twice.as_dict() == upgraded.as_dict()


def test_count_mismatch_is_rejected():
    with pytest.raises(MarksError):
        WordMarks.from_storage(
            _legacy(["one", "two"]),
            text="one two three",
            duration_ms=1000,
            source="legacy",
        )

    envelope = WordMarks.build(
        ["one", "two"], [0, 400], text="one two", duration_ms=1000, source="x"
    ).as_dict()
    envelope["token_count"] = 3
    with pytest.raises(MarksError):
        WordMarks.from_storage(
            envelope, text="one two", duration_ms=1000, source="legacy"
        )


def test_punctuation_duplicates_one_word_and_devanagari_are_kept():
    cases = [
        ("wait — what?", ["wait", "—", "what?"]),
        ("no no no", ["no", "no", "no"]),
        ("sunlight", ["sunlight"]),
        ("हवा पावसाळी पानी", ["हवा", "पावसाळी", "पानी"]),
    ]
    for text, tokens in cases:
        marks = WordMarks.build(
            tokens,
            [index * 100 for index in range(len(tokens))],
            text=text,
            duration_ms=len(tokens) * 100 + 200,
            source="test",
        )
        assert [word.text for word in marks.words] == tokens
        assert marks.token_count == len(tokens)
        assert marks.as_dict()["text_sha256"] == text_sha256(text)


def test_zero_length_span_is_extended_but_not_past_the_next_start():
    marks = WordMarks.build(
        ["a", "b", "c"],
        [100, 300, 600],
        text="a b c",
        duration_ms=900,
        source="test",
        ends_ms=[100, 300, 600],
    )
    assert [(word.start_ms, word.end_ms) for word in marks.words] == [
        (100, 160),
        (300, 360),
        (600, 660),
    ]


def test_end_is_clamped_to_the_pcm_duration():
    marks = WordMarks.build(
        ["a", "b"],
        [100, 500],
        text="a b",
        duration_ms=700,
        source="test",
        ends_ms=[900, 5000],
    )
    assert marks.words[0].end_ms == 500
    assert marks.words[1].end_ms == 700


def test_non_monotonic_starts_are_rejected():
    with pytest.raises(MarksError):
        WordMarks.build(
            ["a", "b", "c"],
            [100, 300, 200],
            text="a b c",
            duration_ms=900,
            source="test",
        )


def test_a_start_past_the_clip_is_rejected_but_a_small_overshoot_is_clamped():
    with pytest.raises(MarksError):
        WordMarks.build(
            ["a", "b"],
            [100, 1030],
            text="a b",
            duration_ms=1000,
            source="test",
        )

    marks = WordMarks.build(
        ["a", "b"],
        [100, 1005],
        text="a b",
        duration_ms=1000,
        source="test",
    )
    assert marks.words[-1].start_ms == 999
    assert marks.words[-1].end_ms == 1000


def test_missing_end_is_rejected():
    legacy = _legacy(["one", "two"])
    del legacy[1]["e"]
    with pytest.raises(MarksError):
        WordMarks.from_storage(
            legacy, text="one two", duration_ms=1000, source="legacy"
        )


def test_unknown_units_are_rejected():
    envelope = WordMarks.build(
        ["one"], [100], text="one", duration_ms=1000, source="x"
    ).as_dict()
    envelope["unit"] = "s"
    with pytest.raises(MarksError):
        WordMarks.from_storage(
            envelope, text="one", duration_ms=1000, source="legacy"
        )


def test_legacy_index_that_disagrees_with_its_position_is_corruption():
    legacy = _legacy(["one", "two"])
    legacy[1]["i"] = 7
    with pytest.raises(MarksError):
        WordMarks.from_storage(
            legacy, text="one two", duration_ms=1000, source="legacy"
        )


def test_text_sha256_uses_normalized_text():
    text = "  What   is\nphotosynthesis? "
    assert text_sha256(text) == hashlib.sha256(
        b"What is photosynthesis?"
    ).hexdigest()
    marks = WordMarks.build(
        normalize_text(text).split(),
        [0, 100, 300],
        text=text,
        duration_ms=1000,
        source="test",
    )
    assert marks.text_sha256 == text_sha256(text)


def test_envelope_estimator_and_alignment_agree_on_the_same_onsets():
    text = "What is photosynthesis?"
    tokens = text.split()
    samples = (
        array.array("h", [0] * int(0.15 * SAMPLE_RATE))
        + _tone(0.45)
        + array.array("h", [0] * int(0.25 * SAMPLE_RATE))
        + _tone(0.40)
        + array.array("h", [0] * int(0.10 * SAMPLE_RATE))
    )
    duration = clip_duration_ms(samples, SAMPLE_RATE)

    estimator = word_spans(
        tokens,
        duration,
        samples,
        SAMPLE_RATE,
        text=text,
        source="envelope-v1",
    )
    alignment = map_words(
        tokens,
        [
            {
                "word": word,
                "start": mark.start_ms / 1000.0,
                "end": mark.end_ms / 1000.0,
                "confidence": 0.9,
            }
            for word, mark in zip(tokens, estimator.words)
        ],
        duration,
        text=text,
    )
    assert alignment is not None
    aligned = WordMarks.build(
        [span.text for span in alignment.spans],
        [span.start_ms for span in alignment.spans],
        text=text,
        duration_ms=duration,
        source=ALIGNMENT_VERSION,
        ends_ms=[span.end_ms for span in alignment.spans],
    )

    assert aligned.duration_ms == estimator.duration_ms
    assert aligned.text_sha256 == estimator.text_sha256
    assert aligned.words == estimator.words


def test_normalise_marks_labels_the_source_only_outside_the_envelope():
    marks = normalise_marks(
        "stt-nova3-v1",
        _legacy(["one"]),
        text="one",
        duration_ms=800,
    )
    assert marks.source == "stt-nova3-v1"
    assert "source" not in marks.as_dict()
    assert "provider" not in marks.as_dict()
