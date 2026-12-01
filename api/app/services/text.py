"""Small text helpers shared by grading and coaching.

Kept separate so `dialogue` and `coaching` can both use them without importing
each other.
"""

from __future__ import annotations

import re
import unicodedata

# Used by phrase matching. Deliberately small: adding words here makes the
# 75% token overlap looser and would change what counts as a landed point.
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "them",
    "to",
    "with",
}

# Used only by `content_words`, which answers "did the child say enough for this
# to be a stall rather than a cough?". Pronouns and auxiliaries are not content.
_FILLER = STOPWORDS | {
    "about",
    "also",
    "am",
    "are",
    "because",
    "but",
    "can",
    "could",
    "did",
    "do",
    "does",
    "don",
    "dont",
    "had",
    "has",
    "have",
    "he",
    "her",
    "him",
    "his",
    "how",
    "i",
    "if",
    "just",
    "know",
    "like",
    "me",
    "my",
    "no",
    "not",
    "our",
    "she",
    "so",
    "some",
    "than",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "very",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "will",
    "would",
    "yes",
    "you",
    "your",
}


def _is_word_character(character: str) -> bool:
    """Keep letters, digits and combining marks; drop punctuation.

    `\\w` is not enough for Indic scripts: a vowel sign (matra) or virama is a
    combining mark, not a letter, so stripping it turned "कुत्र्याचे" into
    consonant fragments and made unrelated Marathi words look alike.
    """
    if character.isspace() or character in {"\u200c", "\u200d"}:
        return True
    return unicodedata.category(character)[0] in {"L", "M", "N"}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = text.replace("co 2", "co2").replace("o 2", "o2")
    spaced = "".join(
        character if _is_word_character(character) else " " for character in text
    )
    return re.sub(r"\s+", " ", spaced).strip()


def tokens(text: str) -> list[str]:
    return normalize(text).split()


def content_words(text: str) -> list[str]:
    """Words that carry meaning, in order. Drops fillers and pronouns."""
    return [token for token in tokens(text) if token not in _FILLER and len(token) > 1]


def count_words(text: str) -> int:
    return len((text or "").split())


def trailing_repeat_count(text: str, size: int = 4) -> int:
    """How many times the closing phrase repeats, for the decision state.

    A stuck child repeats one phrase ("photosynthesis is the process of" three
    times). Counting is deterministic and belongs here, not in the model: Jev
    should judge the repetition, not count it.
    """
    words = tokens(text)
    if len(words) < size * 2:
        return 1
    tail = tuple(words[-size:])
    count = 0
    index = 0
    while index <= len(words) - size:
        if tuple(words[index : index + size]) == tail:
            count += 1
            index += size
        else:
            index += 1
    return max(1, count)


def sentence_case(text: str) -> str:
    """Upper-case the first letter only. Used when a term opens a sentence."""
    text = (text or "").strip()
    if not text:
        return ""
    return text[0].upper() + text[1:]


def merge_transcript(committed: str, interim: str) -> str:
    """Combine a finalised segment with the live partial that follows it.

    Deepgram finalises a segment at its own endpointing interval, which can land
    after our turn confirmation. The live partial is the only evidence of the
    child's last words at that moment, so it is better to use it than to drop
    the tail of the answer.
    """
    committed = (committed or "").strip()
    interim = (interim or "").strip()
    if not interim:
        return committed
    if not committed:
        return interim
    final_norm = normalize(committed)
    live_norm = normalize(interim)
    if not live_norm or live_norm == final_norm:
        return committed
    if live_norm.startswith(final_norm):
        # The partial repeats the final and continues past it.
        return interim
    if live_norm in final_norm or final_norm.endswith(live_norm):
        # The partial is an older, shorter copy of what we already have.
        return committed
    return f"{committed} {interim}"


_CONJUNCTIONS = {
    "en": "and",
    "hinglish": "aur",
    "hi": "और",
    "mr": "आणि",
}


def natural_list(items: list[str], language: str = "en") -> str:
    clean = [item.strip() for item in items if item and item.strip()]
    if not clean:
        return ""
    if len(clean) == 1:
        return clean[0]
    conjunction = _CONJUNCTIONS.get((language or "en").strip().lower(), "and")
    if len(clean) == 2:
        return f"{clean[0]} {conjunction} {clean[1]}"
    return f"{', '.join(clean[:-1])}, {conjunction} {clean[-1]}"


__all__ = [
    "STOPWORDS",
    "content_words",
    "count_words",
    "merge_transcript",
    "natural_list",
    "normalize",
    "sentence_case",
    "tokens",
    "trailing_repeat_count",
]
