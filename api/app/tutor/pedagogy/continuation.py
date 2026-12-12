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

from app.tutor.text_utils import STOPWORDS, content_words, normalize, same_word

from .question_content import model_answer
from .recast import finish_line

# Counting rule — these are deliberately different units:
#   CONTINUATION_OVERLAP_TOKENS = 3  -> surface tokens echoed verbatim
#   CONTINUATION_CONTENT_WORDS = 2   -> meaningful new words; glue between
#                                       them is included, so the line never
#                                       ends on "which" or "because".
# Do not swap the two counts: two *tokens* would say "In which."; two
# *content words* say "In which green plants."
CONTINUATION_OVERLAP_TOKENS = 3
CONTINUATION_CONTENT_WORDS = 2
# Hindi and Marathi postpositions are separate tokens. Starting a continuation
# on one ("से खरीदा") sounds like a fragment, so step past a leading particle.
_INDIC_LEADING_GLUE = frozenset(
    {
        "और",
        "आणि",
        "का",
        "की",
        "के",
        "को",
        "ला",
        "ना",
        "ने",
        "से",
        "में",
        "मध्ये",
        "पर",
        "वर",
        "तून",
        "पासून",
        "चा",
        "ची",
        "चे",
        "साठी",
        "बरोबर",
        "नंतर",
        "आधी",
    }
)
# Words that must not end a continuation. The list is deliberately small and
# local to the continuation: it is not a general part-of-speech tagger.
_ENGLISH_FUNCTION = STOPWORDS | {
    "they",
    "we",
    "you",
    "he",
    "she",
    "it",
    "i",
    "me",
    "him",
    "her",
    "us",
    "them",
    "my",
    "your",
    "his",
    "its",
    "our",
    "this",
    "these",
    "those",
    "which",
    "who",
    "whom",
    "whose",
    "where",
    "when",
    "why",
    "how",
    "if",
    "then",
    "than",
    "so",
    "but",
    "because",
    "while",
    "as",
    "until",
    "before",
    "after",
    "since",
    "though",
    "although",
    "yet",
    "nor",
    "either",
    "neither",
    "both",
    "each",
    "few",
    "more",
    "most",
    "other",
    "some",
    "such",
    "no",
    "not",
    "only",
    "own",
    "same",
    "too",
    "very",
    "can",
    "will",
    "just",
    "should",
    "now",
    "using",
}
_INDIC_FUNCTION = _INDIC_LEADING_GLUE | {
    "क्योंकि",
    "कारण",
    "म्हणून",
    "तरी",
    "पण",
    "तथा",
    "जो",
    "जे",
    "ज्या",
    "म्हणजे",
    "आहे",
    "होते",
    "होती",
    "होता",
    "होतो",
    "होतं",
    "किंवा",
    "वा",
}


def _is_function(word: str, language: str) -> bool:
    """True for glue that must not end a continuation.

    Deterministic lookup; no model, provider or network call.
    """
    words = _INDIC_FUNCTION if language in {"hi", "mr"} else _ENGLISH_FUNCTION
    return word.casefold() in words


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


def _answer_position(expected: list[str], heard: str) -> int:
    """Where in the model answer the child is, or ``-1`` when they are off it.

    Only content words count. The result indexes ``expected``, not ``heard``.
    ``0`` means a later fragment, so the tutor restarts at the answer opening.
    """
    spoken = content_words(heard)
    first = next(
        (index for index, token in enumerate(expected) if token not in STOPWORDS),
        -1,
    )
    if first < 0 or not spoken:
        return -1

    def walk(start: int) -> int:
        position = -1
        reach = start
        for token in spoken:
            found = -1
            for index in range(reach, len(expected)):
                if same_word(expected[index], token):
                    found = index
                    break
            if found < 0:
                return -1
            position = found
            reach = found + 1
        return position

    if same_word(expected[first], spoken[0]):
        return walk(0)
    # Not from the start. If every word is on the answer's track, the child
    # is quoting a later part and should be taken back to the opening.
    return 0 if walk(0) >= 0 else -1


def continuation_span(
    question: Any,
    heard: str,
    *,
    language: str = "en",
    next_content_words: int = CONTINUATION_CONTENT_WORDS,
    overlap_tokens: int = CONTINUATION_OVERLAP_TOKENS,
) -> ContinuationSpan | None:
    """The model answer from the child's last words onward, one breath long.

    The child's words match on content only, so fillers and skipped glue do not
    break the run. ``overlap_tokens`` counts whitespace tokens echoed from the
    answer; ``next_content_words`` counts meaningful words added, with the glue
    between them included. Indices address the same whitespace tokens as the
    clip's word marks, so the caller can slice stored audio.
    """
    answer = model_answer(question)
    if not answer or not str(heard or "").strip():
        return None
    expected = normalize(answer).split()
    # The authored surface keeps commas and capitals; fall back to the
    # normalized tokens when normalisation changed the token count.
    surface = answer.split()
    if len(surface) != len(expected):
        surface = expected
    if len(content_words(heard)) < 2:
        return None
    start = _answer_position(expected, heard)
    if start < 0 or start >= len(expected) - 1:
        return None
    # Re-speak the child's last words, then give the next content words.
    echo = max(0, start - (max(1, int(overlap_tokens)) - 1))
    if language in {"hi", "mr"}:
        while echo < start and surface[echo] in _INDIC_LEADING_GLUE:
            echo += 1
    end = start + 1
    wanted = max(1, int(next_content_words))
    added = 0
    while end < len(expected) and added < wanted:
        if not _is_function(expected[end], language):
            added += 1
        end += 1
    # Carry the run past a trailing function word so the child never hears a
    # line that ends on "which", "because" or a postposition.
    while end < len(expected) and _is_function(expected[end - 1], language):
        end += 1
    return ContinuationSpan(
        start=echo,
        end=end,
        text=finish_line(" ".join(surface[echo:end]), language),
    )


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
    next_content_words: int = CONTINUATION_CONTENT_WORDS,
) -> str:
    """The continuation line, or ``""`` when there is nothing to continue."""
    span = continuation_span(
        question,
        heard,
        language=language,
        next_content_words=next_content_words,
    )
    return span.text if span else ""


__all__ = [
    "CONTINUATION_CONTENT_WORDS",
    "CONTINUATION_OVERLAP_TOKENS",
    "ContinuationSpan",
    "advances_answer",
    "answer_position",
    "continuation_span",
    "expected_continuation",
    "starts_answer",
]
