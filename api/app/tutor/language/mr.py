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
    terminal="।",
    conjunction="आणि",
    dangling_glue=frozenset(
        {
            "असेल",
            "असतील",
            "आणि",
            "आहे",
            "आहेत",
            "आपला",
            "आपली",
            "आपले",
            "चा",
            "ची",
            "चे",
            "जे",
            "जी",
            "जो",
            "त्या",
            "ती",
            "ते",
            "तो",
            "कारण",
            "मध्ये",
            "पासून",
            "पण",
            "ने",
            "ला",
            "वर",
            "स्वतःचे",
            "हा",
            "होता",
            "होती",
            "होते",
        }
    ),
    copy=COPY,
)

__all__ = ["COPY", "PROFILE"]
