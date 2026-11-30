"""Question/answer ingestion.

A student or teacher can paste a wall of text or photograph a notebook page.
Images go straight to the vision model (no OCR pass), then one structured LLM
call turns the text into question/answer pairs with the key points the grader
will listen for.

Nothing here invents hints. The student sees the question; the chunk list is
internal grading data.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import get_settings
from .llm import LLMError, chat_json, vision_text
from .object_storage import get_object_storage, material_image_key

logger = logging.getLogger(__name__)

MAX_TEXT_CHARS = 40_000
# A chapter's worth of notebook pages. Ten by default; an operator can raise it
# with CHAPTER_MAX_PAGES. The hard ceiling keeps one upload from becoming an
# unbounded vision bill.
MAX_IMAGES_CEILING = 50
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def max_images() -> int:
    return max(1, min(MAX_IMAGES_CEILING, get_settings().chapter_max_pages))

EXTRACT_SYSTEM = """You convert a student's study material into recitation questions.
The input comes from notes, a textbook page, or an answer key. It may be messy.

Return ONLY JSON in this shape:
{"title": "<short chapter title>", "questions": [{"question": "<the question>", "answer": "<the complete answer>", "key_points": ["<phrase the child must say>", "..."]}]}

Rules:
- Extract every question/answer pair you can find. Keep the original wording when it is clear.
- Do not invent questions that are not in the material.
- `answer` is the full model answer, one or two sentences.
- `key_points` are 3 to 6 short phrases (2-7 words each) that a correct spoken answer must contain.
  They are used for grading, so they must be things a child would actually say.
