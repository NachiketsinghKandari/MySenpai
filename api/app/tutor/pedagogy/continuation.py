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

from .question_content import model_answer
from .recast import finish_line

# One authored clause is one breath. A longer clause falls through to the
# ladder, which names one point instead of reading half a sentence.
CONTINUATION_MAX_WORDS = 14
# Authored sentence punctuation. A continuation may only end where the author
# ended a clause; adding a stop mid-phrase is what produced "in which green."
_CLAUSE_MARKS = (",", ".", ";", ":", "!", "?", "।")


def _ends_clause(token: str) -> bool:
    """True when the authored token closes a clause."""
    return token.endswith(_CLAUSE_MARKS)


def _clause_bounds(surface: list[str], index: int) -> tuple[int, int]:
    """The authored clause around ``index``, as half-open token indices.

    Starting and ending on authored punctuation is the whole point: it keeps
    the subject in the line and stops ``finish_line`` from inventing a full
    stop in the middle of a noun phrase.
    """
    start = index
    while start > 0 and not _ends_clause(surface[start - 1]):
        start -= 1
    end = index + 1
    while end < len(surface) and not _ends_clause(surface[end - 1]):
        end += 1
    return start, end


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


def _match_run(expected: list[str], heard: str) -> tuple[int, int] | None:
    """The answer token range the child's words match, in order.

    Returns ``(first, last)`` indices into ``expected``, or ``None`` when the
    child's content words are not a forward run through the answer. Only
    content words count, so fillers and skipped glue do not break the run.
    """
    spoken = content_words(heard)
    if not spoken:
        return None
    reach = 0
    first = -1
    last = -1
    for token in spoken:
        found = -1
        for index in range(reach, len(expected)):
            if same_word(expected[index], token):
                found = index
                break
        if found < 0:
            return None
        if first < 0:
            first = found
        last = found
        reach = found + 1
    return first, last


def _answer_position(expected: list[str], heard: str) -> int:
    """The last answer token the child reached, or ``-1`` when off-track.

    A child who quotes a later part of the answer has still reached that part;
    returning ``0`` here made ``advances_answer`` think two different points
    were the same position, so a thinking pause was never extended.
    """
    run = _match_run(expected, heard)
    return run[1] if run is not None else -1


def continuation_span(
    question: Any,
    heard: str,
    *,
    language: str = "en",
) -> ContinuationSpan | None:
    """The authored clause the child is inside, or ``None``.

    A continuation is only offered when the child started at the answer's
    opening and is still moving forward. A child who quotes a later part gets
    the ladder's point instead: replaying the opening would be a restart, not a
    continuation, and it repeated the same line every turn.
    """
    answer = model_answer(question)
    if not answer or not str(heard or "").strip():
        return None
    if len(content_words(heard)) < 2:
        return None
    if not starts_answer(question, heard):
        return None
    expected = normalize(answer).split()
    # The authored surface keeps commas and capitals; fall back to the
    # normalized tokens when normalisation changed the token count.
    surface = answer.split()
    if len(surface) != len(expected):
        surface = expected
    run = _match_run(expected, heard)
    if run is None:
        return None
    _first, last = run
    if last >= len(surface) - 1:
        # The child already reached the end of the answer.
        return None
    if _ends_clause(surface[last]):
        # The child finished this clause. Echoing it back would repeat their
        # own words; carry the next authored clause instead.
        start, end = _clause_bounds(surface, last + 1)
    else:
        start, end = _clause_bounds(surface, last)
    if end - start > CONTINUATION_MAX_WORDS:
        # Longer than one breath: name a point instead of reading a paragraph.
        return None
    text = finish_line(" ".join(surface[start:end]), language)
    if not text or normalize(text) == normalize(answer):
        # A one-clause answer has no smaller clause to model. The ladder's
        # terminal rung owns the full answer, and it sends `answer.reveal`.
        return None
    return ContinuationSpan(start=start, end=end, text=text)


def answer_position(question: Any, heard: str, *, language: str = "en") -> int:
    """Index of the last answer token the child has reached, or ``-1``."""
    answer = model_answer(question)
    if not answer or not str(heard or "").strip():
        return -1
    return _answer_position(normalize(answer).split(), heard)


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


def starts_answer(question: Any, heard: str, *, language: str = "en") -> bool:
    """True when the child has begun reciting the model answer."""
    answer = content_words(model_answer(question))
    spoken = content_words(heard)
    if len(answer) < 2 or len(spoken) < 2:
        return False
    return same_word(answer[0], spoken[0]) and same_word(answer[1], spoken[1])


def expected_continuation(
    question: Any,
    heard: str,
    *,
    language: str = "en",
) -> str:
    """The continuation line, or ``""`` when there is nothing to continue."""
    span = continuation_span(question, heard, language=language)
    return span.text if span else ""


__all__ = [
    "CONTINUATION_MAX_WORDS",
    "ContinuationSpan",
    "advances_answer",
    "answer_position",
    "continuation_span",
    "expected_continuation",
    "starts_answer",
]
