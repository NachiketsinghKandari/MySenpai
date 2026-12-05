from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..models import Question
from .coaching import (
    copy_for,
    decide,
    find_repetition,
    is_explicit_help,
    is_too_short,
    too_short_message,
)
from .text import STOPWORDS, content_words, count_words, natural_list, normalize

# A whole answer said in one fluent turn is closed, not sent back for a retell.
# Asking a child who just explained everything to "say it again" is what made a
# correct answer feel unheard.
FLUENT_ANSWER_WORDS = 8

# A near-exact recital of the written answer is accepted even when one chunk's
# wording differs. This is the LLM-free guarantee for "the exact answer": the
# child should never be asked again for a point they just read back verbatim.
EXPECTED_RECALL = 0.85

# Words that turn a trap phrase into its opposite. Kept explicit even though a
# negator is also a content word, so the guard survives a future STOPWORDS edit.
_NEGATORS = {"not", "no", "never", "without"}

__all__ = [
    "DialogueResult",
    "answer_matches_expected",
    "build_summary",
    "chunk_labels",
    "evaluate_answer",
    "find_trap",
    "hint_text",
    "is_question_covered",
    "matched_labels",
    "natural_list",
    "normalize",
    "phrase_present",
    "question_text",
    "silence_message",
    "spoken_points",
]


def phrase_present(text: str, phrase: str) -> bool:
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)
    if not normalized_phrase:
        return False
    if normalized_phrase in normalized_text:
        return True
    phrase_tokens = [token for token in normalized_phrase.split() if token not in STOPWORDS]
    if len(phrase_tokens) < 2:
        return False
    text_tokens = set(normalized_text.split())
    hits = sum(1 for token in phrase_tokens if token in text_tokens)
    return hits / len(phrase_tokens) >= 0.75


def matched_labels(chunks: list[dict], text: str) -> list[str]:
    labels: list[str] = []
    for chunk in chunks:
        label = str(chunk.get("label", "")).strip()
        accepts = [str(item) for item in chunk.get("accepts", [])]
        if label and any(phrase_present(text, phrase) for phrase in [label, *accepts]):
            labels.append(label)
    return labels


def find_trap(traps: list[dict], text: str) -> dict | None:
    for trap in traps:
        # The seed often states the claim more naturally than its short
        # `accepts` aliases do ("Chlorophyll is the plant's food" vs
        # "chlorophyll is food"), so the wrong claim itself is a candidate too.
        phrases = [
            str(trap.get("wrong_claim", "")),
            *[str(item) for item in trap.get("accepts", [])],
        ]
        if any(
            _trap_phrase_present(text, phrase)
            for phrase in phrases
            if phrase.strip()
        ):
            return trap
    return None


def _trap_phrase_present(text: str, phrase: str) -> bool:
    """A misconception must be stated, not merely share words with the answer.

    The 75% overlap used for key points is too loose for traps. On the Hindi
    chimta question, a correct "हामिद ने चिमटा खरीदा" shares "हामिद", "ने" and
    "खरीदा" with the wrong "हामिद ने खिलौना खरीदा" and was corrected as if the
    child had said "toy".

    A bag-of-words check is still too loose for short traps: "chlorophyll is
    food" has only two content words, so a correct answer containing
    "chlorophyll" and "food" anywhere triggered it. Keep the phrase's words in
    order, allow only stopwords between them, and treat a negation as a
    different claim. So "chlorophyll is not food" is not the misconception.
    """
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)
    if not normalized_phrase:
        return False
    if normalized_phrase in normalized_text:
        return True
    phrase_tokens = [
        token for token in normalized_phrase.split() if token not in STOPWORDS
    ]
    if len(phrase_tokens) < 2:
        return False
    text_tokens = normalized_text.split()
    previous = -1
    for token in phrase_tokens:
        try:
            index = text_tokens.index(token, previous + 1)
        except ValueError:
            return False
        gap = text_tokens[previous + 1 : index]
        if previous >= 0 and any(word not in STOPWORDS for word in gap):
            return False
        if _NEGATORS.intersection(gap):
            return False
        previous = index
    return True


