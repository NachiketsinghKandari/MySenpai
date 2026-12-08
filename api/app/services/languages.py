"""One profile per language for voice, recognition, punctuation and copy.

The live pipeline, the offline asset compiler, the one-shot read-back route and
the legacy socket all have to agree on what a language *is*. Before this module
that answer lived in six tables that could drift: the Sarvam voice catalog, two
live STT maps, the alignment code map, the Deepgram read-back voices and the
copy table. A language is data, not a subclass: only the authored prompt field
and the terminal mark differ in logic.

`VOICE_LANGUAGES` in `config` remains the canonical list of routable languages;
`LANGUAGES` has exactly those keys.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class LanguageProfile:
    """Everything the tutor needs to speak and hear one language."""

    code: str
    label: str
    # Sarvam (live TTS and the offline compiler).
    tts_voice: str
    tts_code: str
    indic: bool
    # Speech recognition. Sarvam uses a region-tagged code ("hi-IN"); Nova-3
    # streams the base tag ("hi") and rejects the region tag at handshake.
    stt_sarvam: str
    stt_deepgram: str
    stt_mode: str
    # Build-time word alignment. "multi" lets the aligner hear the mixed
    # en-hi companion voice; Hindi and Marathi stay explicit.
    align_code: str
    # One-shot read-back fallback when Sarvam is not configured.
    readback_provider: str
    readback_voice: str
    # Authored question fields and the sentence mark.
    prompt_field: str
    hint_field: str
    terminal: str
    copy: dict[str, str] = field(default_factory=dict)


# The authored strings. One table, one language per profile below.
_COPY: dict[str, dict[str, str]] = {
    "en": {
        "greet": (
            "Hi {name}. I am {tutor}. Let's recite {chapter}. "
            "Take your time. I will help you build the answer."
        ),
        "model_chunk": "{model}",
        "needs_practice": "Let's keep this point for practice. Next question.",
        "complete": "That's right — you explained it fully.",
        "stop": "Okay. Let's stop here.",
        "try_again": "Let's try that again.",
        "next_question": "Next question.",
        "followup_done": "Let's move to the next question.",
        "followup_intro": "One more question: {follow_up}",
    },
    "hinglish": {
        "greet": (
            "Hi {name}. Main {tutor} hoon. Chalo {chapter} dohrate hain. "
            "Aaram se bolo, main madad karungi."
        ),
        "model_chunk": "{model}",
        "needs_practice": "Ise abhyas ke liye rakh lete hain. Agla sawaal.",
        "complete": "Sahi hai — aapne poora samjhaya.",
        "stop": "Theek hai. Yahan rukte hain.",
        "try_again": "Chalo phir se koshish karein.",
        "next_question": "Agla sawaal.",
        "followup_done": "Theek hai, agle sawaal par chalte hain.",
        "followup_intro": "Ek aur sawaal: {follow_up}",
    },
    "hi": {
        "greet": (
            "नमस्ते {name}। मैं {tutor} हूँ। चलो {chapter} दोहराते हैं। "
            "आराम से बोलो, मैं मदद करूँगी।"
        ),
        "model_chunk": "{model}",
        "needs_practice": "इसे अभ्यास के लिए रख लेते हैं। अगला सवाल।",
        "complete": "सही है — आपने पूरा समझाया।",
        "stop": "ठीक है। यहीं रुकते हैं।",
        "try_again": "चलो फिर से कोशिश करें।",
        "next_question": "अगला सवाल।",
        "followup_done": "ठीक है, अगले सवाल पर चलते हैं।",
        "followup_intro": "एक और सवाल: {follow_up}",
    },
    "mr": {
        "greet": (
            "नमस्कार {name}. मी {tutor} आहे. चला {chapter} वाचूया. "
            "घाई नको, मी मदत करते."
        ),
        "model_chunk": "{model}",
        "needs_practice": "हे सरावासाठी ठेवूया. पुढचा प्रश्न.",
        "complete": "बरोबर — तुम्ही पूर्ण समजावून सांगितले.",
        "stop": "ठीक आहे. इथे थांबूया.",
        "try_again": "चला, पुन्हा प्रयत्न करूया.",
        "next_question": "पुढचा प्रश्न.",
        "followup_done": "ठीक आहे, पुढच्या प्रश्नाकडे जाऊया.",
        "followup_intro": "अजून एक प्रश्न: {follow_up}",
    },
}

LANGUAGES: dict[str, LanguageProfile] = {
    "en": LanguageProfile(
        code="en",
        label="English",
        tts_voice="ishita_enhi_companion",
        tts_code="hi-IN",
        indic=False,
        stt_sarvam="en-IN",
        stt_deepgram="en-IN",
        stt_mode="transcribe",
        align_code="multi",
        readback_provider="deepgram",
        readback_voice="flux-priya-en",
        prompt_field="prompt",
        hint_field="hint",
        terminal=".",
        copy=_COPY["en"],
    ),
    "hi": LanguageProfile(
        code="hi",
        label="Hindi",
        tts_voice="aparna_hi_customer",
        tts_code="hi-IN",
        indic=True,
        stt_sarvam="hi-IN",
        stt_deepgram="hi",
        stt_mode="transcribe",
        align_code="hi",
        readback_provider="sarvam",
        readback_voice="flux-anjali-hi",
        prompt_field="prompt_hi",
        hint_field="hint_hi",
        terminal="।",
        copy=_COPY["hi"],
    ),
    "hinglish": LanguageProfile(
        code="hinglish",
        label="Hinglish",
        tts_voice="ishita_enhi_companion",
        tts_code="hi-IN",
        # Hinglish is Roman-script Indian English; it keeps the English pace.
        indic=False,
        stt_sarvam="hi-IN",
        stt_deepgram="en-IN",
        stt_mode="codemix",
        align_code="multi",
        readback_provider="sarvam",
        readback_voice="flux-priya-en",
        prompt_field="prompt_hinglish",
        hint_field="hint_hinglish",
        terminal=".",
        copy=_COPY["hinglish"],
    ),
    "mr": LanguageProfile(
        code="mr",
        label="Marathi",
        tts_voice="ishita_mr_conversational",
        tts_code="mr-IN",
        indic=True,
        stt_sarvam="mr-IN",
        stt_deepgram="mr",
        stt_mode="transcribe",
        align_code="mr",
        readback_provider="sarvam",
        readback_voice="flux-pooja-mr",
        prompt_field="prompt_mr",
        hint_field="hint_mr",
        terminal="।",
        copy=_COPY["mr"],
    ),
}


def profile_for(language: str | None) -> LanguageProfile:
    """The profile for a language, falling back to English."""
    return LANGUAGES.get((language or "en").strip().lower(), LANGUAGES["en"])


def copy_for(language: str | None) -> dict[str, str]:
    """The authored strings for a language, falling back to English."""
    return profile_for(language).copy


def authored_field(question: Any, field: str, language: str | None) -> str:
    """Read an authored field, falling back to the plain English column."""
    value = getattr(question, field, None)
    if value:
        return str(value)
    fallback = "prompt" if field.startswith("prompt") else "hint"
    return str(getattr(question, fallback, "") or "")


__all__ = [
    "LANGUAGES",
    "LanguageProfile",
    "authored_field",
    "copy_for",
    "profile_for",
]
