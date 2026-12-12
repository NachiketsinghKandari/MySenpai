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
_MARATHI_MARKERS = ("ळ", "आहे", "आणि", "म्हणून", "नाही", "केले")


def detect_language(text: str) -> str:
    """Pick the chapter language from the script it is written in.

    This reads the page; it does not rewrite it. Hindi and Marathi share
    Devanagari, so a few unambiguous Marathi words separate them. Roman-script
    material stays English, which is the only voice that reads it correctly.
    """
    sample = (text or "").strip()
    if not sample:
        return "en"
    devanagari = len(_DEVANAGARI.findall(sample))
    latin = len(_LATIN.findall(sample))
    if devanagari < 20 or devanagari < latin:
        return "en"
    if any(marker in sample for marker in _MARATHI_MARKERS):
        return "mr"
    return "hi"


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
