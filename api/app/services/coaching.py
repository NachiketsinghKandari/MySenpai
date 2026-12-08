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

from .question_content import (
    chunk_index,
    model_answer,
    prompt_text,
    spoken_of,
)
from .recast import build_recast, finish_line
from .text import (
    STOPWORDS,
    content_words,
    normalize,
    same_word,
)

# No spoken line may need more than one breath. The chunk handed back is
# content, not copy, so it is kept short separately.
MAX_LINE_WORDS = 18
# How many nudges a question gets before the next point is modelled. A short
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
        "model_chunk": "{model}",
        "needs_practice": "Let's keep this point for practice. Next question.",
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
        "model_chunk": "{model}",
        "needs_practice": "Ise abhyas ke liye rakh lete hain. Agla sawaal.",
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
        "model_chunk": "{model}",
        "needs_practice": "इसे अभ्यास के लिए रख लेते हैं। अगला सवाल।",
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
        "model_chunk": "{model}",
        "needs_practice": "हे सरावासाठी ठेवूया. पुढचा प्रश्न.",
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
    `chunk` is the point the line is about, when it models or corrects one.
    """

    text: str
    step: int
    reason: str
    awaiting_echo: bool = False
    advance: bool = False
    complete: bool = False
    chunk: str = ""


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


def copy_for(language: str) -> dict[str, str]:
    return _COPY.get((language or "en").strip().lower(), _COPY["en"])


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
    attempts: int = 0,
    heard: str = "",
) -> CoachDecision:
    """Pick the next spoken line for a stalled turn.

    A cue question ("What colour is it inside the leaf?") was a second
    question wrapped around one word; a child who is already unsure does not
    need to answer a new question to get the word. The one exception is a
    wholly silent first pause: there is no deviation to correct yet, so the
    tutor repeats the question it already asked.

    When the child is reciting the model answer, the turn carries the answer's
    own words instead of a point phrase: the line continues after the child's
    last word, or starts again from the answer's opening when they began in the
    middle. Otherwise the turn says the next missing point's words.

    `step` is how many coaching turns this question has already had. One rung
    per stalled turn; the ladder is capped so a stuck child is never
    interrogated.
    """
    index = chunk_index(question)
    step = max(0, int(step))

    if not missing:
        return CoachDecision(text="", step=step, reason="complete")

    if reason == "silence" and attempts <= 0 and not landed:
        # Nothing has been said yet. A one-word answer here would be a guess,
        # not a correction, so repeat the question instead of leaking a point.
        return CoachDecision(
            text=prompt_text(question, language),
            step=step,
            reason="silence",
        )

    budget = nudge_budget(missing)
    first = spoken_of(index, missing[0])

    # Rotate through the missing points so a longer answer gets a different
    # target on each rung, not the same point four times.
    target_label = missing[step % len(missing)]
    target = spoken_of(index, target_label)

    # Help is the strongest signal: say the exact point. The child repeats it,
    # not the whole answer; the rest is already tracked.
    if reason == "explicit_help":
        return CoachDecision(
            text=first,
            step=budget + 1,
            reason="explicit_help",
            chunk=missing[0],
        )

    # The child is reciting the model answer, from its opening or from a
    # later part of it. Carry their sentence, or take them back to the top
    # when they started in the middle, instead of naming a point phrase. A
    # turn the child repeated is handled by the ladder: saying the same
    # continuation again would be dropped as a duplicate line.
    line = expected_continuation(question, heard, language=language) if repeated is None else ""
    if line:
        return CoachDecision(
            text=line,
            step=max(1, step + 1),
            reason=reason,
        )

    if step >= budget:
        # The nudge budget is spent. Say the point and wait for the child to
        # repeat it, then continue from the next point.
        return CoachDecision(
            text=first,
            step=budget + 1,
            reason="capped",
            chunk=missing[0],
        )

    return CoachDecision(
        text=target,
        step=max(1, step + 1) if step > 0 or repeated is not None or landed else 1,
        reason="repeated" if repeated is not None else reason,
    )


# How many words of the model answer to hand back after the child's own words.
# Four is roughly one breath and enough to restart a stalled sentence.
CONTINUATION_WORDS = 4


@dataclass(frozen=True, slots=True)
class ContinuationSpan:
    """Where the continuation sits in the model answer's token list.

    ``start`` is the echoed word and ``end`` is exclusive. The indices address
    the same whitespace tokens as the stored clip's word marks, so the caller
    can slice the preloaded audio instead of synthesizing the text again.
    """

    start: int
    end: int
    text: str


def _answer_position(expected: list[str], heard: str) -> int:
    """Where in the model answer the child is, or ``-1`` when they are off it.

    Only content words count as evidence. A filler the child adds ("is, like,
    the") is their own glue, not a deviation, so it is skipped instead of
    breaking the match; glue on the answer's side ("in which") may be left
    unsaid.

    The return value is a position in ``expected``, not in ``heard``. The two
    differ as soon as the child skips a word ("green plants use sunlight" for
    "…in which green plants use sunlight"), and slicing the answer with the
    heard index used to hand back the wrong words.

    ``0`` means the child is quoting a later part of the answer without its
    opening. The tutor then starts again from the top; "Plants use sunlight"
    is a point, not the answer, and the child needs "Photosynthesis is the
    process in…" before the point makes sense. ``-1`` means the words are not
    in the answer at all, so the point ladder owns the turn.
    """
    spoken = content_words(heard)
    first = next((index for index, token in enumerate(expected) if token not in STOPWORDS), -1)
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
    next_words: int = CONTINUATION_WORDS,
) -> ContinuationSpan | None:
    """The model answer from the child's last word onward, one breath long.

    A short answer is usually a prefix, not a separate idea. The child who says
    "Photosynthesis is the process" hears "Process in which green plants." The
    last word is echoed so the line joins their sentence instead of starting
    cold mid-clause; the next few words are the answer's own, so the child can
    finish it.

    The child's words are matched on content only, so an inserted filler ("is,
    like, the") or an unsaid word of glue ("in which") does not break the
    match and restart the explanation from a point phrase. The run keeps the
    authored surface, so a comma the answer carries stays spoken.

    The span indices address the same whitespace tokens the stored clip's word
    marks use, so the caller can play ``marks[start].start_ms`` to
    ``marks[end-1].end_ms`` instead of paying to synthesize the line again.
    ``model_answer`` is the source, not ``expected_answer``: an uploaded
    chapter with no written answer still has a compiled clip of its points.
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
    # Echo the child's last word, then give the next few of the answer.
    end = min(len(expected), start + 1 + max(1, int(next_words)))
    # Do not stop the model on "and" or "in"; carry the phrase to the next
    # content word so the child hears a usable run.
    while end < len(expected) and expected[end - 1] in STOPWORDS:
        end += 1
    return ContinuationSpan(
        start=start,
        end=end,
        text=finish_line(" ".join(surface[start:end]), language),
    )


def expected_continuation(
    question: Any,
    heard: str,
    *,
    language: str = "en",
    next_words: int = CONTINUATION_WORDS,
) -> str:
    """The continuation line, or ``""`` when there is nothing to continue."""
    span = continuation_span(
        question,
        heard,
        language=language,
        next_words=next_words,
    )
    return span.text if span else ""


def too_short_message(
    question: Any,
    *,
    missing: list[str],
    language: str = "en",
    heard: str = "",
) -> str:
    line = expected_continuation(question, heard, language=language)
    if line:
        return line
    index = chunk_index(question)
    label = missing[0] if missing else ""
    if not label:
        return ""
    # The child has spoken, even if only a fragment. Give the point's words,
    # not a new cue question.
    return spoken_of(index, label)


def remaining_message(
    question: Any,
    *,
    landed: list[str],
    missing: list[str],
    language: str = "en",
    attempts: int = 0,
    heard: str = "",
) -> str:
    """One short line naming only what the child has left to say.

    This is what a mid-answer pause gets. It never restarts the explanation, never
    repeats a line the tutor already used, and carries no wrapper: the point's
    words are the correction. Before the child has said anything there is no
    deviation yet, so the question is repeated instead of a cue question.
    """
    if not missing:
        return ""
    line = expected_continuation(question, heard, language=language)
    if line:
        return line
    index = chunk_index(question)
    if landed or attempts > 0:
        return spoken_of(index, missing[0])
    return prompt_text(question, language)


# Copy that never takes a value. One clip per language, shared by every chapter.
FIXED_COPY_KEYS = (
    "needs_practice",
    "complete",
    "stop",
    "try_again",
    "next_question",
    "followup_done",
)


def fixed_lines(language: str = "en") -> list[str]:
    copy = copy_for(language)
    return [copy[key] for key in FIXED_COPY_KEYS if copy[key].strip()]


def spoken_chunk_lines(question: Any, language: str = "en") -> list[str]:
    """Every point's own words: the only line a correction can need.

    The ladder, the short-answer line and the model line all speak the point
    itself. Cues are not corrections and are no longer compiled; a silent
    first pause repeats the question prompt instead.
    """
    index = chunk_index(question)
    lines: list[str] = []
    for label in index:
        term = spoken_of(index, label)
        if term:
            lines.append(term)
    return [line for line in lines if line.strip()]


def advance_message(question: Any, *, missing: list[str], language: str = "en") -> str:
    # The model answer has already been shown and repeated. A list of missed
    # points here is another carrier sentence; one move is enough.
    return copy_for(language)["next_question"]


def recast_chunk_message(
    question: Any,
    label: str,
    heard: str,
    language: str = "en",
    *,
    extend: int = 0,
) -> str:
    """Correct one point by echoing the child, then giving the next words.

    The first correction overlaps two or three words the child already said.
    A retry lengthens the nudge; if the point is too short for that to change
    the line, it says the full point, and only if that is also identical does
    it fall back to the explicit model line. This keeps a repeated wrong answer
    from being answered with silence by the repeated-line guard.
    """
    index = chunk_index(question)
    model = spoken_of(index, label)
    if not model:
        return ""
    extend = max(0, int(extend))

    recast = build_recast(
        model,
        heard,
        language=language,
    )
    base = recast.text if recast else ""
    full = finish_line(model, language)
    first = base or full

    if extend == 0:
        return first

    if base:
        longer = build_recast(
            model,
            heard,
            language=language,
            extend=extend,
        )
        candidate = longer.text if longer else ""
        if candidate and normalize(candidate) != normalize(first):
            return candidate

    if full and normalize(full) != normalize(first):
        return full
    return model_chunk_message(question, label, language)


def model_chunk_message(question: Any, label: str, language: str = "en") -> str:
    copy = copy_for(language)
    model = spoken_of(chunk_index(question), label)
    return copy["model_chunk"].format(model=model) if model else ""


def needs_practice_message(language: str = "en") -> str:
    return copy_for(language)["needs_practice"]


def copy_violations(text: str) -> list[str]:
    """Banned phrases found in a line. Used by tests, not at runtime."""
    lowered = (text or "").lower()
    return [phrase for phrase in BANNED_PHRASES if phrase in lowered]


__all__ = [
    "BANNED_PHRASES",
    "MAX_LINE_WORDS",
    "CoachDecision",
    "ContinuationSpan",
    "advance_message",
    "continuation_span",
    "copy_for",
    "copy_violations",
    "decide",
    "expected_continuation",
    "find_repetition",
    "fixed_lines",
    "is_explicit_help",
    "is_next_request",
    "is_stop_request",
    "is_too_short",
    "model_chunk_message",
    "needs_practice_message",
    "nudge_budget",
    "recast_chunk_message",
    "remaining_message",
    "silence_may_advance",
    "spoken_chunk_lines",
    "spoken_of",
    "too_short_message",
]
