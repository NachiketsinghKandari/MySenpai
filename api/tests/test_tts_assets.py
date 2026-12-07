from __future__ import annotations

import array
import math

import pytest

from app.config import Settings
from app.db import init_db
from app.models import Question
from app.services.alignment import ALIGNMENT_VERSION, Alignment
from app.services.coaching import decide, remaining_message, too_short_message
from app.services.object_storage import LocalObjectStorage
from app.services.tts_assets import (
    SAMPLE_RATE,
    cache_key,
    encode_wav,
    ensure_asset,
    lookup_clip,
    spoken_lines,
)
from app.services.word_marks import WordMark


def _tone(seconds: float) -> array.array:
    count = int(SAMPLE_RATE * seconds)
    return array.array(
        "h",
        [int(11000 * math.sin(2 * math.pi * 190 * index / SAMPLE_RATE)) for index in range(count)],
    )


def _wav() -> bytes:
    # Two voiced runs with a clear gap, which is what the word timer anchors on.
    samples = (
        array.array("h", [0] * int(0.15 * SAMPLE_RATE))
        + _tone(0.45)
        + array.array("h", [0] * int(0.25 * SAMPLE_RATE))
        + _tone(0.4)
        + array.array("h", [0] * int(0.1 * SAMPLE_RATE))
    )
    return encode_wav(samples, SAMPLE_RATE)


@pytest.mark.asyncio
async def test_ensure_asset_stores_once_and_reuses_it(monkeypatch, tmp_path):
    init_db()
    storage = LocalObjectStorage(tmp_path)
    settings = Settings(_env_file=None)
    calls: list[str] = []

    async def fake_synthesize(text, language, settings):
        calls.append(text)
        return _wav()

    monkeypatch.setattr("app.services.tts_assets.synthesize_wav", fake_synthesize)

    text = "What is photosynthesis?"
    first = await ensure_asset(text, "en", settings, storage)
    assert first.status == "ready"
    assert first.duration_ms >= 1300
    assert first.marks_schema == 2
    assert first.words["schema"] == 2
    assert first.words["token_count"] == 3
    assert first.words["words"][0]["text"] == "What"
    assert first.words["words"][-1]["end_ms"] <= first.duration_ms
    assert calls == [text]

    second = await ensure_asset(text, "en", settings, storage)
    assert second.id == first.id
    assert calls == [text]  # no second synthesis call

    clip = await lookup_clip(text, "en", settings, storage)
    assert clip is not None
    assert clip.cache_key == cache_key(text, "en", settings)
    assert len(clip.pcm) > 0
    assert clip.words.as_dict() == first.words
    assert clip.duration_ms == first.duration_ms


