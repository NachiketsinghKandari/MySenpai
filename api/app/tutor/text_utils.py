"""Small text helpers shared by grading and coaching.

Kept separate so `dialogue` and `coaching` can both use them without importing
each other.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .language.registry import profile_for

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
    # Disfluencies are not content. A child saying "the process, uh, in which"
    # is still on the answer; treating "uh" as a word broke the pause
    # continuation and made the tutor reveal the whole answer instead.
    "uh",
    "um",
    "erm",
    "hmm",
    "mm",
    "ah",
    "eh",
    "oh",
    "मतलब",
    "अरे",
    "अं",
    "उम",
    "हं",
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


# A small set of irregular forms that a suffix rule cannot recover. Kept to
# grammar variants, not synonyms: "leaves" is the plural of "leaf"; "near" is
# not a form of "attached".
_IRREGULARS = {
    "ate": "eat",
    "been": "be",
    "being": "be",
    "bought": "buy",
    "brought": "bring",
    "built": "build",
    "came": "come",
    "caught": "catch",
    "children": "child",
    "did": "do",
    "died": "die",
    "does": "do",
    "doing": "do",
    "done": "do",
    "dying": "die",
    "eaten": "eat",
    "fed": "feed",
    "feet": "foot",
    "felt": "feel",
    "found": "find",
    "gave": "give",
    "given": "give",
    "grew": "grow",
    "grown": "grow",
    "goes": "go",
    "going": "go",
    "had": "have",
    "has": "have",
    "held": "hold",
    "kept": "keep",
    "knew": "know",
    "known": "know",
    "knives": "knife",
    "leaves": "leaf",
    "lost": "lose",
    "lying": "lie",
    "made": "make",
    "meant": "mean",
    "men": "man",
    "met": "meet",
    "mice": "mouse",
    "paid": "pay",
    "ran": "run",
    "said": "say",
    "saw": "see",
    "seen": "see",
    "sent": "send",
    "stood": "stand",
    "taught": "teach",
    "teeth": "tooth",
    "told": "tell",
    "took": "take",
    "taken": "take",
    "thought": "think",
    "tied": "tie",
    "tying": "tie",
    "understood": "understand",
    "used": "use",
    "using": "use",
    "was": "be",
    "were": "be",
    "wolves": "wolf",
    "women": "woman",
    "won": "win",
    "wrote": "write",
    "written": "write",
}


@lru_cache(maxsize=4096)
def _word_variants(word: str) -> frozenset[str]:
    """Common inflected forms of one word, for matching only.

    This is deliberately conservative. It strips plural, past-tense and
    continuous endings, then restores a trailing "e" so "make", "makes" and
    "making" meet at the same place. It does not replace one content word with
    another: "near" and "attached" stay different.
    """
    word = (word or "").casefold()
    variants = {word}
    irregular = _IRREGULARS.get(word)
    if irregular:
        variants.add(irregular)
    if len(word) < 3 or not word.isascii() or not word.isalpha():
        return frozenset(variants)

    if word.endswith("ies") and len(word) > 4:
        variants.add(word[:-3] + "y")
    if word.endswith("ied") and len(word) > 4:
        variants.add(word[:-3] + "y")
    if word.endswith("es") and len(word) > 4:
        variants.add(word[:-2])
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        variants.add(word[:-1])
    if word.endswith("ed") and len(word) > 4:
        base = word[:-2]
        variants.update({base, base + "e"})
        if len(base) > 2 and base[-1] == base[-2] and base[-1] not in "aeiou":
            variants.add(base[:-1])
    if word.endswith("ing") and len(word) > 5:
        base = word[:-3]
        variants.update({base, base + "e"})
        if len(base) > 2 and base[-1] == base[-2] and base[-1] not in "aeiou":
            variants.add(base[:-1])
    if word.endswith("e") and len(word) > 3:
        variants.add(word[:-1])
    return frozenset(variants)


def same_word(first: str, second: str) -> bool:
    """True when two tokens are the same word or a small grammar variant.

    Used by rote matching so a plural or tense slip does not force a child to
    repeat a point. A different content word is still a different word.
    """
    if first == second:
        return True
    return bool(_word_variants(first) & _word_variants(second))


def count_words(text: str) -> int:
    return len((text or "").split())


def required_token(token: str) -> bool:
    """True when the grader keeps a token: not glue and longer than one char."""
    return token not in STOPWORDS and len(token) > 1


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?।॥])\s+")


def split_sentences(text: str) -> list[str]:
    """Stripped, non-empty sentences split after Latin or Devanagari terminals."""
    return [
        sentence.strip()
        for sentence in _SENTENCE_SPLIT.split(text or "")
        if sentence.strip()
    ]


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


def append_segment(committed: str, segment: str, *, min_overlap: int = 2) -> str:
    """Append a provider segment without repeating its overlap.

    Deepgram can finalise a phrase boundary and then send the tail with the
    last few words repeated ("... oxygen and" + "and oxygen and water vapour").
    A plain space-join duplicates them. Drop the longest suffix/prefix overlap
    first; a one-word overlap is left alone because a repeated "and" is real
    speech.
    """
    committed = (committed or "").strip()
    segment = (segment or "").strip()
    if not committed:
        return segment
    if not segment:
        return committed
    left = committed.split()
    right = segment.split()
    overlap = 0
    for size in range(min(len(left), len(right)), 0, -1):
        if all(
            same_word(normalize(left[-size + index]), normalize(right[index]))
            for index in range(size)
        ):
            overlap = size
            break
    if overlap >= max(1, int(min_overlap)):
        return " ".join(left + right[overlap:])
    if normalize(segment) in normalize(committed):
        return committed
    return f"{committed} {segment}"


def natural_list(items: list[str], language: str = "en") -> str:
    clean = [item.strip() for item in items if item and item.strip()]
    if not clean:
        return ""
    if len(clean) == 1:
        return clean[0]
    conjunction = profile_for(language).conjunction
    if len(clean) == 2:
        return f"{clean[0]} {conjunction} {clean[1]}"
    return f"{', '.join(clean[:-1])}, {conjunction} {clean[-1]}"


__all__ = [
    "STOPWORDS",
    "append_segment",
    "content_words",
    "count_words",
    "merge_transcript",
    "natural_list",
    "normalize",
    "required_token",
    "same_word",
    "sentence_case",
    "split_sentences",
    "tokens",
]
