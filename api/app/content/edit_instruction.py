"""Edit one question by a teacher's instruction, as a proposal only.

The teacher types (or dictates) what should change; the model returns only
the fields it changed. Nothing here writes to the database: the router owns
gates, the stale check and the audit row, and the proposal is applied through
the same ``apply_question_content`` funnel as a hand-typed edit. Sentences in
the proposed answer that are not substrings of the saved answer are reported
so the teacher can override them knowingly.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.content.ingestion import _normalize_source, _source_contains, parse_comparison
from app.content.question_write import comparison_from_chunks
from app.platform.llm_client import chat_json
from app.settings import Settings, get_settings
from app.tutor.language.registry import profile_for
from app.tutor.text_utils import normalize

_EDIT_SYSTEM = """You apply a teacher's instruction to one recitation question.
The instruction is the only reason to change anything.

Rules:
- Keep the question's language and script. Never translate or transliterate.
- Return ONLY the fields that change, as JSON:
  {"prompt": "...", "answer": "...", "key_points": ["..."], "comparison": {...}}.
  Omit every field the instruction does not touch.
- Never return grading or internal fields (no chunks, accepts, traps,
  follow-ups, required words, kinds or versions).
- Add no new facts beyond what the instruction asks for. Keep wording the
  instruction does not mention exactly as it is.
- key_points: at most 8 short phrases, each copied from the (new) answer.
- comparison: {"left": {"label": "...", "points": ["..."]},
  "right": {"label": "...", "points": ["..."]}} with both sides named.
- Return only JSON, no prose outside it.
"""

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।॥])\s+")
_MAX_UNSUPPORTED = 20


class EditUnavailable(RuntimeError):
    """The model is not configured, so no suggestion can be written."""


class EditUnusable(RuntimeError):
    """The model replied, but not in a form that can be proposed."""


@dataclass(slots=True)
class ProposalResult:
    proposal: dict[str, Any]
    override_required: bool
    unsupported_sentences: list[str] = field(default_factory=list)
    would_clear_traps: bool = False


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


def edit_system_for(
    language: str | None = None,
    *,
    enabled: bool | None = None,
) -> str:
    """_EDIT_SYSTEM plus the language fragment, when one exists.

    No language profile carries an "edit" fragment today, so this returns the
    core prompt unchanged; the language is named in the user block instead.
    """
    if not _fragments_enabled(enabled):
        return _EDIT_SYSTEM
    fragment = (
        profile_for(language).prompt_fragments.get("edit", "") if language else ""
    )
    return _append_parts(_EDIT_SYSTEM, fragment)


def content_snapshot(question: Any) -> dict[str, Any]:
    """The editable content of one question row, as plain JSON-able values."""
    return {
        "prompt": str(getattr(question, "prompt", "") or ""),
        "answer": str(getattr(question, "expected_answer", "") or ""),
        "key_points": [
            str(point) for point in (getattr(question, "key_points", None) or [])
        ],
        "comparison": comparison_from_chunks(
            list(getattr(question, "recall_chunks", None) or [])
        ),
        "kind": str(getattr(question, "kind", "") or "recall"),
    }


def snapshot_fingerprint(snapshot: dict[str, Any]) -> str:
    """SHA-256 of the canonical content snapshot; the apply stale guard."""
    payload = {
        key: snapshot.get(key)
        for key in ("prompt", "answer", "key_points", "comparison", "kind")
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def split_sentences(text: str) -> list[str]:
    parts = _SENTENCE_SPLIT_RE.split(str(text or "").strip())
    return [part.strip() for part in parts if part.strip()]


def unsupported_sentences(proposed_answer: str, base_answer: str) -> list[str]:
    """Proposed sentences that are not substrings of the saved answer.

    The list is capped; emptiness still reflects every sentence, so a
    deletion or a reorder of saved sentences stays supported.
    """
    base_norm = _normalize_source(base_answer)
    missing: list[str] = []
    for sentence in split_sentences(proposed_answer):
        if not _source_contains(sentence, base_norm) and len(missing) < _MAX_UNSUPPORTED:
            missing.append(sentence)
    return missing


def _comparison_dict(comparison: Any) -> dict[str, Any]:
    return {
        "left": {"label": comparison.left.label, "points": list(comparison.left.points)},
        "right": {
            "label": comparison.right.label,
            "points": list(comparison.right.points),
        },
    }


def _comparison_usable(comparison: Any) -> bool:
    return bool(
        comparison is not None
        and comparison.left.label.strip()
        and comparison.right.label.strip()
        and comparison.left.points
        and comparison.right.points
    )


def parse_partial(data: Any) -> dict[str, Any] | None:
    """Keep only the allowed changed fields; None when the reply is unusable.

    Extra keys are dropped. A null field means "unchanged". A present field
    of the wrong type (or a one-sided comparison) makes the reply unusable.
    """
    if not isinstance(data, dict):
        return None
    partial: dict[str, Any] = {}
    for field_name, limit in (("prompt", 500), ("answer", 8000)):
        if field_name not in data or data[field_name] is None:
            continue
        value = data[field_name]
        if not isinstance(value, str) or len(value) > limit:
            return None
        partial[field_name] = value
    if "key_points" in data and data["key_points"] is not None:
        raw = data["key_points"]
        if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
            return None
        partial["key_points"] = [
            point.strip() for point in raw if point.strip()
        ][:8]
    if "comparison" in data and data["comparison"] is not None:
        comparison = parse_comparison(data["comparison"])
        if not _comparison_usable(comparison):
            return None
        partial["comparison"] = _comparison_dict(comparison)
    return partial


def merge_proposal(
    base: dict[str, Any], partial: dict[str, Any]
) -> dict[str, Any]:
    """The full intended content: the partial overlaid on the saved snapshot."""
    return {
        "prompt": partial.get("prompt", base.get("prompt", "")),
        "answer": partial.get("answer", base.get("answer", "")),
        "key_points": list(partial.get("key_points", base.get("key_points") or [])),
        "comparison": copy.deepcopy(
            partial.get("comparison", base.get("comparison"))
        ),
    }


def _check_points(key_points: list[str]) -> None:
    """The funnel's zero/duplicate rule, with its messages."""
    if not key_points:
        raise ValueError("Write at least one key point.")
    seen: set[str] = set()
    for point in key_points:
        key = normalize(point)
        if key in seen:
            raise ValueError(f"Key point '{point}' is listed twice.")
        seen.add(key)