def question_text(question: Question, language: str = "en") -> str:
    if language == "hi" and question.prompt_hi:
        return question.prompt_hi
    if language == "hinglish" and question.prompt_hinglish:
        return question.prompt_hinglish
    if language == "mr" and question.prompt_mr:
        return question.prompt_mr
    return question.prompt


def hint_text(question: Question, language: str = "en") -> str:
    if language == "hi" and question.hint_hi:
        return question.hint_hi
    if language == "hinglish" and question.hint_hinglish:
        return question.hint_hinglish
    if language == "mr" and question.hint_mr:
        return question.hint_mr
    return question.hint


def chunk_labels(question: Question) -> list[str]:
    return [str(chunk.get("label", "")).strip() for chunk in question.recall_chunks]


@dataclass(slots=True)
class DialogueResult:
    assistant_text: str
    stage: str
    landed: list[str]
    missing: list[str]
    complete: bool
    trap: dict | None = None
    # True when the question is finished even if points are still missing: the
    # child heard the model answer and the echo did not cover everything.
    advance: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


def _merge_labels(labels: list[str], *groups: list[str]) -> list[str]:
    present = {label for group in groups for label in group}
    return [label for label in labels if label in present]


def spoken_points(question: Any) -> list[str]:
    """The child-facing key points, in the order the tutor says them."""
    points: list[str] = []
    for chunk in question.recall_chunks or []:
        spoken = str(chunk.get("spoken") or chunk.get("label") or "").strip()
        if spoken and spoken not in points:
            points.append(spoken)
    return points


def answer_matches_expected(text: str, expected: str) -> bool:
    """True when the answer contains almost every content word of the key.

    Order-free and synonym-free on purpose: this is the deterministic backstop
    for a child who recites the written answer. Paraphrases are the semantic
    grader's job, not this one's.
    """
    expected_words = set(content_words(expected))
    if len(expected_words) < 4:
        return False
    answer_words = set(content_words(text))
    if len(answer_words) < 3:
        return False
    hits = len(expected_words & answer_words)
    return hits / len(expected_words) >= EXPECTED_RECALL


def _covered_labels(
    question: Question,
    text: str,
    semantic_landed: list[str] | None,
) -> list[str]:
    """Key points covered by the words, plus the model's meaning check.

    The two are unioned on purpose: the deterministic matcher is fast and keeps
    working when the model is unavailable, and the semantic pass catches the
    same idea said in different words. Neither can add a label that is not in
    the question's own chunk list.
    """
    labels = chunk_labels(question)
    if answer_matches_expected(text, getattr(question, "expected_answer", "")):
        return labels
    hits = set(matched_labels(question.recall_chunks, text))
    for label in semantic_landed or []:
        hits.add(label)
    return [label for label in labels if label in hits]


def _close_question(
    question: Question,
    merged: list[str],
    attempts: int,
    language: str,
) -> DialogueResult:
    copy = copy_for(language)
    completed = copy["complete"]
    if question.follow_up:
        return DialogueResult(
            assistant_text=(
                f"{completed} "
                f"{copy['followup_intro'].format(follow_up=question.follow_up)}"
            ),
            stage="followup",
            landed=merged,
            missing=[],
            complete=False,
            meta={
                "attempts": attempts,
                "coach_step": 0,
                "reveal": True,
                "follow_up": question.follow_up,
            },
        )
    return DialogueResult(
        assistant_text=completed,
        stage="complete",
        landed=merged,
        missing=[],
        complete=True,
        meta={"attempts": attempts, "coach_step": 0, "reveal": True},
    )


