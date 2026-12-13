"""The next words of the model answer after the child stops.

Kept separate from the stall ladder so ``coaching.py`` stays under its size
budget. The span addresses the authored answer's whitespace tokens, which are
the same tokens the stored clip's word marks use.

Everything here is deterministic: the content-word test is a local lookup
table, not a model call. A pause nudge must stay instant and offline.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.tutor.text_utils import content_words, normalize, same_word

from ..language.registry import profile_for
from .question_content import model_answer

# Longest span at the default settings: two overlapping tokens plus up to
# four new counted tokens.
CONTINUATION_MAX_WORDS = 6
_DEFAULT_OVERLAP_TOKENS = 2
_DEFAULT_NEW_TOKENS = 2
_DEFAULT_MAX_NEW_TOKENS = 4
_MIN_MATCHED_CONTENT_WORDS = 2


@dataclass(frozen=True, slots=True)
class ContinuationSpan:
    """Where the continuation sits in the model answer's token list.

    ``start`` is the first echoed word and ``end`` is exclusive. The indices
    address the same whitespace tokens as the stored clip's word marks, so the
    caller can slice the preloaded audio instead of synthesizing the text again.
    """

    start: int
    end: int
    text: str


@dataclass(frozen=True, slots=True)
class _Frontier:
    """The furthest reliable match between heard words and the answer."""

    frontier: int
    matches: int
    expected_gap: int
    heard_gap: int
    heard_end: int
    heard_start: int
    expected_start: int


def _rank(frontier: _Frontier) -> tuple[int, int, int, int, int, int, int]:
    """Best-first ordering: furthest, then most matches, then least gap."""
    return (
        frontier.frontier,
        frontier.matches,
        -frontier.expected_gap,
        frontier.heard_end,
        -frontier.heard_gap,
        -frontier.heard_start,
        -frontier.expected_start,
    )


def _extend(
    previous: _Frontier,
    *,
    frontier: int,
    heard_end: int,
    expected_skip: int,
    heard_skip: int,
) -> _Frontier:
    return _Frontier(
        frontier=frontier,
        matches=previous.matches + 1,
        expected_gap=previous.expected_gap + expected_skip,
        heard_gap=previous.heard_gap + heard_skip,
        heard_end=heard_end,
        heard_start=previous.heard_start,
        expected_start=previous.expected_start,
    )


def _frontier(expected: list[str], heard: str) -> _Frontier | None:
    """The furthest reliable monotone match, or ``None`` when off-track.

    At least two content words must match in order. Between two matches at
    most one expected content word may be omitted and at most one heard
    content word may be substituted; a larger jump breaks the chain. The
    child need not start at the answer's opening.
    """
    spoken = content_words(heard)
    if len(spoken) < _MIN_MATCHED_CONTENT_WORDS:
        return None
    positions = [index for index, token in enumerate(expected) if content_words(token)]
    if len(positions) < _MIN_MATCHED_CONTENT_WORDS:
        return None
    best_by_pair: dict[tuple[int, int], _Frontier] = {}
    best: _Frontier | None = None
    for heard_index, heard_word in enumerate(spoken):
        for content_position, surface_index in enumerate(positions):
            if not same_word(expected[surface_index], heard_word):
                continue
            candidates = [
                _Frontier(
                    frontier=surface_index,
                    matches=1,
                    expected_gap=0,
                    heard_gap=0,
                    heard_end=heard_index,
                    heard_start=heard_index,
                    expected_start=surface_index,
                )
            ]
            for heard_skip in (0, 1):
                for expected_skip in (0, 1):
                    previous = best_by_pair.get(
                        (
                            heard_index - heard_skip - 1,
                            content_position - expected_skip - 1,
                        )
                    )
                    if previous is not None:
                        candidates.append(
                            _extend(
                                previous,
                                frontier=surface_index,
                                heard_end=heard_index,
                                expected_skip=expected_skip,
                                heard_skip=heard_skip,
                            )
                        )
            current = max(candidates, key=_rank)
            best_by_pair[(heard_index, content_position)] = current
            if current.matches >= _MIN_MATCHED_CONTENT_WORDS and (
                best is None or _rank(current) > _rank(best)
            ):
                best = current
    return best


def _tokens(question: Any) -> tuple[str, list[str], list[str]]:
    """Authored surface tokens, normalized tokens and the raw answer."""
    answer = model_answer(question)
    expected = normalize(answer).split()
    surface = answer.split()
    if len(surface) != len(expected):
        surface = expected
    return answer, surface, expected


def _is_dangling(token: str, glue: frozenset[str]) -> bool:
    """True when a window ending on this token reads as unfinished glue."""
    words = normalize(token).split()
    return not words or words[-1] in glue


_TERMINAL_PUNCT = (".", "।", "!", "?")


def _trimmed(token: str) -> str:
    return token.strip().rstrip("\"'”’)]»")


def _is_terminal(token: str) -> bool:
    """True when the token carries sentence-final punctuation."""
    return _trimmed(token).endswith(_TERMINAL_PUNCT)


def _ends_comma(token: str) -> bool:
    return _trimmed(token).endswith(",")


def _is_conjunction(token: str, conjunction: str) -> bool:
    words = normalize(token).split()
    return bool(words) and bool(conjunction) and words[-1] == normalize(conjunction)


def _coerce_count(value: Any, default: int) -> int:
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return default


def _window_sizes(
    overlap_tokens: int | None,
    new_tokens: int | None,
    max_new_tokens: int | None,
) -> tuple[int, int, int]:
    """Overlap / new-token counts: explicit argument, else settings, else default."""
    overlap = _DEFAULT_OVERLAP_TOKENS
    new = _DEFAULT_NEW_TOKENS
    maximum = _DEFAULT_MAX_NEW_TOKENS
    try:
        from app.settings import get_settings

        configured = get_settings()
        overlap = _coerce_count(configured.continuation_overlap_tokens, overlap)
        new = _coerce_count(configured.continuation_new_tokens, new)
        maximum = _coerce_count(configured.continuation_max_new_tokens, maximum)
    except Exception:  # noqa: BLE001, S110 - pure callers may have no settings
        pass
    if overlap_tokens is not None:
        overlap = _coerce_count(overlap_tokens, overlap)
    if new_tokens is not None:
        new = _coerce_count(new_tokens, new)
    if max_new_tokens is not None:
        maximum = _coerce_count(max_new_tokens, maximum)
    return overlap, new, max(maximum, new)


def _window_end(
    surface: list[str],
    new_start: int,
    glue: frozenset[str],
    *,
    new_tokens: int,
    max_new_tokens: int,
    conjunction: str = "and",
) -> int | None:
    """End of the window, extended past unfinished phrasing, or ``None``.

    Counted tokens are content words (see ``content_words``), with the glue
    between them included in the surface span. The window may grow from
    ``new_tokens`` to at most ``max_new_tokens`` counted tokens while its
    last token is unfinished: it ends on dangling glue, or the next token
    closes the clause (comma or sentence end), or the token after the next
    is the language conjunction. It stops at a comma or sentence end. A
    window that would consume a long remaining tail dumps the ending as
    an ordinary continuation, so a terminal window is only allowed when
    the tail left to speak is short (at most eight surface tokens); a
    window still ending on glue at the cap has no safe small form; both
    return ``None``.
    """
    end = new_start
    counted = 0
    while end < len(surface) and counted < new_tokens:
        if content_words(surface[end]):
            counted += 1
        end += 1
    while end < len(surface) and counted < max_new_tokens and end > new_start:
        last = surface[end - 1]
        if _is_terminal(last) or _ends_comma(last):
            break
        nxt = surface[end]
        after = surface[end + 1] if end + 1 < len(surface) else ""
        if not (
            _is_dangling(last, glue)
            or _ends_comma(nxt)
            or _is_terminal(nxt)
            or (after and _is_conjunction(after, conjunction))
        ):
            break
        if content_words(nxt):
            counted += 1
        end += 1
    if end <= new_start:
        return None
    if end >= len(surface) and len(surface) - new_start > 8:
        return None
    last = surface[end - 1]
    if (
        _is_dangling(last, glue)
        and not _ends_comma(last)
        and not _is_terminal(last)
    ):
        return None
    return end


def continuation_span(
    question: Any,
    heard: str,
    *,
    language: str = "en",
    overlap_tokens: int | None = None,
    new_tokens: int | None = None,
    max_new_tokens: int | None = None,
) -> ContinuationSpan | None:
    """A small overlap plus a few new authored words, or ``None``.

    The span starts ``overlap_tokens - 1`` tokens before the frontier, then
    speaks ``new_tokens`` new counted (content) tokens with their glue,
    extended up to ``max_new_tokens`` only while the phrasing is unfinished
    (see ``_window_end``). A sentence guard keeps the span inside one
    sentence: it never echoes across a boundary, and it stops at the
    first sentence end inside the window. Sizes default to
    ``Settings.continuation_*`` (2 / 2 / 4); explicit arguments win.
    Authored surface text and punctuation are preserved exactly; no stop
    is invented.
    """
    answer, surface, expected = _tokens(question)
    if not answer or not str(heard or "").strip():
        return None
    match = _frontier(expected, heard)
    if match is None:
        return None
    frontier = match.frontier
    overlap, new, maximum = _window_sizes(overlap_tokens, new_tokens, max_new_tokens)
    start = max(0, frontier - (overlap - 1))
    # Sentence guard: never echo across a sentence boundary. A frontier
    # token carrying the sentence end starts the span at the next sentence.
    for index in range(start, frontier + 1):
        if _is_terminal(surface[index]):
            start = index + 1
    profile = profile_for(language)
    glue = profile.dangling_glue
    end = _window_end(
        surface,
        frontier + 1,
        glue,
        new_tokens=new,
        max_new_tokens=maximum,
        conjunction=profile.conjunction,
    )
    if end is None:
        return None
    # Sentence guard: stop at the first sentence end strictly inside.
    for index in range(frontier + 1, end - 1):
        if _is_terminal(surface[index]):
            end = index + 1
            break
    text = " ".join(surface[start:end])
    if not text or (start == 0 and end >= len(surface)):
        return None
    if normalize(text) == normalize(answer):
        return None
    return ContinuationSpan(start=start, end=end, text=text)


def answer_position(question: Any, heard: str, *, language: str = "en") -> int:
    """Index of the last answer token the child has reached, or ``-1``."""
    answer, _surface, expected = _tokens(question)
    if not answer or not str(heard or "").strip():
        return -1
    match = _frontier(expected, heard)
    return match.frontier if match is not None else -1


def advances_answer(
    question: Any,
    before: str,
    after: str,
    *,
    language: str = "en",
) -> bool:
    """True when the new words move the child further into the model answer.

    Fillers, repeats and off-track words do not move the position. The pause
    deadline uses this so a thinking pause is not extended by "uh" or by the
    same fragment arriving twice from the provider.
    """
    if normalize(after) == normalize(before):
        return False
    previous = answer_position(question, before, language=language)
    current = answer_position(question, after, language=language)
    return current >= 0 and current > previous


def expected_continuation(
    question: Any,
    heard: str,
    *,
    language: str = "en",
    overlap_tokens: int | None = None,
    new_tokens: int | None = None,
    max_new_tokens: int | None = None,
) -> str:
    """The continuation line, or ``""`` when there is nothing to continue."""
    span = continuation_span(
        question,
        heard,
        language=language,
        overlap_tokens=overlap_tokens,
        new_tokens=new_tokens,
        max_new_tokens=max_new_tokens,
    )
    return span.text if span else ""


def continuation_wire(
    question: Any,
    heard: str,
    *,
    language: str = "en",
    span: ContinuationSpan | None = None,
) -> dict[str, Any] | None:
    """Wire shape for the L3 sentence strip, or ``None`` when there is none.

    ``tokens`` are the model answer's authored surface tokens. ``heard_up_to``
    is an exclusive count: ``tokens[:heard_up_to]`` is what the child has
    reached, ``tokens[heard_up_to:span_end]`` is the new words the tutor is
    about to say, and the rest is the remainder. ``span_start``/``span_end``
    address the spoken span itself (overlap echo plus new words), so
    ``tokens[span_start:span_end]`` is exactly the continuation line. No
    coverage number is derived here.
    """
    if span is None:
        span = continuation_span(question, heard, language=language)
    if span is None:
        return None
    frontier = answer_position(question, heard, language=language)
    _answer, surface, _expected = _tokens(question)
    heard_up_to = frontier + 1
    if frontier < 0 or not (
        0 <= span.start <= heard_up_to <= span.end <= len(surface)
    ):
        return None
    return {
        "tokens": surface,
        "heard_up_to": heard_up_to,
        "span_start": span.start,
        "span_end": span.end,
    }


__all__ = [
    "CONTINUATION_MAX_WORDS",
    "ContinuationSpan",
    "advances_answer",
    "answer_position",
    "continuation_span",
    "continuation_wire",
    "expected_continuation",
]
