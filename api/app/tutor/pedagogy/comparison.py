"""The one mid-answer check a comparison question allows.

A comparison answer has no fixed order, so a missing point is not wrong. This
service reacts only to a point stated incorrectly, including a correct fact on
the wrong side. It returns one short correction or ``None``, and never grades,
advances or reveals the full answer.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

from app.settings import Settings, get_settings
from .coaching import copy_violations
from .grading import is_comparison_question, paired_points
from app.platform.llm_client import chat_json
from app.tutor.language.registry import profile_for, prompt_text
from app.tutor.text_utils import count_words, normalize

logger = logging.getLogger(__name__)

MAX_SAY_WORDS = 14

_SYSTEM = """You are listening to a child answer a comparison question.
The points are fixed. The child may say them in any order.
Decide only whether the child just stated a point INCORRECTLY (a wrong fact, a fact assigned to the wrong side, or a contradiction with an earlier point).
Do not mark an unsaid point as wrong. Do not ask for missing points.
If the child is on track or merely incomplete, return {"action": "listen"}.
If the child is wrong, return {"action": "correct", "point": "<exact offered label>", "say": "<one short correction, <= 14 words, in the child's language>"}.
Keep the correction specific to that point; never give the whole answer.
Never praise, never ask a new question, never repeat the whole answer.
Return only JSON.
"""


def _fragments_enabled(enabled: bool | None = None) -> bool:
    """Explicit argument wins; else settings; else on (pure callers)."""
    if enabled is not None:
        return bool(enabled)
    try:
        return bool(get_settings().llm_prompt_fragments_enabled)
    except Exception:  # noqa: BLE001 - pure callers may have no settings
        return True


def _append_parts(core: str, *parts: str) -> str:
    """Append stripped, non-empty parts after the core prompt."""
    kept = [part.strip() for part in parts if part and part.strip()]
    if not kept:
        return core
    return core.rstrip("\n") + "\n\n" + "\n\n".join(kept) + "\n"


def comparison_system_for(
    language: str | None = None,
    *,
    enabled: bool | None = None,
) -> str:
    """_SYSTEM plus the language comparison fragment."""
    if not _fragments_enabled(enabled):
        return _SYSTEM
    fragment = (
        profile_for(language).prompt_fragments.get("comparison", "") if language else ""
    )
    return _append_parts(_SYSTEM, fragment)


def _language_line(language: str, enabled: bool) -> str:
    """The prompt language name: the llm_label when on, else the raw code."""
    profile = profile_for(language)
    return (profile.llm_label or profile.label) if enabled else language


@dataclass(slots=True)
class ComparisonCorrection:
    action: str
    point: str
    say: str


def _labels(question: Any) -> list[str]:
    labels: list[str] = []
    for chunk in paired_points(question):
        label = str(chunk.get("label", "")).strip()
        if label and label not in labels:
            labels.append(label)
    return labels


def _points_block(question: Any) -> str:
    """The fixed points, tagged with their column so "wrong side" is visible."""
    lines: list[str] = []
    for number, chunk in enumerate(paired_points(question), start=1):
        label = str(chunk.get("label", "")).strip()
        if not label:
            continue
        tags = [
            str(chunk.get(key, "") or "").strip()
            for key in ("group", "side")
            if str(chunk.get(key, "") or "").strip()
        ]
        prefix = f"[{' | '.join(tags)}] " if tags else ""
        lines.append(f"{number}. {prefix}{label}")
    return "\n".join(lines)


def _clean_line(text: str, max_words: int = MAX_SAY_WORDS) -> str:
    """One whitespace-normalised line, word-capped.

    A correction that repeats the same line is rejected outright: it is the
    model padding or looping, not something to say to a child.
    """
    lines: list[str] = []
    seen: set[str] = set()
    for raw in (text or "").splitlines():
        line = " ".join(raw.replace("\n", " ").split()).strip(" \"'`“”‘’«»")
        key = normalize(line)
        if not line or not key:
            continue
        if key in seen:
            return ""
        seen.add(key)
        lines.append(line)
    line = " ".join(lines).strip()
    if not line:
        return ""
    words = line.split()
    if len(words) > max_words:
        line = " ".join(words[:max_words]).rstrip(",;:")
    return line.strip(" \"'`“”‘’«»")


def _offered_point(value: Any, labels: list[str]) -> str | None:
    """Resolve a model's point field to one exact offered label.

    The model usually returns the label verbatim, but it sometimes copies the
    list prefix too ("[Primary industry | left] obtains…"). Strip a leading
    bracket tag and list number before matching; never accept a new label.
    """
    text = " ".join(str(value or "").split()).strip()
    if text.startswith("[") and "]" in text:
        text = text.split("]", 1)[1].strip()
    text = re.sub(r"^\d+[.)]\s*", "", text)
    wanted = {normalize(label): label for label in labels}
    return wanted.get(normalize(text))


def _gives_away_answer(
    say: str, expected_answer: str, labels: list[str]
) -> bool:
    """Reject a correction that is effectively the whole modelled answer."""
    spoken = normalize(say)
    if not spoken:
        return False
    expected = normalize(expected_answer)
    if expected:
        if spoken == expected or expected in spoken:
            return True
        if spoken in expected:
            minimum = max(4, int(len(expected.split()) * 0.6))
            if len(spoken.split()) >= minimum:
                return True
    if len(labels) >= 2:
        # Uploaded chapters sometimes have no written answer. Restating every
        # fixed point is still the whole answer, even without one.
        normalised_labels = [normalize(label) for label in labels if normalize(label)]
        if normalised_labels and all(label in spoken for label in normalised_labels):
            return True
    return False


async def check_comparison_mistake(
    question: Any,
    text: str,
    *,
    language: str = "en",
    timeout_s: float | None = None,
    settings: Settings | None = None,
) -> ComparisonCorrection | None:
    """Return a correction only when the child just stated a point wrongly.

    ``None`` means "say nothing": the child is on track, merely incomplete, the
    turn is too short to judge, or the model is unavailable or slow.
    """
    settings = settings or get_settings()
    if not settings.llm_ready or not getattr(
        settings, "semantic_grader_enabled", True
    ):
        return None
    if not is_comparison_question(question):
        return None
    text = (text or "").strip()
    if count_words(text) < 3:
        return None
    labels = _labels(question)
    if len(labels) < 2:
        return None

    expected = str(getattr(question, "expected_answer", "") or "").strip()
    user = (
        f"Language: {_language_line(language, getattr(settings,'llm_prompt_fragments_enabled',True))}\n"
        f"Comparison question: {prompt_text(question, language)}\n"
        f"Expected answer: {expected or '(not supplied)'}\n"
        f"Fixed points:\n{_points_block(question)}\n"
        f"Child has said so far: \"{text[:2000]}\"\n"
    )
    try:
        data = await chat_json(
            comparison_system_for(language, enabled=getattr(settings, "llm_prompt_fragments_enabled", True)),
            user,
            max_tokens=140,
            temperature=0.0,
            timeout_s=(
                timeout_s
                if timeout_s is not None
                else getattr(settings, "semantic_grader_timeout_s", 1.2)
            ),
            settings=settings,
        )
    except Exception:
        # The pause is the product. A failed comparison check must never hold
        # the reply or turn into a spoken error; the final grade still runs.
        logger.warning("Comparison check skipped", exc_info=True)
        return None
    if not isinstance(data, dict):
        return None

    action = str(data.get("action", "")).strip().lower()
    if action == "listen":
        return None
    if action != "correct":
        return None

    point = _offered_point(data.get("point", ""), labels)
    if not point:
        return None
    raw_say = data.get("say")
    if not isinstance(raw_say, str):
        return None
    say = _clean_line(raw_say)
    if not say:
        return None
    if normalize(say) == normalize(point):
        # Repeating the point is not a correction. The final turn will ask for
        # it if it is still missing; a pause must not read the answer out.
        return None
    if "?" in say:
        return None
    if copy_violations(say):
        return None
    if _gives_away_answer(say, expected, labels):
        logger.info("Comparison correction rejected as answer giveaway: %r", say)
        return None
    return ComparisonCorrection(action="correct", point=point, say=say)


__all__ = [
    "ComparisonCorrection",
    "check_comparison_mistake",
    "comparison_system_for",
]
