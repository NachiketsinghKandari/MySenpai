"""The single funnel every question-content write goes through.

Seed sync, upload import and teacher edits used to rebuild chunks, bags and
variants in four different shapes, so an edit could destroy authored
``accepts`` while leaving stale traps and variants behind. ``apply_question_content``
takes the complete intended content and atomically recomputes the derived
set: canonical prompt and variants, preservation-merged chunks, key points,
kind, the required-word bag, trap/follow-up clearing, and in-flight progress
remapped through the label map. It never commits; the caller adds and
commits the row as before.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content.language_detect import SCRIPT_BY_LANGUAGE, VARIANT_FIELD, script_of
from app.database_models import Question, QuestionProgress
from app.tutor.language.registry import profile_for
from app.tutor.pedagogy.slot_correction import merge_required_words, slot_stopwords_for
from app.tutor.text_utils import content_words, normalize, required_token

logger = logging.getLogger(__name__)

# Sentinel: the caller did not supply this field, so the clearing rules
# decide between keeping the row's old value and clearing it.
UNSET = object()

_VARIANT_CODES = ("hi", "hinglish", "mr")


def clean_text(value: Any, limit: int = 4000) -> str:
    """One-line, whitespace-collapsed, length-capped text."""
    return " ".join(str(value or "").replace("\n", " ").split())[:limit].strip()


def chunk_for(
    point: str,
    *,
    group: str = "",
    side: str = "",
    pair: int = 0,
) -> dict[str, Any]:
    """One grader chunk.

    A comparison point is labelled "<side>: <point>" so a progress label read
    on its own still says which column it came from. The short point stays the
    spoken form and one of the accepted answers.
    """
    text = clean_text(point, 160)
    label = clean_text(f"{group}: {text}", 200) if group else text
    accepts = [text]
    if group:
        accepts.append(clean_text(f"{group} {text}", 200))
    chunk: dict[str, Any] = {"label": label, "accepts": accepts, "spoken": text}
    if group:
        chunk["group"] = group
    if side:
        chunk["side"] = side
    if pair:
        chunk["pair"] = pair
    return chunk


def contested_label_tokens(points_or_labels: Any, language: str) -> list[str]:
    """Grader-required label tokens invisible to frontier/slot mechanisms.

    A token is required when the grader keeps it
    (``text_utils.required_token``: normalized, not glue, longer than one
    character). It is contested when that required token is also filler for
    ``content_words``, a slot stop for ``language``, or in the language's
    dangling glue. Log-only audit data; callers must not reject content on
    this basis.
    """
    if isinstance(points_or_labels, str):
        items: list[Any] = [points_or_labels]
    else:
        items = list(points_or_labels or [])
    invisible = slot_stopwords_for(language) | set(profile_for(language).dangling_glue)
    contested: list[str] = []
    for item in items:
        label = str(item.get("label") or "") if isinstance(item, dict) else str(item or "")
        for token in normalize(label).split():
            if not required_token(token):
                continue
            if token in contested:
                continue
            if content_words(token) == [] or token in invisible:
                contested.append(token)
    return contested


def _comparison_chunks(comparison: Any) -> tuple[list[dict[str, Any]], list[str]]:
    chunks: list[dict[str, Any]] = []
    points: list[str] = []
    pair_count = max(len(comparison.left.points), len(comparison.right.points))
    for pair in range(1, pair_count + 1):
        for side_name, side in (("left", comparison.left), ("right", comparison.right)):
            if pair > len(side.points):
                continue
            point = side.points[pair - 1]
            chunks.append(
                chunk_for(point, group=side.label, side=side_name, pair=pair)
            )
            if point not in points:
                points.append(point)
    return chunks, points[:8]


def comparison_from_chunks(chunks: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Rebuild the left/right view from stored grader chunks.

    A comparison question is stored as paired chunks, each carrying its side,
    group heading and spoken point. Older recall questions have neither, so this
    returns None and the caller shows plain key points.
    """
    points: dict[str, list[str]] = {"left": [], "right": []}
    labels: dict[str, str] = {"left": "", "right": ""}
    for chunk in chunks or []:
        if not isinstance(chunk, dict):
            continue
        side = str(chunk.get("side") or "")
        if side not in points:
            continue
        spoken = str(chunk.get("spoken") or "").strip()
        if not spoken:
            continue
        labels[side] = labels[side] or str(chunk.get("group") or "").strip()
        points[side].append(spoken)
    if not points["left"] and not points["right"]:
        return None
    return {
        "left": {"label": labels["left"], "points": points["left"]},
        "right": {"label": labels["right"], "points": points["right"]},
    }


