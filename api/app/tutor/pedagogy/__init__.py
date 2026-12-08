"""The tutor's pure pedagogy: grading, coaching, policy, completion."""

from .coaching import CoachDecision, ContinuationSpan, continuation_span, decide
from .completion import LessonCompletion, finalize_lesson
from .content import chunk_index, chunk_labels, model_answer, prompt_text, spoken_of
from .dialogue import DialogueResult, build_summary, evaluate_answer
from .policy import CompletionPlan, correction_load, plan_completion
from .readback import ReadbackSettlement, settle_readback

__all__ = [
    "CoachDecision",
    "CompletionPlan",
    "ContinuationSpan",
    "DialogueResult",
    "LessonCompletion",
    "ReadbackSettlement",
    "build_summary",
    "chunk_index",
    "chunk_labels",
    "continuation_span",
    "correction_load",
    "decide",
    "evaluate_answer",
    "finalize_lesson",
    "model_answer",
    "plan_completion",
    "prompt_text",
    "settle_readback",
    "spoken_of",
]
