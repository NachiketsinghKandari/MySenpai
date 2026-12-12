"""Chapter language and script detection from a text sample.

Split out of ingestion so the funnel and the chapter-language gate can ask
which script a text is in without importing the extraction pipeline.
"""

from __future__ import annotations

import re

# Devanagari is shared by Hindi and Marathi. A chapter is only treated as
# Devanagari when the script dominates the sample, so an English page that
# quotes one Hindi word keeps its English voice.
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")
_TOKEN_PUNCT = "।.!?,;:()[]{}\"'“”‘’—-…"
_HI_TOKENS = {
    "क्या", "क्यों", "क्योंकि", "कौन", "हैं", "है", "था", "थी", "थे", "होगा",
    "होगी", "होंगे", "और", "के", "की", "को", "में", "से", "लिए", "चाहिए",
    "अपना", "अपने", "अपनी", "यह", "ये", "वह", "इस", "उस", "हमें", "लेकिन",
    "तथा", "एवं", "बिना", "द्वारा", "तक",
}
_MR_TOKENS = {
    "आहे", "आहेत", "आणि", "काय", "नाही", "म्हणून", "मध्ये", "च्या", "पण",
    "साठी", "पासून", "कडे", "शिवाय", "होता", "होती", "होते", "केले", "हा",
    "आपला", "आपली", "आपले", "ला", "वर", "असेल", "असतील",
}
_MR_FUSED_SUFFIXES = (
    "च्या", "कडे", "पासून", "मध्ये", "शिवाय", "साठी", "तील", "तून", "ची",
    "चे", "चा", "ला", "ने", "वर",
)
_ROMAN_MARKERS = {
    "hai", "hain", "hota", "hote", "hoti", "hoga", "hogi", "honge", "ka",
    "ki", "ke", "ko", "mein", "aur", "ya", "nahi", "kya", "kyun", "kaise",
    "kyunki", "kaun", "tha", "thi", "yeh", "woh", "jo", "ne", "se", "par",
    "lekin", "liye", "bhi", "apna", "apni", "apne", "ise",
}


def _word_tokens(sample: str) -> list[str]:
    return [
        token
        for token in (part.strip(_TOKEN_PUNCT) for part in sample.split())
        if token
    ]


def _indic_scores(sample: str) -> tuple[int, int]:
    hindi = 0
    marathi = 0
    for token in _word_tokens(sample):
        if token in _HI_TOKENS:
            hindi += 1
        fused = any(
            token.endswith(suffix) and len(token) - len(suffix) >= 4
            for suffix in _MR_FUSED_SUFFIXES
        )
        if token in _MR_TOKENS or fused or "ळ" in token or "ऱ" in token:
            marathi += 1
    return hindi, marathi


def _is_roman_hinglish(sample: str) -> bool:
    tokens = re.findall(r"[a-z]+", sample.casefold())
    if not tokens:
        return False
    markers = [token for token in tokens if token in _ROMAN_MARKERS]
    return len(set(markers)) >= 3 and len(markers) / len(tokens) >= 0.15


def detect_language(text: str) -> str:
    """Pick the chapter language from the script it is written in.

    This reads the page; it does not rewrite it. Hindi and Marathi share
    Devanagari, so per-token scores separate them. Roman-script Hindi counts
    as hinglish.
    """
    sample = (text or "").strip()
    if not sample:
        return "en"
    devanagari = len(_DEVANAGARI.findall(sample))
    latin = len(_LATIN.findall(sample))
    # Intentionally 8 here vs 20 in script_of: the gate must stay stable on
    # short samples, so the two thresholds diverge on purpose.
    if devanagari >= 8 and devanagari >= latin:
        hindi, marathi = _indic_scores(sample)
        return "mr" if marathi > hindi else "hi"
    if _is_roman_hinglish(sample):
        return "hinglish"
    return "en"


def script_of(text: str) -> str:
    """The dominant script of a sample: "devanagari", "latin" or "empty"."""
    sample = (text or "").strip()
    if not sample:
        return "empty"
    devanagari = len(_DEVANAGARI.findall(sample))
    latin = len(_LATIN.findall(sample))
    if devanagari >= 20 and devanagari >= latin:
        return "devanagari"
    return "latin"


SCRIPT_BY_LANGUAGE = {
    "en": "latin",
    "hinglish": "latin",
    "hi": "devanagari",
    "mr": "devanagari",
}

VARIANT_FIELD = {
    "en": "prompt",
    "hi": "prompt_hi",
    "hinglish": "prompt_hinglish",
    "mr": "prompt_mr",
}

__all__ = [
    "SCRIPT_BY_LANGUAGE",
    "VARIANT_FIELD",
    "detect_language",
    "script_of",
]
