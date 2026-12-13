from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.database_models import Question
from app.tutor.text_utils import (
    STOPWORDS,
    content_words,
    natural_list,
    normalize,
    required_token,
    same_word,
)

from .coaching import (
    copy_for,
    decide,
    find_repetition,
    is_explicit_help,
    needs_practice_message,
    recast_chunk_message,
    super_wrong_line,
)
from .lesson_policy import CompletionPlan, plan_completion
from .mastery import ASSISTANCE_BUDGET
from .question_content import (
    chunk_labels,
    display_point,
    model_answer,
)
from .question_content import prompt_text as question_text
from .terminal import decide_with_terminal

# Words that turn a trap phrase into its opposite. Kept explicit even though a
# negator is also a content word, so the guard survives a future STOPWORDS edit.
_NEGATORS = {
    "not",
    "no",
    "never",
    "without",
    "nahi",
    "nahin",
    "mat",
    "बिना",
    "नहीं",
    "नही",
    "मत",
    "नाही",
    "नको",
}

# A near miss is a point the child reached but worded differently. It must be
# corrected in place, never counted as landed. Short points get no near window:
# "uses water" and "uses sunlight" differ by one word but are different points.
NEAR_MIN_CONTENT = 3
# A near miss only has to be close enough to correct in place; it never counts
# as landed. 0.4 catches a clause where the topic words are right but a verb or
# modifier changed ("glow and produce light" for "give out light").
NEAR_RATIO = 0.4
NEAR_OVERLAP = 0.5

# How many times the tutor asks for the exact words before it records the point
# for later practice. Two corrections plus the original attempt is enough; a
# third loop would be an argument, not a lesson.
MAX_CORRECTION_ASKS = 3

__all__ = [
    "DialogueResult",
    "answer_matches_question",
    "assess_chunks",
    "build_summary",
    "chunk_labels",
    "evaluate_answer",
    "find_trap",
    "first_pending",
    "has_negated_chunk",
    "is_comparison_question",
    "is_question_covered",
    "matched_labels",
    "natural_list",
    "normalize",
    "paired_points",
    "phrase_present",
    "question_text",
    "silence_message",
    "spoken_points",
    "trap_chunk",
]


def _chunk_text(chunk: Any, key: str) -> str:
    if not isinstance(chunk, dict):
        return ""
    return str(chunk.get(key, "") or "").strip()


def _chunk_side(chunk: Any) -> str:
    return _chunk_text(chunk, "side").lower()


def _chunk_group(chunk: Any) -> str:
    return _chunk_text(chunk, "group")


def _chunk_pair(chunk: Any) -> int | None:
    if not isinstance(chunk, dict):
        return None
    try:
        pair = int(chunk.get("pair"))
    except (TypeError, ValueError):
        return None
    return pair if pair > 0 else None


def is_comparison_question(question: Any) -> bool:
    """True for a two-column comparison question.

    Accepts ``kind == "compare"`` or per-point side/group metadata.
    """
    if str(getattr(question, "kind", "") or "").strip().lower() == "compare":
        return True
    for chunk in getattr(question, "recall_chunks", None) or []:
        if _chunk_side(chunk) or _chunk_group(chunk):
            return True
    return False


def paired_points(question: Any) -> list[dict]:
    """The comparison points in pair order: left1, right1, left2, right2…

    The same dicts come back in a new list; recall questions keep authored
    order.
    """
    chunks = [
        chunk
        for chunk in (getattr(question, "recall_chunks", None) or [])
        if isinstance(chunk, dict)
    ]
    if not any(_chunk_side(chunk) for chunk in chunks):
        return list(chunks)

    # A chunk without a valid pair index is paired by its occurrence on that
    # side. This keeps malformed-but-sided data deterministic instead of
    # dropping the point or falling back to an authored order that puts all of
    # one side first.
    occurrence = {"left": 0, "right": 0}
    keyed: list[tuple[tuple[int, int, int], dict]] = []
    for index, chunk in enumerate(chunks):
        side = _chunk_side(chunk)
        if side in occurrence:
            occurrence[side] += 1
        pair = _chunk_pair(chunk)
        if pair is None and side in occurrence:
            pair = occurrence[side]
        rank = 0 if side == "left" else 1
        keyed.append(((pair if pair is not None else index + 1, rank, index), chunk))
    keyed.sort(key=lambda item: item[0])
    return [chunk for _, chunk in keyed]


def _in_pair_order(question: Any, labels: list[str]) -> list[str]:
    """Order display labels by the comparison's pair order (stable)."""
    if not is_comparison_question(question):
        return labels
    order: dict[str, int] = {}
    for chunk in paired_points(question):
        label = _chunk_text(chunk, "label")
        if label and label not in order:
            order[label] = len(order)
    return sorted(labels, key=lambda label: order.get(label, len(order)))


