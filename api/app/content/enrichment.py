"""Additive derived-field enrichment for one stored question.

Enrichment proposes prompt variants, chunk accepts, and (recall only)
traps plus chunk implied_by edges. It never proposes a new prompt,
answer, key points or follow-up: the canonical content is passed through
the question-write funnel unchanged, with the stored required-word bag
riding along as extras, so authored traps and accepts survive and only
the missing derived fields are filled.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from app.content.ingestion import _normalize_source, _source_contains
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
_MAX_TRAPS = 2
_MAX_TRAP_ACCEPTS = 4
_MAX_IMPLIED_BY = 3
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

# Appended only when full=True (recall questions). Compare questions keep
# the E1 schema above: variants and accepts only.
_ENRICH_TRAPS_SECTION = """Additional derived fields for this recall question:
- traps: at most 2 entries {"wrong_claim": "...", "accepts": ["..."], "correction": "..."}.
  Each trap is one plausible wrong claim a child might say about this answer; accepts are
  short alternative wordings for the same wrong claim; correction must reuse wording copied
  from the answer. Never state the correct answer itself as a wrong claim.
- implied_by_by_chunk: [{"label": "...", "implied_by": ["..."]}] by exact chunk labels.
  Include an entry only when the listed points fully cover this chunk's point.
