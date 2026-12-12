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
import re
import tempfile
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.settings import get_settings
from app.platform.llm_client import LLMError, chat_json, vision_text
from app.platform.object_storage import get_object_storage, material_image_key
from app.tutor.pedagogy.slot_correction import merge_required_words

logger = logging.getLogger(__name__)

MAX_TEXT_CHARS = 40_000
# One extraction reply copies whole answers, so it needs room to finish. A
# chapter-sized source is split into page groups before it gets here; this is
# the output budget for each call.
EXTRACT_MAX_TOKENS = 8000
# Aim for roughly a page or two of Hindi per call. Vision dominates the bill,
# but a truncated extraction loses a whole chapter's answers.
EXTRACT_CHUNK_CHARS = 12_000
# A chapter's worth of notebook pages. Twenty by default; an operator can raise
# it with CHAPTER_MAX_PAGES. The hard ceiling keeps one upload from becoming an
# unbounded vision bill.
MAX_IMAGES_CEILING = 50
MAX_IMAGE_BYTES = 8 * 1024 * 1024

# Devanagari is shared by Hindi and Marathi. A chapter is only treated as
# Devanagari when the script dominates the sample, so an English page that
# quotes one Hindi word keeps its English voice.
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")
_MARATHI_MARKERS = ("ळ", "आहे", "आणि", "म्हणून", "नाही", "केले")


def detect_language(text: str) -> str:
    """Pick the chapter language from the script it is written in.

    This reads the page; it does not rewrite it. Hindi and Marathi share
    Devanagari, so a few unambiguous Marathi words separate them. Roman-script
    material stays English, which is the only voice that reads it correctly.
    """
    sample = (text or "").strip()
    if not sample:
        return "en"
    devanagari = len(_DEVANAGARI.findall(sample))
    latin = len(_LATIN.findall(sample))
    if devanagari < 20 or devanagari < latin:
        return "en"
    if any(marker in sample for marker in _MARATHI_MARKERS):
        return "mr"
    return "hi"


def max_images() -> int:
    return max(1, min(MAX_IMAGES_CEILING, get_settings().chapter_max_pages))

EXTRACT_SYSTEM = """You copy a teacher's study material into recitation questions.
The material is the only source of truth. Never use outside knowledge.

Return ONLY JSON in this shape:
{"title": "<short chapter title>", "questions": [{
  "question": "<printed question, copied exactly>",
  "answer": "<printed answer, copied exactly>",
  "source_question": "<the exact question span copied from the material>",
  "source_answer": "<the exact answer span copied from the material>",
  "needs_review": false,
  "key_points": ["<short phrase copied from the answer>", "..."], "required_words": ["<content word or phrase copied exactly from the answer>", "..."],
  "comparison": null
}]}

Rules:
- Copy `question` and `answer` character for character. The only allowed change is
  joining a line that wraps mid-sentence with a single space. Keep every word, matra,
  half-letter, nukta, punctuation mark, number, and repeated word.
- Never correct spelling, grammar, or facts. Never translate, transliterate, solve,
  summarise, reword, or add commentary. If the material says "Kyjrat", keep "Kyjrat".
- A leading "Q1." or "1." on a question may be removed. Nothing else may change.
- `source_question` and `source_answer` must be exact spans copied from the material,
  never paraphrases or reconstructions.
- Only return an item when the material prints BOTH a question and its answer (or a
  table / "Distinguish between" row with its task heading and cells). If an answer has
  no printed question, skip it entirely. Never write a question from the answer, and
  never include answer-only sections such as "मौखिक" or "लिखित".
- Keep the whole answer, including every example, analogy, and repeated word.
- `key_points`: 3 to 8 short phrases copied from the answer. For a comparison, use one
  point per distinct fact, not a whole cell or sentence. `required_words`: up to 15 content words or phrases copied exactly from the answer.
- If the material contains a table, or a "Distinguish between" / "Difference between"
  section:
  - Emit exactly ONE question per table ROW, never one question per column.
  - A "Distinguish between" section may list numbered pairs (1, 2, 3...). Return one
    comparison item for EVERY numbered pair; never skip one, even when its heading
    and answer are split by a page break.
  - Set `question` to the section heading plus that row's label (or term), using only
    words printed in the material.
  - Set `comparison` to {"left": {"label": "<column heading or term>",
    "points": ["<left fact>", "..."]}, "right": {"label": "<column heading or term>",
    "points": ["<right fact>", "..."]}}.
  - `answer` and `source_answer` must make the side explicit by starting each cell
    with its printed column heading/term, e.g. "Primary industry: obtains a product
    directly from nature. Secondary industry: processes primary products." Use only
    words printed in the material; the heading/term is printed, so this is formatting,
    not invention. Never use "|" in the answer and never put both labels side by side.
  - Each side gets 1 to 8 points in source order. Each point is one distinct fact
    printed in that row; never paste a whole multi-fact cell into a single point.
  - Never emit the same prompt twice. If two rows would produce the same prompt,
    merge their points into one question.
- `needs_review`: true if any wording could not be quoted exactly.
- No hints, no explanations, no prose outside the JSON.
"""

