"""The tutor's pure pedagogy: grading, coaching, policy, completion."""

from .coaching import CoachDecision, ContinuationSpan, continuation_span, decide
from .completion import LessonCompletion, finalize_lesson
from .question_content import chunk_index, chunk_labels, model_answer, prompt_text, spoken_of
from .grading import DialogueResult, build_summary, evaluate_answer
from .lesson_policy import CompletionPlan, plan_completion
from .slot_correction import (
    SlotCorrection,
    derive_required_words,
    detect_slot_correction,
    required_words_for,
)
from .readback import ReadbackSettlement, settle_readback

__all__ = [
    "CoachDecision",
    "CompletionPlan",
    "ContinuationSpan",
    "DialogueResult",
    "LessonCompletion",
    "ReadbackSettlement",
    "SlotCorrection",
    "build_summary",
    "chunk_index",
    "chunk_labels",
    "continuation_span",
    "decide",
    "derive_required_words",
    "detect_slot_correction",
    "evaluate_answer",
    "finalize_lesson",
    "model_answer",
    "plan_completion",
    "prompt_text",
    "required_words_for",
    "settle_readback",
    "spoken_of",
]