def _chunk_display(question: Any, label: str) -> str:
    """The child-facing words for one point, taken from the model answer."""
    return display_point(question, label)


def _phrase_tokens(phrase: str) -> list[str]:
    """Content words in order; dropped glue is fine, changed content is not."""
    return [token for token in normalize(phrase).split() if required_token(token)]


def _ordered_spans(normalized_text: str, phrase: str) -> list[tuple[int, int]]:
    """``(start, end)`` token spans where the phrase's content words occur."""
    text_tokens = normalized_text.split()
    needle = _phrase_tokens(phrase)
    if not needle:
        return []
    needle_set = set(needle)
    spans: list[tuple[int, int]] = []
    for start in range(len(text_tokens)):
        if not same_word(text_tokens[start], needle[0]):
            continue
        previous = start
        gaps: list[list[str]] = []
        matched = True
        for token in needle[1:]:
            found = -1
            for index in range(previous + 1, len(text_tokens)):
                if same_word(text_tokens[index], token):
                    found = index
                    break
            if found < 0:
                matched = False
                break
            gaps.append(text_tokens[previous + 1 : found])
            previous = found
        if not matched:
            continue
        before = text_tokens[max(0, start - 4) : start]
        if any(
            word in _NEGATORS and word not in needle_set
            for group in [before, *gaps]
            for word in group
        ):
            continue
        spans.append((start, previous))
    return spans


def _ordered_positions(normalized_text: str, phrase: str) -> list[int]:
    """Start indexes where every content word of ``phrase`` appears in order.

    Other content words may sit between them; a negation in a gap invalidates
    the occurrence.
    """
    return [start for start, _ in _ordered_spans(normalized_text, phrase)]


def _extra_negation(normalized_text: str, position: int, phrase: str) -> bool:
    """True when the phrase gains a negation its own wording does not have."""
    phrase_tokens = set(normalize(phrase).split())
    before = normalized_text.split()[max(0, position - 4) : position]
    return any(token in _NEGATORS and token not in phrase_tokens for token in before)


def phrase_present(text: str, phrase: str) -> bool:
    """True only when the point's words are said in order.

    Accepted variants must be listed in the chunk's ``accepts``.
    """
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)
    if not normalized_phrase:
        return False
    return any(
        not _extra_negation(normalized_text, position, normalized_phrase)
        for position in _ordered_positions(normalized_text, normalized_phrase)
    )


def _chunk_point(chunk: dict) -> str:
    """The point a child would say for one chunk."""
    return _chunk_text(chunk, "spoken") or _chunk_text(chunk, "label")


def _comparison_groups(chunks: list[dict]) -> list[str]:
    """Unique column headings, in authored order."""
    groups: list[str] = []
    seen: set[str] = set()
    for chunk in chunks:
        group = _chunk_group(chunk)
        key = normalize(group)
        if key and key not in seen:
            seen.add(key)
            groups.append(group)
    return groups


def _group_anchors(
    normalized_text: str,
    groups: list[str],
) -> list[tuple[int, int, str]]:
    """Every group mention as ``(start, end, group)``.

    Longer labels are placed first so "Large-scale industry" wins over the
    shorter "industry" inside it. A shorter group is still registered when it
    appears on its own elsewhere.
    """
    anchors: list[tuple[int, int, str]] = []
    ordered = sorted(groups, key=lambda group: len(normalize(group)), reverse=True)
    for group in ordered:
        needle = normalize(group)
        if not needle:
            continue
        start = 0
        while True:
            index = normalized_text.find(needle, start)
            if index < 0:
                break
            end = index + len(needle)
            if not any(
                anchor_start <= index and end <= anchor_end
                for anchor_start, anchor_end, _ in anchors
            ):
                anchors.append((index, end, group))
            start = index + 1
    return anchors


def _nearest_group(anchors: list[tuple[int, int, str]], position: int) -> str | None:
    """Closest group before the point, otherwise the closest one after it."""
    before = [anchor for anchor in anchors if anchor[0] <= position]
    if before:
        return max(before, key=lambda anchor: anchor[0])[2]
    after = [anchor for anchor in anchors if anchor[0] > position]
    if after:
        return min(after, key=lambda anchor: anchor[0])[2]
    return None


def _point_positions(normalized_text: str, normalized_point: str) -> list[int]:
    if not normalized_text or not normalized_point:
        return []
    positions: list[int] = []
    start = 0
    while True:
        index = normalized_text.find(normalized_point, start)
        if index < 0:
            break
        positions.append(index)
        start = index + 1
    return positions


def _point_overlap(first: str, second: str) -> float:
    """Share of content words the two points have in common."""
    first_words = set(content_words(first))
    second_words = set(content_words(second))
    if not first_words or not second_words:
        return 0.0
    return len(first_words & second_words) / min(len(first_words), len(second_words))


def _opposite_side(side: str) -> str:
    if side == "left":
        return "right"
    if side == "right":
        return "left"
    return ""