- If the material has no explicit questions, write one question per distinct fact.
- No hints, no explanations, no prose outside the JSON.
"""

VISION_SYSTEM = """You transcribe a photographed school notebook or textbook page.
Return ONLY the text written on the page, in order, preserving question numbers,
headings and answer text. Do not solve anything. Do not add commentary.
If a word is unreadable, write [unclear] instead of guessing.
"""


@dataclass(slots=True)
class ExtractedQuestion:
    question: str
    answer: str
    key_points: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExtractionResult:
    title: str
    questions: list[ExtractedQuestion]
    source_chars: int = 0


@dataclass(slots=True)
class StoredImage:
    object_key: str
    content_type: str
    byte_size: int
    original_name: str
    storage_backend: str


async def store_images(
    files: list[tuple[bytes, str, str]],
    *,
    user_id: str,
) -> tuple[str, list[StoredImage]]:
    """Put every page photo under `materials/<date>/<user>/<upload>/`.

    The upload happens before extraction so a vision or model failure never
    loses the child's photos. Returns the shared upload id and what was stored.
    """
    upload_id = f"mat-{uuid.uuid4().hex[:16]}"
    storage = get_object_storage()
    if not storage.enabled:
        return upload_id, []
    stored: list[StoredImage] = []
    for index, (data, mime, name) in enumerate(files[: max_images()], start=1):
        if len(data) > MAX_IMAGE_BYTES:
            raise LLMError(f"Page {index} is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
        key = material_image_key(user_id, upload_id, index, mime)
        suffix = Path(key).suffix or ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            handle.write(data)
            path = Path(handle.name)
        try:
            await storage.put_file(key, path, mime or "image/jpeg")
        except Exception:
            # Extraction can still succeed; the missing original is logged so
            # it is visible in R2/ops rather than silent.
            logger.exception("Could not store material image %s", key)
            continue
        finally:
            path.unlink(missing_ok=True)
        stored.append(
            StoredImage(
                object_key=key,
                content_type=mime or "image/jpeg",
                byte_size=len(data),
                original_name=(name or "")[:255],
                storage_backend=storage.backend,
            )
        )
    return upload_id, stored


def _clean(value: Any, limit: int = 4000) -> str:
    return " ".join(str(value or "").replace("\n", " ").split())[:limit].strip()


def _key_points(raw: Any, answer: str) -> list[str]:
    points: list[str] = []
    if isinstance(raw, list):
        for item in raw:
            text = _clean(item, 120)
            if text and text not in points:
                points.append(text)
    if not points and answer:
        # A model that returns no key points still gets a usable grader:
        # split the answer into short phrases, not whole sentences.
        words = answer.split()
        for start in range(0, min(len(words), 24), 6):
            phrase = " ".join(words[start : start + 6]).strip(" ,;:")
            if phrase:
                points.append(phrase)
    return points[:6]


def parse_extraction(data: dict[str, Any], *, fallback_title: str = "Uploaded chapter") -> ExtractionResult:
    questions: list[ExtractedQuestion] = []
    raw_questions = data.get("questions")
    if isinstance(raw_questions, list):
        for item in raw_questions:
            if not isinstance(item, dict):
                continue
            question = _clean(item.get("question"), 500)
            answer = _clean(item.get("answer"), 4000)
            if not question or not answer:
                continue
            questions.append(
                ExtractedQuestion(
                    question=question,
                    answer=answer,
                    key_points=_key_points(item.get("key_points"), answer),
                )
            )
    title = _clean(data.get("title"), 160) or fallback_title
    return ExtractionResult(title=title, questions=questions)


async def transcribe_images(images: list[tuple[bytes, str]]) -> str:
    """Read photos with the vision model; returns one concatenated transcript."""
    if not images:
        return ""
    pages: list[str] = []
    semaphore = asyncio.Semaphore(3)

    async def read_page(index: int, data: bytes, mime: str) -> str:
        async with semaphore:
            try:
                text = await vision_text(
                    VISION_SYSTEM,
                    "Transcribe this page exactly.",
                    data,
                    mime or "image/jpeg",
                    max_tokens=2000,
                    timeout_s=60.0,
                )
            except LLMError as exc:
                # One unreadable page must not discard the rest of the chapter.
                logger.warning("Vision could not read page %d: %s", index, exc)
                return f"--- Page {index} (unreadable) ---"
            return f"--- Page {index} ---\n{text}"

    limit = max_images()
    for index, (data, mime) in enumerate(images[:limit], start=1):
        if len(data) > MAX_IMAGE_BYTES:
            raise LLMError(f"Page {index} is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    pages = await asyncio.gather(
        *(
            read_page(index, data, mime)
            for index, (data, mime) in enumerate(images[:limit], start=1)
        )
    )
    return "\n\n".join(pages)


async def extract_questions(text: str, *, fallback_title: str = "Uploaded chapter") -> ExtractionResult:
    text = (text or "").strip()
    if len(text) < 20:
        raise LLMError("There is not enough text to extract questions from.")
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
    data = await chat_json(
        EXTRACT_SYSTEM,
        f"Material:\n\n{text}",
        max_tokens=4000,
        temperature=0.0,
        timeout_s=90.0,
    )
    if not data:
        raise LLMError("The model did not return a usable extraction.")
    result = parse_extraction(data, fallback_title=fallback_title)
    result.source_chars = len(text)
    if not result.questions:
        raise LLMError("No question/answer pairs were found in that material.")
    return result


def chunk_for(point: str) -> dict[str, Any]:
    """One grader chunk. `accepts` is intentionally the same phrase for now."""
    label = _clean(point, 160)
    return {"label": label, "accepts": [label], "spoken": label, "cue": ""}


def question_rows(result: ExtractionResult) -> list[dict[str, Any]]:
    rows = []
    for number, item in enumerate(result.questions, start=1):
        rows.append(
            {
                "number": number,
                "kind": "recall",
                "prompt": item.question,
                "hint": (item.key_points[0] if item.key_points else ""),
                "expected_answer": item.answer,
                "recall_chunks": [chunk_for(point) for point in item.key_points],
                "key_points": item.key_points,
                "traps": [],
            }
        )
    return rows


def settings_ready() -> bool:
    return get_settings().llm_ready


__all__ = [
    "MAX_IMAGES_CEILING",
    "ExtractedQuestion",
    "ExtractionResult",
    "StoredImage",
    "chunk_for",
    "extract_questions",
    "max_images",
    "parse_extraction",
    "question_rows",
    "settings_ready",
    "store_images",
    "transcribe_images",
]
