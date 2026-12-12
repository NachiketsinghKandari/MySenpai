"""English: Indian classroom English read by the en-hi companion voice."""

from __future__ import annotations

from .profile import LanguageProfile

COPY = {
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
    prompt_field="prompt",
    hint_field="hint",
    terminal=".",
    copy=COPY,
)

__all__ = ["COPY", "PROFILE"]
