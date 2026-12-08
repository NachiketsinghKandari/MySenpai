"""The one place that decides which voice reads a chapter.

The live pipeline, the legacy REST adapter and the offline asset compiler all
have to agree, otherwise a cached clip is stored under one identity and looked
up under another and every line misses. Keep the mapping here and import it.
"""

from __future__ import annotations

from ..tutor.language import LANGUAGES

DEFAULT_TTS_VOICE = "aparna_en_edtech"
DEFAULT_TTS_LANGUAGE = "en-IN"

# One identity per language, derived from the profile registry so the live
# pipeline, the compiler and the REST adapter cannot disagree.
TTS_VOICES = {code: profile.tts_voice for code, profile in LANGUAGES.items()}
TTS_LANGUAGES = {code: profile.tts_code for code, profile in LANGUAGES.items()}

# Hindi and Marathi are easier to follow at natural speed. English and
# Hinglish keep the 1.2x classroom pace.
INDIC_LANGUAGES = frozenset(
    code for code, profile in LANGUAGES.items() if profile.indic
)


def voice_for(language: str, fallback: str = DEFAULT_TTS_VOICE) -> str:
    return TTS_VOICES.get(language, fallback)


def language_code_for(language: str, fallback: str = DEFAULT_TTS_LANGUAGE) -> str:
    return TTS_LANGUAGES.get(language, fallback)


def pace_for(language: str, settings) -> float:
    return settings.sarvam_tts_pace_indic if language in INDIC_LANGUAGES else settings.sarvam_tts_pace