def evaluate_answer(
    question: Question,
    text: str,
    *,
    landed: list[str],
    stage: str,
    attempts: int,
    coach_step: int = 0,
    previous_text: str = "",
    awaiting_echo: bool = False,
    language: str = "en",
    semantic_landed: list[str] | None = None,
) -> DialogueResult:
    labels = chunk_labels(question)
    copy = copy_for(language)

    if stage == "followup":
        # A follow-up has no modelled answer to read back, so any answer closes
        # it. Say so in the chapter's language: a Marathi child must not hear
        # "good thought" in English.
        return DialogueResult(
            assistant_text=copy["followup_done"],
            stage="complete",
            landed=landed,
            missing=[],
            complete=True,
            meta={"attempts": attempts, "coach_step": 0},
        )

    attempts += 1

    if is_explicit_help(text):
        # "I don't know" is never a reason to ask the same question again. In
        # every stage — first try, retell, or mid-echo — model the whole answer
        # and hand over to the read-along. The caller starts the readback when
        # `awaiting_echo` is set and there is a written answer; the model line
        # is the fallback for questions that have none.
        missing = [label for label in labels if label not in landed]
        decision = decide(
            question,
            landed=list(landed),
            missing=missing,
            stage=stage,
            step=3,
            language=language,
            default_cue=hint_text(question, language),
            reason="explicit_help",
        )
        return DialogueResult(
            assistant_text=decision.text,
            stage=stage,
            landed=list(landed),
            missing=missing,
            complete=False,
            meta={
                "attempts": attempts,
                "coach_step": 3,
                "coach_reason": "explicit_help",
                "awaiting_echo": True,
            },
        )

    # A wrong claim is still worth correcting, but only after help has been
    # ruled out: "I don't know, maybe food from soil" should model the answer,
    # not bounce the child into a correction loop with no read-along.
    trap = find_trap(question.traps or [], text)
    if trap:
        correction = str(trap.get("correction", "")).strip()
        return DialogueResult(
            assistant_text=(
                f"{correction} {copy['try_again']}" if correction else copy["try_again"]
            ),
            stage="collect" if stage != "retell" else "retell",
            landed=landed,
            missing=[label for label in labels if label not in landed],
            complete=False,
            trap=trap,
            meta={"attempts": attempts, "coach_step": coach_step},
        )

    # The child heard the model answer and was asked to say it back. Whatever
    # comes next closes the question: recitation pedagogy, not a loop.
    if awaiting_echo:
        merged = _merge_labels(
            labels, landed, _covered_labels(question, text, semantic_landed)
        )
        gap = [label for label in labels if label not in merged]
        if gap:
            return DialogueResult(
                assistant_text=decide(
                    question,
                    landed=merged,
                    missing=gap,
                    stage="echo",
                    step=3,
                    language=language,
                ).text,
                stage="complete",
                landed=merged,
                missing=gap,
                complete=False,
                advance=True,
                meta={"attempts": attempts, "coach_step": 0, "coach_reason": "echo_capped"},
            )
        return DialogueResult(
            assistant_text=copy_for(language)["complete"],
            stage="complete",
            landed=merged,
            missing=[],
            complete=True,
            advance=True,
            meta={"attempts": attempts, "coach_step": 0, "reveal": True},
        )

    # The independent run-through. It has to contain the points on its own,
    # otherwise it is another attempt, not a retell.
    if stage == "retell":
        hits = _covered_labels(question, text, semantic_landed)
        gap = [label for label in labels if label not in hits]
        if not gap:
            return _close_question(question, _merge_labels(labels, landed), attempts, language)
        decision = decide(
            question,
            landed=list(landed),
            missing=gap,
            stage="retell",
            step=coach_step,
            language=language,
            default_cue=hint_text(question, language),
            reason="retell",
        )
        return DialogueResult(
            assistant_text=decision.text,
            stage="retell",
            landed=list(landed),
            missing=[label for label in labels if label not in landed],
            complete=decision.complete,
            advance=decision.advance,
            meta={
                "attempts": attempts,
                "coach_step": decision.step,
                "coach_reason": decision.reason,
            },
        )

    newly = [
        label
        for label in _covered_labels(question, text, semantic_landed)
        if label not in landed
    ]
    merged = _merge_labels(labels, landed, newly)
    missing = [label for label in labels if label not in merged]

    if not missing:
        # A whole answer in one fluent turn is closed, not sent back for a
        # retell. When the points were built up across turns, the independent
        # run-through is still the useful next step.
        #
        # Word count is a proxy for "said the whole thing", and it fails on
        # short answers: the Marathi model answer is five words. If the child
        # recited the written answer, that is the whole thing by definition,
        # so close on the exact recital before consulting the word count.
        exact_recital = answer_matches_expected(
            text, getattr(question, "expected_answer", "")
        )
        if exact_recital or (
            count_words(text) >= FLUENT_ANSWER_WORDS
            and (not labels or len(newly) == len(labels))
        ):
            return _close_question(question, merged, attempts, language)
        return DialogueResult(
            assistant_text=copy_for(language)["retell_ask"].format(count=len(labels)),
            stage="retell",
            landed=merged,
            missing=[],
            complete=False,
            meta={"attempts": attempts, "coach_step": 0},
        )

    # A cough, a single word, or a fragment is not a stall. Answer gently and
    # leave the ladder where it was.
    if not newly and is_too_short(text):
        return DialogueResult(
            assistant_text=too_short_message(question, missing=missing, language=language),
            stage="collect",
            landed=merged,
            missing=missing,
            complete=False,
            meta={"attempts": attempts, "coach_step": coach_step},
        )

    repeated = None if newly else find_repetition(text, previous_text)
    # A new point resets the ladder: the child is making progress, not stuck.
    effective_step = 0 if newly else coach_step
    decision = decide(
        question,
        landed=merged,
        missing=missing,
        stage="collect",
        step=effective_step,
        repeated=repeated,
        language=language,
        default_cue=hint_text(question, language),
        reason="stalled",
    )
    return DialogueResult(
        assistant_text=decision.text,
        stage="collect",
        landed=merged,
        missing=missing,
        complete=decision.complete,
        advance=decision.advance,
        meta={
            "attempts": attempts,
            "coach_step": decision.step,
            "coach_reason": decision.reason,
            "awaiting_echo": decision.awaiting_echo,
        },
    )


