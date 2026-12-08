"""Hinglish: Roman-script Indian English with Hindi phrases mixed in."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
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
}

PROFILE = LanguageProfile(
    code="hinglish",
    label="Hinglish",
    tts_voice="ishita_enhi_companion",
    tts_code="hi-IN",
    # Roman-script Indian English; it keeps the English pace.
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
    conjunction="aur",
    copy=COPY,
)

__all__ = ["COPY", "PROFILE"]