def _point_is_ambiguous(chunk: dict, chunks: list[dict]) -> bool:
    """True when an opposite-side point says almost the same thing.

    Without a column heading a bare "formed by at least 10 persons" could be
    either side of the table, so it must not credit both. A point with no
    opposite-side twin is still safe to credit from its own words.
    """
    point = _chunk_point(chunk)
    if not point:
        return False
    side = _chunk_side(chunk)
    opposite = _opposite_side(side)
    for other in chunks:
        if other is chunk:
            continue
        other_side = _chunk_side(other)
        if opposite and other_side != opposite:
            continue
        other_point = _chunk_point(other)
        if other_point and _point_overlap(point, other_point) >= 0.75:
            return True
    return False


def _comparison_chunk_matches(
    chunk: dict,
    chunks: list[dict],
    text: str,
    normalized_text: str,
    anchors: list[tuple[int, int, str]],
) -> bool:
    """One comparison point, matched with its column in mind."""
    point = _chunk_point(chunk)
    if not point:
        return False
    group = normalize(_chunk_group(chunk))

    positions = _point_positions(normalized_text, normalize(point))
    if positions:
        for position in positions:
            if _extra_negation(normalized_text, position, point):
                continue
            anchor_group = _nearest_group(anchors, position)
            if anchor_group is None:
                if not _point_is_ambiguous(chunk, chunks):
                    return True
                continue
            if normalize(anchor_group) == group:
                return True
        return False

    # A fuzzy match is only trusted when the child has not moved to another
    # column. If both headings are named, a bag-of-words match cannot tell
    # which side the point belongs to.
    if not phrase_present(text, point):
        return False
    if anchors:
        anchor_groups = {normalize(anchor[2]) for anchor in anchors}
        return anchor_groups == {group}
    return not _point_is_ambiguous(chunk, chunks)


def matched_labels(chunks: list[dict], text: str) -> list[str]:
    """Key points stated exactly in ``text``, in authored chunk order.

    Comparison points must also match the column being spoken about.
    """
    labels: list[str] = []
    seen: set[str] = set()
    comparison_chunks = [
        chunk
        for chunk in chunks
        if isinstance(chunk, dict) and (_chunk_group(chunk) or _chunk_side(chunk))
    ]
    normalized_text = normalize(text)
    anchors = _group_anchors(normalized_text, _comparison_groups(comparison_chunks))
    # A short accepted alias ("food") often sits inside another point's full
    # phrase ("make their own food"). Credit the longer point, not both: the
    # child said one idea, not two.
    canonical_spans: list[tuple[int, int, str]] = []
    accepted_hits: list[tuple[int, int, str, int]] = []
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        label = str(chunk.get("label", "")).strip()
        if not label or label in seen:
            continue
        if _chunk_group(chunk) or _chunk_side(chunk):
            matched = _comparison_chunk_matches(
                chunk, comparison_chunks, text, normalized_text, anchors
            )
            if matched:
                labels.append(label)
                seen.add(label)
            continue
        spoken = str(chunk.get("spoken", "") or "").strip()
        canonical = [phrase for phrase in (label, spoken) if phrase]
        spans: list[tuple[int, int]] = []
        for phrase in canonical:
            spans.extend(_ordered_spans(normalized_text, phrase))
        if spans:
            labels.append(label)
            seen.add(label)
            canonical_spans.extend((start, end, label) for start, end in spans)
            continue
        for accept in chunk.get("accepts", []) or []:
            phrase = str(accept or "").strip()
            if not phrase:
                continue
            for start, end in _ordered_spans(normalized_text, phrase):
                accepted_hits.append((start, end, label, len(_phrase_tokens(phrase))))
    for start, end, label, words in accepted_hits:
        if label in seen:
            continue
        contained = any(
            other_start <= start and end <= other_end and other_label != label
            for other_start, other_end, other_label in canonical_spans
        )
        # A one-word alias inside another point's full phrase is that point's
        # word, not a second point. Longer aliases (a gas, an example) are
        # still real evidence when they appear elsewhere in the answer.
        if contained and words <= 1:
            continue
        labels.append(label)
        seen.add(label)
    ordered = [
        str(chunk.get("label", "")).strip()
        for chunk in chunks
        if isinstance(chunk, dict) and str(chunk.get("label", "")).strip()
    ]
    return [label for label in ordered if label in seen]


def _expected_phrases(chunk: dict) -> list[str]:
    phrases: list[str] = []
    for key in ("label", "spoken"):
        value = str(chunk.get(key, "") or "").strip()
        if value and value not in phrases:
            phrases.append(value)
    for value in chunk.get("accepts", []) or []:
        text = str(value or "").strip()
        if text and text not in phrases:
            phrases.append(text)
    return phrases


