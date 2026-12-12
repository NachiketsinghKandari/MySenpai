"""Hindi: Devanagari, Sarvam hi-IN, danda terminal."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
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
}

PROFILE = LanguageProfile(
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
    terminal="।",
    conjunction="और",
    dangling_glue=frozenset(
        {
            "अपना",
            "अपनी",
            "अपने",
            "और",
            "इस",
            "उस",
            "एवं",
            "क्योंकि",
            "का",
            "की",
            "के",
            "को",
            "जो",
            "तथा",
            "था",
            "थी",
            "थे",
            "ने",
            "पर",
            "में",
            "यह",
            "या",
            "लेकिन",
            "वह",
            "से",
            "हैं",
            "है",
            "होगा",
            "होगी",
            "होंगे",
        }
    ),
    copy=COPY,
)

__all__ = ["COPY", "PROFILE"]