def build_question_row(
    *,
    number: int,
    prompt: str,
    answer: str,
    key_points: list[str],
    comparison: Any,
    required_extras: list[str],
    language: str,
) -> dict[str, Any]:
    """One imported question as a stored row dict (the extraction adapter)."""
    if comparison is not None:
        chunks, points = _comparison_chunks(comparison)
        return {
            "number": number,
            "kind": "compare",
            "prompt": prompt,
            "expected_answer": answer,
            "recall_chunks": chunks,
            "key_points": points,
            "required_words": None,
            "traps": [],
        }
    return {
        "number": number,
        "kind": "recall",
        "prompt": prompt,
        "expected_answer": answer,
        "recall_chunks": [chunk_for(point) for point in key_points],
        "key_points": list(key_points),
        "required_words": merge_required_words(
            answer, key_points, required_extras, language
        ),
        "traps": [],
    }


def _validate_points(key_points: list[str] | None) -> list[str]:
    cleaned = [str(point).strip() for point in (key_points or []) if str(point).strip()][
        :8
    ]
    if not cleaned:
        raise ValueError("Write at least one key point.")
    seen: set[str] = set()
    for point in cleaned:
        key = normalize(point)
        if key in seen:
            raise ValueError(f"Key point '{point}' is listed twice.")
        seen.add(key)
    return cleaned


def _clean_accepts(values: Any) -> list[str]:
    accepts: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        text = str(value or "").strip()
        key = normalize(text)
        if not text or not key or key in seen:
            continue
        seen.add(key)
        accepts.append(text)
        if len(accepts) >= 8:
            break
    return accepts


def _label_of(chunk: Any) -> str:
    return str(chunk.get("label") or "").strip() if isinstance(chunk, dict) else ""


def _spoken_of(chunk: Any) -> str:
    return str(chunk.get("spoken") or "").strip() if isinstance(chunk, dict) else ""


def _pair_of(chunk: Any) -> int:
    if not isinstance(chunk, dict):
        return 0
    try:
        return int(chunk.get("pair") or 0)
    except (TypeError, ValueError):
        return 0


def _side_pair(chunk: Any) -> tuple[str, int]:
    side = str(chunk.get("side") or "").strip().lower() if isinstance(chunk, dict) else ""
    return side, _pair_of(chunk)


def _is_compare_chunk(chunk: Any) -> bool:
    side, pair = _side_pair(chunk)
    return bool(side or pair)