def _lcs_length(first: list[str], second: list[str]) -> int:
    if not first or not second:
        return 0
    previous = [0] * (len(second) + 1)
    for word in first:
        current = [0]
        for index, other in enumerate(second, start=1):
            if same_word(word, other):
                current.append(previous[index - 1] + 1)
            else:
                current.append(max(previous[index], current[-1]))
        previous = current
    return previous[-1]


def _near_score(phrase: str, text: str) -> float:
    """How close a heard window is to the point, on content words only.

    The score is the word-level Dice coefficient of the best matching window.
    It is used only to decide whether to correct that point in place; it never
    marks a point as landed.
    """
    expected = _phrase_tokens(phrase)
    heard = _phrase_tokens(text)
    if len(expected) < NEAR_MIN_CONTENT or not heard:
        return 0.0
    best = 0.0
    for size in range(max(NEAR_MIN_CONTENT - 1, len(expected) - 2), len(expected) + 3):
        if size > len(heard):
            continue
        for start in range(len(heard) - size + 1):
            window = heard[start : start + size]
            shared = _lcs_length(expected, window)
            if shared < 2:
                continue
            ratio = (2 * shared) / (len(expected) + size)
            overlap = len(set(expected) & set(window)) / len(set(expected))
            if ratio >= NEAR_RATIO and overlap >= NEAR_OVERLAP:
                best = max(best, ratio)
    return best


def _near_side_allowed(question: Any, chunk: dict, text: str) -> bool:
    chunks = [
        item
        for item in (getattr(question, "recall_chunks", None) or [])
        if isinstance(item, dict) and (_chunk_group(item) or _chunk_side(item))
    ]
    if not chunks:
        return True
    if _point_is_ambiguous(chunk, chunks):
        return False
    group = normalize(_chunk_group(chunk))
    anchors = _group_anchors(normalize(text), _comparison_groups(chunks))
    if not anchors:
        return True
    return group in {normalize(anchor[2]) for anchor in anchors}


def _chunk_near(question: Any, chunk: dict, text: str) -> bool:
    if not _near_side_allowed(question, chunk, text):
        return False
    return any(_near_score(phrase, text) >= NEAR_RATIO for phrase in _expected_phrases(chunk))


def _negated_chunk(chunk: dict, text: str) -> bool:
    """True when the point is said with an extra negation.

    This is the difference between a memory slip and a contradiction. A point
    that itself contains "not" keeps it; an extra "not" around a positive point
    is marked wrong, not near.
    """
    normalized_text = normalize(text)
    text_tokens = normalized_text.split()
    for phrase in _expected_phrases(chunk):
        needle = _phrase_tokens(phrase)
        if len(needle) < 2:
            continue
        needle_set = set(needle)
        for start in range(len(text_tokens)):
            if not same_word(text_tokens[start], needle[0]):
                continue
            previous = start
            gaps: list[list[str]] = []
            matched = True
            for token in needle[1:]:
                found = -1
                for index in range(previous + 1, len(text_tokens)):
                    if same_word(text_tokens[index], token):
                        found = index
                        break
                if found < 0:
                    matched = False
                    break
                gaps.append(text_tokens[previous + 1 : found])
                previous = found
            if not matched:
                continue
            before = text_tokens[max(0, start - 3) : start]
            if any(
                word in _NEGATORS and word not in needle_set
                for group in [before, *gaps]
                for word in group
            ):
                return True
    return False


def has_negated_chunk(chunks: Any, text: str) -> bool:
    """True when any chunk is stated with an extra negation in ``text``."""
    return any(
        _negated_chunk(chunk, text) for chunk in (chunks or []) if isinstance(chunk, dict)
    )


def _chunk_is_wrong(question: Any, chunk: dict, text: str) -> bool:
    if _negated_chunk(chunk, text):
        return True
    chunks = [
        item for item in (getattr(question, "recall_chunks", None) or []) if isinstance(item, dict)
    ]
    if not chunks:
        return False
    if _point_is_ambiguous(chunk, chunks):
        return False
    point = _chunk_point(chunk)
    if not point:
        return False
    normalized_text = normalize(text)
    positions = _point_positions(normalized_text, normalize(point))
    if not positions:
        return False
    anchors = _group_anchors(normalized_text, _comparison_groups(chunks))
    group = normalize(_chunk_group(chunk))
    for position in positions:
        anchor = _nearest_group(anchors, position)
        if anchor and normalize(anchor) != group:
            return True
    return False


def _strip_trap(text: str, trap: dict) -> str:
    """Remove the trap clause so its words cannot credit other points."""
    normalized = normalize(text)
    for phrase in [
        str(trap.get("wrong_claim", "") or ""),
        *[str(item or "") for item in trap.get("accepts", []) or []],
    ]:
        if not phrase.strip():
            continue
        spans = _ordered_spans(normalized, phrase)
        if not spans:
            continue
        # Tightest span is the trap clause itself, not an earlier loose match.
        start, end = min(spans, key=lambda span: span[1] - span[0])
        tokens = normalized.split()
        return " ".join(tokens[:start] + tokens[end + 1 :])
    return normalized


