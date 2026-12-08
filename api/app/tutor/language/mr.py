"""Marathi: Devanagari, Sarvam mr-IN, danda terminal."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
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
}

PROFILE = LanguageProfile(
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
    conjunction="आणि",
    copy=COPY,
)

__all__ = ["COPY", "PROFILE"]
