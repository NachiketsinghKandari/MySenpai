"""One tutor language is data, not a subclass.

A `LanguageProfile` is the whole answer to "what does this language sound and
look like": the Sarvam voice and pace, the two speech-recognition codes, the
alignment hint, the read-back fallback, the authored prompt field, the
sentence mark and the copy. The tutor state machine is one implementation; a
new language is a new data module plus a registry entry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class LanguageProfile:
    """Everything the tutor needs to speak and hear one language."""

    code: str
    label: str
    # Sarvam live TTS and the offline compiler.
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
    # Authored question field and the sentence mark.
    prompt_field: str
    terminal: str
    # The conjunction for a spoken list ("a and b").
    conjunction: str = "and"
    # Words a continuation window must not end on: articles, postpositions,
    # auxiliaries and possessives that only make sense with a following word.
    dangling_glue: frozenset[str] = field(default_factory=frozenset)
    copy: dict[str, str] = field(default_factory=dict)
    # How the language is named inside an LLM prompt, and the per-task prompt
    # fragments appended to a core system prompt for this language.
    llm_label: str = ""
    prompt_fragments: dict[str, str] = field(default_factory=dict)


def authored_field(question: Any, field: str, language: str | None = None) -> str:
    """Read an authored field, falling back to the plain English column."""
    value = getattr(question, field, None)
    if value:
        return str(value)
    return str(getattr(question, "prompt", "") or "")


__all__ = ["LanguageProfile", "authored_field"]