def trap_chunk(question: Any, trap: dict) -> str:
    """The point a misconception is closest to, for the red chunk state."""
    source = " ".join(
        [
            str(trap.get("wrong_claim", "") or ""),
            *[str(item) for item in trap.get("accepts", []) or []],
        ]
    )
    source_tokens = set(_phrase_tokens(source))
    if not source_tokens:
        return ""
    best_label = ""
    best_score = 0.0
    for chunk in getattr(question, "recall_chunks", None) or []:
        if not isinstance(chunk, dict):
            continue
        label = str(chunk.get("label", "") or "").strip()
        if not label:
            continue
        for phrase in (
            str(chunk.get("label", "") or ""),
            str(chunk.get("spoken", "") or ""),
        ):
            expected = set(_phrase_tokens(phrase))
            if not expected:
                continue
            score = len(expected & source_tokens) / len(expected)
            if score > best_score:
                best_score = score
                best_label = label
    return best_label if best_score >= 0.5 else ""


def _cloze_exact_labels(question: Any, text: str) -> set[str]:
    """Exact cloze answers, bypassing stopword filtering.

    A cloze tests one glue word ("in", "the", "a"); the content-word matcher
    erases exactly those tokens, so an exact spoken answer must match here.
    """
    if str(getattr(question, "kind", "") or "").strip().lower() != "cloze":
        return set()
    spoken_text = normalize(text)
    if not spoken_text:
        return set()
    labels: set[str] = set()
    for chunk in getattr(question, "recall_chunks", None) or []:
        if not isinstance(chunk, dict):
            continue
        label = str(chunk.get("label", "") or "").strip()
        forms = [chunk.get("spoken"), label, *(chunk.get("accepts") or [])]
        if any(normalize(str(form or "")) == spoken_text for form in forms if str(form or "").strip()):
            labels.add(label)
    return labels


def assess_chunks(
    question: Any,
    text: str,
    prior_states: dict[str, str] | None = None,
) -> dict[str, str]:
    """Classify every point: correct, near, wrong or missing.

    A point already marked correct stays correct for the rest of the question.
    """
    labels = chunk_labels(question)
    prior = prior_states or {}
    states = {label: str(prior.get(label) or "missing") for label in labels}
    exact = set(matched_labels(question.recall_chunks, text)) | _cloze_exact_labels(question, text)
    for label in labels:
        if label in exact:
            states[label] = "correct"
    # An umbrella point such as "gas exchange" is covered when the points it
    # summarises are covered. The child should not have to say the category
    # name after already saying both gases.
    changed = True
    while changed:
        changed = False
        for chunk in getattr(question, "recall_chunks", None) or []:
            if not isinstance(chunk, dict):
                continue
            label = str(chunk.get("label", "") or "").strip()
            if not label or states.get(label) == "correct":
                continue
            implied_by = [
                str(item or "").strip()
                for item in (chunk.get("implied_by") or [])
                if str(item or "").strip()
            ]
            if implied_by and all(states.get(item) == "correct" for item in implied_by):
                states[label] = "correct"
                changed = True
    for chunk in getattr(question, "recall_chunks", None) or []:
        if not isinstance(chunk, dict):
            continue
        label = str(chunk.get("label", "") or "").strip()
        if not label or states.get(label) == "correct":
            continue
        if _chunk_is_wrong(question, chunk, text):
            states[label] = "wrong"
    for chunk in getattr(question, "recall_chunks", None) or []:
        if not isinstance(chunk, dict):
            continue
        label = str(chunk.get("label", "") or "").strip()
        if not label or states.get(label) in {"correct", "wrong"}:
            continue
        if _chunk_near(question, chunk, text):
            states[label] = "near"
    return states


def first_pending(states: dict[str, str], labels: list[str]) -> str:
    for label in labels:
        if states.get(label) in {"near", "wrong"}:
            return label
    return ""


def find_trap(traps: list[dict], text: str) -> dict | None:
    for trap in traps:
        # The seed often states the claim more naturally than its short
        # `accepts` aliases do ("Chlorophyll is the plant's food" vs
        # "chlorophyll is food"), so the wrong claim itself is a candidate too.
        phrases = [
            str(trap.get("wrong_claim", "")),
            *[str(item) for item in trap.get("accepts", [])],
        ]
        if any(_trap_phrase_present(text, phrase) for phrase in phrases if phrase.strip()):
            return trap
    return None