VISION_SYSTEM = """You transcribe a photographed school notebook or textbook page.
Return ONLY the text written on the page, in reading order, preserving question
numbers, headings, numbering, tables, and answer text.

Rules:
- Copy text character for character: every word, matra, half-letter, nukta, digit,
  and punctuation mark exactly as printed. Preserve the spelling, including any
  spelling mistake in the original.
- Never correct spelling, grammar, facts, or punctuation. Never translate,
  transliterate, solve, summarise, reword, or add commentary.
- Preserve the order of items, question numbers, headings, and numbering.
- Preserve a table as rows, with cells separated by " | " and the columns in their
  printed order.
- If a word is genuinely unreadable, write [unclear] in its place. Never guess.
"""


@dataclass(slots=True)
class ComparisonSide:
    label: str
    points: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Comparison:
    left: ComparisonSide
    right: ComparisonSide


@dataclass(slots=True)
class ExtractedQuestion:
    question: str
    answer: str
    key_points: list[str] = field(default_factory=list)
    required_words: list[str] = field(default_factory=list)
    source_question: str = ""
    source_answer: str = ""
    needs_question: bool = False
    needs_review: bool = False
    comparison: Comparison | None = None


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


# A printed question may lose its leading "Q1." / "1." but nothing else. The
# number is punctuation, not content, so it does not count as a rewrite when
# two copies of the same prompt are compared.
_QUESTION_NUMBER_RE = re.compile(
    r"^\s*(?:(?:q(?:uestion)?|प्रश्न|प्र\.)\s*)?(?:\d+|[०-९]+)\s*[.,):\-–—]\s*",
    re.IGNORECASE,
)
# A table-row prompt is the section heading plus the row label. These are the
# separators a model uses to join them; each part must appear on the page.
_QUESTION_PART_RE = re.compile(r"[:\n|—–]+|\s+-\s+")
# "उत्तर:", "उत्तर -", "Ans." and "Answer:" are labels, not the answer. The
# separator is required so a real word beginning with "answer" is left alone.
_ANSWER_LABEL_RE = re.compile(
    r"^\s*(?:उत्तर|ans(?:wer)?)\b\s*[:.\-–—]\s*",
    re.IGNORECASE,
)


def _clean_answer(value: Any, limit: int = 8000) -> str:
    return _ANSWER_LABEL_RE.sub("", _clean(value, limit), count=1).strip()


