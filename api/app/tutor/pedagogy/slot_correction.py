"""One missing slot word inside an otherwise faithful recitation.

The detector fires only on a very specific shape: the child recites the
model answer in order, omits exactly one required word or phrase, and
substitutes nothing. Everything else — a paraphrase, a stall, a trap, a
negation — is left to the ordinary grading and coaching paths.

The required-word bag is derived from the answer itself (content words,
with key-point phrases kept whole) unless the question already stores
one in ``required_words``. Nothing here calls a model; a pause nudge
must stay instant and offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.tutor.text_utils import STOPWORDS, content_words, count_words, normalize, same_word

from ..language.registry import profile_for
from .continuation import ContinuationSpan, _is_terminal
from .grading import _NEGATORS, find_trap, is_comparison_question, is_explicit_help
from .coaching import find_repetition
from .question_content import model_answer

# English-only slot stopwords on top of the profile glue and STOPWORDS.
# "own" is a content word for the grader, but a child who drops it has
# not lost a required word ("make food" for "make their own food").
_EN_SLOT_EXTRAS = {"own", "them", "when", "where"}

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")

# Postpositions fused onto the previous word (Hindi + Marathi, longest
# first). An exact match needs no stem; a fused match needs a stem of at
# least four codepoints, so short words ("लड़की") stay content.
_FUSED_SUFFIXES = (
    "द्वारा",
    "पासून",
    "मध्ये",
    "शिवाय",
    "बिना",
    "साठी",
    "लिए",
    "में",
    "कडे",
    "तक",
    "की",
    "का",
    "के",
    "को",
    "से",
    "पर",
    "ने",
    "ची",
    "चा",
    "चे",
    "ला",
    "वर",
    "त",
)

# A recast line is one breath: at most seven surface tokens.
_MAX_SPAN_TOKENS = 7

# These stop sets are slot-glue semantics (which tokens may dangle at a slot
# boundary), not the grader's keep-token test in text_utils.required_token:
# glue here is language-aware and length-blind by design.


def slot_stopwords_for(language: str | None = "en") -> set[str]:
    """Glue plus phrase-stopwords for a language; a fresh set per call.

    Latin-script profiles also drop the English extras above. Indic
    profiles add nothing: their own glue words are already in the set,
    and the Latin extras would never match a Devanagari token anyway.
    """
    profile = profile_for(language)
    stops = set(profile.dangling_glue) | set(STOPWORDS)
    if not profile.indic:
        stops |= _EN_SLOT_EXTRAS
    return stops


def _indic_stopwords() -> set[str]:
    """Hindi and Marathi glue together: the script does not say which."""
    stops = set(STOPWORDS)
    for code in ("hi", "mr"):
        stops |= set(profile_for(code).dangling_glue)
    return stops


def _stops_for(text: str, language: str | None) -> set[str]:
    if language is not None:
        return slot_stopwords_for(language)
    if _DEVANAGARI.search(text or ""):
        return _indic_stopwords()
    return slot_stopwords_for("en")


def _has_digit(token: str) -> bool:
    return any(character.isdigit() for character in token)


def _is_content(token: str) -> bool:
    """Content for alignment: real words, plus digit tokens like ``co2``."""
    return bool(content_words(token)) or _has_digit(token)


def _is_slot_stop(token: str, stops: set[str]) -> bool:
    """Exact glue, or a Devanagari token fused with a postposition suffix."""
    parts = normalize(token or "").split()
    if not parts:
        return False
    normalized = parts[0]
    if normalized in stops:
        return True
    if not _DEVANAGARI.search(normalized):
        return False
    return any(
        normalized.endswith(suffix) and len(normalized) - len(suffix) >= 4
        for suffix in _FUSED_SUFFIXES
    )


def _occurrences(
    phrase_tokens: list[str],
    tokens: list[str],
    start: int = 0,
    end: int | None = None,
) -> list[tuple[int, int]]:
    """Contiguous, non-overlapping matches of a phrase, ``same_word`` per token."""
    limit = len(tokens) if end is None else end
    size = len(phrase_tokens)
    if not size or size > limit - start:
        return []
    found: list[tuple[int, int]] = []
    index = start
    while index + size <= limit:
        if all(same_word(tokens[index + offset], phrase_tokens[offset]) for offset in range(size)):
            found.append((index, index + size))
            index += size
        else:
            index += 1
    return found


def derive_required_words(
    answer: str,
    key_points: list[str] | None,
    language: str | None = None,
) -> list[str]:
    """The required-word bag for an answer, in first-occurrence order.

    Multi-word key points that occur verbatim in the answer become single
    bag entries ("carbon dioxide"); the tokens they cover are not also
    added one by one. Every other content token joins on its own unless
    it is slot glue for the language. Digit-bearing tokens (``co2``)
    are always eligible. With no language, Devanagari answers use the
    Hindi+Marathi glue and Latin answers use English.
    """
    tokens = normalize(answer or "").split()
    if not tokens:
        return []
    stops = _stops_for(answer or "", language)
    covered: set[int] = set()
    seen: set[str] = set()
    entries: list[tuple[int, str]] = []
    phrases = sorted(
        (normalize(str(point)).split() for point in (key_points or [])),
        key=lambda phrase: (-len(phrase), -len(" ".join(phrase))),
    )
    for phrase_tokens in phrases:
        if len(phrase_tokens) < 2 or not any(not _is_slot_stop(token, stops) for token in phrase_tokens):
            continue
        for span_start, span_end in _occurrences(phrase_tokens, tokens):
            if any(index in covered for index in range(span_start, span_end)):
                continue
            covered.update(range(span_start, span_end))
            entry = " ".join(tokens[span_start:span_end])
            if entry not in seen:
                seen.add(entry)
                entries.append((span_start, entry))
    for index, token in enumerate(tokens):
        if index in covered or _is_slot_stop(token, stops) or token in seen or not _is_content(token):
            continue
        seen.add(token)
        entries.append((index, token))
    entries.sort(key=lambda item: item[0])
    return [entry for _, entry in entries]


def merge_required_words(
    answer: str,
    key_points: list[str] | None,
    extra_phrases: list[str] | None,
    language: str | None = None,
) -> list[str]:
    """Derived bag unioned with sanitized phrases, capped at fifteen.

    A suggested phrase survives only when it occurs verbatim (normalized,
    ``same_word`` per token) in the answer and carries no slot-stop
    token. Entries are ordered by their first occurrence in the answer.
    Used by ingestion, where a model may name phrases derivation missed.
    """
    tokens = normalize(answer or "").split()
    if not tokens:
        return []
    stops = _stops_for(answer or "", language)
    positions: dict[str, int] = {}
    for entry in derive_required_words(answer, key_points, language):
        spans = _occurrences(normalize(entry).split(), tokens)
        positions[entry] = spans[0][0] if spans else len(tokens)
    for phrase in extra_phrases or []:
        phrase_tokens = normalize(str(phrase)).split()
        if not phrase_tokens or any(_is_slot_stop(token, stops) for token in phrase_tokens):
            continue
        spans = _occurrences(phrase_tokens, tokens)
        if not spans:
            continue
        entry = " ".join(tokens[spans[0][0] : spans[0][1]])
        positions.setdefault(entry, spans[0][0])
    ordered = sorted(positions.items(), key=lambda item: item[1])
    return [entry for entry, _ in ordered[:15]]


def required_words_for(question: Any, language: str = "en") -> list[str]:
    """The stored bag when present, else the bag derived from the answer."""
    stored = getattr(question, "required_words", None)
    if isinstance(stored, list) and stored:
        cleaned = [str(item).strip() for item in stored if str(item).strip()]
        if cleaned:
            return cleaned
    return derive_required_words(
        model_answer(question),
        getattr(question, "key_points", None) or [],
        language,
    )


@dataclass(frozen=True, slots=True)
class SlotCorrection:
    """One fired slot correction: where it sits and what Senpai says."""

    span: ContinuationSpan
    line: str
    bag_token: str
    sentence_index: int


@dataclass(frozen=True, slots=True)
class _SlotUnit:
    """One occurrence of a bag entry inside a single sentence."""

    bag_token: str
    start: int
    end: int
    sentence_index: int


def _surface_and_norm(answer: str) -> tuple[list[str], list[str]]:
    """Surface tokens with one normalized token each, clip-aligned."""
    surface = (answer or "").split()
    expected = normalize(answer or "").split()
    if len(surface) != len(expected):
        return expected, expected
    norm: list[str] = []
    for token in surface:
        parts = normalize(token).split()
        norm.append(parts[0] if parts else "")
    return surface, norm


def _sentences(surface: list[str]) -> list[tuple[int, int]]:
    """``(start, end)`` ranges split after terminal punctuation."""
    sentences: list[tuple[int, int]] = []
    start = 0
    for index, token in enumerate(surface):
        if _is_terminal(token):
            sentences.append((start, index + 1))
            start = index + 1
    if start < len(surface):
        sentences.append((start, len(surface)))
    return sentences


def _sentence_index(sentences: list[tuple[int, int]], index: int) -> int | None:
    for number, (start, end) in enumerate(sentences):
        if start <= index < end:
            return number
    return None


def _slot_units(
    bag: list[str],
    norm_tokens: list[str],
    sentences: list[tuple[int, int]],
) -> list[_SlotUnit]:
    """Bag phrases matched longest-first, then remaining bag singles."""
    phrases: list[tuple[str, list[str]]] = []
    singles: list[tuple[str, str]] = []
    for entry in bag:
        entry_tokens = normalize(entry).split()
        if len(entry_tokens) > 1:
            phrases.append((entry, entry_tokens))
        elif entry_tokens:
            singles.append((entry, entry_tokens[0]))
    phrases.sort(key=lambda item: (-len(item[1]), -len(normalize(item[0]))))
    units: list[_SlotUnit] = []
    for sentence_index, (start, end) in enumerate(sentences):
        claimed: set[int] = set()
        for entry, phrase_tokens in phrases:
            for span_start, span_end in _occurrences(phrase_tokens, norm_tokens, start, end):
                if any(index in claimed for index in range(span_start, span_end)):
                    continue
                claimed.update(range(span_start, span_end))
                units.append(_SlotUnit(entry.strip(), span_start, span_end, sentence_index))
        for index in range(start, end):
            if index in claimed:
                continue
            for entry, token in singles:
                if same_word(norm_tokens[index], token):
                    units.append(_SlotUnit(entry.strip(), index, index + 1, sentence_index))
                    break
    units.sort(key=lambda unit: (unit.start, unit.end))
    return units


def _anchors(
    norm_tokens: list[str],
    heard_tokens: list[str],
) -> list[tuple[int, int]]:
    """Greedy monotone alignment: earliest match per expected content token."""
    anchors: list[tuple[int, int]] = []
    cursor = 0
    for expected_index, token in enumerate(norm_tokens):
        if not _is_content(token):
            continue
        for heard_index in range(cursor, len(heard_tokens)):
            if same_word(token, heard_tokens[heard_index]):
                anchors.append((expected_index, heard_index))
                cursor = heard_index + 1
                break
    return anchors


def _present_in_heard(unit_tokens: list[str], heard_tokens: list[str]) -> bool:
    if not unit_tokens:
        return False
    if len(unit_tokens) == 1:
        return any(same_word(token, unit_tokens[0]) for token in heard_tokens)
    return bool(_occurrences(unit_tokens, heard_tokens))


def _ends_on_glue(surface_token: str, glue: frozenset[str]) -> bool:
    words = normalize(surface_token).split()
    return bool(words) and words[-1] in glue


def _recast_span(
    surface: list[str],
    norm_tokens: list[str],
    sentences: list[tuple[int, int]],
    sentence_index: int,
    prev_anchor: int,
    after_anchor: int,
    slot: _SlotUnit,
    language: str,
) -> ContinuationSpan | None:
    """Span from just before the previous anchor through the next content word."""
    sentence_start, sentence_end = sentences[sentence_index]
    glue = profile_for(language).dangling_glue
    start = prev_anchor
    if prev_anchor - 1 >= sentence_start and _ends_on_glue(surface[prev_anchor - 1], glue):
        start = prev_anchor - 1
    end = after_anchor + 1
    for index in range(after_anchor + 1, sentence_end):
        if _is_content(norm_tokens[index]):
            end = index + 1
            break
    if end - start > _MAX_SPAN_TOKENS:
        start = max(start, end - _MAX_SPAN_TOKENS)
        if start > slot.start:
            start = slot.start
    if end - start > _MAX_SPAN_TOKENS:
        end = min(end, start + _MAX_SPAN_TOKENS)
        if end <= after_anchor:  # trimming must never cut the after-anchor
            return None
    if end - start > _MAX_SPAN_TOKENS:
        return None
    text = " ".join(surface[start:end])
    if not text:
        return None
    return ContinuationSpan(start=start, end=end, text=text)


def _first_firing_gap(
    surface: list[str],
    norm_tokens: list[str],
    sentences: list[tuple[int, int]],
    units: list[_SlotUnit],
    anchors: list[tuple[int, int]],
    heard_tokens: list[str],
    language: str,
) -> SlotCorrection | None:
    """The first between-anchors gap holding exactly one missing slot."""
    for position in range(len(anchors) - 1):
        prev_exp, prev_heard = anchors[position]
        after_exp, after_heard = anchors[position + 1]
        sentence_index = _sentence_index(sentences, prev_exp)
        if sentence_index is None or sentence_index != _sentence_index(sentences, after_exp):
            continue
        gap_units = [
            unit
            for unit in units
            if unit.sentence_index == sentence_index and unit.start > prev_exp and unit.end <= after_exp
        ]
        if len(gap_units) != 1:
            continue
        slot = gap_units[0]
        slot_span = set(range(slot.start, slot.end))
        if any(
            _is_content(norm_tokens[index]) and index not in slot_span
            for index in range(prev_exp + 1, after_exp)
        ):
            continue
        heard_gap = heard_tokens[prev_heard + 1 : after_heard]
        if any(_is_content(token) for token in heard_gap):
            continue
        if any(token in _NEGATORS for token in heard_gap):
            continue
        if any(token in _NEGATORS for token in heard_tokens[max(0, after_heard - 2) : after_heard]):
            continue
        if not any(_is_content(tok) for tok in heard_tokens[after_heard + 1 :]):
            continue
        sent_start, sent_end = sentences[sentence_index]
        if sum(1 for exp, _ in anchors if sent_start <= exp < slot.start) < 2:
            continue
        if sum(1 for exp, _ in anchors if slot.end <= exp < sent_end) < 1:
            continue
        if _present_in_heard(normalize(slot.bag_token).split(), heard_tokens):
            continue
        span = _recast_span(surface, norm_tokens, sentences, sentence_index, prev_exp, after_exp, slot, language)
        if span is None:
            continue
        return SlotCorrection(span=span, line=span.text, bag_token=slot.bag_token, sentence_index=sentence_index)
    return None


def _min_heard_words() -> int:
    try:
        from app.settings import get_settings

        return max(3, int(get_settings().pause_nudge_min_words))
    except Exception:  # noqa: BLE001 - pure callers may have no settings
        return 3


def detect_slot_correction(
    question: Any,
    heard: str,
    *,
    language: str = "en",
    previous_text: str = "",
) -> SlotCorrection | None:
    """Correct one omitted slot word in an otherwise faithful recitation."""
    if not (heard or "").strip():
        return None
    if is_comparison_question(question) or is_explicit_help(heard):
        return None
    if find_trap(getattr(question, "traps", None) or [], heard) is not None:
        return None
    if count_words(heard) < _min_heard_words():
        return None
    if previous_text and find_repetition(heard, previous_text) is not None:
        return None
    answer = model_answer(question)
    if not answer:
        return None
    bag = required_words_for(question, language)
    if not bag:
        return None
    surface, norm_tokens = _surface_and_norm(answer)
    if not surface:
        return None
    sentences = _sentences(surface)
    heard_tokens = normalize(heard).split()
    units = _slot_units(bag, norm_tokens, sentences)
    anchors = _anchors(norm_tokens, heard_tokens)
    return _first_firing_gap(surface, norm_tokens, sentences, units, anchors, heard_tokens, language)


__all__ = [
    "SlotCorrection",
    "derive_required_words",
    "detect_slot_correction",
    "merge_required_words",
    "required_words_for",
    "slot_stopwords_for",
]
