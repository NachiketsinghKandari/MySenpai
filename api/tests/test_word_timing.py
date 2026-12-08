from __future__ import annotations

import array
import io
import math
import wave

from app.config import Settings
from app.services.tts_assets import (
    SAMPLE_RATE,
    TTSClip,
    asset_identity,
    cache_key,
    clip_duration_ms,
    encode_wav,
    normalize_text,
)
from app.services.word_marks import WordMarks
from app.services.word_timing import word_spans, word_starts_from_pcm


def _tone(samples: int, amplitude: int = 12000) -> array.array:
    out = array.array("h")
    for index in range(samples):
        out.append(int(amplitude * math.sin(2 * math.pi * 220 * index / SAMPLE_RATE)))
    return out


def _silence(samples: int) -> array.array:
    return array.array("h", [0] * samples)


def _clip() -> array.array:
    # 200 ms silence, 1 s tone, 300 ms silence, 400 ms tone, 100 ms silence.
    return _silence(int(0.2 * SAMPLE_RATE)) + _tone(SAMPLE_RATE) + _silence(
        int(0.3 * SAMPLE_RATE)
    ) + _tone(int(0.4 * SAMPLE_RATE)) + _silence(int(0.1 * SAMPLE_RATE))


def test_normalize_collapses_whitespace():
    assert normalize_text("  What   is\nphotosynthesis? ") == "What is photosynthesis?"


def test_cache_key_is_stable_and_depends_on_voice_and_language():
    settings = Settings(_env_file=None)
    first = cache_key("What is photosynthesis?", "en", settings)
    assert first == cache_key("What is  photosynthesis?", "en", settings)
    assert first != cache_key("What is photosynthesis?", "hi", settings)
    assert first != cache_key("What is respiration?", "en", settings)

    voice, language_code, model, pace = asset_identity("line", "en", settings)
    assert voice == "ishita_enhi_companion"
    assert language_code == "hi-IN"
    assert model == settings.sarvam_tts_model
    assert pace == settings.sarvam_tts_pace


def test_encode_wav_round_trips_duration():
    samples = _clip()
    data = encode_wav(samples, SAMPLE_RATE)
    with wave.open(io.BytesIO(data), "rb") as handle:
        assert handle.getnchannels() == 1
        assert handle.getsampwidth() == 2
        assert handle.getframerate() == SAMPLE_RATE
        assert handle.getnframes() == len(samples)
    assert clip_duration_ms(samples, SAMPLE_RATE) == 2000


def test_word_timings_anchor_on_a_pause():
    samples = _clip()
    words = ["what", "is", "photo", "synthesis"]
    starts = word_starts_from_pcm(list(samples), SAMPLE_RATE, words)
    assert starts is not None
    assert starts == sorted(starts)
    # The second voiced run is treated as the start of a word.
    assert 1400 <= max(starts) <= 1650

    spans = word_spans(words, 2000, list(samples), SAMPLE_RATE)
    assert [span.text for span in spans.words] == words
    assert spans.words[0].start_ms < spans.words[-1].start_ms
    assert spans.words[-1].end_ms <= 2000
    assert all(
        spans.words[index].end_ms == spans.words[index + 1].start_ms
        for index in range(len(spans.words) - 1)
    )


def test_word_timings_fall_back_when_the_clip_is_quiet():
    assert word_starts_from_pcm([0] * SAMPLE_RATE, SAMPLE_RATE, ["a", "b"]) is None
    spans = word_spans(["a", "b"], 600, [0] * 600, SAMPLE_RATE)
    assert [span.start_ms for span in spans.words] == [0, 300]


def test_slice_keeps_a_little_air_and_stays_inside_the_clip():
    samples = _clip()
    clip = TTSClip(
        cache_key="test",
        text="a b",
        language="en",
        sample_rate=SAMPLE_RATE,
        duration_ms=clip_duration_ms(samples, SAMPLE_RATE),
        words=WordMarks.build(
            ["a", "b"],
            [0, 1000],
            text="a b",
            duration_ms=clip_duration_ms(samples, SAMPLE_RATE),
            source="test",
        ),
        pcm=samples,
    )
    data = clip.slice_wav(1000, 1100, lead_ms=90, tail_ms=120)
    with wave.open(io.BytesIO(data), "rb") as handle:
        duration_ms = handle.getnframes() / handle.getframerate() * 1000
    assert 280 <= duration_ms <= 320
