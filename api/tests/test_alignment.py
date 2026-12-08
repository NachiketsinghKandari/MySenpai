from __future__ import annotations

import pytest

from app.settings import Settings
from app.providers.deepgram.word_alignment import align_wav, map_words, words_from_response


def _asr(word: str, start: float, end: float | None = None, confidence: float = 0.9):
    return {
        "word": word,
        "start": start,
        "end": start if end is None else end,
        "confidence": confidence,
    }


def test_equal_counts_map_by_position_despite_misspellings():
    source = ["हवा", "पावसाळी", "पानी", "ढग"]
    asr = [
        _asr("हवा", 0.2),
        _asr("पावसाई", 0.9),
        _asr("पानी", 1.6),
        _asr("ढग", 2.2),
    ]

    alignment = map_words(source, asr, 2600)

    assert alignment is not None
    assert alignment.method == "ordinal"
    assert [span.start_ms for span in alignment.spans] == [200, 900, 1600, 2200]
    # The authored token is kept, not the transcript's spelling.
    assert alignment.spans[1].text == "पावसाळी"


def test_a_one_word_line_uses_the_first_onset_even_when_asr_splits_it():
    alignment = map_words(
        ["sunlight"], [_asr("sun", 0.1), _asr("light", 0.35)], 800
    )

    assert alignment is not None
    assert alignment.method == "single"
    assert alignment.spans[0].start_ms == 100
    assert alignment.spans[0].end_ms == 800


def test_equal_counts_trust_position_even_when_words_are_misheard():
    source = ["takes", "in", "carbon", "dioxide"]
    asr = [
        _asr("take", 0.0),
        _asr("sin", 0.24),
        _asr("carbon", 0.4),
        _asr("dioxide", 0.8),
    ]

    alignment = map_words(source, asr, 1400)

    assert alignment is not None
    assert alignment.method == "ordinal"
    assert [span.start_ms for span in alignment.spans] == [0, 240, 400, 800]


def test_a_short_line_tolerates_a_merged_word():
    source = ["which", "bacterium", "lives", "in", "dal", "roots"]
    asr = [
        _asr("which", 0.0),
        _asr("bacterium", 0.24),
        _asr("lives", 0.8),
        _asr("in", 1.2),
        _asr("dalroots", 1.28),
    ]

    alignment = map_words(source, asr, 2000)

    assert alignment is not None
    assert alignment.method == "aligned"
    starts = [span.start_ms for span in alignment.spans]
    assert starts[:4] == [0, 240, 800, 1200]
    assert 1200 < starts[4] < starts[5] < 2000


def test_a_short_line_tolerates_one_misspelt_token():
    source = ["कुत्र्याला", "काय", "म्हणतात?"]
    asr = [_asr("कुत्र्याला", 0.2), _asr("काय", 0.8), _asr("म्हणतात", 1.4)]

    alignment = map_words(source, asr, 2200)

    assert alignment is not None
    assert alignment.method == "ordinal"
    assert [span.start_ms for span in alignment.spans] == [200, 800, 1400]


def test_equal_counts_with_a_drop_and_an_insert_are_not_shifted():
    source = [
        "plants",
        "do",
        "not",
        "make",
        "food",
        "today",
        "using",
        "sunlight",
        "and",
        "water",
    ]
    asr = [
        _asr("plants", 0.1),
        _asr("make", 0.8),
        _asr("food", 1.4),
        _asr("today", 2.0),
        _asr("using", 2.6),
        _asr("sunlight", 3.2),
        _asr("and", 3.8),
        _asr("water", 4.4),
        _asr("uh", 5.0),
        _asr("ok", 5.4),
    ]

    alignment = map_words(source, asr, 6000)

    assert alignment is not None
    # Counts are equal (10/10), but "do"/"not" were dropped and two ASR-only
    # words were appended. Position 3 must still be "make", not "food".
    assert alignment.method == "aligned"
    starts = [span.start_ms for span in alignment.spans]
    assert starts[3:] == [800, 1400, 2000, 2600, 3200, 3800, 4400]
    assert starts[0] == 100
    assert 100 < starts[1] < starts[2] < 800


def test_equal_counts_but_a_length_outlier_do_not_use_ordinal():
    source = ["plants", "do", "not", "make", "food", "today", "using", "sunlight"]
    asr = [
        _asr("plants", 0.1),
        _asr("photosynthesis", 0.8),
        _asr("not", 1.4),
        _asr("make", 2.0),
        _asr("food", 2.6),
        _asr("today", 3.2),
        _asr("using", 3.8),
        _asr("sunlight", 4.4),
    ]

    alignment = map_words(source, asr, 5000)

    assert alignment is not None
    assert alignment.method == "aligned"