# Page markers and the printed page header ("PAGE No.", "DATE") are transcript
# furniture, not material. They must not break a sentence that continues onto
# the next photographed page.
_PAGE_MARKER_RE = re.compile(r"(?m)^--- Page .*? ---\s*$")
_PAGE_FURNITURE_RE = re.compile(
    r"(?mi)^--- Page .*? ---[ \t]*\n"
    r"(?:[ \t]*\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}[ \t]*\n)?"
    r"(?:[ \t]*PAGE\s*(?:No\.?|Number)?\s*:?.*\n)?"
    r"(?:[ \t]*DATE\s*:?.*\n)?"
)


def _normalize_source(value: Any) -> str:
    """Comparable form of a quote: letters, digits and matras only.

    Punctuation, whitespace, page markers and case are stripped so a line
    break or a stray comma does not make a verbatim quote look invented.
    Letters are never stripped, and every matra (Mn/Mc) is kept, so "भक्ति"
    and "भक्त्र" stay different words.
    """
    text = _PAGE_FURNITURE_RE.sub(" ", str(value or "")).casefold()
    return "".join(
        char
        for char in text
        if char.isalnum() or unicodedata.category(char) in {"Mn", "Mc"}
    )


def _source_contains(value: Any, source_norm: str) -> bool:
    needle = _normalize_source(value)
    return bool(needle) and needle in source_norm


def _question_identity(value: Any) -> str:
    return _normalize_source(_QUESTION_NUMBER_RE.sub("", str(value or ""), count=1))


def _question_supported(value: Any, source_norm: str) -> bool:
    """True when the prompt, or every part of a heading+label prompt, is on the page."""
    if not value or not source_norm:
        return False
    if _source_contains(value, source_norm):
        return True
    parts = [part.strip() for part in _QUESTION_PART_RE.split(str(value)) if part.strip()]
    if len(parts) < 2:
        return False
    return all(_source_contains(part, source_norm) for part in parts)


def _has_unclear(*values: Any) -> bool:
    return any("[unclear]" in str(value or "").casefold() for value in values)


def _comparison_has_unclear(comparison: Comparison | None) -> bool:
    if comparison is None:
        return False
    return any(
        _has_unclear(side.label, *side.points)
        for side in (comparison.left, comparison.right)
    )


def _string_list(raw: Any, *, limit: int = 8, max_chars: int = 240) -> list[str]:
    points: list[str] = []
    if not isinstance(raw, list):
        return points
    for item in raw:
        text = _clean(item, max_chars)
        if text and text not in points:
            points.append(text)
        if len(points) >= limit:
            break
    return points


def _comparison_side(raw: Any) -> ComparisonSide | None:
    if not isinstance(raw, dict):
        return None
    points = _string_list(raw.get("points"), limit=8)
    if not points:
        return None
    return ComparisonSide(label=_clean(raw.get("label"), 160), points=points)


def parse_comparison(raw: Any) -> Comparison | None:
    """Validate a model or import payload's comparison; None when unusable."""
    if not isinstance(raw, dict):
        return None
    left = _comparison_side(raw.get("left"))
    right = _comparison_side(raw.get("right"))
    if left is None or right is None:
        return None
    return Comparison(left=left, right=right)


def _comparison_supported(comparison: Comparison, source_norm: str) -> bool:
    """Every printed label and point in the comparison must be on the page."""
    for side in (comparison.left, comparison.right):
        if not side.label or not _source_contains(side.label, source_norm):
            return False
        if not side.points:
            return False
        if not all(_source_contains(point, source_norm) for point in side.points):
            return False
    return True


def _comparison_answer_supported(
    value: str, source_norm: str, comparison: Comparison | None
) -> bool:
    """A comparison answer is valid when it names both sides and quotes them.

    The row's answer is formatted as "<side label>: <cell>. <side label>:
    <cell>." The labels are printed column headings, so this is formatting, not
    a rewrite. Every label and point must still appear in the source.
    """
    if comparison is None or not value:
        return False
    answer_norm = _normalize_source(value)
    for side in (comparison.left, comparison.right):
        if not side.label or not _source_contains(side.label, source_norm):
            return False
        if not _source_contains(side.label, answer_norm):
            return False
        if not side.points:
            return False
        for point in side.points:
            if not _source_contains(point, source_norm):
                return False
            if not _source_contains(point, answer_norm):
                return False
    return True