def _authored_chunks(recall_chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chunks = list(recall_chunks or [])
    seen: set[str] = set()
    for chunk in chunks:
        label = _label_of(chunk)
        if not label:
            raise ValueError("Each key point needs a label.")
        key = normalize(label)
        if key in seen:
            raise ValueError(f"Key point '{label}' is listed twice.")
        seen.add(key)
    return chunks


def _base_chunks(
    *,
    key_points: list[str] | None,
    comparison: Any,
    recall_chunks: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    if recall_chunks is not None:
        return _authored_chunks(recall_chunks)
    if comparison is not None:
        return _comparison_chunks(comparison)[0]
    return [chunk_for(point) for point in _validate_points(key_points)]


def _match_bases(
    base: list[dict[str, Any]], old: list[Any]
) -> dict[int, int]:
    """Base index -> old index. Labels are identity and are never renamed."""
    pool = [
        (index, chunk)
        for index, chunk in enumerate(old)
        if isinstance(chunk, dict) and _label_of(chunk)
    ]
    matches: dict[int, int] = {}
    consumed: set[int] = set()

    def bucket_matches(base_chunk: dict[str, Any], old_chunk: dict[str, Any]) -> bool:
        return _side_pair(base_chunk) == _side_pair(old_chunk)

    def find(base_index: int, key_of: Any, *, compare_only: bool) -> None:
        base_chunk = base[base_index]
        needle = normalize(key_of(base_chunk))
        if not needle:
            return
        for old_index, old_chunk in pool:
            if old_index in consumed:
                continue
            if compare_only and not bucket_matches(base_chunk, old_chunk):
                continue
            if normalize(key_of(old_chunk)) == needle:
                matches[base_index] = old_index
                consumed.add(old_index)
                return

    for key_of in (_label_of, _spoken_of):
        for index, chunk in enumerate(base):
            if index not in matches and not _is_compare_chunk(chunk):
                find(index, key_of, compare_only=False)
    # Comparison chunks match inside their (side, pair) bucket, in the same
    # label-then-spoken order.
    for key_of in (_label_of, _spoken_of):
        for index, chunk in enumerate(base):
            if index not in matches and _is_compare_chunk(chunk):
                find(index, key_of, compare_only=True)
    for index, chunk in enumerate(base):
        if index in matches or not _is_compare_chunk(chunk):
            continue
        bucket = [
            old_index
            for old_index, old_chunk in pool
            if old_index not in consumed and bucket_matches(chunk, old_chunk)
        ]
        if len(bucket) == 1:
            matches[index] = bucket[0]
            consumed.add(bucket[0])
    _match_by_accepts(base, pool, matches, consumed)
    return matches


def _normalized_set(values: Any) -> set[str]:
    return {
        normalize(str(value))
        for value in (values or [])
        if str(value).strip() and normalize(str(value))
    }


def _match_by_accepts(base, pool, matches, consumed) -> None:
    """Recall accepts are the last resort, after label and spoken."""
    for index, chunk in enumerate(base):
        if index in matches or _is_compare_chunk(chunk):
            continue
        needles = _normalized_set(chunk.get("accepts") or [])
        for old_index, old_chunk in pool:
            if old_index in consumed:
                continue
            if needles & _normalized_set(old_chunk.get("accepts") or []):
                matches[index] = old_index
                consumed.add(old_index)
                break


def _merge_chunks(
    base: list[dict[str, Any]], old: list[Any], *, is_compare: bool
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    matches = _match_bases(base, old)
    labels: list[str] = []
    for index, chunk in enumerate(base):
        matched = old[matches[index]] if index in matches else None
        labels.append(_label_of(matched) if matched is not None else _label_of(chunk))
    seen: set[str] = set()
    for label in labels:
        if not label:
            raise ValueError("Each key point needs a label.")
        key = normalize(label)
        if key in seen:
            raise ValueError(f"Key point '{label}' is listed twice.")
        seen.add(key)
    surviving = set(labels)
    new_chunks: list[dict[str, Any]] = []
    implied_sources: list[Any] = []
    label_map: dict[str, str] = {}
    for index, chunk in enumerate(base):
        matched = old[matches[index]] if index in matches else None
        label = labels[index]
        if matched is not None:
            label_map[_label_of(matched)] = label
            # Explicit caller wording wins; stored fills only when none given.
            spoken = _spoken_of(chunk) or _spoken_of(matched)
            accepts = _clean_accepts(
                list(matched.get("accepts") or []) + list(chunk.get("accepts") or [])
            )
            # implied_by unions old and base; the pass below filters/dedups.
            implied_sources.append(list(matched.get("implied_by") or []) + list(chunk.get("implied_by") or []))
        else:
            spoken = _spoken_of(chunk)
            accepts = _clean_accepts(chunk.get("accepts") or [])
            implied_sources.append(chunk.get("implied_by") or [])
        built: dict[str, Any] = {"label": label, "accepts": accepts}
        if spoken:
            built["spoken"] = spoken
        if is_compare:
            group = (
                str(chunk.get("group") or "").strip() if isinstance(chunk, dict) else ""
            )
            side, pair = _side_pair(chunk)
            if group:
                built["group"] = group
            if side:
                built["side"] = side
            if pair:
                built["pair"] = pair
        new_chunks.append(built)
    for built, source in zip(new_chunks, implied_sources):
        kept: list[str] = []
        for value in source or []:
            text = str(value or "").strip()
            if text and text in surviving and text != built["label"] and text not in kept:
                kept.append(text)
        if kept:
            built["implied_by"] = kept
    return new_chunks, label_map


def _remap_progress(
    db: Session,
    question: Question,
    label_map: dict[str, str],
    surviving: list[str],
    traps_kept: bool,
) -> None:
    """Prune orphaned progress keys; landed credit follows the label map."""
    if question.id is None:
        return
    surviving_set = set(surviving)
    claims = {
        str(trap.get("wrong_claim") or "")
        for trap in (question.traps or [])
        if isinstance(trap, dict)
    }
    rows = db.scalars(
        select(QuestionProgress).where(QuestionProgress.question_id == question.id)
    ).all()
    for row in rows:
        landed: list[str] = []
        for label in row.landed_labels or []:
            new = label_map.get(str(label))
            if new is not None and new not in landed:
                landed.append(new)
        row.landed_labels = list(landed)
        landed_set = set(landed)
        row.missing_labels = [label for label in surviving if label not in landed_set]
        row.chunk_states = {
            label_map.get(str(key), str(key)): value
            for key, value in (row.chunk_states or {}).items()
            if label_map.get(str(key), str(key)) in surviving_set
        }
        tries: dict[str, Any] = {}
        for key, value in (row.correction_tries or {}).items():
            text_key = str(key)
            mapped = label_map.get(text_key, text_key)
            if mapped in surviving_set:
                tries[mapped] = value
            elif (
                traps_kept
                and text_key.startswith("__trap__:")
                and text_key[len("__trap__:") :] in claims
            ):
                tries[text_key] = value
        row.correction_tries = dict(tries)


def _variant_value(variants: Any, code: str) -> Any:
    if not isinstance(variants, dict):
        return None
    return variants.get(code)


def _effective_prompt(prompt: str, variants: Any, language: str) -> str:
    if variants is UNSET or language not in _VARIANT_CODES:
        return prompt
    value = _variant_value(variants, language)
    if value and str(value).strip():
        return str(value)
    return prompt


def _apply_variants(
    question: Question,
    *,
    language: str,
    prompt: str,
    prompt_changed: bool,
    variants: Any,
) -> None:
    if variants is not UNSET:
        question.prompt_hi = _variant_value(variants, "hi")
        question.prompt_hinglish = _variant_value(variants, "hinglish")
        question.prompt_mr = _variant_value(variants, "mr")
        question.prompt = _effective_prompt(prompt, variants, language)
        english = _variant_value(variants, "en")
        if english and str(english).strip():
            question.prompt_en = english
        elif language == "en":
            question.prompt_en = question.prompt
        elif prompt_changed:
            # A non-English prompt edit invalidates the preserved English
            # beside it; switching back must not resurrect the old question.
            question.prompt_en = None
        return
    question.prompt = prompt
    if language == "en":
        question.prompt_en = prompt
    if not prompt_changed:
        return
    question.prompt_hi = None
    question.prompt_hinglish = None
    question.prompt_mr = None
    if language != "en":
        question.prompt_en = None
    if language in _VARIANT_CODES:
        setattr(question, VARIANT_FIELD[language], prompt)


def _prepare_base(*, key_points, comparison, recall_chunks):
    if recall_chunks is not None and key_points is not None and comparison is None:
        _validate_points(key_points)
    base = _base_chunks(
        key_points=key_points, comparison=comparison, recall_chunks=recall_chunks
    )
    if not base:
        raise ValueError("Write at least one key point.")
    is_compare = comparison is not None or any(_is_compare_chunk(c) for c in base)
    return base, is_compare


def _derived_key_points(new_chunks: list[dict[str, Any]]) -> list[str]:
    points: list[str] = []
    seen: set[str] = set()
    for chunk in new_chunks:
        text = str(chunk.get("spoken") or chunk.get("label") or "").strip()
        key = normalize(text)
        if text and key not in seen:
            seen.add(key)
            points.append(text)
    return points


def _ancillary_values(*, traps, follow_up, content_changed, old_traps, old_follow_up):
    if traps is UNSET:
        new_traps = [] if content_changed else old_traps
    else:
        new_traps = traps
    if follow_up is UNSET:
        new_follow_up = None if content_changed else old_follow_up
    else:
        new_follow_up = follow_up
    return new_traps, new_follow_up, traps is UNSET and not content_changed


def _write_content_fields(
    question, language, answer, new_chunks, new_key_points, is_compare,
    required_words_extras, new_traps, new_follow_up, origin, content_version,
) -> None:
    question.expected_answer = answer
    question.kind = "compare" if is_compare else "recall"
    question.recall_chunks = [dict(chunk) for chunk in new_chunks]
    question.key_points = list(new_key_points)
    question.required_words = (
        None
        if is_compare
        else merge_required_words(answer, new_key_points, required_words_extras, language)
    )
    question.traps = new_traps
    question.follow_up = new_follow_up
    if origin is not None:
        question.origin = origin
    if content_version is not None:
        question.content_version = int(content_version)


def _audit_contested_labels(new_chunks: list[dict[str, Any]], language: str) -> None:
    for chunk in new_chunks:
        label = str(chunk.get("label") or "")
        contested = contested_label_tokens([label], language)
        if contested:
            logger.warning(
                "contested label tokens %s in point %r: grader-required but frontier/slot-invisible",
                contested,
                label,
            )


def apply_question_content(
    db: Session,
    question: Question,
    *,
    chapter_language: str,
    prompt: str,
    answer: str,
    key_points: list[str] | None = None,
    comparison: Any = None,
    recall_chunks: list[dict[str, Any]] | None = None,
    required_words_extras: list[str] | None = None,
    traps: Any = UNSET,
    follow_up: Any = UNSET,
    variants: Any = UNSET,
    origin: str | None = None,
    content_version: int | None = None,
) -> dict[str, str]:
    """Write the complete intended content onto ``question``; return label map."""
    language = (chapter_language or "en").strip().lower()
    old_prompt = str(question.prompt or "")
    old_answer = str(question.expected_answer or "")
    old_chunks = [
        dict(chunk) if isinstance(chunk, dict) else chunk
        for chunk in (question.recall_chunks or [])
    ]
    old_traps = list(question.traps or [])
    old_follow_up = question.follow_up
    base, is_compare = _prepare_base(
        key_points=key_points, comparison=comparison, recall_chunks=recall_chunks
    )
    new_chunks, label_map = _merge_chunks(base, old_chunks, is_compare=is_compare)
    new_key_points = _derived_key_points(new_chunks)
    effective = _effective_prompt(prompt, variants, language)
    prompt_changed = normalize(effective) != normalize(old_prompt)
    answer_changed = normalize(answer) != normalize(old_answer)
    content_changed = prompt_changed or answer_changed
    new_traps, new_follow_up, traps_kept = _ancillary_values(
        traps=traps, follow_up=follow_up, content_changed=content_changed,
        old_traps=old_traps, old_follow_up=old_follow_up,
    )
    _apply_variants(question, language=language, prompt=prompt,
                    prompt_changed=prompt_changed, variants=variants)
    _write_content_fields(
        question, language, answer, new_chunks, new_key_points, is_compare,
        required_words_extras, new_traps, new_follow_up, origin, content_version,
    )
    _audit_contested_labels(new_chunks, language)
    _remap_progress(
        db,
        question,
        label_map,
        [str(chunk.get("label") or "") for chunk in new_chunks],
        traps_kept,
    )
    db.flush()
    return label_map


def _in_target_script(value: Any, target_script: str) -> bool:
    """True when a value has the target script, tolerating proper nouns.

    ``script_of`` needs a longer sample to call a short word Devanagari, so it
    is safe for prompts but not for a two-word key point. Presence of target
    letters is the right test here: an English answer has no Devanagari, while
    a Hindi key point with an English acronym still has Devanagari. Digits and
    symbols are language-neutral, so an answer of "100" is allowed.
    """
    text = str(value or "").strip()
    if not text:
        return True
    devanagari = any(
        "\u0900" <= char <= "\u097f" and char.isalpha() for char in text
    )
    latin = any(char.isascii() and char.isalpha() for char in text)
    if not devanagari and not latin:
        return True
    if target_script == "devanagari":
        return devanagari
    return latin


def check_language_switch(old: str, new: str, questions: Any) -> None:
    """Refuse a cross-script language change without target-language prompts."""
    old_code = (old or "en").strip().lower()
    new_code = (new or "en").strip().lower()
    if new_code == old_code:
        return
    target_script = SCRIPT_BY_LANGUAGE.get(new_code, "latin")
    same_script = SCRIPT_BY_LANGUAGE.get(old_code, "latin") == target_script
    field = VARIANT_FIELD.get(new_code, "prompt")
    label = profile_for(new_code).label
    for question in questions or []:
        value = getattr(question, field, None)
        if new_code == "en":
            value = getattr(question, "prompt_en", None) or value
        if same_script:
            if not value or not str(value).strip():
                logger.warning(
                    "Language changes to %s without a %s prompt on question %s; "
                    "keeping the current prompt.",
                    new_code,
                    field,
                    getattr(question, "id", "?"),
                )
            continue
        if (
            not value
            or not str(value).strip()
            or script_of(str(value)) != target_script
        ):
            raise ValueError(
                f"This chapter's questions are not written in {label} yet. "
                f"Write them in {label} before changing the language."
            )
    for question in questions or []:
        answer = getattr(question, "expected_answer", None)
        if not _in_target_script(answer, target_script):
            raise ValueError(
                f"This chapter's answers are not written in {label} yet. "
                f"Edit the answer in {label} before changing the language."
            )
        points = getattr(question, "key_points", None) or []
        for point in points:
            value = point.get("label") if isinstance(point, dict) else point
            if value and not _in_target_script(value, target_script):
                raise ValueError(
                    f"This chapter's key points are not written in {label} yet. "
                    f"Edit them in {label} before changing the language."
                )


def recanonicalize_prompts(
    questions: Any, new_language: str, old_language: str | None = None
) -> None:
    """Make the canonical prompt the new language's variant when one exists.

    The English original is stamped into ``prompt_en`` before the canonical
    prompt is overwritten, and restored when switching back to English.
    """
    code = (new_language or "en").strip().lower()
    old_code = (old_language or "en").strip().lower()
    field = VARIANT_FIELD.get(code, "prompt")
    for question in questions or []:
        if old_code == "en" and not getattr(question, "prompt_en", None):
            question.prompt_en = question.prompt
        if field == "prompt":
            english = getattr(question, "prompt_en", None)
            if english and str(english).strip():
                question.prompt = english
            continue
        value = getattr(question, field, None)
        if value and str(value).strip():
            question.prompt = value


__all__ = [
    "UNSET",
    "apply_question_content",
    "build_question_row",
    "check_language_switch",
    "chunk_for",
    "clean_text",
    "comparison_from_chunks",
    "contested_label_tokens",
    "recanonicalize_prompts",
]
