from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from ..models import Question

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


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = text.replace("co 2", "co2").replace("o 2", "o2")
    text = re.sub(r"[^\w\s]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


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
        accepts = [str(item) for item in trap.get("accepts", [])]
        if any(phrase_present(text, phrase) for phrase in accepts):
            return trap
    return None


def question_text(question: Question, language: str = "en") -> str:
    if language == "hi" and question.prompt_hi:
        return question.prompt_hi
    if language == "hinglish" and question.prompt_hinglish:
        return question.prompt_hinglish
    return question.prompt


def hint_text(question: Question, language: str = "en") -> str:
    if language == "hi" and question.hint_hi:
        return question.hint_hi
    if language == "hinglish" and question.hint_hinglish:
        return question.hint_hinglish
    return question.hint


def natural_list(items: list[str]) -> str:
    clean = [item.strip() for item in items if item and item.strip()]
    if not clean:
        return ""
    if len(clean) == 1:
        return clean[0]
    if len(clean) == 2:
        return f"{clean[0]} and {clean[1]}"
    return f"{', '.join(clean[:-1])}, and {clean[-1]}"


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
    meta: dict[str, Any] = field(default_factory=dict)


def evaluate_answer(
    question: Question,
    text: str,
    *,
    landed: list[str],
    stage: str,
    attempts: int,
) -> DialogueResult:
    labels = chunk_labels(question)
    missing = [label for label in labels if label not in landed]
    trap = find_trap(question.traps or [], text)

    if trap:
        correction = str(trap.get("correction", "")).strip()
        return DialogueResult(
            assistant_text=(
                f"{correction} Let's try that again. {hint_text(question)}"
                if correction
                else f"Let's try that again. {hint_text(question)}"
            ),
            stage="collect" if stage != "retell" else "retell",
            landed=landed,
            missing=missing,
            complete=False,
            trap=trap,
        )

    if stage == "followup":
        text_out = "Thank you — that is a good thought. Let's move to the next question."
        return DialogueResult(
            assistant_text=text_out,
            stage="complete",
            landed=landed,
            missing=[],
            complete=True,
        )

    newly_matched = [label for label in matched_labels(question.recall_chunks, text) if label not in landed]
    merged = [label for label in labels if label in set(landed) | set(newly_matched)]
    missing = [label for label in labels if label not in merged]
    attempts += 1

    if not merged:
        if attempts >= 2:
            first = missing[0] if missing else ""
            text_out = (
                f"{hint_text(question)} Try starting with: {first}."
                if first
                else hint_text(question)
            )
        else:
            first = missing[0] if missing else ""
            text_out = (
                f"Let's build it together. Start with: {first}. Take your time."
                if first
                else "Take your time. Say whatever you remember."
            )
        return DialogueResult(
            assistant_text=text_out,
            stage="collect" if stage != "retell" else "retell",
            landed=merged,
            missing=missing,
            complete=False,
            meta={"attempts": attempts},
        )

    if missing:
        if stage == "retell":
            text_out = (
                f"Almost. You still need {natural_list(missing)}. "
                "Try the whole answer once more, in your own words."
            )
        else:
            text_out = (
                f"Good. You have {natural_list(merged)}. "
                f"Now add {missing[0]}."
            )
        return DialogueResult(
            assistant_text=text_out,
            stage="retell" if stage == "retell" else "collect",
            landed=merged,
            missing=missing,
            complete=False,
            meta={"attempts": attempts},
        )

    if stage != "retell":
        return DialogueResult(
            assistant_text=(
                f"You got {natural_list(merged)}. "
                "Now say the whole answer in your own words, without my help."
            ),
            stage="retell",
            landed=merged,
            missing=[],
            complete=False,
            meta={"attempts": attempts},
        )

    if question.follow_up:
        return DialogueResult(
            assistant_text=(
                f"That's it — you explained it fully. One more thought: {question.follow_up}"
            ),
            stage="followup",
            landed=merged,
            missing=[],
            complete=False,
            meta={"attempts": attempts},
        )

    return DialogueResult(
        assistant_text="That's it — you explained it fully.",
        stage="complete",
        landed=merged,
        missing=[],
        complete=True,
        meta={"attempts": attempts},
    )


def silence_message(question: Question, *, landed: list[str], stage: str) -> str:
    labels = chunk_labels(question)
    missing = [label for label in labels if label not in landed]
    if stage == "retell":
        return "Take your time. Try the whole answer from the beginning, in your own words."
    if landed and missing:
        return f"You already have {natural_list(landed)}. Now add {missing[0]}. Take your time."
    return f"No rush. {hint_text(question)}"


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

    next_step = (
        f"Practise this point first: {grow[0]}."
        if grow
        else "Try one more round and explain each answer without a hint."
    )

    return {
        "headline": headline,
        "completed_questions": completed,
        "total_questions": len(questions),
        "strengths": strengths,
        "grow": grow,
        "next_step": next_step,
        "questions": per_question,
    }