def _answer_supported(
    value: str, source_norm: str, comparison: Comparison | None = None
) -> bool:
    if comparison is not None:
        return _comparison_answer_supported(value, source_norm, comparison)
    return _source_contains(value, source_norm)


def _comparison_points(comparison: Comparison, limit: int = 8) -> list[str]:
    """Flatten a comparison in pair order: left1, right1, left2, right2, ..."""
    points: list[str] = []
    pair_count = max(len(comparison.left.points), len(comparison.right.points))
    for index in range(pair_count):
        for side in (comparison.left, comparison.right):
            if index >= len(side.points):
                continue
            text = side.points[index]
            if text and text not in points:
                points.append(text)
            if len(points) >= limit:
                return points
    return points


def _key_points(raw: Any, answer: str, comparison: Comparison | None = None) -> list[str]:
    if comparison:
        points = _comparison_points(comparison)
        if points:
            return points
    points = _string_list(raw, limit=8, max_chars=120)
    if not points and answer:
        # A model that returns no key points still gets a usable grader:
        # split the answer into short phrases, not whole sentences.
        words = answer.split()
        for start in range(0, min(len(words), 48), 6):
            phrase = " ".join(words[start : start + 6]).strip(" ,;:")
            if phrase and phrase not in points:
                points.append(phrase)
            if len(points) >= 8:
                break
    return points[:8]


def _merge_unique(primary: list[str], extra: list[str], limit: int = 8) -> list[str]:
    merged = list(primary)
    for text in extra:
        if text and text not in merged:
            merged.append(text)
        if len(merged) >= limit:
            break
    return merged[:limit]


def _merge_quoted_text(primary: str, extra: str) -> tuple[str, bool]:
    """Keep the longer quote, or append a half that the first copy does not have."""
    if not extra:
        return primary, False
    if not primary:
        return extra, False
    primary_norm = _normalize_source(primary)
    extra_norm = _normalize_source(extra)
    if extra_norm in primary_norm:
        return primary, False
    if primary_norm in extra_norm:
        return extra, False
    return f"{primary} {extra}".strip(), True


def _merge_question(target: ExtractedQuestion, extra: ExtractedQuestion) -> None:
    """Collapse a duplicate prompt, keeping every distinct answer and point."""
    target.answer, answer_review = _merge_quoted_text(target.answer, extra.answer)
    target.source_answer, source_review = _merge_quoted_text(
        target.source_answer, extra.source_answer
    )
    target.needs_review = (
        target.needs_review
        or extra.needs_review
        or answer_review
        or source_review
    )
    if target.comparison is None and extra.comparison is not None:
        target.comparison = extra.comparison
    if target.comparison is not None:
        if extra.comparison is not None and extra.comparison is not target.comparison:
            target.comparison.left.label = (
                target.comparison.left.label or extra.comparison.left.label
            )
            target.comparison.right.label = (
                target.comparison.right.label or extra.comparison.right.label
            )
            target.comparison.left.points = _merge_unique(
                target.comparison.left.points, extra.comparison.left.points
            )
            target.comparison.right.points = _merge_unique(
                target.comparison.right.points, extra.comparison.right.points
            )
        target.key_points = _comparison_points(target.comparison)
    else:
        target.key_points = _merge_unique(target.key_points, extra.key_points)


