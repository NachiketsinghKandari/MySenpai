"""The one place that decides which voice reads a chapter.

The live pipeline, the legacy REST adapter and the offline asset compiler all
have to agree, otherwise a cached clip is stored under one identity and looked
up under another and every line misses. Keep the mapping here and import it.
"""

from __future__ import annotations

# English chapters use the Hinglish companion voice: the material is Indian
# classroom English with Indian names, and the hi-IN model handles that better
# than a pure en-IN voice. Hindi and Hinglish share it.
TTS_VOICES = {
    "en": "ishita_enhi_companion",
    "hi": "aparna_hi_customer",
    "hinglish": "ishita_enhi_companion",
    "mr": "ishita_mr_conversational",
    "kn": "chaitra_kn_conversation",
}

TTS_LANGUAGES = {
    "en": "hi-IN",
    "hi": "hi-IN",
    "hinglish": "hi-IN",
    "mr": "mr-IN",
    "kn": "kn-IN",
}

DEFAULT_TTS_VOICE = "aparna_en_edtech"
DEFAULT_TTS_LANGUAGE = "en-IN"

# Hindi and Marathi are easier to follow at natural speed. English keeps the
# 1.2x classroom pace that was tuned for it.
INDIC_LANGUAGES = {"hi", "mr"}


def voice_for(language: str, fallback: str = DEFAULT_TTS_VOICE) -> str:
    return TTS_VOICES.get(language, fallback)


def language_code_for(language: str, fallback: str = DEFAULT_TTS_LANGUAGE) -> str:
    return TTS_LANGUAGES.get(language, fallback)


def pace_for(language: str, settings) -> float:
    return settings.sarvam_tts_pace_indic if language in INDIC_LANGUAGES else settings.sarvam_tts_pace