def _trap_phrase_present(text: str, phrase: str) -> bool:
    """Trap words in order with only stopwords between; negation differs."""
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)
    if not normalized_phrase:
        return False
    if normalized_phrase in normalized_text:
        return True
    phrase_tokens = [token for token in normalized_phrase.split() if token not in STOPWORDS]
    if len(phrase_tokens) < 2:
        return False
    text_tokens = normalized_text.split()
    previous = -1
    for token in phrase_tokens:
        found = -1
        for index in range(previous + 1, len(text_tokens)):
            if same_word(text_tokens[index], token):
                found = index
                break
        if found < 0:
            return False
        gap = text_tokens[previous + 1 : found]
        if previous >= 0 and any(word not in STOPWORDS for word in gap):
            return False
        if _NEGATORS.intersection(gap):
            return False
        previous = found
    return True


@dataclass(slots=True)
class DialogueResult:
    assistant_text: str
    stage: str
    landed: list[str]
    missing: list[str]
    complete: bool
    trap: dict | None = None
    # Finished even if points are missing (corrected as far as allowed).
    advance: bool = False
    chunk_states: dict[str, str] = field(default_factory=dict)
    pending_label: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    # End-of-question plan; the executor decides how to speak it.
    completion: CompletionPlan | None = None


def spoken_points(question: Any) -> list[str]:
    """The child-facing key points in spoken order (pair order for comparisons)."""
    points: list[str] = []
    for chunk in paired_points(question):
        spoken = str(chunk.get("spoken") or chunk.get("label") or "").strip()
        if spoken and spoken not in points:
            points.append(spoken)
    return points


def answer_matches_question(question: Any, text: str) -> bool:
    """True when every point was recited exactly, in any order."""
    labels = chunk_labels(question)
    if not labels:
        return False
    return len(matched_labels(question.recall_chunks, text)) == len(labels)


def _collect_result(
    assistant_text: str,
    landed: list[str],
    missing: list[str],
    states: dict[str, str],
    tries: dict[str, int],
    attempts: int,
    coach_step: int,
    reason: str = "",
    trap: dict | None = None,
    pending_label: str = "",
) -> DialogueResult:
    """One collect-stage correction turn (trap or in-place recast)."""
    meta: dict[str, Any] = {
        "attempts": attempts,
        "coach_step": coach_step,
        "chunk_states": states,
        "correction_tries": tries,
    }
    if reason:
        meta["coach_reason"] = reason
    if pending_label:
        meta["pending_label"] = pending_label
    return DialogueResult(
        assistant_text=assistant_text,
        stage="collect",
        landed=landed,
        missing=missing,
        complete=False,
        trap=trap,
        chunk_states=states,
        pending_label=pending_label,
        meta=meta,
    )


def _practice_result(
    question: Question,
    landed: list[str],
    missing: list[str],
    states: dict[str, str],
    tries: dict[str, int],
    attempts: int,
    coach_step: int,
    assistant_text: str,
    reason: str,
    trap: dict | None = None,
    model_chunk: str = "",
) -> DialogueResult:
    """Terminal practice: reveal the full answer, never award mastery."""
    meta: dict[str, Any] = {"attempts": attempts, "coach_step": coach_step}
    meta.update(coach_reason=reason, chunk_states=states, correction_tries=tries)
    if model_chunk:
        meta["model_chunk"] = model_chunk
    plan = plan_completion(question, states=states, missing=missing)
    return DialogueResult(
        assistant_text=assistant_text,
        stage="complete",
        landed=landed,
        missing=missing,
        complete=False,
        advance=True,
        trap=trap,
        chunk_states=states,
        meta=meta,
        completion=plan,
    )


def _success_result(
    question: Question,
    landed: list[str],
    states: dict[str, str],
    tries: dict[str, int],
    attempts: int,
    coach_step: int,
    language: str,
) -> DialogueResult:
    """Covered within budget: show the answer once, no read-back."""
    meta: dict[str, Any] = {"attempts": attempts, "coach_step": coach_step}
    meta.update(chunk_states=states, correction_tries=tries)
    plan = plan_completion(question, states=states, missing=[], clean=True)
    return DialogueResult(
        assistant_text=copy_for(language)["complete"],
        stage="complete",
        landed=landed,
        missing=[],
        complete=True,
        advance=True,
        chunk_states=states,
        meta=meta,
        completion=plan,
    )


def _semantic_upgrade(states: dict, question: Any, labels: list, wanted: set) -> None:
    """Additive-only semantic union (see coverage.py).

    Upgrades missing/near points the model credited; never removes a
    deterministic hit and never upgrades a point judged wrong. The trap
    override in evaluate_answer still wins for its own chunk.
    """
    for label in labels:
        if label in wanted and states.get(label) in {"missing", "near"}:
            states[label] = "correct"
    changed = True
    while changed:
        changed = False
        for chunk in getattr(question, "recall_chunks", None) or []:
            if not isinstance(chunk, dict):
                continue
            label = str(chunk.get("label", "") or "").strip()
            if not label or states.get(label) not in {"missing", "near"}:
                continue
            implied = [str(i or "").strip() for i in (chunk.get("implied_by") or []) if str(i or "").strip()]
            if implied and all(states.get(item) == "correct" for item in implied):
                states[label] = "correct"
                changed = True