def _parse_item(item: dict[str, Any], source_norm: str) -> ExtractedQuestion | None:
    model_question = _clean(item.get("question"), 500)
    model_answer = _clean_answer(item.get("answer"), 8000)
    claimed_question = _clean(item.get("source_question"), 500)
    claimed_answer = _clean_answer(item.get("source_answer"), 8000)
    comparison = parse_comparison(item.get("comparison"))

    if source_norm:
        # The page decides whether wording is exact. A model that marks every
        # item for review is ignored when the quotes really are verbatim.
        needs_review = False
        comparison_ok = comparison is None or _comparison_supported(comparison, source_norm)
        if comparison is not None and not comparison_ok:
            needs_review = True
        answer_comparison = comparison if comparison_ok else None

        claimed_question_ok = bool(claimed_question) and _question_supported(
            claimed_question, source_norm
        )
        model_question_ok = bool(model_question) and _question_supported(
            model_question, source_norm
        )
        claimed_answer_ok = bool(claimed_answer) and _answer_supported(claimed_answer, source_norm, answer_comparison)
        model_answer_ok = bool(model_answer) and _answer_supported(
            model_answer, source_norm, answer_comparison
        )

        if (claimed_question and not claimed_question_ok) or (
            model_question and not model_question_ok
        ):
            needs_review = True
        if (claimed_answer and not claimed_answer_ok) or (
            model_answer and not model_answer_ok
        ):
            needs_review = True

        # The printed answer span is the oracle. A rewrite never wins.
        if claimed_answer_ok:
            answer = claimed_answer
            if model_answer and _normalize_source(model_answer) != _normalize_source(
                claimed_answer
            ):
                needs_review = True
        else:
            answer = model_answer or claimed_answer

        # A printed question may be a table-row heading plus its label, so the
        # model's richer prompt wins when every part is on the page.
        if model_question_ok and (
            not claimed_question_ok
            or _question_identity(model_question) == _question_identity(claimed_question)
            or _question_identity(claimed_question) in _question_identity(model_question)
        ):
            question = model_question
        elif claimed_question_ok:
            question = claimed_question
            if model_question and _question_identity(model_question) != _question_identity(
                claimed_question
            ):
                needs_review = True
        else:
            question = ""

        source_question = (
            claimed_question
            if claimed_question_ok
            else (model_question if model_question_ok else "")
        )
        source_answer = (
            claimed_answer if claimed_answer_ok else (model_answer if model_answer_ok else "")
        )
        needs_question = False
    else:
        # A pasted-text fallback has nothing to validate against, so the
        # model's own review flag is the only signal we can keep.
        question = model_question or claimed_question
        answer = model_answer or claimed_answer
        source_question = claimed_question or question
        source_answer = claimed_answer or answer
        needs_question = False
        needs_review = bool(item.get("needs_review"))

    # The product only asks about printed questions. An answer-only section is
    # not a question the child can recite, so it is dropped instead of being
    # surfaced with a blank prompt.
    if not question or not answer:
        return None

    if _has_unclear(question, answer) or _comparison_has_unclear(comparison):
        needs_review = True

    return ExtractedQuestion(
        question=question,
        answer=answer,
        key_points=_key_points(item.get("key_points"), answer, comparison),
        source_question=source_question,
        source_answer=source_answer,
        needs_question=needs_question,
        needs_review=needs_review,
        comparison=comparison, required_words=_string_list(item.get("required_words"), limit=15, max_chars=120),
    )


def _append_question(
    questions: list[ExtractedQuestion], parsed: ExtractedQuestion
) -> None:
    """Add one question, merging a duplicate prompt."""
    if not parsed.question:
        return
    identity = _question_identity(parsed.question)
    if identity:
        for existing in questions:
            if existing.question and _question_identity(existing.question) == identity:
                _merge_question(existing, parsed)
                return
    questions.append(parsed)


def parse_extraction(
    data: dict[str, Any],
    *,
    fallback_title: str = "Uploaded chapter",
    source: str = "",
) -> ExtractionResult:
    questions: list[ExtractedQuestion] = []
    source_norm = _normalize_source(source)
    raw_questions = data.get("questions")
    if isinstance(raw_questions, list):
        for item in raw_questions:
            if not isinstance(item, dict):
                continue
            parsed = _parse_item(item, source_norm)
            if parsed is not None:
                _append_question(questions, parsed)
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


