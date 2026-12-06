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
)

# No spoken line may need more than one breath. The chunk handed back is
# content, not copy, so it is kept short separately.
MAX_LINE_WORDS = 18
# How many words of the missing part Senpai may say at once.
MAX_STEM_WORDS = 6
# How many nudges a question gets before the whole answer is modelled. A short
# answer needs at least two tries; a long answer earns one more rung per point,
# capped so a stuck child is never interrogated.
MIN_NUDGES = 2
MAX_NUDGES = 4


def nudge_budget(missing: list[str]) -> int:
    """Nudges left before the model answer, from the points still missing."""
    return max(MIN_NUDGES, min(len(missing), MAX_NUDGES))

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
# Unambiguous help: first-person ("I forgot", "मुझे नहीं पता", "मला माहीत नाही")
# or a phrase that is only ever a request for help ("no idea", "skip").
_EXPLICIT_HELP = (
    "i don't know",
    "i dont know",
    "i do not know",
    "dunno",
    "i have no idea",
    "i forgot",
    "i forget",
    "i can't remember",
    "i cant remember",
    "i cannot remember",
    "i don't remember",
    "i do not remember",
    "i can't recall",
    "i cant recall",
    "i'm not sure",
    "im not sure",
    "i am not sure",
    "skip",
    "idk",
    "i'm lost",
    "im lost",
    "i am lost",
    "mujhe nahi pata",
    "mujhe nahin pata",
    "mujhe pata nahi",
    "mujhe pata nahi hai",
    "mujhe nahi malum",
    "mujhe nahin malum",
    "mujhe malum nahi",
    "mujhe yaad nahi",
    "mujhe yaad nahin",
    "mujhe yaad nahi hai",
    "mujhe yaad nahin hai",
    "mujhe kuch nahi aata",
    "mujhe kuch nahi pata",
    "mujhe nahi aata",
    "mujhe nahin aata",
    "mujhe nahi aata hai",
    "मुझे नहीं पता",
    "मुझे नहीं पता है",
    "मुझे पता नहीं",
    "मुझे पता नहीं है",
    "मुझे नही पता",
    "मुझे याद नहीं",
    "मुझे याद नहीं है",
    "मुझे नहीं मालूम",
    "मुझे मालूम नहीं",
    "मुझे नहीं आता",
    "मुझे नहीं आता है",
    "मैं भूल गया",
    "मैं भूल गई",
    "मला माहीत नाही",
    "मला माहित नाही",
    "मला माहिती नाही",
    "मला नाही माहीत",
    "मला नाही माहित",
    "मला काहीच माहीत नाही",
    "मला काहीच माहित नाही",
    "मला माहीत नाहीये",
    "मला हे माहीत नाही",
    "मला हे माहित नाही",
    "मला ठाऊक नाही",
    "मला आठवत नाही",
    "मला येत नाही",
    "मला कळत नाही",
    "मी विसरले",
    "मी विसरलं",
)

# Bare forms that are also normal third-person narration: "भुलूला पोहता येत
# नाही" (Bhulu cannot swim), "उसे तैरना नहीं आता", "she forgot". These count
# only when the whole turn is the phrase, never when it is a clause inside an
# answer; otherwise a correct story answer is mistaken for "I don't know".
_EXPLICIT_HELP_EXACT = (
    "don't know",
    "dont know",
    "no idea",
    "have no idea",
    "no clue",
    "not sure",
    "not certain",
    "forgot",
    "forget",
    "can't remember",
    "cant remember",
    "cannot remember",
    "don't remember",
    "dont remember",
    "yaad nahi",
    "yaad nahin",
    "yaad nahi hai",
    "yaad nahin hai",
    "pata nahi",
    "pata nahin",
    "pata nahi hai",
    "mujhe pata nahi",
    "nahi pata",
    "nahin pata",
    "malum nahi",
    "malum nahin",
    "maloom nahi",
    "nahi malum",
    "samajh nahi aaya",
    "kuch samajh nahi aaya",
    "kuch nahi aata",
    "kuch nahi pata",
    "bhool gaya",
    "bhul gaya",
    "bhool gayi",
    "bhul gayi",
    "nahi aata",
    "nahin aata",
    "nahi aata hai",
    "पता नहीं",
    "पता नहीं है",
    "पता नही",
    "नहीं पता",
    "नही पता",
    "नहीं पता है",
    "याद नहीं",
    "याद नहीं है",
    "याद नही",
    "मालूम नहीं",
    "नहीं मालूम",
    "भूल गया",
    "भूल गई",
    "नहीं आता",
    "नहीं आता है",
    "समझ नहीं आया",
    "कुछ समझ नहीं आया",
    "माहित नाही",
    "माहीत नाही",
    "ठाऊक नाही",
    "आठवत नाही",
    "येत नाही",
    "कळत नाही",
    "विसरलं",
    "विसरले",
    "विसरला",
    "काहीच माहित नाही",
    "माहीत नाहीये",
)

