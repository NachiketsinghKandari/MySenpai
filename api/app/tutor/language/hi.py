"""Hindi: Devanagari, Sarvam hi-IN, danda terminal."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
    "model_chunk": "{model}",
    "needs_practice": "इसे अभ्यास के लिए रख लेते हैं। अगला सवाल।",
    "complete": "सही है — आपने पूरा समझाया।",
    "stop": "ठीक है। यहीं रुकते हैं।",
    "try_again": "चलो फिर से कोशिश करें।",
    "next_question": "अगला सवाल।",
    "pinned": "सेव किया। हम इस पर वापस आएंगे।",
    "not_right_answer": "यह सही उत्तर नहीं है।",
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
            "तक",
            "था",
            "थी",
            "थे",
            "द्वारा",
            "ने",
            "पर",
            "में",
            "यह",
            "या",
            "बिना",
            "लेकिन",
            "लिए",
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
    llm_label="Hindi (हिन्दी, Devanagari script)",
    prompt_fragments={
        "extract": "The material is in Hindi (हिन्दी, Devanagari script): copy every question, answer, matra, nukta and half-letter exactly as printed, and never translate it into English or Marathi. Hindi and Marathi share Devanagari, so keep the printed wording itself — do not change a Hindi word to a Marathi one or the reverse.",
        "vision": "The page is in Hindi (हिन्दी, Devanagari script): transcribe it in Devanagari exactly as printed, keeping every matra, nukta and half-letter, and do not translate or transliterate.",
        "coverage": "The child is answering in Hindi (हिन्दी, Devanagari script); match the meaning of the Hindi against the key points whatever script they are in.",
        "comparison": "Write say in Hindi in Devanagari script.",
    },
)

__all__ = ["COPY", "PROFILE"]
