"""The live coach: should Senpai speak *while* the child is still answering?

The deterministic ladder in `coaching.py` runs on final transcripts. This is
the other half: a fast, structured decision on the interim transcript, so a
stuck child hears the next two or three words instead of a whole answer.

Contract with the model (enforced again in code):

* `listen`  — the child is mid-sentence and on track; say nothing.
* `prompt`  — hand back the next 2–5 words as a stem, never a whole clause.
* `correct` — one short factual correction, then stop.

The model never advances a question and never closes a session.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ..config import get_settings
from .llm import chat_json
from .text import count_words, normalize

logger = logging.getLogger(__name__)

ACTIONS = {"listen", "prompt", "correct"}

_SYSTEM = """You are Tara, a patient recitation tutor for an Indian middle-school student.
The child is reciting a chapter answer out loud. A speech-to-text stream shows what they have said so far.
The child has just paused. Decide whether to stay silent or to help them finish this one answer.

Rules:
- If they stopped mid-clause and the next words are clear, choose "prompt" and give ONLY the next 2 to 5 words.
  Never write a full clause, a full sentence, or the whole answer. The child must say it.
- Choose "listen" only when the partial already covers a complete thought, or no useful 2-5 word stem exists.
- If they stated something factually wrong, choose "correct": one short correction (at most 12 words), then stop.
- Never praise, never scold, never ask a new question, never repeat the question, never say "good job" or "you can do it".
- Do not repeat a line the tutor already said.
- Speak in the child's language: "en" = English, "hi" = Hindi (Devanagari), "mr" = Marathi (Devanagari), "hinglish" = Roman-script Hinglish.
- Do not wrap the spoken line in quotes. Return ONLY JSON with this shape:
  {"action": "listen" | "prompt" | "correct", "say": "<spoken line, or empty>", "target_phrase": "<2-5 words, or empty>", "confidence": 0.0-1.0}
"""


@dataclass(slots=True)
class LiveDecision:
    action: str
    say: str
    target_phrase: str = ""
    confidence: float = 0.0


def _clean_line(text: str, max_words: int) -> str:
    line = " ".join((text or "").replace("\n", " ").split())
    line = line.strip(" \"'`“”‘’«»")
    if not line:
        return ""
    words = line.split()
    if len(words) > max_words:
        # A model that ignores the word budget does not get to finish a
        # sentence on the child's behalf.
        line = " ".join(words[:max_words]).rstrip(",;:")
    return line.strip(" \"'`“”‘’«»")


def _gives_away_answer(say: str, expected_answer: str) -> bool:
    """Reject a line that is effectively the whole modelled answer."""
    expected = normalize(expected_answer)
    spoken = normalize(say)
    if not expected or not spoken:
        return False
    if len(spoken.split()) < 4:
        return spoken == expected
    return spoken in expected and len(spoken.split()) >= max(
        4, int(len(expected.split()) * 0.6)
    )


class LiveCoach:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def enabled(self) -> bool:
        return bool(
            self.settings.live_coach_enabled
            and self.settings.llm_ready
        )

    async def consider(
        self,
        *,
        question: str,
        expected_answer: str,
        key_points: list[str],
        partial: str,
        last_assistant: str,
        last_coach_line: str,
        language: str,
        attempts: int,
    ) -> LiveDecision | None:
        if not self.enabled:
            return None
        partial = (partial or "").strip()
        if count_words(partial) < self.settings.live_coach_min_words:
            return None

        points = "; ".join(point for point in key_points if point)[:600]
        user = (
            f"Language: {language}\n"
            f"Question: {question}\n"
            f"Expected answer: {expected_answer}\n"
            f"Key points: {points or '(none)'}\n"
            f"Tutor's last line: {last_assistant or '(none)'}\n"
            f"Tutor already nudged with: {last_coach_line or '(none)'}\n"
            f"Attempts so far on this question: {attempts}\n"
            f"Child has said so far: \"{partial}\"\n"
        )

        data = await chat_json(
            _SYSTEM,
            user,
            max_tokens=180,
            temperature=0.3,
            timeout_s=self.settings.live_coach_timeout_s,
        )
        if not data:
            return None

        action = str(data.get("action", "")).strip().lower()
        if action not in ACTIONS:
            return None
        say = _clean_line(str(data.get("say", "")), self.settings.live_coach_max_say_words)
        target = _clean_line(str(data.get("target_phrase", "")), 6)
        try:
            confidence = float(data.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0

        if action == "listen" or not say:
            return None
        if _gives_away_answer(say, expected_answer):
            logger.info("Live coach line rejected as answer giveaway: %r", say)
            return None
        if last_coach_line and normalize(say) == normalize(last_coach_line):
            return None

        return LiveDecision(
            action=action,
            say=say,
            target_phrase=target,
            confidence=confidence,
        )


__all__ = ["LiveCoach", "LiveDecision"]