def silence_message(
    question: Question,
    *,
    landed: list[str],
    stage: str,
    step: int = 0,
    language: str = "en",
) -> str:
    """What Senpai says when the child has said nothing at all."""
    labels = chunk_labels(question)
    missing = [label for label in labels if label not in landed]
    if not missing:
        return copy_for(language)["retell_ask"].format(count=len(labels))
    return decide(
        question,
        landed=landed,
        missing=missing,
        stage=stage,
        step=step,
        language=language,
        default_cue=hint_text(question, language),
        reason="silence",
    ).text


def is_question_covered(
    question: Question,
    *,
    landed: list[str],
    missing: list[str],
    complete: bool,
) -> bool:
    """True when the child explained every key idea, even before the retell."""
    return bool(complete) or (
        bool(landed) and not missing and len(landed) == len(question.recall_chunks)
    )


def build_summary(
    questions: list[Question],
    progress_by_question: dict[str, dict],
) -> dict:
    per_question: list[dict] = []
    strengths: list[str] = []
    grow: list[str] = []
    completed = 0

    for question in questions:
        progress = progress_by_question.get(question.id, {})
        landed = list(progress.get("landed", []))
        missing = list(progress.get("missing", []))
        # A question is "covered" when every key idea landed, even if the child
        # ended before the independent retell. This keeps the summary encouraging
        # and accurate about what they actually explained.
        covered = is_question_covered(
            question,
            landed=landed,
            missing=missing,
            complete=bool(progress.get("complete")),
        )
        if covered:
            completed += 1
        for label in landed:
            if label not in strengths:
                strengths.append(label)
        for label in missing:
            if label not in grow:
                grow.append(label)
        per_question.append(
            {
                "question_id": question.id,
                "prompt": question.prompt,
                "landed": landed,
                "missing": missing,
                "complete": covered,
                "follow_up": question.follow_up,
            }
        )

    if completed == len(questions):
        headline = "You recited the whole chapter."
    elif completed > 0:
        headline = "You built a strong start."
    else:
        headline = "You made a start — that counts."

    if grow:
        # Name the point the way Senpai says it, not the internal label.
        spoken = grow[0]
        for question in questions:
            for chunk in question.recall_chunks:
                if str(chunk.get("label", "")).strip() == grow[0]:
                    spoken = str(chunk.get("spoken") or grow[0])
                    break
        next_step = f"Practise this point first: {spoken}."
    else:
        next_step = "Try one more round and explain each answer without a hint."

    return {
        "headline": headline,
        "completed_questions": completed,
        "total_questions": len(questions),
        "strengths": strengths,
        "grow": grow,
        "next_step": next_step,
        "questions": per_question,
    }