@pytest.mark.asyncio
async def test_ensure_asset_prefers_the_aligned_marks(monkeypatch, tmp_path):
    init_db()
    storage = LocalObjectStorage(tmp_path)
    settings = Settings(_env_file=None)

    async def fake_synthesize(text, language, settings):
        return _wav()

    async def fake_align(text, wav, language, settings, duration_ms):
        words = text.split()
        step = max(80, duration_ms // (len(words) + 1))
        return Alignment(
            spans=[
                WordMark(
                    index=index,
                    text=word,
                    start_ms=step * (index + 1),
                    end_ms=step * (index + 2),
                )
                for index, word in enumerate(words)
            ],
            method="ordinal",
            ratio=1.0,
        )

    monkeypatch.setattr("app.services.tts_assets.synthesize_wav", fake_synthesize)
    monkeypatch.setattr("app.services.tts_assets.align_wav", fake_align)

    text = "Align this line once?"
    asset = await ensure_asset(text, "en", settings, storage)

    assert asset.marks_source == ALIGNMENT_VERSION
    assert asset.marks_schema == 2
    assert [word["start_ms"] for word in asset.words["words"]] == [
        max(80, asset.duration_ms // 5) * (index + 1) for index in range(4)
    ]
    clip = await lookup_clip(text, "en", settings, storage)
    assert clip is not None
    assert clip.marks_source == ALIGNMENT_VERSION
    assert [word.start_ms for word in clip.words.words] == [
        max(80, asset.duration_ms // 5) * (index + 1) for index in range(4)
    ]


@pytest.mark.asyncio
async def test_a_known_text_in_another_language_is_a_different_asset(monkeypatch, tmp_path):
    init_db()
    storage = LocalObjectStorage(tmp_path)
    settings = Settings(_env_file=None)
    calls: list[str] = []

    async def fake_synthesize(text, language, settings):
        calls.append(language)
        return _wav()

    monkeypatch.setattr("app.services.tts_assets.synthesize_wav", fake_synthesize)
    text = "Photosynthesis kya hota hai?"
    english = await ensure_asset(text, "en", settings, storage)
    hindi = await ensure_asset(text, "hi", settings, storage)
    assert english.id != hindi.id
    assert calls == ["en", "hi"]


def test_spoken_lines_match_the_tutor_segments():
    question = Question(
        prompt="You have nitrogen. What about the other two?",
        hint="Think of a leaf as a kitchen.",
        expected_answer="Plants need nitrogen, phosphorus and potassium.",
        recall_chunks=[{"label": "uses sunlight"}, {"label": "makes food"}],
        key_points=[],
        traps=[],
    )
    lines = spoken_lines(question, "en")
    # The prompt keeps the same beat the live tutor inserts between sentences.
    assert lines[:2] == [
        "You have nitrogen.",
        "What about the other two?",
    ]
    assert "Think of a leaf as a kitchen." in lines
    assert "uses sunlight" in lines
    assert "makes food" in lines
    # The coaching ladder is compiled too, not built at runtime.
    assert "uses sunlight" in lines
    assert "makes food" in lines
    assert "That's right — you explained it fully." in lines
    # A hint that repeats the prompt is not compiled twice.
    assert len(lines) == len(set(lines))


def test_a_correction_is_only_the_point_words():
    question = Question(
        prompt="What is photosynthesis?",
        hint="Think of a kitchen.",
        expected_answer="Plants use sunlight and water to make food.",
        recall_chunks=[
            {"label": "uses sunlight", "cue": "What do plants catch from the sun?"},
            {"label": "makes food", "cue": ""},
            {"label": "releases oxygen", "cue": ""},
        ],
        key_points=[],
        traps=[],
    )
    compiled = set(spoken_lines(question, "en"))

    # Mid-answer, the tutor corrects with the missing point's words.
    line = remaining_message(
        question,
        landed=["uses sunlight"],
        missing=["makes food"],
        language="en",
    )
    assert line == "makes food"
    assert "What about" not in line
    assert "You have" not in line
    assert line in compiled

    # Before anything is said, the tutor repeats the question. A cue question
    # is not a correction and is no longer compiled.
    opening = remaining_message(
        question,
        landed=[],
        missing=["uses sunlight"],
        language="en",
    )
    assert opening == "What is photosynthesis?"
    assert opening in compiled


def test_the_ladder_and_the_short_answer_line_are_words_only():
    question = Question(
        prompt="What is photosynthesis?",
        hint="Think of a kitchen.",
        expected_answer="Plants use sunlight and water to make food.",
        recall_chunks=[
            {"label": "uses sunlight"},
            {"label": "makes food"},
        ],
        key_points=[],
        traps=[],
    )
    compiled = set(spoken_lines(question, "en"))
    assert too_short_message(question, missing=["makes food"]) == "makes food"
    for step in (0, 1):
        decision = decide(
            question,
            landed=[],
            missing=["makes food"],
            stage="collect",
            step=step,
            language="en",
        )
        assert decision.text == "makes food"
        assert "?" not in decision.text
        assert decision.text in compiled
    help_decision = decide(
        question,
        landed=[],
        missing=["makes food"],
        stage="collect",
        step=0,
        reason="explicit_help",
        language="en",
    )
    assert help_decision.text == "makes food"
    assert "Say it with me" not in help_decision.text
    assert help_decision.text in compiled
