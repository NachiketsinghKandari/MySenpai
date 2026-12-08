"""A short spoken recast for one point said with a deviation.

The tutor should not read the whole point back, and it should not say "almost"
or "say it exactly". It echoes two or three words the child already said, then
gives the next two or three correct words as a nudge. The child finishes the
point.

Example:
    expected: small industries are attached to home
    heard:    industries are near home
    recast:   industries are attached to home.

The overlap is only taken from words that match the expected prefix. When the
child paraphrased too far for a clean overlap, the last shared content word is
used as the anchor; if there is no anchor, the caller falls back to the full
point.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..language import profile_for
from app.tutor.text_utils import STOPWORDS, content_words, normalize, same_word, sentence_case

DEFAULT_OVERLAP_WORDS = 3
DEFAULT_NUDGE_WORDS = 3
# A retry gets a longer nudge. If the point is too short for that to change the
# line, the caller says the full point instead, so an identical coach line is
# never swallowed by the repeated-line guard.
RETRY_NUDGE_STEP = 2

# Determiners that cannot be dropped from the nudge without changing whom the
# point is about. "Plants make own food" is not a shorter correction; it is a
# different sentence.
_POSSESSIVES = {"their", "its", "his", "her", "our", "your", "my"}

# A recast that starts with one of these reads as a fragment ("Are attached to
# home"). Pull in the subject before it when the child said one.
_BAD_STARTS = {
    "am",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "has",
    "have",
    "had",
    "do",
    "does",
    "did",
    "will",
    "would",
    "shall",
    "should",
    "can",
    "could",
    "may",
    "might",
    "must",
}

# Starting the echo on a conjunction makes the tutor sound like it is
# continuing an argument ("Product and makes something new"). Start after it.
_CONJUNCTIONS = {"and", "or", "but", "so", "because", "then"}


@dataclass(slots=True)
class Recast:
    text: str
    overlap: list[str]
    correction: list[str]
    expected_index: int
    heard_index: int


def _tokens(text: str) -> list[str]:
    return normalize(text).split()


def _stop(token: str) -> bool:
    return token in STOPWORDS or len(token) <= 1


def _find(token: str, heard: list[str], start: int) -> int:
    for index in range(max(0, start), len(heard)):
        if same_word(heard[index], token):
            return index
    return -1


def _divergence(
    expected: list[str], heard: list[str]
) -> tuple[int, int, int, bool] | None:
    """The first expected content word the child did not say in order.

    Stopwords are flexible, exactly as they are in the exact matcher. Extra
    heard words between expected words are paraphrase noise, so they are
    skipped. The first expected content word that has no later match is the
    point to correct; this is deliberately not the *last* mismatch, which
    would correct "new" and leave "something" out.

    Returns ``(divergence, after_heard, continue_at, stopped)``. ``continue_at``
    is where the nudge starts: the divergence itself when the child went on to
    say more, or the word right after their last one when they stopped. That
    second case keeps the glue the child has not said yet ("process **in
    which** green plants"), instead of dropping it and starting the line on a
    bare relative word.
    """
    heard_position = 0
    last_expected = -1
    last_heard = -1
    for index, token in enumerate(expected):
        if _stop(token):
            found = _find(token, heard, heard_position)
            if found >= 0:
                heard_position = found + 1
                last_expected = index
                last_heard = found
            continue
        found = _find(token, heard, heard_position)
        if found < 0:
            if last_expected < 0:
                # The first content word is missing. There is no earlier word
                # to overlap, so the caller models the full point. This keeps
                # the correction honest: "industries are near home" becomes
                # "Small industries are attached to home", not a partial line
                # that leaves "small" for a second loop.
                return None
            start = index
            while (
                start > last_expected + 1
                and expected[start - 1] in _POSSESSIVES
            ):
                start -= 1
            stopped = heard_position >= len(heard)
            continuation = last_expected + 1 if stopped else start
            return start, last_heard + 1, continuation, stopped
        heard_position = found + 1
        last_expected = index
        last_heard = found
    return None


def _prefix_end(expected: list[str], heard: list[str]) -> int:
    """Where the child stopped when they are reciting the point from its start.

    Returns the expected index of the last word they said, or ``-1`` when the
    utterance is not a prefix. Only content words are walked, so a filler the
    child adds ("is, like, the") or glue of the point they skip ("in which")
    does not look like a stop at the wrong word.
    """
    spoken = content_words(" ".join(heard))
    first = next((index for index, token in enumerate(expected) if not _stop(token)), -1)
    if first < 0 or not spoken or not same_word(expected[first], spoken[0]):
        return -1
    last = -1
    reach = 0
    for token in spoken:
        found = _find(token, expected, reach)
        if found < 0:
            return -1
        last = found
        reach = found + 1
    return last


def _overlap(
    expected: list[str],
    heard: list[str],
    expected_index: int,
    heard_index: int,
    limit: int,
) -> list[str]:
    """The last matching words before the divergence, up to ``limit``."""
    words: list[str] = []
    row = expected_index - 1
    column = heard_index - 1
    while (
        row >= 0
        and column >= 0
        and same_word(expected[row], heard[column])
        and len(words) < limit
    ):
        # Use the point's surface form, not the child's slip. The overlap is
        # the child's words, but "industry" becomes "industries" and "make"
        # becomes "making"; the child hears the point, not their own error.
        words.insert(0, expected[row])
        row -= 1
        column -= 1

    if not words:
        # Paraphrases rarely share the immediate glue ("are" vs "that"), but
        # they often share the subject. Use the nearest shared content word as
        # the anchor so the recast still sounds like a reply, not a cold read.
        for candidate in range(min(expected_index, len(expected)) - 1, -1, -1):
            if _stop(expected[candidate]):
                continue
            for heard_position in range(
                min(heard_index, len(heard)) - 1, -1, -1
            ):
                if same_word(expected[candidate], heard[heard_position]):
                    return [expected[candidate]]
        return []

    # "Product and makes something new" continues an argument. Start after
    # the last conjunction so the nudge is a clause ("Makes something new").
    conjunction = -1
    for position, word in enumerate(words):
        if word in _CONJUNCTIONS and position + 1 < len(words):
            conjunction = position
    if conjunction >= 0:
        words = words[conjunction + 1 :]
        row = expected_index - len(words) - 1
        column = heard_index - len(words) - 1

    # "Are attached to home" needs its subject, and "Making their own food"
    # is a fragment without one. Walk back one matched word at a time until
    # the line can start a sentence, or give up and let the caller model the
    # whole point.
    while words and (
        words[0] in _BAD_STARTS or words[0].endswith("ing")
    ):
        if (
            row >= 0
            and column >= 0
            and same_word(expected[row], heard[column])
            and len(words) <= limit + 1
        ):
            words.insert(0, expected[row])
            row -= 1
            column -= 1
        else:
            return []
    return words


def _correction(
    expected: list[str], start: int, nudge_words: int
) -> list[str]:
    """The next correct words, through the ``nudge_words``-th content word.

    Glue between those words is kept, so a nudge never stops on "objects that
    give" or "plants making their". The last word is always a content word
    unless the point itself ends on glue.
    """
    if nudge_words <= 0 or start >= len(expected):
        return []
    index = start
    content = 0
    while index < len(expected) and content < nudge_words:
        if not _stop(expected[index]):
            content += 1
        index += 1
    return expected[start:index]


def _punctuation(language: str) -> str:
    return profile_for(language).terminal


def finish_line(text: str, language: str = "en") -> str:
    """Sentence-case one spoken point and give it a terminal stop."""
    text = sentence_case((text or "").strip()).rstrip(" .,;:।?!")
    if not text:
        return ""
    return text + _punctuation(language)


def build_recast(
    expected: str,
    heard: str,
    *,
    nudge_words: int = DEFAULT_NUDGE_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
    language: str = "en",
    extend: int = 0,
) -> Recast | None:
    """Build one short recast, or ``None`` when there is no clean anchor.

    ``extend`` is the number of times this point has already been corrected.
    The nudge grows on each retry so the child hears a stronger model, not the
    same line again.
    """
    expected_tokens = _tokens(expected)
    heard_tokens = _tokens(heard)
    if not expected_tokens or not heard_tokens:
        return None

    prefix = _prefix_end(expected_tokens, heard_tokens)
    if prefix >= 0:
        # The child stopped inside the point. Echo the word they stopped on,
        # then give the next words: they are finishing their own sentence.
        if prefix >= len(expected_tokens) - 1:
            return None
        expected_index = prefix
        heard_index = len(heard_tokens) - 1
        overlap = [expected_tokens[prefix]]
        continuation = prefix + 1
    else:
        found = _divergence(expected_tokens, heard_tokens)
        if found is None:
            return None
        expected_index, heard_index, continuation, stopped = found
        # The overlap is the child's last words, and the nudge picks up right
        # after the last one they said. Starting the nudge at the divergence
        # content word dropped the glue in between ("process **in which**
        # green plants" became "Process which green plants").
        overlap = _overlap(
            expected_tokens,
            heard_tokens,
            continuation,
            heard_index,
            max(0, overlap_words),
        )
        if stopped:
            # The child stopped on a filler or an unmatched word; hand back
            # the last content word they said and carry on from there.
            overlap = [word for word in overlap if not _stop(word)][-1:]
        if not overlap:
            return None
    correction = _correction(
        expected_tokens,
        continuation,
        max(1, nudge_words + max(0, extend) * RETRY_NUDGE_STEP),
    )

    words = [*overlap, *correction]
    if not words:
        return None
    if len(words) == 1 and _stop(words[0]):
        return None

    return Recast(
        text=finish_line(" ".join(words), language),
        overlap=overlap,
        correction=correction,
        expected_index=expected_index,
        heard_index=heard_index,
    )


__all__ = [
    "DEFAULT_NUDGE_WORDS",
    "DEFAULT_OVERLAP_WORDS",
    "RETRY_NUDGE_STEP",
    "Recast",
    "build_recast",
    "finish_line",
]
