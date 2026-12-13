"""Marathi: Devanagari, Sarvam mr-IN, danda terminal."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
    "model_chunk": "{model}",
    "needs_practice": "हे सरावासाठी ठेवूया. पुढचा प्रश्न।",
    "complete": "बरोबर — तुम्ही पूर्ण समजावून सांगितले।",
    "stop": "ठीक आहे. इथे थांबूया।",
    "try_again": "चला, पुन्हा प्रयत्न करूया।",
    "next_question": "पुढचा प्रश्न।",
    "not_right_answer": "हे बरोबर उत्तर नाही।",
    "still_there": "तुम्ही अजूनही तिथे आहात का?",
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
            "कडे",
            "कारण",
            "मध्ये",
            "पासून",
            "पण",
            "ने",
            "ला",
            "वर",
            "स्वतःचे",
            "साठी",
            "शिवाय",
            "हा",
            "होता",
            "होती",
            "होते",
        }
    ),
    copy=COPY,
    llm_label="Marathi (मराठी, Devanagari script)",
    prompt_fragments={
        "extract": "The material is in Marathi (मराठी, Devanagari script): copy every question, answer, matra and letter such as ळ/ऱ exactly as printed, and never translate it into English or Hindi. Hindi and Marathi share Devanagari, so keep the printed wording itself — do not change a Marathi word to a Hindi one or the reverse.",
        "vision": "The page is in Marathi (मराठी, Devanagari script): transcribe it in Devanagari exactly as printed, keeping every matra and letter such as ळ/ऱ, and do not translate or transliterate.",
        "coverage": "The child is answering in Marathi (मराठी, Devanagari script); match the meaning of the Marathi against the key points whatever script they are in.",
        "comparison": "Write say in Marathi in Devanagari script.",
    },
)

__all__ = ["COPY", "PROFILE"]