def _page_blocks(text: str) -> list[str]:
    """Keep each page marker with the block it introduces."""
    matches = list(_PAGE_MARKER_RE.finditer(text))
    if not matches:
        stripped = text.strip()
        return [stripped] if stripped else []
    blocks: list[str] = []
    prefix = text[: matches[0].start()].strip()
    if prefix:
        blocks.append(prefix)
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : end].strip()
        if block:
            blocks.append(block)
    return blocks


def _split_long_text(text: str, limit: int) -> list[str]:
    """Break one oversized paragraph on whitespace, never mid-word if possible."""
    pieces: list[str] = []
    remaining = text.strip()
    while len(remaining) > limit:
        cut = remaining.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        piece = remaining[:cut].strip()
        if piece:
            pieces.append(piece)
        remaining = remaining[cut:].lstrip()
    if remaining:
        pieces.append(remaining)
    return pieces


def _split_oversized_block(block: str, limit: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for paragraph in re.split(r"\n\s*\n", block):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        for piece in _split_long_text(paragraph, limit):
            candidate = f"{current}\n\n{piece}" if current else piece
            if len(candidate) > limit and current:
                chunks.append(current)
                current = piece
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def split_source(text: str, *, limit: int | None = None) -> list[str]:
    """Split a transcript into extraction calls without cutting a page block.

    Pages are grouped up to `limit` characters. A single page larger than the
    limit is split on blank-line paragraphs (or whitespace as a last resort).
    """
    size = limit or EXTRACT_CHUNK_CHARS
    if size <= 0:
        size = EXTRACT_CHUNK_CHARS
    chunks: list[str] = []
    current = ""
    for block in _page_blocks(text or ""):
        pieces = [block] if len(block) <= size else _split_oversized_block(block, size)
        for piece in pieces:
            if not piece:
                continue
            candidate = f"{current}\n\n{piece}" if current else piece
            if len(candidate) > size and current:
                chunks.append(current)
                current = piece
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def _merge_extractions(
    results: list[ExtractionResult], *, fallback_title: str
) -> ExtractionResult:
    """Merge per-chunk extractions; the first non-empty title wins."""
    title = ""
    questions: list[ExtractedQuestion] = []
    for result in results:
        if not title and result.title:
            title = result.title
        for parsed in result.questions:
            _append_question(questions, parsed)
    return ExtractionResult(title=title or fallback_title, questions=questions)


async def extract_questions(text: str, *, fallback_title: str = "Uploaded chapter") -> ExtractionResult:
    text = (text or "").strip()
    if len(text) < 20:
        raise LLMError("There is not enough text to extract questions from.")
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]

    chunks = split_source(text)
    results: list[ExtractionResult] = []
    failures = 0
    for index, chunk in enumerate(chunks, start=1):
        try:
            data = await chat_json(
                EXTRACT_SYSTEM,
                f"Material:\n\n{chunk}",
                max_tokens=EXTRACT_MAX_TOKENS,
                temperature=0.0,
                timeout_s=120.0,
            )
        except LLMError as exc:
            failures += 1
            logger.warning(
                "Extraction chunk %d/%d failed: %s", index, len(chunks), exc
            )
            continue
        if not data:
            failures += 1
            logger.warning(
                "Extraction chunk %d/%d returned no usable JSON", index, len(chunks)
            )
            continue
        results.append(parse_extraction(data, fallback_title="", source=text))

    if not results:
        raise LLMError("The model did not return a usable extraction.")
    if failures:
        logger.warning(
            "Extraction completed with %d failed chunk(s) out of %d",
            failures,
            len(chunks),
        )

    result = _merge_extractions(results, fallback_title=fallback_title)
    result.source_chars = len(text)
    if not result.questions:
        raise LLMError("No question/answer pairs were found in that material.")
    return result


