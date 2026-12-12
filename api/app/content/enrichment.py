"""Additive derived-field enrichment for one stored question.

Enrichment proposes prompt variants and chunk accepts only. It never
proposes a new prompt, answer, key points or follow-up: the canonical
content is passed through the question-write funnel unchanged, with the
stored required-word bag riding along as extras, so authored traps and
accepts survive and only the missing derived fields are filled.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from app.content.language_detect import VARIANT_FIELD
from app.content.question_write import apply_question_content
from app.content.subject_prompts import subject_overlay
from app.database_models import Subject
from app.platform.llm_client import chat_json
from app.settings import get_settings
from app.tutor.language.registry import profile_for, prompt_text
from app.tutor.text_utils import content_words, normalize, same_word

logger = logging.getLogger(__name__)

_STORABLE_VARIANTS = ("hi", "hinglish", "mr")
_MAX_ACCEPTS_PER_CHUNK = 6
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")

_ENRICH_SYSTEM = """You propose ADDITIVE derived fields for one recitation question.
Propose only the derived fields listed below. Never propose or change the
prompt, the answer, the key_points, or a follow_up.

Rules:
- variants are translations of the PROMPT ONLY. Keep the meaning exactly and
  keep every number and every name exactly as written.
- accepts_by_chunk: alternative wordings a child might say for the same chunk
  point, as short phrases. Name each chunk by its exact label. Propose a
  wording only when it plainly says the same point.
- Return only JSON with exactly these keys:
  {"variants": {"<lang>": "..."}, "accepts_by_chunk": [{"label": "...", "accepts": ["..."]}]}
- Script rules: copy each language's script exactly (Devanagari for hi and
  mr, Roman script for hinglish — never Devanagari for hinglish).