Return traps and implied_by_by_chunk alongside variants and accepts_by_chunk in one JSON.
"""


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


_src = _normalize_source


def _supported(value: Any, norm_source: str) -> bool:
    return _source_contains(value, norm_source)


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


def _trap_accepts(raw_accepts: Any, *, wrong_norm: str, answer_norm: str):
    if not isinstance(raw_accepts, list):
        return [], 0
    kept: list[str] = []
    kept_norms: set[str] = set()
    rejected = 0
    for raw in raw_accepts:
        cleaned = _clean_text(raw, 80)
        norm = normalize(cleaned) if cleaned else ""
        invalid = (
            cleaned is None or len(cleaned.split()) > 6 or len(norm) < 2
            or norm == wrong_norm or norm in kept_norms
            or _supported(cleaned, answer_norm) or len(kept) >= _MAX_TRAP_ACCEPTS
        )
        if invalid:
            rejected += 1
            continue
        kept.append(cleaned)
        kept_norms.add(norm)
    return kept, rejected


def _anchor_candidates(chunks: list[Any], key_points: Any) -> list[str]:
    raw: list[Any] = [
        value
        for chunk in chunks or []
        for value in (_chunk_label(chunk), _chunk_spoken(chunk))
    ]
    raw.extend(list(key_points or []))
    return [
        " ".join(v.split())
        for v in raw
        if isinstance(v, str) and v.strip()
    ]


def validate_traps(
    data_traps: Any, *, answer: str, chunks: list[Any], key_points: Any,
    chapter_language: str,
) -> tuple[list[dict[str, Any]], int]:
    """Admit plausible wrong claims anchored in the answer; count rejects."""
    if not isinstance(data_traps, list):
        return [], 0
    answer_norm = _src(answer)
    candidates = _anchor_candidates(chunks, key_points)
    admitted: list[dict[str, Any]] = []
    admitted_norms: set[str] = set()
    rejected = 0
    for trap in data_traps:
        if not isinstance(trap, dict):
            rejected += 1
            continue
        wrong = _clean_text(trap.get("wrong_claim"), 160)
        correction = _clean_text(trap.get("correction"), 320)
        if (wrong is None or correction is None
                or not 2 <= len(wrong.split()) <= 20 or len(correction) < 10):
            rejected += 1
            continue
        if _supported(wrong, answer_norm):
            rejected += 1
            continue
        kept, accept_rejected = _trap_accepts(
            trap.get("accepts"), wrong_norm=normalize(wrong), answer_norm=answer_norm)
        rejected += accept_rejected
        correction_norm = _src(correction)
        anchored = any(
            len(_src(p)) >= 4 and _supported(p, answer_norm)
            and _supported(p, correction_norm) for p in candidates)
        if not anchored:
            rejected += 1
            continue
        if not (_script_ok(correction, chapter_language)
                and _script_ok(wrong, chapter_language)):
            rejected += 1
            continue
        wrong_norm = normalize(wrong)
        if wrong_norm in admitted_norms or len(admitted) >= _MAX_TRAPS:
            rejected += 1
            continue
        admitted.append({"wrong_claim": wrong, "accepts": kept, "correction": correction})
        admitted_norms.add(wrong_norm)
    return admitted, rejected


def _chunk_labels(chunks: list[Any]) -> list[str]:
    labels: list[str] = []
    for chunk in chunks or []:
        label = _chunk_label(chunk).strip()
        if label:
            labels.append(label)
    return labels


def _existing_implied_graph(chunks: list[Any], label_set: set[str]):
    graph: dict[str, list[str]] = {}
    for chunk in chunks or []:
        if not isinstance(chunk, dict):
            continue
        label = _chunk_label(chunk).strip()
        if not label or label in graph:
            continue
        kept: list[str] = []
        raw = chunk.get("implied_by")
        for target in raw if isinstance(raw, (list, tuple)) else []:
            text = target.strip() if isinstance(target, str) else ""
            if text in label_set and text != label and text not in kept:
                kept.append(text)
        graph[label] = kept
    return graph


def _has_cycle(graph: dict[str, list[str]]) -> bool:
    state: dict[str, int] = {}

    def visit(node: str) -> bool:
        state[node] = 1
        for nxt in graph.get(node, []):
            if state.get(nxt, 0) == 1:
                return True
            if state.get(nxt, 0) == 0 and visit(nxt):
                return True
        state[node] = 2
        return False

    return any(state.get(node, 0) == 0 and visit(node) for node in graph)


def _proposed_target_count(items: Any) -> int:
    if not isinstance(items, list):
        return 0
    total = 0
    for item in items:
        targets = item.get("implied_by") if isinstance(item, dict) else None
        total += len(targets) if isinstance(targets, list) else 1
    return total


def validate_implied_by(data_items: Any, *, chunks: list[Any]):
    """Merge proposed implied_by edges; count every rejected target."""
    if not isinstance(data_items, list):
        return {}, 0
    labels = _chunk_labels(chunks)
    label_set = set(labels)
    duplicates = _duplicate_chunk_labels(chunks)
    merged = _existing_implied_graph(chunks, label_set)
    for label in label_set:
        merged.setdefault(label, [])
    if _has_cycle(merged):
        return {}, _proposed_target_count(data_items)
    changed: dict[str, list[str]] = {}
    rejected = 0
    for item in data_items:
        if not isinstance(item, dict):
            rejected += 1
            continue
        raw_label = item.get("label")
        label = raw_label.strip() if isinstance(raw_label, str) else ""
        raw_targets = item.get("implied_by")
        if label not in label_set or normalize(label) in duplicates:
            rejected += len(raw_targets) if isinstance(raw_targets, list) else 1
            continue
        if not isinstance(raw_targets, list):
            rejected += 1
            continue
        new_targets: list[str] = []
        for raw in raw_targets:
            target = raw.strip() if isinstance(raw, str) else ""
            invalid = (
                not isinstance(raw, str) or target not in label_set
                or target == label or target in merged[label]
                or target in new_targets or normalize(target) in duplicates
                or len(merged[label]) + len(new_targets) >= _MAX_IMPLIED_BY
            )
            if invalid:
                rejected += 1
                continue
            new_targets.append(target)
        if not new_targets:
            continue
        tentative = {key: list(values) for key, values in merged.items()}
        tentative[label] = [*merged[label], *new_targets]
        if _has_cycle(tentative):
            rejected += len(new_targets)
            continue
        merged[label] = tentative[label]
        changed[label] = list(tentative[label])
    return changed, rejected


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


def _is_compare_snapshot(question: Any, chunks: list[Any]) -> bool:
    if str(getattr(question, "kind", "") or "recall") == "compare":
        return True
    return any(
        isinstance(chunk, dict) and bool(chunk.get("side") or chunk.get("pair"))
        for chunk in chunks
    )


def _snapshot(db: Any, question: Any, chapter: Any) -> dict[str, Any]:
    chapter_language = (str(getattr(chapter, "language", "") or "en")).strip().lower()
    subject_id = getattr(chapter, "subject_id", None)
    subject = db.get(Subject, subject_id) if subject_id else None
    existing = _existing_variants(question)
    chunks = copy.deepcopy(list(getattr(question, "recall_chunks", None) or []))
    existing_traps = copy.deepcopy(list(getattr(question, "traps", None) or []))
    is_compare = _is_compare_snapshot(question, chunks)
    return {
        "chapter_language": chapter_language or "en",
        "subject_code": subject.code if subject is not None else None,
        "canonical_prompt": prompt_text(question, chapter_language or "en"),
        "expected_answer": str(getattr(question, "expected_answer", "") or ""),
        "kind": str(getattr(question, "kind", "") or "recall"),
        "key_points": list(getattr(question, "key_points", None) or []),
        "chunks": chunks,
        "existing_variants": existing,
        "missing_languages": _missing_languages(existing, chapter_language or "en"),
        "stored_bag": list(getattr(question, "required_words", None) or []),
        "traps_present": bool(existing_traps),
        "existing_traps": existing_traps,
        "is_compare": is_compare,
        "needs_traps": not is_compare and len(existing_traps) == 0,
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
        row["implied_by"] = list(chunk.get("implied_by") or [])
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
        "needs_traps": bool(snapshot.get("needs_traps", False)),
    }
    return json.dumps(payload, ensure_ascii=False)


def _augment_chunks(chunks: list[Any], admitted: dict[str, list[str]],
                    implied_by: dict[str, list[str]] | None = None) -> list[Any]:
    augmented = copy.deepcopy(chunks)
    implied_by = implied_by or {}
    for chunk in augmented:
        if not isinstance(chunk, dict):
            continue
        extras = admitted.get(_chunk_label(chunk)) or []
        if extras:
            merged: list[str] = []
            seen: set[str] = set()
            for value in [*_chunk_accepts(chunk), *extras]:
                key = normalize(value)
                if not value.strip() or not key or key in seen:
                    continue
                seen.add(key)
                merged.append(value)
            chunk["accepts"] = merged
        label = _chunk_label(chunk).strip()
        if label in implied_by:
            chunk["implied_by"] = list(implied_by[label])
    return augmented


def _outcome(
    admitted_variants: int = 0,
    admitted_accepts: int = 0,
    rejected_variants: int = 0,
    rejected_accepts: int = 0,
    admitted_traps: int = 0,
    rejected_traps: int = 0,
    admitted_implied_by: int = 0,
    rejected_implied_by: int = 0,
    *,
    skipped: str | None = None,
) -> EnrichmentOutcome:
    admitted = {"variants": admitted_variants, "accepts": admitted_accepts,
                "traps": admitted_traps, "implied_by": admitted_implied_by}
    rejected = {"variants": rejected_variants, "accepts": rejected_accepts,
                "traps": rejected_traps, "implied_by": rejected_implied_by}
    return EnrichmentOutcome(admitted=admitted, rejected=rejected, skipped=skipped)


async def _request_enrichment(snapshot: dict[str, Any], settings: Any) -> Any:
    fragments_on = bool(getattr(settings, "llm_prompt_fragments_enabled", True))
    full = not snapshot.get("is_compare", False)
    system = enrichment_system_for(
        snapshot["chapter_language"],
        snapshot["subject_code"],
        enabled=fragments_on,
        full=full,
    )
    return await chat_json(
        system,
        _user_block(snapshot, fragments_on=fragments_on),
        max_tokens=3000 if full else 2000,
        temperature=0.0,
        timeout_s=getattr(settings, "enrichment_timeout_s", 30.0),
        settings=settings,
    )


def _trap_outcome(data: dict[str, Any], snapshot: dict[str, Any]):
    raw = data.get("traps")
    if not snapshot.get("needs_traps", False):
        return [], len(raw) if isinstance(raw, list) else 0
    return validate_traps(raw, answer=snapshot["expected_answer"],
                          chunks=snapshot["chunks"], key_points=snapshot["key_points"],
                          chapter_language=snapshot["chapter_language"])


def _new_implied_count(merged: dict[str, list[str]], existing: dict[str, list[str]]):
    return sum(1 for label, targets in merged.items() for t in targets
               if t not in existing.get(label, []))


def _implied_outcome(data: dict[str, Any], snapshot: dict[str, Any]):
    raw = data.get("implied_by_by_chunk")
    if snapshot.get("is_compare", False):
        return {}, _proposed_target_count(raw), 0
    merged, rejected = validate_implied_by(raw, chunks=snapshot["chunks"])
    if not merged:
        return merged, rejected, 0
    existing = _existing_implied_graph(snapshot["chunks"],
                                       set(_chunk_labels(snapshot["chunks"])))
    return merged, rejected, _new_implied_count(merged, existing)


def _validate_reply(data: dict[str, Any], snapshot: dict[str, Any]):
    variants, variants_rejected = validate_variants(
        data.get("variants"), canonical_prompt=snapshot["canonical_prompt"],
        chapter_language=snapshot["chapter_language"],
        missing_languages=snapshot["missing_languages"])
    accepts, accepts_rejected = validate_accepts(
        data.get("accepts_by_chunk"), chunks=snapshot["chunks"],
        chapter_language=snapshot["chapter_language"])
    traps, traps_rejected = _trap_outcome(data, snapshot)
    implied, implied_rejected, implied_admitted = _implied_outcome(data, snapshot)
    return (variants, variants_rejected, accepts, accepts_rejected, traps,
            traps_rejected, implied, implied_rejected, implied_admitted)


def _is_stale(db, question, chapter, snapshot) -> bool:
    """True when stored content changed since the snapshot was taken.

    LLM calls take seconds; a mid-call teacher edit must not be overwritten.
    Every snapshot key is content or derived from it, so compare whole dicts.
    """
    db.refresh(question)
    db.refresh(chapter)
    return _snapshot(db, question, chapter) != snapshot


def _persist_enrichment(db, question, snapshot, variants, accepts, traps=(), implied_by=None):
    variants_full = {
        code: variants.get(code) or snapshot["existing_variants"].get(code)
        for code in _STORABLE_VARIANTS
    }
    # traps are passed only when newly admitted for a trap-less recall
    # question; otherwise they stay UNSET so unchanged content keeps them.
    # follow_up always stays UNSET: enrichment never generates one.
    traps_kw: dict[str, Any] = {}
    if snapshot.get("needs_traps", False) and traps:
        traps_kw["traps"] = list(traps)
    apply_question_content(
        db,
        question,
        chapter_language=snapshot["chapter_language"],
        prompt=snapshot["canonical_prompt"],
        answer=snapshot["expected_answer"],
        recall_chunks=_augment_chunks(snapshot["chunks"], accepts, implied_by),
        required_words_extras=list(snapshot["stored_bag"]),
        variants=variants_full,
        origin=None,
        content_version=None,
        **traps_kw,
    )
    # No await between the funnel flush above and this commit.
    db.commit()


async def enrich_question(db, question, chapter, *, settings=None) -> EnrichmentOutcome:
    """Fill missing derived fields for one question; never raise."""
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
        (variants, variants_rejected, accepts, accepts_rejected, traps,
         traps_rejected, implied, implied_rejected, implied_admitted) = (
            _validate_reply(data, snapshot))
        if _is_stale(db, question, chapter, snapshot):
            logger.info("Enrichment skipped stale question %s: content changed", question_id)
            return _outcome(skipped="stale")
        accepts_count = sum(len(values) for values in accepts.values())
        if not variants and accepts_count == 0 and not traps and not implied_admitted:
            return _outcome(
                rejected_variants=variants_rejected,
                rejected_accepts=accepts_rejected,
                rejected_traps=traps_rejected,
                rejected_implied_by=implied_rejected,
            )
        _persist_enrichment(db, question, snapshot, variants, accepts, traps, implied)
        return _outcome(
            admitted_variants=len(variants),
            admitted_accepts=accepts_count,
            rejected_variants=variants_rejected,
            rejected_accepts=accepts_rejected,
            admitted_traps=len(traps),
            rejected_traps=traps_rejected,
            admitted_implied_by=implied_admitted,
            rejected_implied_by=implied_rejected,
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
    "validate_implied_by",
    "validate_traps",
    "validate_variants",
]
