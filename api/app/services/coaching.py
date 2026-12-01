"""Stall coaching: what Senpai says when the child stops part-way.

The ladder is deliberately small: one rung per stalled turn. It hands back the
next few words, never the whole answer, and never advances a question on
silence — a child who steps away must not burn the chapter unattended.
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

# No spoken line may need more than one breath. The chunk handed back is
# content, not copy, so it is kept short separately.
MAX_LINE_WORDS = 18
# How many words of the missing part Senpai may say at once.
MAX_STEM_WORDS = 6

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
    "build it together",
    "let's build it",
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
    "मला माहीत नाही",
    "मला माहित नाही",
    "मला आठवत नाही",
    "मला येत नाही",
    "विसरलं",
)

_HELP_PATTERNS = tuple(
    re.compile(rf"(?<!\w){re.escape(normalize(phrase))}(?!\w)") for phrase in _EXPLICIT_HELP
)

_COPY: dict[str, dict[str, str]] = {
    "en": {
        "greet": (
            "Hi {name}. I am {tutor}. Let's recite {chapter}. "
            "Take your time. I will help you build the answer."
        ),
        "rung1": "You have {items}. What about {term}? {cue}",
        "cue_only": "{cue}",
        "rung2": "What about {term}?",
        "rung3": "Say it with me: {model}.",
        "repeat": "You said {term}. {cue}",
        "retell_ask": "You have all {count} parts. Now say the whole answer in your own words.",
        "retell": "You have all {count} parts. Say the whole answer in one go.",
        "retell_done": "That's enough for this one. Let's move on.",
        "advance": "Let's move on. Practise {items} next time.",
        "advance_generic": "Let's move on. We will practise this one again.",
        "too_short": "What about {term}?",
        "remaining": "You have {items}. What about {term}?",
        "remaining_bare": "What about {term}?",
        "complete": "That's right — you explained it fully.",
        "stop": "Okay. Let's stop here.",
    },
    "hinglish": {
        "greet": (
            "Hi {name}. Main {tutor} hoon. Chalo {chapter} dohrate hain. "
            "Aaram se bolo, main madad karungi."
        ),
        "rung1": "Aapne {items} kaha. {term} bhi bolo. {cue}",
        "cue_only": "{cue}",
        "rung2": "{term}?",
        "rung3": "Mere saath kaho: {model}.",
        "repeat": "Aapne {term} kaha. {cue}",
        "retell_ask": "Aapke paas sab {count} hisse hain. Ab poora jawab apne shabdon mein kaho.",
        "retell": "Aapke paas sab {count} hisse hain. Poora jawab ek saath kaho.",
        "retell_done": "Itna kaafi hai. Aage badhte hain.",
        "advance": "Aage badhte hain. Agli baar {items} ka abhyas karna.",
        "advance_generic": "Aage badhte hain. Ise agli baar phir karenge.",
        "too_short": "{term}?",
        "remaining": "Aapne {items} kaha. {term}?",
        "remaining_bare": "{term}?",
        "complete": "Sahi hai — aapne poora samjhaya.",
        "stop": "Theek hai. Yahan rukte hain.",
    },
    "hi": {
        "greet": (
            "नमस्ते {name}। मैं {tutor} हूँ। चलो {chapter} दोहराते हैं। "
            "आराम से बोलो, मैं मदद करूँगी।"
        ),
        "rung1": "आपके पास {items} है। {term}? {cue}",
        "cue_only": "{cue}",
        "rung2": "{term}?",
        "rung3": "मेरे साथ कहो: {model}।",
        "repeat": "आपने {term} कहा। {cue}",
        "retell_ask": "आपके पास सभी {count} हिस्से हैं। अब पूरा जवाब अपने शब्दों में कहो।",
        "retell": "आपके पास सभी {count} हिस्से हैं। पूरा जवाब एक साथ कहो।",
        "retell_done": "इतना काफ़ी है। आगे बढ़ते हैं।",
        "advance": "आगे बढ़ते हैं। अगली बार {items} का अभ्यास करना।",
        "advance_generic": "आगे बढ़ते हैं। इसे अगली बार फिर करेंगे।",
        "too_short": "{term}?",
        "remaining": "आपके पास {items} है। {term}?",
        "remaining_bare": "{term}?",
        "complete": "सही है — आपने पूरा समझाया।",
        "stop": "ठीक है। यहीं रुकते हैं।",
    },
    "mr": {
        "greet": (
            "नमस्कार {name}. मी {tutor} आहे. चला {chapter} वाचूया. "
            "घाई नको, मी मदत करते."
        ),
        "rung1": "तुमच्याकडे {items} आहे. {term}? {cue}",
        "cue_only": "{cue}",
        "rung2": "{term}?",
        "rung3": "माझ्यासोबत म्हणा: {model}.",
        "repeat": "तुम्ही {term} म्हणालात. {cue}",
        "retell_ask": "तुमच्याकडे सर्व {count} भाग आहेत. आता पूर्ण उत्तर तुमच्या शब्दांत सांगा.",
        "retell": "तुमच्याकडे सर्व {count} भाग आहेत. पूर्ण उत्तर एकदम सांगा.",
        "retell_done": "इतके पुरेसे आहे. पुढे जाऊया.",
        "advance": "पुढे जाऊया. पुढच्या वेळी {items} चा सराव करा.",
        "advance_generic": "पुढे जाऊया. हे पुढच्या वेळी पुन्हा करू.",
        "too_short": "{term}?",
        "remaining": "तुमच्याकडे {items} आहे. {term}?",
        "remaining_bare": "{term}?",
        "complete": "बरोबर — तुम्ही पूर्ण समजावून सांगितले.",
        "stop": "ठीक आहे. इथे थांबूया.",
    },
}

# Marathi templates are authored, not translated word-for-word: the tutor's
# voice and the child's answer both run through Sarvam's MR_IN model.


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


# "Can we stop?" is a request to leave, not a short answer. Keep the vocabulary
# tight so a science sentence ("plants stop growing") is never mistaken for it.
_STOP_VERBS = frozenset(
    {
        "stop",
        "end",
        "finish",
        "quit",
        "exit",
        "bye",
        "goodbye",
        "band",
        "rok",
        "ruko",
        "bas",
        "रोको",
        "बंद",
        "बस",
        "थांब",
        "थांबा",
        "पुरे",
    }
)
_STOP_FILLER = frozenset(
    {
        "a",
        "be",
        "can",
        "could",
        "do",
        "done",
        "for",
        "here",
        "i",
        "it",
        "kar",
        "karo",
        "kro",
        "let",
        "lets",
        "now",
        "ok",
        "okay",
        "please",
        "s",
        "session",
        "should",
        "the",
        "this",
        "to",
        "want",
        "we",
        "will",
        "would",
        "आता",
        "कृपया",
        "झाले",
        "you",
    }
)


def is_stop_request(text: str) -> bool:
    """True when the child is asking to end the session."""
    words = normalize(text).split()
    if not words or not (_STOP_VERBS & set(words)):
        return False
    return set(words) <= (_STOP_VERBS | _STOP_FILLER)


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


def _first_words(text: str, limit: int) -> str:
    words = (text or "").split()
    return " ".join(words[: max(1, limit)]).strip(" ,;:")


def cue_of(index: dict[str, dict], label: str, default_cue: str = "") -> str:
    chunk = index.get(label) or {}
    label_text = str(chunk.get("label") or label).strip()
    cue = str(chunk.get("cue") or "").strip()
    if not cue:
        cue = str(default_cue or "").strip() or label_text
    # A cue that just repeats the term reads as a stutter: "Next: X. X".
    # Uploaded chapters have no cue and their hint is the first key point, so
    # this collision is the common case, not an edge case.
    return "" if normalize(cue) == normalize(label_text) else cue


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
    # The hint describes the first key point only. Attaching it to a different
    # missing point appends an unrelated phrase ("Next: Candles. objects that
    # give out light").
    first_label = next(iter(index), "")
    if normalize(missing[0]) != normalize(first_label):
        default_cue = ""
    cue = cue_of(index, missing[0], default_cue)

    if step >= 3:
        stem = _first_words(first, MAX_STEM_WORDS)
        if not stem:
            return CoachDecision(text="", step=step, reason="capped")
        # Stay on the question and say it again, slowly. Never move on because
        # the child went quiet: silence is not an attempt.
        return CoachDecision(
            text=copy["rung3"].format(model=stem),
            step=step,
            reason="capped",
            awaiting_echo=True,
        )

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

    # A child asking for help should hear the answer, not another question.
    # Go straight to the model rung and hand over to the read-along; making a
    # stuck child guess one more time is what produced the loop in the first
    # place.
    if reason == "explicit_help":
        return CoachDecision(
            text=copy["rung3"].format(model=_first_words(first, MAX_STEM_WORDS)),
            step=3,
            reason="explicit_help",
            awaiting_echo=True,
        )

    if step == 2:
        return CoachDecision(
            text=copy["rung3"].format(model=_first_words(first, MAX_STEM_WORDS)),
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
        # No cue means the cue-less wording; "rung1" would render the same
        # phrase twice ("You have X. Next: Y. Y").
        text = _fit_items(
            copy,
            "rung1" if cue else "remaining",
            landed[-2:],
            index,
            term=sentence_case(first),
            cue=cue,
        )
        if text:
            return CoachDecision(text=text, step=1, reason=reason)

    return CoachDecision(
        text=copy["cue_only"].format(cue=cue)
        if cue
        else copy["remaining_bare"].format(term=first),
        step=1,
        reason=reason,
    )


def too_short_message(question: Any, *, missing: list[str], language: str = "en") -> str:
    copy = copy_for(language)
    index = _chunk_index(question)
    first = spoken_of(index, missing[0]) if missing else ""
    return copy["too_short"].format(term=first)


def remaining_message(
    question: Any,
    *,
    landed: list[str],
    missing: list[str],
    language: str = "en",
) -> str:
    """One short line naming only what the child has left to say.

    This is what a 1.5 s pause gets. It never restarts the explanation and
    never repeats a line the tutor already used.
    """
    copy = copy_for(language)
    index = _chunk_index(question)
    if not missing:
        return ""
    first = spoken_of(index, missing[0])
    if landed:
        items = natural_list([spoken_of(index, label) for label in landed[-1:]])
        return copy["remaining"].format(items=items, term=first)
    return copy["remaining_bare"].format(term=first)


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
    "is_stop_request",
    "is_too_short",
    "remaining_message",
    "silence_may_advance",
    "spoken_of",
    "too_short_message",
]