_HELP_PATTERNS = tuple(
    re.compile(rf"(?<!\w){re.escape(normalize(phrase))}(?!\w)") for phrase in _EXPLICIT_HELP
)
_EXACT_HELP = frozenset(normalize(phrase) for phrase in _EXPLICIT_HELP_EXACT)

# Discourse particles a child tacks onto a short help line ("pata nahi yaar",
# "माहित नाही हो"). They do not turn the phrase into content.
_HELP_PARTICLES = frozenset(
    {
        "yaar",
        "yar",
        "ya",
        "na",
        "re",
        "toh",
        "to",
        "ho",
        "gan",
        "g",
        "are",
        "arre",
        "अरे",
        "यार",
        "ना",
        "हो",
        "तो",
        "गं",
        "बरं",
        "बर",
        "रे",
    }
)

_COPY: dict[str, dict[str, str]] = {
    "en": {
        "greet": (
            "Hi {name}. I am {tutor}. Let's recite {chapter}. "
            "Take your time. I will help you build the answer."
        ),
        # One ask per line. Naming the missing term and then asking the
        # question that has that term as its answer reads as a contradiction
        # ("Chimta? What did he buy?"), so a cue line carries only the cue.
        "cue_only": "{cue}",
        "rung2": "What about {term}?",
        "rung3": "Say it with me: {model}.",
        "repeat": "You said that twice. {cue}",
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
        "try_again": "Let's try that again.",
        "next_question": "Next question.",
        "followup_done": "Let's move to the next question.",
        "followup_intro": "One more question: {follow_up}",
    },
    "hinglish": {
        "greet": (
            "Hi {name}. Main {tutor} hoon. Chalo {chapter} dohrate hain. "
            "Aaram se bolo, main madad karungi."
        ),
        "cue_only": "{cue}",
        "rung2": "{term}?",
        "rung3": "Mere saath kaho: {model}.",
        "repeat": "Aapne wahi do baar kaha. {cue}",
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
        "try_again": "Chalo phir se koshish karein.",
        "next_question": "Agla sawaal.",
        "followup_done": "Theek hai, agle sawaal par chalte hain.",
        "followup_intro": "Ek aur sawaal: {follow_up}",
    },
    "hi": {
        "greet": (
            "नमस्ते {name}। मैं {tutor} हूँ। चलो {chapter} दोहराते हैं। "
            "आराम से बोलो, मैं मदद करूँगी।"
        ),
        "cue_only": "{cue}",
        "rung2": "{term}?",
        "rung3": "मेरे साथ कहो: {model}।",
        "repeat": "आपने वही दो बार कहा। {cue}",
        "retell_ask": "आपके पास सभी {count} हिस्से हैं। अब पूरा जवाब अपने शब्दों में कहो।",
        "retell": "आपके पास सभी {count} हिस्से हैं। पूरा जवाब एक साथ कहो।",
        "retell_done": "इतना काफ़ी है। आगे बढ़ते हैं।",
        "advance": "आगे बढ़ते हैं। अगली बार {items} का अभ्यास करना।",
        "advance_generic": "आगे बढ़ते हैं। इसे अगली बार फिर करेंगे।",
        "too_short": "{term}?",
        "remaining": "{term}?",
        "remaining_bare": "{term}?",
        "complete": "सही है — आपने पूरा समझाया।",
        "stop": "ठीक है। यहीं रुकते हैं।",
        "try_again": "चलो फिर से कोशिश करें।",
        "next_question": "अगला सवाल।",
        "followup_done": "ठीक है, अगले सवाल पर चलते हैं।",
        "followup_intro": "एक और सवाल: {follow_up}",
    },
    "mr": {
        "greet": (
            "नमस्कार {name}. मी {tutor} आहे. चला {chapter} वाचूया. "
            "घाई नको, मी मदत करते."
        ),
        "cue_only": "{cue}",
        "rung2": "{term}?",
        "rung3": "माझ्यासोबत म्हणा: {model}.",
        "repeat": "तुम्ही तेच दोन वेळा म्हणालात. {cue}",
        "retell_ask": "तुमच्याकडे सर्व {count} भाग आहेत. आता पूर्ण उत्तर तुमच्या शब्दांत सांगा.",
        "retell": "तुमच्याकडे सर्व {count} भाग आहेत. पूर्ण उत्तर एकदम सांगा.",
        "retell_done": "इतके पुरेसे आहे. पुढे जाऊया.",
        "advance": "पुढे जाऊया. पुढच्या वेळी {items} चा सराव करा.",
        "advance_generic": "पुढे जाऊया. हे पुढच्या वेळी पुन्हा करू.",
        "too_short": "{term}?",
        "remaining": "{term}?",
        "remaining_bare": "{term}?",
        "complete": "बरोबर — तुम्ही पूर्ण समजावून सांगितले.",
        "stop": "ठीक आहे. इथे थांबूया.",
        "try_again": "चला, पुन्हा प्रयत्न करूया.",
        "next_question": "पुढचा प्रश्न.",
        "followup_done": "ठीक आहे, पुढच्या प्रश्नाकडे जाऊया.",
        "followup_intro": "अजून एक प्रश्न: {follow_up}",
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
    # Bare forms count only when that is the whole turn, up to a discourse
    # particle ("pata nahi yaar"). A clause inside a real answer ("भुलूला पोहता
    # येत नाही") must be graded as content.
    core = " ".join(
        word for word in normalized.split() if word not in _HELP_PARTICLES
    )
    if normalized in _EXACT_HELP or core in _EXACT_HELP:
        return True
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


# "Next question" is a skip, not a stop. Keep the phrase short and start it
# with the skip word so an answer that merely contains "next" is not skipped.
_NEXT_FILLERS = {
    "okay",
    "ok",
    "now",
    "please",
    "sir",
    "maam",
    "ma'am",
    "haan",
    "yes",
    "chalo",
    "chal",
    "theek",
    "thik",
}
_NEXT_MARKERS = {"next", "skip", "agla", "aage", "अगला", "आगे", "पुढे", "पुढचा", "पुढील"}
_NEXT_PHRASES = {
    ("move", "on"),
    ("can", "we", "move", "on"),
    ("i", "want", "to", "skip"),
}


def is_next_request(text: str) -> bool:
    """True when the child is asking to skip the current question."""
    words = normalize(text).split()
    if not words or len(words) > 6:
        return False
    while words and words[0] in _NEXT_FILLERS:
        words.pop(0)
    if not words:
        return False
    if words[0] in _NEXT_MARKERS:
        return True
    return tuple(words[:4]) in _NEXT_PHRASES or tuple(words[:2]) in _NEXT_PHRASES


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


def _fit_items(
    copy: dict[str, str],
    key: str,
    labels: list[str],
    index: dict,
    language: str = "en",
    **fields,
) -> str:
    """Render a template, dropping leading items until it fits one breath."""
    items = [spoken_of(index, label) for label in labels]
    while items:
        line = copy[key].format(items=natural_list(items, language), **fields)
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

    budget = nudge_budget(missing)
    first = spoken_of(index, missing[0])
    # The hint describes the first key point only. Attaching it to a different
    # missing point appends an unrelated phrase ("Next: Candles. objects that
    # give out light").
    first_label = next(iter(index), "")
    if normalize(missing[0]) != normalize(first_label):
        default_cue = ""

    # Rotate through the missing points so a longer answer gets a different
    # target on each rung, not the same clue four times.
    target_label = missing[step % len(missing)]
    target = spoken_of(index, target_label)
    cue = cue_of(
        index,
        target_label,
        default_cue if normalize(target_label) == normalize(first_label) else "",
    )

    # Help is the strongest signal: model the answer now, whatever the stage or
    # the existing step, and let the caller open the read-along. This must run
    # before the capped/retell branches so help never gets a retell ask or a
    # silent move-on instead.
    if reason == "explicit_help":
        stem = _first_words(first, MAX_STEM_WORDS)
        return CoachDecision(
            text=copy["rung3"].format(model=stem) if stem else "",
            step=budget + 1,
            reason="explicit_help",
            awaiting_echo=True,
        )

    # Retell has its own one-ask ladder. The model answer is not the retell
    # target; "say the whole thing" then "enough for this one" is.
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

    if step >= budget:
        stem = _first_words(first, MAX_STEM_WORDS)
        if not stem:
            return CoachDecision(text="", step=budget + 1, reason="capped")
        # The nudge budget is spent. Model the answer and hand over to the
        # read-along; more questions would be an interrogation.
        return CoachDecision(
            text=copy["rung3"].format(model=stem),
            step=budget + 1,
            reason="capped",
            awaiting_echo=True,
        )

    if step > 0:
        return CoachDecision(
            text=copy["rung2"].format(term=target),
            step=step + 1,
            reason=reason,
        )

    if repeated is not None:
        # Reflect the repetition without naming the word again: saying the
        # answer term and then asking its question is the contradiction this
        # ladder must never produce.
        text = (
            copy["repeat"].format(cue=cue)
            if cue
            else copy["remaining_bare"].format(term=target)
        )
        return CoachDecision(text=text, step=1, reason="repeated")

    if landed:
        # A cue line asks only the question. Naming the next point here and
        # then asking its cue is the "Chimta? What did he buy?" contradiction.
        if cue:
            return CoachDecision(
                text=copy["cue_only"].format(cue=cue), step=1, reason=reason
            )
        text = _fit_items(
            copy,
            "remaining",
            landed[-2:],
            index,
            language=language,
            term=target,
        )
        if text:
            return CoachDecision(text=text, step=1, reason=reason)

    return CoachDecision(
        text=copy["cue_only"].format(cue=cue)
        if cue
        else copy["remaining_bare"].format(term=target),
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
        items = natural_list(
            [spoken_of(index, label) for label in landed[-1:]], language
        )
        return copy["remaining"].format(items=items, term=first)
    return copy["remaining_bare"].format(term=first)


def advance_message(question: Any, *, missing: list[str], language: str = "en") -> str:
    copy = copy_for(language)
    index = _chunk_index(question)
    return (
        _fit_items(copy, "advance", missing[:2], index, language=language)
        or copy["advance_generic"]
    )


def complete_message(language: str = "en") -> str:
    return copy_for(language)["complete"]


def copy_violations(text: str) -> list[str]:
    """Banned phrases found in a line. Used by tests, not at runtime."""
    lowered = (text or "").lower()
    return [phrase for phrase in BANNED_PHRASES if phrase in lowered]


__all__ = [
    "BANNED_PHRASES",
    "MAX_LINE_WORDS",
    "CoachDecision",
    "advance_message",
    "complete_message",
    "copy_for",
    "copy_violations",
    "cue_of",
    "decide",
    "find_repetition",
    "is_explicit_help",
    "is_next_request",
    "is_stop_request",
    "is_too_short",
    "nudge_budget",
    "remaining_message",
    "silence_may_advance",
    "spoken_of",
    "too_short_message",
]