- Return only JSON, no prose outside it.
"""

# Phase E2 fills this delimited section (traps and implied_by); it stays
# empty in E1 so the E1 schema above carries variants and accepts only.
_ENRICH_TRAPS_SECTION = ""


@dataclass(slots=True)
class EnrichmentOutcome:
    admitted: dict[str, int] = field(default_factory=dict)
    rejected: dict[str, int] = field(default_factory=dict)
    skipped: str | None = None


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


def enrichment_system_for(
    language: str | None = None,
    subject_code: str | None = None,
    *,
    enabled: bool | None = None,
    full: bool = False,
) -> str:
    """_ENRICH_SYSTEM plus the language fragment and subject style overlay."""
    if not _fragments_enabled(enabled):
        return _ENRICH_SYSTEM
    fragment = (
        profile_for(language).prompt_fragments.get("extract", "") if language else ""
    )
    overlay = subject_overlay(subject_code)
    style = (
        f"Style guidance for this subject (style only; the verbatim rules above "
        f"win over this style guidance): {overlay}"
        if overlay
        else ""
    )
    traps_section = _ENRICH_TRAPS_SECTION if full else ""
    return _append_parts(_ENRICH_SYSTEM, fragment, style, traps_section)


def _script_ok(text: str, language: str) -> bool:
    devanagari = len(_DEVANAGARI_RE.findall(text))
    latin = len(_LATIN_RE.findall(text))
    if language in {"hi", "mr"}:
        return devanagari >= 8 and devanagari >= latin
    if language in {"en", "hinglish"}:
        return devanagari == 0
    return False


def _clean_text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or len(text) > limit:
        return None
    return text


def _capitalized_tokens(canonical_prompt: str) -> list[str]:
    return [
        match.group(0)
        for match in re.finditer(r"[A-Z][a-zA-Z']+", canonical_prompt)
        if match.start() != 0
    ]


def validate_variants(
    data_variants: Any,
    *,
    canonical_prompt: str,
    chapter_language: str,
    missing_languages: Any,
) -> tuple[dict[str, str], int]:
    """Admit variant texts for missing languages only; count the rejects."""
    if not isinstance(data_variants, dict):
        return {}, 0
    missing = set(missing_languages or [])
    canonical_digits = Counter(re.findall(r"\d+", canonical_prompt or ""))
    canonical_norm = normalize(canonical_prompt or "")
    names = _capitalized_tokens(canonical_prompt or "")
    admitted: dict[str, str] = {}
    rejected = 0
    for code, value in data_variants.items():
        cleaned = _clean_text(value, 500)
        if (
            code not in missing
            or cleaned is None
            or not _script_ok(cleaned, str(code))
            or canonical_digits - Counter(re.findall(r"\d+", cleaned))
            or normalize(cleaned) == canonical_norm
            or (
                code in {"en", "hinglish"}
                and any(token not in cleaned for token in names)
            )
        ):
            rejected += 1
            continue
        admitted[str(code)] = cleaned
    return admitted, rejected


def _chunk_label(chunk: Any) -> str:
    return str(chunk.get("label") or "") if isinstance(chunk, dict) else ""


def _chunk_spoken(chunk: Any) -> str:
    return str(chunk.get("spoken") or "") if isinstance(chunk, dict) else ""


def _chunk_accepts(chunk: Any) -> list[str]:
    if not isinstance(chunk, dict):
        return []
    return [str(value) for value in (chunk.get("accepts") or [])]


def _item_reject_count(item: Any) -> int:
    accepts = item.get("accepts") if isinstance(item, dict) else None
    return len(accepts) if isinstance(accepts, list) and accepts else 1


def _duplicate_chunk_labels(chunks: list[Any]) -> set[str]:
    counts = Counter(
        normalize(_chunk_label(chunk))
        for chunk in chunks
        if _chunk_label(chunk).strip()
    )
    return {label for label, count in counts.items() if count > 1}


def _find_chunk(chunks: list[Any], stripped_label: str) -> dict[str, Any] | None:
    for chunk in chunks:
        if isinstance(chunk, dict) and _chunk_label(chunk).strip() == stripped_label:
            return chunk
    return None


def _collides_with_other(
    norm: str,
    chunk: dict[str, Any],
    chunks: list[Any],
    admitted: dict[str, list[str]],
) -> bool:
    own_label = _chunk_label(chunk)
    for other in chunks:
        if not isinstance(other, dict) or _chunk_label(other) == own_label:
            continue
        norms = {normalize(_chunk_label(other)), normalize(_chunk_spoken(other))}
        norms.update(normalize(value) for value in _chunk_accepts(other))
        norms.update(
            normalize(value) for value in admitted.get(_chunk_label(other), [])
        )
        if norm in norms:
            return True
    return False


def _romanization_ok(cleaned: str, chapter_language: str) -> bool:
    if chapter_language not in {"hi", "mr"}:
        return False
    if _DEVANAGARI_RE.search(cleaned):
        return False
    tokens = re.findall(r"[A-Za-z]+", cleaned)
    return bool(tokens) and all(len(token) >= 3 for token in tokens)


def _accept_ok(
    cleaned: str,
    norm: str,
    *,
    chunk: dict[str, Any],
    chunks: list[Any],
    admitted: dict[str, list[str]],
    chapter_language: str,
) -> bool:
    label = _chunk_label(chunk)
    seen = {normalize(label), normalize(_chunk_spoken(chunk))}
    seen.update(normalize(value) for value in _chunk_accepts(chunk))
    seen.update(normalize(value) for value in admitted.get(label, []))
    if norm in seen or _collides_with_other(norm, chunk, chunks, admitted):
        return False
    target_tokens = content_words(f"{label} {_chunk_spoken(chunk)}")
    if any(
        same_word(token, target)
        for token in content_words(cleaned)
        for target in target_tokens
    ):
        return True
    return _romanization_ok(cleaned, chapter_language)


def validate_accepts(
    data_items: Any,
    *,
    chunks: list[Any],
    chapter_language: str,
) -> tuple[dict[str, list[str]], int]:
    """Admit per-chunk alternative wordings; count every rejected accept."""
    if not isinstance(data_items, list):
        return {}, 0
    duplicates = _duplicate_chunk_labels(chunks)
    admitted: dict[str, list[str]] = {}
    rejected = 0
    for item in data_items:
        label_text = item.get("label") if isinstance(item, dict) else None
        chunk = (
            _find_chunk(chunks, label_text.strip())
            if isinstance(label_text, str)
            else None
        )
        if chunk is None or normalize(_chunk_label(chunk)) in duplicates:
            rejected += _item_reject_count(item)
            continue
        label = _chunk_label(chunk)
        raw_accepts = item.get("accepts")
        if not isinstance(raw_accepts, list):
            rejected += 1
            continue
        for raw in raw_accepts:
            cleaned = _clean_text(raw, 80)
            norm = normalize(cleaned) if cleaned else ""
            room = len(_chunk_accepts(chunk)) + len(admitted.get(label, []))
            if (
                cleaned is None
                or len(cleaned.split()) > 6
                or len(norm) < 2
                or room >= _MAX_ACCEPTS_PER_CHUNK
                or not _accept_ok(
                    cleaned,
                    norm,
                    chunk=chunk,
                    chunks=chunks,
                    admitted=admitted,
                    chapter_language=chapter_language,
                )
            ):
                rejected += 1
                continue
            admitted.setdefault(label, []).append(cleaned)
    return admitted, rejected


def _existing_variants(question: Any) -> dict[str, str | None]:
    existing: dict[str, str | None] = {}
    for code in _STORABLE_VARIANTS:
        value = getattr(question, VARIANT_FIELD[code], None)
        existing[code] = value if isinstance(value, str) and value.strip() else None
    return existing


def _missing_languages(
    existing: dict[str, str | None], chapter_language: str
) -> list[str]:
    return [
        code
        for code in _STORABLE_VARIANTS
        if code != chapter_language and not existing.get(code)
    ]


def _snapshot(db: Any, question: Any, chapter: Any) -> dict[str, Any]:
    chapter_language = (str(getattr(chapter, "language", "") or "en")).strip().lower()
    subject_id = getattr(chapter, "subject_id", None)
    subject = db.get(Subject, subject_id) if subject_id else None
    existing = _existing_variants(question)
    return {
        "chapter_language": chapter_language or "en",
        "subject_code": subject.code if subject is not None else None,
        "canonical_prompt": prompt_text(question, chapter_language or "en"),
        "expected_answer": str(getattr(question, "expected_answer", "") or ""),
        "kind": str(getattr(question, "kind", "") or "recall"),
        "key_points": list(getattr(question, "key_points", None) or []),
        "chunks": copy.deepcopy(list(getattr(question, "recall_chunks", None) or [])),
        "existing_variants": existing,
        "missing_languages": _missing_languages(existing, chapter_language or "en"),
        "stored_bag": list(getattr(question, "required_words", None) or []),
        "traps_present": bool(getattr(question, "traps", None)),
    }


def _chunk_payload(chunks: list[Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        row: dict[str, Any] = {"label": _chunk_label(chunk)}
        if chunk.get("spoken"):
            row["spoken"] = str(chunk.get("spoken"))
        row["accepts"] = _chunk_accepts(chunk)
        for key in ("side", "pair", "group"):
            if chunk.get(key):
                row[key] = chunk.get(key)
        rows.append(row)
    return rows


def _user_block(snapshot: dict[str, Any], *, fragments_on: bool) -> str:
    chapter_language = snapshot["chapter_language"]
    profile = profile_for(chapter_language)
    language_name = (
        (profile.llm_label or profile.label) if fragments_on else chapter_language
    )
    payload = {
        "language": language_name,
        "prompt": snapshot["canonical_prompt"],
        "expected_answer": snapshot["expected_answer"],
        "kind": snapshot["kind"],
        "key_points": list(snapshot["key_points"]),
        "chunks": _chunk_payload(snapshot["chunks"]),
        "missing_variant_languages": list(snapshot["missing_languages"]),
    }
    return json.dumps(payload, ensure_ascii=False)


def _augment_chunks(
    chunks: list[Any], admitted: dict[str, list[str]]
) -> list[Any]:
    augmented = copy.deepcopy(chunks)
    for chunk in augmented:
        if not isinstance(chunk, dict):
            continue
        extras = admitted.get(_chunk_label(chunk)) or []
        if not extras:
            continue
        merged: list[str] = []
        seen: set[str] = set()
        for value in [*_chunk_accepts(chunk), *extras]:
            key = normalize(value)
            if not value.strip() or not key or key in seen:
                continue
            seen.add(key)
            merged.append(value)
        chunk["accepts"] = merged
    return augmented


def _outcome(
    admitted_variants: int = 0,
    admitted_accepts: int = 0,
    rejected_variants: int = 0,
    rejected_accepts: int = 0,
    *,
    skipped: str | None = None,
) -> EnrichmentOutcome:
    return EnrichmentOutcome(
        admitted={
            "variants": admitted_variants,
            "accepts": admitted_accepts,
            "traps": 0,
            "implied_by": 0,
        },
        rejected={
            "variants": rejected_variants,
            "accepts": rejected_accepts,
            "traps": 0,
            "implied_by": 0,
        },
        skipped=skipped,
    )


async def _request_enrichment(snapshot: dict[str, Any], settings: Any) -> Any:
    fragments_on = bool(getattr(settings, "llm_prompt_fragments_enabled", True))
    system = enrichment_system_for(
        snapshot["chapter_language"],
        snapshot["subject_code"],
        enabled=fragments_on,
        full=False,
    )
    return await chat_json(
        system,
        _user_block(snapshot, fragments_on=fragments_on),
        max_tokens=2000,
        temperature=0.0,
        timeout_s=getattr(settings, "enrichment_timeout_s", 30.0),
        settings=settings,
    )


def _validate_reply(
    data: dict[str, Any], snapshot: dict[str, Any]
) -> tuple[dict[str, str], int, dict[str, list[str]], int]:
    variants, variants_rejected = validate_variants(
        data.get("variants"),
        canonical_prompt=snapshot["canonical_prompt"],
        chapter_language=snapshot["chapter_language"],
        missing_languages=snapshot["missing_languages"],
    )
    accepts, accepts_rejected = validate_accepts(
        data.get("accepts_by_chunk"),
        chunks=snapshot["chunks"],
        chapter_language=snapshot["chapter_language"],
    )
    return variants, variants_rejected, accepts, accepts_rejected


def _persist_enrichment(db, question, snapshot, variants, accepts) -> None:
    variants_full = {
        code: variants.get(code) or snapshot["existing_variants"].get(code)
        for code in _STORABLE_VARIANTS
    }
    # traps and follow_up stay UNSET so unchanged content keeps them.
    apply_question_content(
        db,
        question,
        chapter_language=snapshot["chapter_language"],
        prompt=snapshot["canonical_prompt"],
        answer=snapshot["expected_answer"],
        recall_chunks=_augment_chunks(snapshot["chunks"], accepts),
        required_words_extras=list(snapshot["stored_bag"]),
        variants=variants_full,
        origin=None,
        content_version=None,
    )
    # No await between the funnel flush above and this commit.
    db.commit()


async def enrich_question(db, question, chapter, *, settings=None) -> EnrichmentOutcome:
    """Fill missing variants and accepts for one question; never raise."""
    settings = settings or get_settings()
    if not getattr(settings, "enrichment_enabled", True):
        return _outcome(skipped="disabled")
    if not getattr(settings, "llm_ready", False):
        return _outcome(skipped="llm_not_ready")
    question_id = getattr(question, "id", None)
    try:
        snapshot = _snapshot(db, question, chapter)
        data = await _request_enrichment(snapshot, settings)
        if not isinstance(data, dict):
            return _outcome()
        variants, variants_rejected, accepts, accepts_rejected = _validate_reply(
            data, snapshot
        )
        accepts_count = sum(len(values) for values in accepts.values())
        if not variants and accepts_count == 0:
            return _outcome(
                rejected_variants=variants_rejected,
                rejected_accepts=accepts_rejected,
            )
        _persist_enrichment(db, question, snapshot, variants, accepts)
        return _outcome(
            admitted_variants=len(variants),
            admitted_accepts=accepts_count,
            rejected_variants=variants_rejected,
            rejected_accepts=accepts_rejected,
        )
    except Exception:  # noqa: BLE001 - enrichment must never break its caller
        db.rollback()
        logger.exception("Enrichment failed for question %s", question_id)
        return _outcome(skipped="error")


__all__ = [
    "EnrichmentOutcome",
    "enrich_question",
    "enrichment_system_for",
    "validate_accepts",
    "validate_variants",
]
