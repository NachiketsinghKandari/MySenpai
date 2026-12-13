"""Stall coaching: what Senpai says when the child stops part-way.

Help is deliberately small and capped: an on-track child gets the next few
words as a continuation, an off-track child gets the prompt once and then
the opening words of the answer, and a spent budget models the full answer
for practice. Bare point labels are corrections, never ordinary help.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from app.tutor.text_utils import (
    STOPWORDS,
    content_words,
    count_words,
    normalize,
    split_sentences,
)

from ..language import copy_for
from .continuation import (
    ContinuationSpan,
    continuation_span,
    expected_continuation,
)
from .mastery import ASSISTANCE_BUDGET
from .question_content import (
    chunk_index,
    model_answer,
    prompt_text,
    spoken_of,
)
from .recast import build_recast, finish_line

# No spoken line may need more than one breath. The chunk handed back is
# content, not copy, so it is kept short separately.
MAX_LINE_WORDS = 18


def nudge_budget(missing: list[str] | None = None) -> int:
    """Shared assistance budget per question (kept for existing callers)."""
    return ASSISTANCE_BUDGET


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
    core = " ".join(word for word in normalized.split() if word not in _HELP_PARTICLES)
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


def doubt_line(
    question: Any,
    term: str,
    *,
    fallback_label: str = "",
    language: str = "en",
) -> str:
    """One authored sentence answering a doubt, from the model answer only.

    The sentence carrying the asked term wins; then the sentence carrying a
    chunk the term names; then the pending point's sentence. Never generic
    world knowledge: corrections cite the chapter, not the model.
    """
    answer = model_answer(question)
    if term:
        term_words = set(content_words(term))
        if term_words and answer:
            best, best_score = "", 0
            for sentence in split_sentences(answer):
                score = len(term_words & set(content_words(sentence)))
                if score > best_score:
                    best, best_score = sentence, score
            if best:
                return best
        index = chunk_index(question)
        for label in index:
            if term_words & set(content_words(spoken_of(index, label))):
                return model_sentence_for(question, label, language)
    if fallback_label:
        return model_sentence_for(question, fallback_label, language)
    sentences = split_sentences(answer)
    return sentences[0] if sentences else ""


def silence_may_advance(attempts: int) -> bool:
    """Silence alone never closes a question.

    Advancing after the model answer is right when the child has tried and is
    stuck. With no attempt at all they may have walked away, so the question is
    held open rather than walking them through the whole chapter unattended.
    """
    return attempts > 0


def find_repetition(text: str, previous_text: str = "") -> str | None:
    """The repeated term, ``"that"`` for a structural repeat, or None."""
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


def model_sentence_for(question: Any, label: str, language: str = "en") -> str:
    """The model-answer sentence that carries one point.

    A point label is not a spoken line ("gas exchange", "carbon dioxide going
    in"). Pick the authored sentence that contains it; fall back to the whole
    answer when no sentence matches.
    """
    answer = model_answer(question)
    if not answer:
        return ""
    spoken = spoken_of(chunk_index(question), label)
    terms = set(content_words(spoken))
    if not terms:
        return answer
    sentences = split_sentences(answer)
    if not sentences:
        return answer
    score, best = max(
        ((len(terms & set(content_words(sentence))), sentence) for sentence in sentences),
        key=lambda item: item[0],
    )
    return best if score else answer


def _terminal_decision(
    question: Any,
    index: dict[str, dict],
    missing: list[str],
    step: int,
    reason: str,
    *,
    chunk: str = "",
) -> CoachDecision:
    """Terminal practice: the full answer, closing the question (no assist spent)."""
    return CoachDecision(
        text=model_answer(question) or spoken_of(index, missing[0]),
        step=step,
        reason=reason,
        advance=True,
        chunk=chunk,
    )


def _answer_start_line(question: Any, language: str = "en") -> str:
    """Opening words of the model answer, as a launch hint.

    Surface slice up to (and including) the 2nd content token, or the 3rd
    when the answer has more than 4 content tokens. No terminal punctuation
    is added, so the line stays a continuation-style slice. Empty when the
    question has no model answer or no content tokens.
    """
    tokens = model_answer(question).split()
    if not tokens:
        return ""
    content_indexes = [
        index for index, token in enumerate(tokens) if content_words(token)
    ]
    if not content_indexes:
        return ""
    target = 3 if len(content_indexes) > 4 else 2
    end = content_indexes[min(target, len(content_indexes)) - 1] + 1
    return " ".join(tokens[:end])


def _stall_line(question: Any, language: str, step: int) -> str:
    """Off-track stall ladder: prompt once, launch hint at step 1, prompt again."""
    if step == 1:
        return _answer_start_line(question, language) or prompt_text(question, language)
    return prompt_text(question, language)


def super_wrong_line(question, heard, *, previous_text="", language="en", comparison=False) -> str:
    """Verdict + answer opening for a second wholly-wrong turn, or ""."""
    if comparison or len(content_words(heard)) < 2:
        return ""
    if is_next_request(heard) or find_repetition(heard, previous_text) is not None:
        return ""
    if continuation_span(question, heard, language=language) is not None:
        return ""
    verdict = copy_for(language).get("not_right_answer", "").strip()
    opening = _answer_start_line(question, language)
    if not verdict or not opening:
        return ""
    line = f"{verdict} {opening}"
    return line if count_words(line) <= MAX_LINE_WORDS else ""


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
    comparison: bool = False,
) -> CoachDecision:
    """Pick the next spoken line for a stalled turn.

    Cap is checked before any continuation. On-track stalls (pause or graded)
    continue the child's own answer; off-track stalls repeat the prompt once,
    then give the opening words of the answer at step 1, then the prompt again.
    ``step`` is the assistance count already spent and is never reset
    by landed points; an ordinary assist returned here costs one more.
    """
    index = chunk_index(question)
    step = max(0, int(step))
    if not missing:
        return CoachDecision(text="", step=step, reason="complete")
    if reason == "explicit_help":
        return _terminal_decision(question, index, missing, step, "explicit_help", chunk=missing[0])
    if step >= ASSISTANCE_BUDGET:
        return _terminal_decision(question, index, missing, step, "capped")
    if repeated is None and heard and not comparison:
        line = expected_continuation(question, heard, language=language)
        if line:
            return CoachDecision(text=line, step=step + 1, reason=reason)
    text = _stall_line(question, language, step)
    return CoachDecision(
        text=text,
        step=step + 1,
        reason="repeated" if repeated is not None else reason,
    )


# Copy that never takes a value. One clip per language, shared by every chapter.
FIXED_COPY_KEYS = (
    "needs_practice",
    "complete",
    "stop",
    "try_again",
    "next_question",
    "pinned",
    "not_right_answer",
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

    A retry lengthens the nudge, then falls back to the full point so the
    repeated-line guard never answers with silence.
    """
    index = chunk_index(question)
    model = spoken_of(index, label)
    if not model:
        return ""
    # Indic short points have no safe partial echo: the recast can start on a
    # postposition ("लिए त्याग"). The child hears the whole point instead.
    if language in {"hi", "mr"} and len(model.split()) <= 6:
        return finish_line(model, language)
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
    "doubt_line",
    "is_explicit_help",
    "is_next_request",
    "is_stop_request",
    "is_too_short",
    "model_chunk_message",
    "model_sentence_for",
    "needs_practice_message",
    "nudge_budget",
    "recast_chunk_message",
    "silence_may_advance",
    "spoken_chunk_lines",
    "spoken_of",
    "super_wrong_line",
]