def evaluate_answer(
    question: Question,
    text: str,
    *,
    landed: list[str],
    stage: str,
    attempts: int,
    coach_step: int = 0,
    previous_text: str = "",
    awaiting_echo: bool = False,
    language: str = "en",
    chunk_states: dict[str, str] | None = None,
    correction_tries: dict[str, int] | None = None,
    force_practice: bool = False,
    semantic_labels: Any = None,
) -> DialogueResult:
    labels = chunk_labels(question)
    copy = copy_for(language)
    # Legacy retell stage is just another collect turn.
    stage = "collect" if stage == "retell" else stage

    attempts += 1
    prior_states = {
        label: str((chunk_states or {}).get(label) or ("correct" if label in landed else "missing"))
        for label in labels
    }
    tries = {str(key): max(0, int(value)) for key, value in (correction_tries or {}).items()}

    if force_practice or is_explicit_help(text):
        prior_correct = [label for label in labels if prior_states.get(label) == "correct"]
        return _practice_result(
            question,
            landed=prior_correct,
            missing=[label for label in labels if label not in prior_correct] or list(labels),
            states=dict(prior_states),
            tries=tries,
            attempts=attempts,
            coach_step=coach_step,
            assistant_text=model_answer(question),
            reason="next_question" if force_practice else "explicit_help",
            model_chunk=labels[0] if labels else "",
        )

    trap = find_trap(question.traps or [], text)
    assessment_text = _strip_trap(text, trap) if trap else text
    states = assess_chunks(question, assessment_text, prior_states)
    if semantic_labels:
        _semantic_upgrade(states, question, labels, set(semantic_labels))
    if coach_step > 0:
        # New matches after assistance are covered, not independent mastery.
        states = {
            label: "assisted"
            if state == "correct" and prior_states.get(label) != "correct"
            else state
            for label, state in states.items()
        }

    if trap:
        wrong = trap_chunk(question, trap)
        if wrong:
            states[wrong] = "wrong"
        trap_key = wrong or f"__trap__:{trap.get('wrong_claim', '')}"
        tries[trap_key] = tries.get(trap_key, 0) + 1
        if tries[trap_key] <= 1:
            correction = str(trap.get("correction", "")).strip()
            line = f"{correction} {copy['try_again']}" if correction else copy["try_again"]
            landed_now = [label for label in labels if states.get(label) == "correct"]
            missing_now = [label for label in labels if states.get(label) != "correct"]
            return _collect_result(
                line, landed_now, missing_now, states, tries, attempts, coach_step + 1, trap=trap
            )

    correct = [label for label in labels if states.get(label) == "correct"]
    missing = [label for label in labels if states.get(label) != "correct"]
    prior_pending = first_pending(prior_states, labels)
    pending_candidates = [
        label
        for label in labels
        if states.get(label) in {"near", "wrong"} and tries.get(label, 0) < MAX_CORRECTION_ASKS
    ]
    pending = pending_candidates[0] if pending_candidates else ""

    if pending:
        if pending == prior_pending:
            tries[pending] = tries.get(pending, 0) + 1
        else:
            tries[pending] = max(1, tries.get(pending, 0))
        if tries[pending] < MAX_CORRECTION_ASKS:
            line = recast_chunk_message(
                question, pending, text, language, extend=max(0, tries[pending] - 1)
            )
            return _collect_result(
                line,
                correct,
                missing,
                states,
                tries,
                attempts,
                coach_step + 1,
                reason="correct_in_place",
                pending_label=pending,
            )
        # Correction budget spent: keep the point red for the report.
        states[pending] = "wrong"

    verdict_line = (
        super_wrong_line(
            question,
            text,
            previous_text=previous_text,
            language=language,
            comparison=is_comparison_question(question),
        )
        if labels
        and coach_step == 1
        and len(states) == len(labels)
        and all(state == "missing" for state in states.values())
        else ""
    )
    if verdict_line:
        return _collect_result(
            verdict_line,
            correct,
            missing,
            states,
            tries,
            attempts,
            coach_step + 1,
            reason="super_wrong",
        )

    unseen = [label for label in labels if states.get(label) == "missing"]
    covered = correct + [label for label in labels if states.get(label) == "assisted"]
    if labels and len(covered) == len(labels):
        if coach_step >= ASSISTANCE_BUDGET:
            # Budget spent: reveal for practice, never a success show.
            return _practice_result(
                question,
                correct,
                missing,
                states,
                tries,
                attempts,
                coach_step,
                model_answer(question),
                "capped",
            )
        upgraded = {
            label: "correct" if state in {"correct", "assisted"} else state
            for label, state in states.items()
        }
        covered_set = set(covered)
        landed_all = [label for label in labels if label in covered_set]
        return _success_result(
            question, landed_all, upgraded, tries, attempts, coach_step, language
        )

    if not unseen:
        # Everything left was corrected as far as this lesson allows: practice.
        return _practice_result(
            question,
            correct,
            missing,
            states,
            tries,
            attempts,
            coach_step,
            needs_practice_message(language),
            "correction_capped",
        )

    newly = [label for label in correct if label not in landed]
    repeated = None if newly else find_repetition(text, previous_text)
    # Landed points never reset the assistance count.
    decision = decide_with_terminal(
        question,
        landed=correct,
        missing=unseen,
        stage="collect",
        step=coach_step,
        repeated=repeated,
        language=language,
        attempts=attempts,
        heard=text,
        states=states,
        comparison=is_comparison_question(question),
    )
    completion = (
        plan_completion(question, states=states, missing=missing) if decision.advance else None
    )
    return DialogueResult(
        assistant_text=decision.text,
        stage="complete" if decision.advance else "collect",
        landed=correct,
        missing=missing,
        complete=False,
        advance=decision.advance,
        chunk_states=states,
        meta={
            "attempts": attempts,
            "coach_step": decision.step,
            "coach_reason": decision.reason,
            "chunk_states": states,
            "correction_tries": tries,
        },
        completion=completion,
    )


