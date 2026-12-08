from __future__ import annotations

from pipecat.transcriptions.language import Language

from app.settings import VOICE_LANGUAGES
from app.routers.live_tutor_ws import DEEPGRAM_LANGUAGES
from app.providers.deepgram.word_alignment import _LANGUAGE_CODES


def test_every_supported_language_has_a_live_stt_language():
    assert set(DEEPGRAM_LANGUAGES) == set(VOICE_LANGUAGES)


def test_every_supported_language_has_an_alignment_language():
    assert set(_LANGUAGE_CODES) >= set(VOICE_LANGUAGES)


def test_live_routing_keeps_explicit_languages():
    # Multi is deliberately not the live default: it is dearer, and it does
    # not cover Marathi. Hinglish stays en-IN because the child is speaking
    # Indian English, not the synthesized companion voice.
    assert DEEPGRAM_LANGUAGES["en"] is Language.EN_IN
    assert DEEPGRAM_LANGUAGES["hinglish"] is Language.EN_IN
    assert DEEPGRAM_LANGUAGES["hi"] is Language.HI
    assert DEEPGRAM_LANGUAGES["mr"] is Language.MR


def test_alignment_uses_multi_only_for_the_hinglish_voice():
    # English chapters are read by the en-hi companion voice; the aligner
    # needs multilingual recognition for those short clips. Hindi and Marathi
    # keep their explicit language.
    assert _LANGUAGE_CODES["en"] == "multi"
    assert _LANGUAGE_CODES["hinglish"] == "multi"
    assert _LANGUAGE_CODES["hi"] == "hi"
    assert _LANGUAGE_CODES["mr"] == "mr"
