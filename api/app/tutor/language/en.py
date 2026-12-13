"""English: Indian classroom English read by the en-hi companion voice."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
    "model_chunk": "{model}",
    "needs_practice": "Let's keep this point for practice. Next question.",
    "complete": "That's right — you explained it fully.",
    "stop": "Okay. Let's stop here.",
    "try_again": "Let's try that again.",
    "next_question": "Next question.",
    "pinned": "Saved. We'll come back to it.",
    "not_right_answer": "That is not the right answer.",
}

PROFILE = LanguageProfile(
    code="en",
    label="English",
    tts_voice="ishita_enhi_companion",
    tts_code="hi-IN",
    indic=False,
    stt_sarvam="en-IN",
    stt_deepgram="en-IN",
    stt_mode="transcribe",
    align_code="multi",
    # The live tutor already reads English in the Sarvam companion voice. Using
    # the same provider here is what lets the reading page serve the prewarmed
    # clip instead of re-synthesizing on every click. Deepgram remains the
    # fallback when the Sarvam key is absent.
    readback_provider="sarvam",
    readback_voice="flux-priya-en",
    # prompt_en holds the English original once the canonical prompt has
    # been recanonicalized to another language; authored_field falls back
    # to the canonical prompt while prompt_en is unset (the common case).
    prompt_field="prompt_en",
    terminal=".",
    dangling_glue=frozenset(
        {
            "a",
            "an",
            "and",
            "are",
            "as",
            "at",
            "be",
            "been",
            "being",
            "but",
            "by",
            "can",
            "could",
            "did",
            "do",
            "does",
            "for",
            "from",
            "had",
            "has",
            "have",
            "her",
            "his",
            "in",
            "into",
            "is",
            "its",
            "may",
            "might",
            "must",
            "my",
            "of",
            "on",
            "or",
            "our",
            "over",
            "shall",
            "should",
            "so",
            "than",
            "that",
            "the",
            "their",
            "then",
            "these",
            "this",
            "those",
            "through",
            "to",
            "was",
            "were",
            "which",
            "who",
            "will",
            "with",
            "would",
            "your",
        }
    ),
    copy=COPY,
    llm_label="English",
    prompt_fragments={
        "extract": "",
        "vision": "",
        "coverage": "",
        "comparison": "",
    },
)

__all__ = ["COPY", "PROFILE"]
