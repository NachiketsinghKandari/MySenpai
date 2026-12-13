"""Live Sarvam chunking must never strand a sub-buffer tail.

Regression coverage for the model answer that lost its final word:
"Photosynthesis is ... and release oxygen." is 152 chars, so the old
``max_chunk_length=150`` split it into a 144-char chunk plus a 7-char
remainder below ``min_buffer_size=30``. These tests pin the app-side
splitter and the socket config that replace that split. They are pure
text/config tests: no provider call, no database.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.providers.contracts import TtsRequest
from app.providers.sarvam.streaming_tts import build_live
from app.voice.speech_text import live_tts_chunks

PHOTOSYNTHESIS = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make their own food, which is glucose, "
    "and release oxygen."
)


def test_photosynthesis_answer_has_no_tiny_tail():
    assert len(PHOTOSYNTHESIS) == 152
    chunks = live_tts_chunks(PHOTOSYNTHESIS)

    assert " ".join(chunks) == PHOTOSYNTHESIS
    assert all(len(chunk) >= 30 for chunk in chunks)
    assert all(len(chunk) <= 150 for chunk in chunks)
    assert chunks[-1].endswith("release oxygen.")


def test_short_line_is_one_chunk():
    assert live_tts_chunks("What is photosynthesis?") == ["What is photosynthesis?"]


def test_empty_line_is_no_chunks():
    assert live_tts_chunks("") == []
    assert live_tts_chunks("   ") == []


def test_long_line_every_piece_is_within_bounds_and_words_survive():
    text = " ".join(["word"] * 200)  # 999 chars
    chunks = live_tts_chunks(text)

    assert " ".join(chunks) == text
    assert all(30 <= len(chunk) <= 150 for chunk in chunks)


def test_tail_fix_shifts_words_instead_of_dropping_them():
    # Greedy split leaves a 6-char tail; words must move, not vanish.
    text = ("Leaves make food using sunlight and water. "
            "The food is sent to stems, roots and other parts, and some is stored.")
    chunks = live_tts_chunks(text)

    assert " ".join(chunks) == text
    assert all(len(chunk) >= 30 for chunk in chunks)
    assert chunks[-1].endswith("stored.")


def _settings() -> SimpleNamespace:
    return SimpleNamespace(
        sarvam_api_key="test-key",
        sarvam_tts_model="bulbul:v4-flash",
        sarvam_tts_speaker="aparna_en_edtech",
        sarvam_tts_language="en-IN",
        sarvam_tts_pace=1.2,
        sarvam_tts_pace_indic=1.0,
        tts_cache_enabled=False,
    )


def test_live_config_covers_a_normal_line_without_splitting_it():
    service = build_live(TtsRequest(language="en", settings=_settings()))

    # A normal spoken line fits one server chunk: no 150-char split, no tail.
    assert service._settings.max_chunk_length >= len(PHOTOSYNTHESIS)
    assert service._settings.min_buffer_size == 30