def validate_proposal(fields: dict[str, Any]) -> tuple[str, str, list[str], Any]:
    """PUT-identical validation of a full proposal.

    Returns the stripped prompt, answer and key points plus the parsed
    comparison (or None). Raises ValueError with the PUT/funnel messages.
    """
    prompt = str(fields.get("prompt") or "").strip()
    answer = str(fields.get("answer") or "").strip()
    if len(prompt) < 3 or len(answer) < 3:
        raise ValueError("Write the question and its answer.")
    comparison = None
    if fields.get("comparison") is not None:
        comparison = parse_comparison(fields["comparison"])
        if not _comparison_usable(comparison):
            raise ValueError("Name both sides and give each side at least one point.")
    key_points = [
        str(point).strip()
        for point in (fields.get("key_points") or [])
        if str(point).strip()
    ][:8]
    if comparison is None:
        _check_points(key_points)
    return prompt, answer, key_points, comparison


def _would_clear(
    base: dict[str, Any],
    prompt: str,
    answer: str,
    *,
    traps_present: bool,
    follow_up_present: bool,
) -> bool:
    changed = prompt != str(base.get("prompt") or "").strip() or answer != str(
        base.get("answer") or ""
    ).strip()
    return bool(changed and (traps_present or follow_up_present))


def _user_block(
    base_snapshot: dict[str, Any],
    *,
    instruction: str,
    language: str,
    settings: Settings,
) -> str:
    language_code = (language or "en").strip().lower()
    fragments_on = bool(getattr(settings, "llm_prompt_fragments_enabled", True))
    profile = profile_for(language_code)
    language_name = (
        (profile.llm_label or profile.label) if fragments_on else language_code
    )
    current = {
        key: base_snapshot.get(key)
        for key in ("prompt", "answer", "key_points", "comparison")
    }
    return (
        f"Language: {language_name}\n"
        f"Current question:\n{json.dumps(current, ensure_ascii=False)}\n"
        f"Instruction:\n```\n{instruction}\n```\n"
    )


async def propose_edit(
    base_snapshot: dict[str, Any],
    *,
    traps_present: bool,
    follow_up_present: bool,
    instruction: str,
    language: str,
    settings: Settings,
) -> ProposalResult:
    """Ask the model for a changed-fields proposal over the saved snapshot."""
    if not settings.llm_ready:
        raise EditUnavailable("The model is not configured.")
    language_code = (language or "en").strip().lower()
    fragments_on = bool(getattr(settings, "llm_prompt_fragments_enabled", True))
    user = _user_block(
        base_snapshot, instruction=instruction, language=language, settings=settings
    )
    data = await chat_json(
        edit_system_for(language_code, enabled=fragments_on),
        user,
        max_tokens=3000,
        temperature=0.0,
        timeout_s=settings.edit_by_instruction_timeout_s,
        settings=settings,
    )
    if not isinstance(data, dict):
        raise EditUnusable("The model returned no usable JSON.")
    partial = parse_partial(data)
    if partial is None:
        raise EditUnusable("The model returned a field in an unusable form.")
    merged = merge_proposal(base_snapshot, partial)
    try:
        prompt, answer, key_points, comparison = validate_proposal(merged)
    except ValueError as exc:
        raise EditUnusable(str(exc)) from exc
    proposal = {
        "prompt": prompt,
        "answer": answer,
        "key_points": key_points,
        "comparison": _comparison_dict(comparison) if comparison is not None else None,
    }
    unsupported = unsupported_sentences(
        answer, str(base_snapshot.get("answer") or "")
    )
    return ProposalResult(
        proposal=proposal,
        override_required=bool(unsupported),
        unsupported_sentences=unsupported,
        would_clear_traps=_would_clear(
            base_snapshot,
            prompt,
            answer,
            traps_present=traps_present,
            follow_up_present=follow_up_present,
        ),
    )


__all__ = [
    "EditUnavailable",
    "EditUnusable",
    "ProposalResult",
    "content_snapshot",
    "edit_system_for",
    "merge_proposal",
    "parse_partial",
    "propose_edit",
    "snapshot_fingerprint",
    "split_sentences",
    "unsupported_sentences",
    "validate_proposal",
]
