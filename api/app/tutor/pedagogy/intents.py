"""Off-script voice intents: repeat, go back, pin, and meaning doubts.

A mentor (or a child) talking off-script mid-answer must not be graded as an
answer. These detectors are deliberately tight, like ``coaching``'s
next/stop checks: short utterances with the command at the lead, so a real
answer that merely contains "back", "again" or "what" mid-sentence is never
mistaken for a command. ``coaching.doubt_line`` turns a detected doubt into
the authored sentence that answers it.
"""

from __future__ import annotations

import re

from app.tutor.text_utils import normalize

from .coaching import _NEXT_FILLERS


def _intent_core(text: str) -> list[str]:
    words = normalize(text).split()
    while words and words[0] in _NEXT_FILLERS:
        words.pop(0)
    while words and words[-1] in _NEXT_FILLERS:
        words.pop()
    return words


_REPEAT_OBJECTS = {"question", "that", "it", "again", "sawal", "prashna", "सवाल", "प्रश्न"}
_REPEAT_VERBS = {"bolo", "batao", "kaho", "बताओ", "बोलिए", "सांगा"}


def is_repeat_request(text: str) -> bool:
    """True when the child is asking to hear the current question again."""
    core = _intent_core(text)
    if not core or len(core) > 6:
        return False
    if core[0] in {"repeat", "replay"}:
        return len(core) <= 3 or bool(set(core) & _REPEAT_OBJECTS)
    if core[0] in {"dobara", "dubara", "दोबारा", "पुन्हा"}:
        return len(core) <= 4
    if tuple(core[:2]) in {("phir", "se"), ("fir", "se"), ("फिर", "से")}:
        return len(core) <= 3 or bool(set(core) & (_REPEAT_VERBS | _REPEAT_OBJECTS))
    if core[0] == "say" and "again" in core:
        return True
    return False


_BACK_PAIRS = {
    ("go", "back"),
    ("previous", "question"),
    ("last", "question"),
    ("pichla", "sawal"),
    ("pichhla", "sawal"),
    ("pichle", "sawal"),
    ("wapas", "jao"),
    ("पिछला", "सवाल"),
    ("पिछले", "सवाल"),
    ("वापस", "जाओ"),
    ("मागे", "जा"),
    ("मागील", "प्रश्न"),
    ("आधीचा", "प्रश्न"),
}
_BACK_TRIPLES = {
    ("pehle", "wala", "sawal"),
    ("pehle", "wala", "prashna"),
    ("go", "to", "previous"),
    ("back", "to", "previous"),
    ("पिछले", "सवाल", "पर"),
}


def is_back_request(text: str) -> bool:
    """True when the child is asking for the previous question (lead only)."""
    core = _intent_core(text)
    if not core or len(core) > 8:
        return False
    if tuple(core[:3]) in _BACK_TRIPLES:
        return True
    return any(tuple(core[i : i + 2]) in _BACK_PAIRS for i in (0, 1) if len(core) > i + 1)


def is_pin_request(text: str) -> bool:
    """True when the child asks to park this question and come back to it."""
    core = _intent_core(text)
    if not core or len(core) > 8:
        return False
    if core[0] in {"pin", "पिन"} and len(core) <= 6:
        return True
    return tuple(core[:3]) in {("come", "back", "to"), ("mark", "this", "question")}


def is_intent(text: str) -> bool:
    """True for any off-script intent (used inside reveal/read-back too)."""
    return (
        is_repeat_request(text)
        or is_back_request(text)
        or is_pin_request(text)
        or doubt_term(text) is not None
    )


_DOUBT_TAIL = {"please", "question", "answer", "this", "it", "in", "now", "बताओ", "बताइए"}


def doubt_term(text: str) -> str | None:
    """The term a mid-answer doubt is about, "" for a bare "explain this".

    None means the utterance is not a doubt at all. A doubt needs an explain
    or meaning marker, a "what does X mean" / "what is X" shape, a Devanagari
    "…क्या है / काय आहे" ending, or a why-question — so a statement answer
    that merely starts with "what" ("what plants do is make food…") stays an
    answer.
    """
    normalized = normalize(text)
    words = normalized.split()
    if not words or len(words) > 14:
        return None
    core = _intent_core(text)

    def _clean(term: str) -> str:
        parts = term.split()
        while parts and parts[-1] in _DOUBT_TAIL:
            parts.pop()
        return " ".join(parts)

    match = re.search(r"\bwhat (?:does|do) (.+?) (?:mean|means)\b", normalized)
    if match:
        return _clean(match.group(1))
    match = re.search(r"\bmeaning of (.+)$", normalized)
    if match:
        return _clean(match.group(1))
    match = re.search(r"\bexplain (.+)$", normalized)
    if match:
        return _clean(match.group(1))
    match = re.search(r"\b(?:समझाओ|समझाइए|समजावून) (.+)$", normalized)
    if match:
        return _clean(match.group(1))
    if core[:2] == ["what", "is"] and len(core) <= 8:
        match = re.search(r"\bwhat is (.+)$", normalized)
        if match:
            return _clean(match.group(1))
    match = re.search(r"^(.+?) (?:क्या है|काय आहे)$", normalized)
    if match:
        return _clean(match.group(1))
    lead_marker = bool(core) and core[0] in {
        "explain", "samjhao", "samjha", "samjhaao", "समझाओ", "समझाइए", "समजावून",
    }
    mid_marker = any(
        marker in normalized
        for marker in (
            "meaning of", "matlab batao", "arth batao", "meaning batao",
            "मतलब बताओ", "अर्थ बताओ", "म्हणजे काय",
        )
    )
    why_question = bool(core) and core[0] == "why" and "?" in text
    if lead_marker or mid_marker or why_question:
        return ""
    return None