def test_an_asr_insertion_does_not_shift_later_words():
    source = ["green", "plants", "do", "not", "make", "food", "today"]
    asr = [
        _asr("green", 0.1),
        _asr("plants", 0.5),
        _asr("dont", 1.0),
        _asr("make", 2.0),
        _asr("food", 2.8),
        _asr("today", 3.4),
    ]

    alignment = map_words(source, asr, 4000)

    assert alignment is not None
    assert alignment.method == "aligned"
    # "do" and "not" share the "dont" window; "make" still starts at 2.0.
    assert [span.start_ms for span in alignment.spans[2:]] == [
        1000,
        1500,
        2000,
        2800,
        3400,
    ]


def test_a_dropped_source_word_is_interpolated_between_neighbours():
    source = ["plants", "make", "food", "today"]
    asr = [_asr("plants", 0.2), _asr("food", 1.6), _asr("today", 2.2)]

    alignment = map_words(source, asr, 2600)

    assert alignment is not None
    starts = [span.start_ms for span in alignment.spans]
    assert starts[0] == 200 and starts[2] == 1600 and starts[3] == 2200
    assert 200 < starts[1] < 1600


def test_an_asr_only_word_is_ignored():
    source = ["plants", "make", "food"]
    asr = [_asr("plants", 0.2), _asr("uh", 0.9), _asr("make", 1.3), _asr("food", 2.0)]

    alignment = map_words(source, asr, 2400)

    assert alignment is not None
    assert [span.start_ms for span in alignment.spans] == [200, 1300, 2000]


def test_a_transcript_that_does_not_match_falls_back():
    source = ["plants", "make", "food"]
    asr = [_asr("totally", 0.2), _asr("different", 0.8), _asr("words", 1.4)]

    assert map_words(source, asr, 2000) is None


def test_low_confidence_rejects_the_alignment():
    source = ["plants", "make", "food"]
    asr = [
        _asr("plants", 0.2, confidence=0.2),
        _asr("make", 0.8, confidence=0.3),
        _asr("food", 1.4, confidence=0.4),
    ]

    assert map_words(source, asr, 2000) is None


def test_last_word_is_clamped_to_the_clip():
    source = ["one", "two"]
    asr = [_asr("one", 0.2), _asr("two", 1.4)]

    alignment = map_words(source, asr, 1200)

    assert alignment is not None
    assert alignment.spans[-1].end_ms == 1200
    assert alignment.spans[-1].start_ms <= 1200


def test_words_from_response_ignores_malformed_entries():
    payload = {
        "results": {
            "channels": [
                {
                    "alternatives": [
                        {
                            "words": [
                                {"word": "plants", "start": 0.1, "end": 0.4, "confidence": 0.9},
                                {"word": "broken"},
                                {"start": 1.0},
                                "not-an-object",
                            ]
                        }
                    ]
                }
            ]
        }
    }

    assert words_from_response(payload) == [
        {"word": "plants", "start": 0.1, "end": 0.4, "confidence": 0.9}
    ]
    assert words_from_response({}) == []


class _Response:
    status_code = 200
    text = ""

    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def json(self) -> dict:
        return self._payload


class _Client:
    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.calls: list[dict] = []

    async def post(self, url, *, params, headers, content):
        self.calls.append(
            {"url": url, "params": params, "headers": headers, "content": content}
        )
        return _Response(self.payload)


@pytest.mark.asyncio
async def test_align_wav_asks_for_the_line_language_and_maps_the_words():
    payload = {
        "results": {
            "channels": [
                {
                    "alternatives": [
                        {
                            "words": [
                                {"word": "plants", "start": 0.1, "end": 0.3, "confidence": 0.9},
                                {"word": "make", "start": 0.4, "end": 0.6, "confidence": 0.9},
                                {"word": "food", "start": 0.7, "end": 0.9, "confidence": 0.9},
                            ]
                        }
                    ]
                }
            ]
        }
    }
    client = _Client(payload)
    settings = Settings(_env_file=None, deepgram_api_key="test")

    alignment = await align_wav(
        "plants make food", b"wav", "en", settings, 1000, client=client
    )

    assert alignment is not None
    assert alignment.method == "ordinal"
    assert [span.start_ms for span in alignment.spans] == [100, 400, 700]
    params = dict(client.calls[0]["params"])
    assert params["language"] == "multi"
    assert params["model"] == settings.deepgram_stt_model
    assert client.calls[0]["headers"]["Content-Type"] == "audio/wav"


@pytest.mark.asyncio
async def test_hinglish_uses_multilingual_mode_with_hints():
    payload = {"results": {"channels": [{"alternatives": [{"words": []}]}]}}
    client = _Client(payload)
    settings = Settings(_env_file=None, deepgram_api_key="test")

    await align_wav("plants make food", b"wav", "hinglish", settings, 1000, client=client)

    params = client.calls[0]["params"]
    assert ("language", "multi") in params
    assert [value for key, value in params if key == "language_hint"] == [
        "en",
        "hi",
        "mr",
    ]
