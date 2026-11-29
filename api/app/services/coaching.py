"""Stall coaching: what Senpai says when the child stops part-way.

The ladder is deliberately small: one rung per stalled turn, three rungs, then
the model answer and a move to the next question. Copy rules live here so a
test can enforce them.

Read `docs/stall-coaching-plan.md` before changing a spoken line.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from .text import (
    STOPWORDS,
    content_words,
    count_words,
    natural_list,
    normalize,
    sentence_case,
)

# No spoken line may need more than one breath. The model answer is content,
# not copy, so it is exempt from the count.
MAX_LINE_WORDS = 18

# From the Interface Craft copy contract. A generated line containing any of
# these is a bug, not a style preference.
BANNED_PHRASES = (
    "no rush",
    "you've got this",
    "you got this",
    "good job",
    "well done",
    "great job",
    "great work",
    "keep it up",
    "don't worry",
    "dont worry",
)

# A child asking for help should hear the answer, not another question.
_EXPLICIT_HELP = (
    "i don't know",
    "i dont know",
    "don't know",
    "dont know",
    "no idea",
    "i forgot",
    "forgot",
    "i can't remember",
    "cant remember",
    "can't remember",
    "cannot remember",
    "not sure",
    "skip",
    "yaad nahi",
    "yaad nahin",
    "nahi pata",
    "nahi aata",
    "malum nahi",
    "मुझे नहीं पता",
    "याद नहीं",
    "नहीं आता",
    "पता नहीं",
)

_HELP_PATTERNS = tuple(
    re.compile(rf"(?<!\w){re.escape(normalize(phrase))}(?!\w)") for phrase in _EXPLICIT_HELP
)

_COPY: dict[str, dict[str, str]] = {
    "en": {
        "rung1": "You have {items}. {term} is still missing. {cue}",
        "cue_only": "Let's take one part. {cue}",
        "rung2": "The next part is {term}. Say it, then keep going.",
        "rung3": "Here is the whole answer. {model} Say it back once.",
        "repeat": "You already said {term}. Next: {cue}",
        "retell_ask": "You have all {count} parts. Now say the whole answer in your own words.",
        "retell": "You have all {count} parts. Say the whole answer in one go.",
        "retell_done": "That's enough for this one. Let's move on.",
        "advance": "Let's move on. Practise {items} next time.",
        "advance_generic": "Let's move on. We will practise this one again.",
        "too_short": "Let's build it together. Start with: {term}.",
        "complete": "That's it — you explained it fully.",
    },
    "hinglish": {
        "rung1": "Aapne {items} kaha. {term} abhi baaki hai. {cue}",
        "cue_only": "Ek hissa lete hain. {cue}",
        "rung2": "Agla hissa {term} hai. Use kaho, phir aage badho.",
        "rung3": "Poora jawab ye hai. {model} Ise ek baar dohrao.",
        "repeat": "Aapne {term} pehle kaha. Ab ye: {cue}",
        "retell_ask": "Aapke paas sab {count} hisse hain. Ab poora jawab apne shabdon mein kaho.",
        "retell": "Aapke paas sab {count} hisse hain. Poora jawab ek saath kaho.",
        "retell_done": "Itna kaafi hai. Aage badhte hain.",
        "advance": "Aage badhte hain. Agli baar {items} ka abhyas karna.",
        "advance_generic": "Aage badhte hain. Ise agli baar phir karenge.",
        "too_short": "Saath mein banate hain. Yahan se shuru karo: {term}.",
        "complete": "Aapne poora samjhaya.",
    },
    "hi": {
        "rung1": "आपके पास {items} है। {term} अभी बाकी है। {cue}",
        "cue_only": "एक हिस्सा लेते हैं। {cue}",
        "rung2": "अगला हिस्सा {term} है। इसे कहो, फिर आगे बढ़ो।",
        "rung3": "पूरा जवाब यह है। {model} इसे एक बार दोहराओ।",
        "repeat": "आपने {term} पहले कहा। अब यह: {cue}",
        "retell_ask": "आपके पास सभी {count} हिस्से हैं। अब पूरा जवाब अपने शब्दों में कहो।",
        "retell": "आपके पास सभी {count} हिस्से हैं। पूरा जवाब एक साथ कहो।",
        "retell_done": "इतना काफ़ी है। आगे बढ़ते हैं।",
        "advance": "आगे बढ़ते हैं। अगली बार {items} का अभ्यास करना।",
        "advance_generic": "आगे बढ़ते हैं। इसे अगली बार फिर करेंगे।",
        "too_short": "साथ में बनाते हैं। यहाँ से शुरू करो: {term}।",
        "complete": "आपने पूरा समझाया।",
    },
}

# Marathi has no authored templates yet. English is read with the Marathi voice,
# which handles the science loanwords; full Marathi copy is separate work.


@dataclass(slots=True)
class CoachDecision:
    """One coaching turn.

    `text` is empty only when there is nothing useful to say.
    `step` is the number of coaching turns given for this question after this one.
    """

    text: str
    step: int
    reason: str
    awaiting_echo: bool = False
    advance: bool = False
    complete: bool = False


def is_too_short(text: str) -> bool:
    """True when the turn is a cough, a single word, or a fragment."""
    return len(content_words(text)) < 3


def is_explicit_help(text: str) -> bool:
    normalized = normalize(text)
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _HELP_PATTERNS)


def silence_may_advance(attempts: int) -> bool:
    """Silence alone never closes a question.

    Advancing after the model answer is right when the child has tried and is
    stuck. With no attempt at all they may have walked away, so the question is
    held open rather than walking them through the whole chapter unattended.
    """
    return attempts > 0


def find_repetition(text: str, previous_text: str = "") -> str | None:
    """Return the repeated term, `"that"` for a structural repeat, or None.

    Three signals, all computable from the transcript:
    - the same word twice in a row ("the the", "plants plants")
    - one content word three or more times inside the last 25 words
    - the whole sentence said again, judged by token overlap
    """
    words = [token for token in normalize(text).split() if len(token) > 1]
    if len(words) < 2:
        return None

    for first, second in zip(words, words[1:]):
        if first == second:
            return first if first not in STOPWORDS else "that"

    window = content_words(text)[-25:]
    for term, count in Counter(window).items():
        if count >= 3:
            return term

    if previous_text:
        previous = content_words(previous_text)
        current = content_words(text)
        if len(previous) >= 4 and len(current) >= 4:
            left, right = set(previous), set(current)
            overlap = len(left & right) / max(1, len(left | right))
            if overlap >= 0.8:
                # A whole sentence said again: name the act, not one word.
                return "that"

    return None


def _chunk_index(question: Any) -> dict[str, dict]:
    return {
        str(chunk.get("label", "")).strip(): chunk
        for chunk in (question.recall_chunks or [])
        if str(chunk.get("label", "")).strip()
    }


def spoken_of(index: dict[str, dict], label: str) -> str:
    chunk = index.get(label) or {}
    return str(chunk.get("spoken") or label).strip()


def cue_of(index: dict[str, dict], label: str, default_cue: str = "") -> str:
    chunk = index.get(label) or {}
    return str(chunk.get("cue") or default_cue or chunk.get("label") or label).strip()


def copy_for(language: str) -> dict[str, str]:
    return _COPY.get((language or "en").strip().lower(), _COPY["en"])


def _fits(line: str) -> bool:
    return count_words(line) <= MAX_LINE_WORDS


def _fit_items(copy: dict[str, str], key: str, labels: list[str], index: dict, **fields) -> str:
    """Render a template, dropping leading items until it fits one breath."""
    items = [spoken_of(index, label) for label in labels]
    while items:
        line = copy[key].format(items=natural_list(items), **fields)
        if _fits(line):
            return line
        items.pop(0)
    return ""


def decide(
    question: Any,
    *,
    landed: list[str],
    missing: list[str],
    stage: str,
    step: int,
    repeated: str | None = None,
    language: str = "en",
    default_cue: str = "",
    reason: str = "stalled",
) -> CoachDecision:
    """Pick the next spoken line for a stalled turn.

    `step` is how many coaching turns this question has already had. One rung
    per stalled turn; the ladder is capped so a stuck child is never
    interrogated.
    """
    copy = copy_for(language)
    index = _chunk_index(question)
    step = max(0, int(step))

    if not missing:
        return CoachDecision(text="", step=step, reason="complete")

    first = spoken_of(index, missing[0])
    cue = cue_of(index, missing[0], default_cue)

    if step >= 3:
        text = _fit_items(copy, "advance", missing[:2], index) or copy["advance_generic"]
        return CoachDecision(text=text, step=step, reason="capped", advance=True)

    if stage == "retell":
        if step == 0:
            return CoachDecision(
                text=copy["retell"].format(count=len(question.recall_chunks or [])),
                step=1,
                reason="retell",
            )
        return CoachDecision(
            text=copy["retell_done"],
            step=step + 1,
            reason="retell_capped",
            advance=True,
            complete=True,
        )

    # Asking a child to find a word they just said they do not know is unkind.
    if reason == "explicit_help" and step < 2:
        return CoachDecision(
            text=copy["rung2"].format(term=first),
            step=2,
            reason="explicit_help",
        )

    if step == 2:
        return CoachDecision(
            text=copy["rung3"].format(model=question.expected_answer),
            step=3,
            reason=reason,
            awaiting_echo=True,
        )

    if step == 1:
        return CoachDecision(
            text=copy["rung2"].format(term=first),
            step=2,
            reason=reason,
        )

    if repeated is not None:
        return CoachDecision(
            text=copy["repeat"].format(term=repeated, cue=cue),
            step=1,
            reason="repeated",
        )

    if landed:
        text = _fit_items(
            copy, "rung1", landed[-2:], index, term=sentence_case(first), cue=cue
        )
        if text:
            return CoachDecision(text=text, step=1, reason=reason)

    return CoachDecision(
        text=copy["cue_only"].format(cue=cue),
        step=1,
        reason=reason,
    )


def too_short_message(question: Any, *, missing: list[str], language: str = "en") -> str:
    copy = copy_for(language)
    index = _chunk_index(question)
    first = spoken_of(index, missing[0]) if missing else ""
    return copy["too_short"].format(term=first)


def advance_message(question: Any, *, missing: list[str], language: str = "en") -> str:
    copy = copy_for(language)
    index = _chunk_index(question)
    return _fit_items(copy, "advance", missing[:2], index) or copy["advance_generic"]


def complete_message(language: str = "en") -> str:
    return copy_for(language)["complete"]


def copy_violations(text: str) -> list[str]:
    """Banned phrases found in a line. Used by tests, not at runtime."""
    lowered = (text or "").lower()
    return [phrase for phrase in BANNED_PHRASES if phrase in lowered]


__all__ = [
    "BANNED_PHRASES",
    "CoachDecision",
    "MAX_LINE_WORDS",
    "advance_message",
    "complete_message",
    "copy_for",
    "copy_violations",
    "cue_of",
    "decide",
    "find_repetition",
    "is_explicit_help",
    "is_too_short",
    "silence_may_advance",
    "spoken_of",
    "too_short_message",
]