def silence_message(
    question: Question,
    *,
    landed: list[str],
    stage: str,
    step: int = 0,
    language: str = "en",
    attempts: int = 0,
) -> str:
    """What Senpai says when the child has said nothing at all."""
    labels = chunk_labels(question)
    missing = [label for label in labels if label not in landed]
    if not missing:
        # Every point is already tracked. There is no retell step to ask for;
        # the caller closes the question.
        return copy_for(language)["complete"]
    return decide(
        question,
        landed=landed,
        missing=missing,
        stage=stage,
        step=step,
        language=language,
        reason="silence",
        attempts=attempts,
    ).text


def is_question_covered(
    question: Question,
    *,
    landed: list[str],
    missing: list[str],
    complete: bool,
) -> bool:
    """True when the child explained every key idea."""
    return bool(complete) or (
        bool(landed) and not missing and len(landed) == len(question.recall_chunks)
    )


def _summary_question(
    question: Question, progress: dict, *, language: str = "en"
) -> tuple[dict, bool, list[str], list[str]]:
    """One summary row; only independently landed labels count as strengths."""
    states = dict(progress.get("chunk_states") or {})
    raw_landed = _in_pair_order(question, list(progress.get("landed", [])))
    independent = [
        label for label in raw_landed if states.get(label) not in {"assisted", "practiced"}
    ]
    grow_labels = _in_pair_order(
        question,
        list(progress.get("missing", []))
        + [label for label in raw_landed if label not in independent],
    )
    grow_labels = list(dict.fromkeys(grow_labels))
    covered = is_question_covered(
        question, landed=independent, missing=grow_labels, complete=bool(progress.get("complete"))
    )
    chunks = [
        {
            "label": label,
            "text": _chunk_display(question, label),
            "state": ("correct" if label in independent else str(states.get(label) or "missing")),
        }
        for label in _in_pair_order(question, chunk_labels(question))
    ]
    row = {
        "question_id": question.id,
        "prompt": question_text(question, language),
        "landed": independent,
        "missing": grow_labels,
        "chunks": chunks,
        "complete": covered,
        "follow_up": question.follow_up,
    }
    return row, covered, independent, grow_labels


def build_summary(
    questions: list[Question],
    progress_by_question: dict[str, dict], *,
    language: str = "en",
) -> dict:
    per_question: list[dict] = []
    strengths: list[str] = []
    grow: list[str] = []
    completed = 0

    for question in questions:
        row, covered, landed, missing = _summary_question(
            question, progress_by_question.get(question.id, {}), language=language
        )
        if covered:
            completed += 1
        for label in landed:
            if label not in strengths:
                strengths.append(label)
        for label in missing:
            if label not in grow:
                grow.append(label)
        per_question.append(row)

    if completed == len(questions):
        headline = "You recited the whole chapter."
    elif completed > 0:
        headline = "You built a strong start."
    else:
        headline = "You made a start — that counts."

    if grow:
        # Name the point the way Senpai says it, not the internal label.
        spoken = grow[0]
        for question in questions:
            for chunk in question.recall_chunks:
                if str(chunk.get("label", "")).strip() == grow[0]:
                    spoken = _chunk_display(question, grow[0])
                    break
        next_step = f"Practise this point first: {spoken}."
    else:
        next_step = "Try one more round and explain each answer on your own."

    return {
        "headline": headline,
        "completed_questions": completed,
        "total_questions": len(questions),
        "strengths": strengths,
        "grow": grow,
        "next_step": next_step,
        "questions": per_question,
    }