def chunk_for(
    point: str,
    *,
    group: str = "",
    side: str = "",
    pair: int = 0,
) -> dict[str, Any]:
    """One grader chunk.

    A comparison point is labelled "<side>: <point>" so a progress label read
    on its own still says which column it came from. The short point stays the
    spoken form and one of the accepted answers.
    """
    text = _clean(point, 160)
    label = _clean(f"{group}: {text}", 200) if group else text
    accepts = [text]
    if group:
        accepts.append(_clean(f"{group} {text}", 200))
    chunk: dict[str, Any] = {"label": label, "accepts": accepts, "spoken": text, "cue": ""}
    if group:
        chunk["group"] = group
    if side:
        chunk["side"] = side
    if pair:
        chunk["pair"] = pair
    return chunk


def _comparison_rows(item: ExtractedQuestion) -> tuple[list[dict[str, Any]], list[str]]:
    comparison = item.comparison
    assert comparison is not None
    chunks: list[dict[str, Any]] = []
    points: list[str] = []
    pair_count = max(len(comparison.left.points), len(comparison.right.points))
    for pair in range(1, pair_count + 1):
        for side_name, side in (("left", comparison.left), ("right", comparison.right)):
            if pair > len(side.points):
                continue
            point = side.points[pair - 1]
            chunks.append(
                chunk_for(point, group=side.label, side=side_name, pair=pair)
            )
            if point not in points:
                points.append(point)
    return chunks, points[:8]


def comparison_from_chunks(chunks: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Rebuild the left/right view from stored grader chunks.

    A comparison question is stored as paired chunks, each carrying its side,
    group heading and spoken point. Older recall questions have neither, so this
    returns None and the caller shows plain key points.
    """
    points: dict[str, list[str]] = {"left": [], "right": []}
    labels: dict[str, str] = {"left": "", "right": ""}
    for chunk in chunks or []:
        if not isinstance(chunk, dict):
            continue
        side = str(chunk.get("side") or "")
        if side not in points:
            continue
        spoken = str(chunk.get("spoken") or "").strip()
        if not spoken:
            continue
        labels[side] = labels[side] or str(chunk.get("group") or "").strip()
        points[side].append(spoken)
    if not points["left"] and not points["right"]:
        return None
    return {
        "left": {"label": labels["left"], "points": points["left"]},
        "right": {"label": labels["right"], "points": points["right"]},
    }


def question_rows(result: ExtractionResult) -> list[dict[str, Any]]:
    rows = []
    for number, item in enumerate(result.questions, start=1):
        if item.comparison is not None:
            chunks, key_points = _comparison_rows(item)
            rows.append(
                {
                    "number": number,
                    "kind": "compare",
                    "prompt": item.question,
                    "expected_answer": item.answer,
                    "recall_chunks": chunks,
                    "key_points": key_points,
                    "required_words": None,
                    "traps": [],
                }
            )
            continue
        rows.append(
            {
                "number": number,
                "kind": "recall",
                "prompt": item.question,
                "expected_answer": item.answer,
                "recall_chunks": [chunk_for(point) for point in item.key_points],
                "key_points": item.key_points,
                "required_words": merge_required_words(item.answer, item.key_points, item.required_words, detect_language(item.answer)),
                "traps": [],
            }
        )
    return rows


def settings_ready() -> bool:
    return get_settings().llm_ready


__all__ = [
    "EXTRACT_CHUNK_CHARS",
    "EXTRACT_MAX_TOKENS",
    "MAX_IMAGES_CEILING",
    "Comparison",
    "ComparisonSide",
    "ExtractedQuestion",
    "ExtractionResult",
    "StoredImage",
    "chunk_for",
    "comparison_from_chunks",
    "detect_language",
    "extract_questions",
    "max_images",
    "parse_comparison",
    "parse_extraction",
    "question_rows",
    "settings_ready",
    "split_source",
    "store_images",
    "transcribe_images",
]
