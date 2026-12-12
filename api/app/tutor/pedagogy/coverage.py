"""Semantic coverage for one spoken answer.

DORMANT: no production caller. ``check_coverage`` exists only for tests and
possible future wiring; do not wire it into grading without a live evaluation
against the deterministic matcher first (the Phase C builder exists since,
but that does not make this service live).

The deterministic matcher in :func:`dialogue.phrase_present` compares words. A
child who says "objects which glow and produce light" has explained "objects
that give out light", but the two phrases share only half their content words,
so the point was marked missing and the tutor asked for it again.

This service asks the small model one narrow question: which of the *existing*
key points did the child state? It never invents a point, never grades the whole
answer, and never writes a spoken line. The recitation ledger stays authoritative;
this only maps meaning onto the same labels. If the model is slow or unavailable
the caller keeps the deterministic result.

Keeping the call here, in one place, is deliberate. When the tutor gets a single
turn writer, it should consume this same coverage decision rather than grow a
second grader.
"""

from __future__ import annotations

from typing import Any

from app.settings import Settings, get_settings
from app.platform.llm_client import chat_json
from app.tutor.language.registry import profile_for, prompt_text
from app.tutor.text_utils import count_words, normalize

_SYSTEM = """You decide which key points a student's answer already covers.
The key points are fixed. You may not add, rename, or reword them.

Rules:
- The student may answer in English, Hindi, Marathi, or Hinglish. Match the meaning, not the script.
- Return a point only when the student's words state that idea. Different words are fine: "glow and produce light" covers "give out light".
- A concrete example covers an example point: "candles, bulbs, the sun" covers "examples are candles, bulbs and the sun".
- Do not credit a point because the question mentions it, because one keyword appears, or because the topic is related.
- If the student is wrong, vague, or only repeats the question, leave the point out.
- For a comparison, the child may take either side first and may interleave points. Credit each point when its meaning is stated. Never require the other side first.
- Return every covered point, in the order given.
- Return only JSON: {"covered": ["<exact point>", ...]}. Use an empty list when nothing is covered.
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


def coverage_system_for(
    language: str | None = None,
    *,
    enabled: bool | None = None,
) -> str:
    """_SYSTEM plus the language coverage fragment."""
    if not _fragments_enabled(enabled):
        return _SYSTEM
    fragment = (
        profile_for(language).prompt_fragments.get("coverage", "") if language else ""
    )
    return _append_parts(_SYSTEM, fragment)


def _labels(question: Any) -> list[str]:
    labels: list[str] = []
    for chunk in question.recall_chunks or []:
        label = str(chunk.get("label", "")).strip()
        if label and label not in labels:
            labels.append(label)
    return labels


def _points_block(question: Any, labels: list[str]) -> str:
    by_label = {
        str(chunk.get("label", "")).strip(): chunk
        for chunk in (question.recall_chunks or [])
        if str(chunk.get("label", "")).strip()
    }
    lines: list[str] = []
    for number, label in enumerate(labels, start=1):
        chunk = by_label.get(label) or {}
        group = str(chunk.get("group", "") or "").strip()
        accepts = [str(item).strip() for item in chunk.get("accepts", []) if str(item).strip()]
        line = f"{number}. [{group}] {label}" if group else f"{number}. {label}"
        if accepts:
            line += f" | also accepted: {'; '.join(accepts[:6])}"
        lines.append(line)
    return "\n".join(lines)


def _parse(data: dict[str, Any], labels: list[str]) -> list[str]:
    """Keep only labels that were actually offered, in their original order."""
    covered = data.get("covered")
    if isinstance(covered, str):
        covered = [covered]
    if not isinstance(covered, list):
        return []
    wanted = {normalize(label): label for label in labels}
    hits: set[str] = set()
    for item in covered:
        if not isinstance(item, str):
            continue
        label = wanted.get(normalize(item))
        if label:
            hits.add(label)
    return [label for label in labels if label in hits]


async def check_coverage(
    question: Any,
    text: str,
    *,
    language: str = "en",
    timeout_s: float | None = None,
    settings: Settings | None = None,
) -> list[str] | None:
    """Return the key points the answer covers, or None when no check ran.

    ``None`` means "keep the deterministic result"; ``[]`` means the model read
    the answer and found no point covered.
    """
    settings = settings or get_settings()
    fragments_on = getattr(settings, "llm_prompt_fragments_enabled", True)
    if not settings.semantic_grader_enabled or not settings.llm_ready:
        return None
    text = (text or "").strip()
    if count_words(text) < 3:
        return None
    labels = _labels(question)
    if not labels:
        return None

    expected = str(getattr(question, "expected_answer", "") or "").strip()
    profile = profile_for(language)
    user = (
        f"Language: {profile.llm_label or profile.label if fragments_on else language}\n"
        f"Question: {prompt_text(question, language)}\n"
        f"Expected answer: {expected or '(not supplied)'}\n"
        f"Key points:\n{_points_block(question, labels)}\n"
        f"Student answer: \"{text[:2000]}\"\n"
    )
    data = await chat_json(
        coverage_system_for(language, enabled=fragments_on),
        user,
        max_tokens=180,
        temperature=0.0,
        timeout_s=timeout_s or settings.semantic_grader_timeout_s,
        settings=settings,
    )
    if not data:
        return None
    return _parse(data, labels)


__all__ = ["check_coverage", "coverage_system_for"]
