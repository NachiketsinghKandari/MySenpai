"""Second-stage material pipeline: segregate, correct, and structure uploads.

`ingestion.transcribe_images` reads every photographed page verbatim, and
`ingestion.extract_questions` copies question/answer pairs out of that text
without ever correcting them. This module adds the steps the upload flow was
missing, in order:

1. `segregate_pages` labels each page textbook / notes / stray, detects
   poem vs prose, and pulls word-meaning pairs (shabdarth / gloss boxes).
2. The textbook pages are assembled, in reading order, into the chapter's
   source-of-truth text.
3. `correct_questions` fixes spelling, matra, grammar and tense in the
   handwritten Q&A against that textbook text. Meaning is never changed;
   the pre-correction originals are kept in `source_question` /
   `source_answer` so the teacher reviews a diff, not a rewrite.
4. `recitation_units` splits the textbook text deterministically into
   stanzas (poem) or paragraphs (prose) for whole-text recitation.

Every LLM step degrades to the pre-existing behaviour when the model is
unconfigured or returns nothing usable: pages count as notes, no textbook
text is assembled, and questions pass through uncorrected.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field, replace

from ..platform.llm_client import chat_json
from ..tutor.text_utils import normalize
from .ingestion import ExtractedQuestion

logger = logging.getLogger(__name__)

PAGE_KINDS = ("textbook", "notes", "stray")
CONTENT_KINDS = ("prose", "poem")
_PAGE_MARKER = re.compile(r"--- Page (\d+)(?: \(unreadable\))? ---\n?")
_PAGE_PROMPT_CHARS = 4500
_TEXTBOOK_CONTEXT_CHARS = 36000
_CORRECT_BATCH = 8
MAX_UNITS = 120
MAX_GLOSSARY = 600

SEGREGATE_SYSTEM = """You sort photographed school pages for one chapter upload.

Each page below is a verbatim transcript of one photo, in upload order. Label
every page:
- "textbook": a printed textbook page (lesson prose, poem verses, exercises,
  grammar rules, gloss / word-meaning boxes).
- "notes": a handwritten notebook page (handwritten questions and answers).
- "stray": a page that belongs to a different lesson or chapter than the rest
  of the upload (a different lesson number or title that does not fit).
- "chapter": a short slug naming the lesson the page belongs to (for example
  "mangalyaan" or "gender"). Pages from the same lesson share one slug; use a
  different slug when the lesson changes inside the upload.

Also report:
- "content_kind": "poem" when the chapter's main text is verses, else "prose".
- "glossary": word-meaning pairs copied from gloss boxes, shabdarth sections,
  or vocabulary lists on the pages, as [{"word": "...", "meaning": "..."}].
  Copy words and meanings exactly as written. Never invent a meaning. Use an
  empty list when the pages contain no word meanings.

Return ONLY JSON in this shape:
{"pages": [{"page": 1, "kind": "textbook", "chapter": "mangalyaan"}],
 "content_kind": "prose",
 "glossary": [{"word": "...", "meaning": "..."}]}
No prose outside the JSON.
"""

CORRECT_SYSTEM = """You fix a student's handwritten questions and answers.

For each item, return the same question and answer with ONLY these fixes:
spelling, matra or diacritic marks, grammar, tense, and punctuation. A
misspelled name or term may be corrected to the spelling used in the
textbook excerpt.

Hard rules:
- Never change the meaning. Never reword, summarise, add, or remove content.
- Keep every fact, number, name, and the original word order.
- When in doubt, return the item exactly as given.
- `key_points` in your reply must be short phrases copied from your corrected
  answer (3 to 8 of them), so they still match the corrected text.

Return ONLY JSON in this shape:
{"items": [{"index": 0, "question": "...", "answer": "...",
            "key_points": ["..."]}]}
Include every index you were given, fixed or not. No prose outside the JSON.
"""


@dataclass(slots=True)
class GlossaryPair:
    word: str
    meaning: str


@dataclass(slots=True)
class RecitationUnit:
    label: str
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass(slots=True)
class PageInfo:
    index: int  # 1-based, matching the upload order
    kind: str  # textbook | notes | stray
    transcript: str
    chapter_key: str = "chapter-1"


@dataclass(slots=True)
class ChapterGroup:
    key: str
    page_indexes: list[int] = field(default_factory=list)
    is_primary: bool = False


@dataclass(slots=True)
class EnrichedMaterial:
    pages: list[PageInfo] = field(default_factory=list)
    textbook_text: str = ""
    content_kind: str = "prose"
    glossary: list[GlossaryPair] = field(default_factory=list)
    units: list[RecitationUnit] = field(default_factory=list)
    questions: list[ExtractedQuestion] = field(default_factory=list)
    # Language exercises with printed answers (fill-blank, voice changes).
    # Kept separate from `questions` because they are never spell-corrected.
    exercises: list[ExtractedQuestion] = field(default_factory=list)
    # Curveball section: generated twist questions plus leftover extracted
    # items that fit nowhere else. Kind is recite or cloze; the teacher
    # approves these in review before they publish.
    curveball: list[ExtractedQuestion] = field(default_factory=list)
    chapters: list[ChapterGroup] = field(default_factory=list)


def split_page_transcripts(joined: str) -> list[str]:
    """Split `transcribe_images` output back into per-page transcripts."""
    if not (joined or "").strip():
        return []
    parts: dict[int, str] = {}
    matches = list(_PAGE_MARKER.finditer(joined))
    if not matches:
        return [joined.strip()]
    for position, match in enumerate(matches):
        end = matches[position + 1].start() if position + 1 < len(matches) else len(joined)
        parts[int(match.group(1))] = joined[match.end() : end].strip()
    return [parts.get(number, "") for number in sorted(parts, key=lambda n: (n,))]


def _clean(value: object, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def _parse_glossary(raw: object) -> list[GlossaryPair]:
    pairs: list[GlossaryPair] = []
    seen: set[str] = set()
    if not isinstance(raw, list):
        return pairs
    for item in raw:
        if not isinstance(item, dict):
            continue
        word = _clean(item.get("word"), 360)
        meaning = _clean(item.get("meaning"), 900)
        if not word or not meaning or normalize(word) in seen:
            continue
        seen.add(normalize(word))
        pairs.append(GlossaryPair(word=word, meaning=meaning))
        if len(pairs) >= MAX_GLOSSARY:
            break
    return pairs


def _chapter_slug(raw: object) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(raw or "").strip().lower()).strip("-")
    return slug[:64] or "chapter-1"


async def segregate_pages(
    transcripts: list[str],
) -> tuple[list[str], list[str], str, list[GlossaryPair]]:
    """Label pages, group chapters, detect poem/prose + glossary.

    Falls back to every page counting as single-chapter notes when the model
    cannot answer, which keeps extraction behaviour unchanged.
    """
    kinds = ["notes"] * len(transcripts)
    keys = ["chapter-1"] * len(transcripts)
    if not transcripts:
        return kinds, keys, "prose", []
    blocks = [
        f"--- Page {index} ---\n{text[:_PAGE_PROMPT_CHARS]}"
        for index, text in enumerate(transcripts, start=1)
    ]
    data = await chat_json(
        SEGREGATE_SYSTEM,
        "Pages:\n\n" + "\n\n".join(blocks),
        max_tokens=4000,
        temperature=0.0,
        timeout_s=120.0,
    )
    if not data:
        logger.info("Segregation skipped; treating %d page(s) as notes", len(transcripts))
        return kinds, keys, "prose", []
    for item in data.get("pages") or []:
        if not isinstance(item, dict):
            continue
        try:
            position = int(item.get("page") or 0) - 1
        except (TypeError, ValueError):
            continue
        if not (0 <= position < len(kinds)):
            continue
        kind = str(item.get("kind") or "").strip().lower()
        if kind in PAGE_KINDS:
            kinds[position] = kind
        keys[position] = _chapter_slug(item.get("chapter"))
    content_kind = str(data.get("content_kind") or "prose").strip().lower()
    if content_kind not in CONTENT_KINDS:
        content_kind = "prose"
    return kinds, keys, content_kind, _parse_glossary(data.get("glossary"))


def primary_chapter(kinds: list[str], keys: list[str]) -> str:
    """The chapter owning the most textbook pages (earliest wins ties)."""
    if not keys:
        return "chapter-1"
    stats: dict[str, list[int]] = {}
    for position, key in enumerate(keys):
        entry = stats.setdefault(key, [0, 0, position])
        entry[1] += 1
        if kinds[position] == "textbook":
            entry[0] += 1
    return max(stats, key=lambda key: (stats[key][0], stats[key][1], -stats[key][2]))


def chapter_groups(
    keys: list[str], primary: str
) -> list[ChapterGroup]:
    """Group page indexes by chapter slug, primary group first."""
    grouped: dict[str, list[int]] = {}
    for position, key in enumerate(keys, start=1):
        grouped.setdefault(key, []).append(position)
    ordered = sorted(grouped, key=lambda key: (key != primary, grouped[key][0]))
    return [
        ChapterGroup(key=key, page_indexes=grouped[key], is_primary=key == primary)
        for key in ordered
    ]


def assemble_textbook(
    transcripts: list[str],
    kinds: list[str],
    chapter_keys: list[str] | None = None,
    primary: str | None = None,
) -> str:
    """Join textbook-kind pages in reading order into the source of truth."""
    return "\n\n".join(
        text.strip()
        for position, text in enumerate(transcripts)
        if kinds[position] == "textbook"
        and text.strip()
        and (primary is None or chapter_keys[position] == primary)
    )


def rasterize_pdf(data: bytes, *, max_pages: int) -> list[tuple[bytes, str]]:
    """Render PDF pages to PNG images for the vision transcription step."""
    try:
        import pymupdf
    except ImportError as exc:  # pragma: no cover - exercised via monkeypatch
        raise ValueError("PDF reading is not installed on the server.") from exc
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ValueError("That PDF could not be opened.") from exc
    with document:
        if document.page_count > max_pages:
            raise ValueError(
                f"That PDF has {document.page_count} pages; add at most {max_pages}."
            )
        pages: list[tuple[bytes, str]] = []
        for page in document:
            rect = page.rect
            if rect.width > 2880 or rect.height > 2880:
                raise ValueError("That PDF has a page that is too large to read.")
            zoom = min(150 / 72, 3600 / max(rect.width, rect.height, 1))
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
            pages.append((pixmap.tobytes("png"), "image/png"))
        return pages


def _still_present(phrases: list[str], answer: str) -> list[str]:
    haystack = normalize(answer)
    return [phrase for phrase in phrases if phrase.strip() and normalize(phrase) in haystack]


def _corrected_item(original: ExtractedQuestion, fixed: dict) -> ExtractedQuestion:
    question = _clean(fixed.get("question"), 1500) or original.question
    answer = str(fixed.get("answer") or "").strip()[:24000] or original.answer
    raw_points = fixed.get("key_points")
    points = (
        [_clean(point, 360) for point in raw_points if isinstance(point, str)][:8]
        if isinstance(raw_points, list)
        else []
    )
    points = _still_present(points, answer) or _still_present(original.key_points, answer)
    changed = normalize(question) != normalize(original.question) or normalize(
        answer
    ) != normalize(original.answer)
    return ExtractedQuestion(
        question=question,
        answer=answer,
        key_points=points,
        required_words=_still_present(original.required_words, answer),
        source_question=original.question if changed else original.source_question,
        source_answer=original.answer if changed else original.source_answer,
        needs_review=original.needs_review or changed,
        comparison=original.comparison,
        accepts=list(original.accepts),
        source_key_points=list(original.key_points) if changed else list(original.source_key_points),
        source_required_words=(
            list(original.required_words) if changed else list(original.source_required_words)
        ),
        page_index=original.page_index,
        kind=original.kind,
    )


async def _correct_batch(
    batch: list[ExtractedQuestion], textbook_text: str
) -> list[ExtractedQuestion]:
    items = [
        {"index": i, "question": item.question, "answer": item.answer}
        for i, item in enumerate(batch)
    ]
    context = textbook_text.strip()[:_TEXTBOOK_CONTEXT_CHARS]
    user = (
        f"Textbook excerpt (may be empty):\n\n{context or '(none)'}\n\nItems:\n"
        + "\n\n".join(
            f"[{item['index']}] Q: {item['question']}\nA: {item['answer']}" for item in items
        )
    )
    data = await chat_json(
        CORRECT_SYSTEM, user, max_tokens=6000, temperature=0.0, timeout_s=120.0
    )
    if not data or not isinstance(data.get("items"), list):
        return batch
    by_index = {
        item.get("index"): item
        for item in data["items"]
        if isinstance(item, dict) and isinstance(item.get("index"), int)
    }
    return [
        _corrected_item(original, by_index[i]) if i in by_index else original
        for i, original in enumerate(batch)
    ]


async def correct_questions(
    questions: list[ExtractedQuestion], textbook_text: str
) -> list[ExtractedQuestion]:
    """Fix language errors only; comparison items are left untouched."""
    corrected: list[ExtractedQuestion] = []
    batch: list[ExtractedQuestion] = []

    async def flush() -> None:
        if batch:
            corrected.extend(await _correct_batch(batch, textbook_text))
            batch.clear()

    for item in questions:
        if item.comparison is not None:
            await flush()
            corrected.append(item)
            continue
        batch.append(item)
        if len(batch) >= _CORRECT_BATCH:
            await flush()
    await flush()
    return corrected


def recitation_units(textbook_text: str, content_kind: str) -> list[RecitationUnit]:
    """Split textbook text into stanzas (poem) or paragraphs (prose)."""
    if not (textbook_text or "").strip():
        return []
    units: list[RecitationUnit] = []
    blocks = [block.strip() for block in re.split(r"\n\s*\n", textbook_text) if block.strip()]
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if content_kind == "poem":
            if not lines:
                continue
            units.append(RecitationUnit(label=f"Stanza {len(units) + 1}", lines=lines))
        elif len(block.split()) >= 8:
            units.append(
                RecitationUnit(label=f"Paragraph {len(units) + 1}", lines=[" ".join(block.split())])
            )
        if len(units) >= MAX_UNITS:
            break
    return units


_BLANK_RE = re.compile(r"_{2,}|-{2,}|\(\s*\)|\[\s*\]|\bdash\b", re.IGNORECASE)
_EXERCISE_SOURCE_CHARS = 60000
_MAX_EXERCISES = 60

EXERCISE_SYSTEM = """You find language exercises in school material whose answers are printed.

Exercise kinds to look for:
- Fill-in-the-blank items with a blank or dash (prepositions, pronouns,
  metaphors, articles, and similar), shown in the material as ____, ----,
  ( ), or the word "dash".
- Active-to-passive and passive-to-active voice changes.
- Tense changes and other one-line sentence transformations with a printed
  answer, including handwritten answers in a notebook.

Rules:
- Only return an exercise when its answer is printed in the material (in the
  textbook or written by hand in the notes). Never solve an exercise yourself.
- `question` copies the task exactly as printed, keeping the blank marker.
  When the task is only an instruction ("Change to passive voice"), include
  the instruction and the sentence together.
- `answer` copies the printed answer exactly. When several answers are
  printed with slashes (for example "over/on"), put the first one in
  `answer` and list every printed alternative in `key_points`.
- Never invent an answer option that is not printed.

Return ONLY JSON in this shape:
{"items": [{"question": "...", "answer": "...", "key_points": ["..."]}]}
No prose outside the JSON.
"""


def normalize_cloze_prompt(text: str) -> str:
    """Write every blank marker as the word "dash" so it can be read aloud."""
    if not _BLANK_RE.search(text or ""):
        return text
    return re.sub(r"\s+", " ", _BLANK_RE.sub("dash", text)).strip()


def is_cloze_question(question: str, answer: str) -> bool:
    """A fill-blank item: the prompt has a blank and the answer is short."""
    return bool(_BLANK_RE.search(question or "")) and 1 <= len((answer or "").split()) <= 4


def _normalize_cloze_prompts(
    questions: list[ExtractedQuestion],
) -> list[ExtractedQuestion]:
    return [
        replace(item, question=normalize_cloze_prompt(item.question))
        if is_cloze_question(item.question, item.answer)
        else item
        for item in questions
    ]


def _parse_exercises_split(
    raw: object,
) -> tuple[list[ExtractedQuestion], list[ExtractedQuestion]]:
    """Split parsed exercises into normal exercises and curveball leftovers.

    Entries the model tagged recite/other/unknown fit nowhere else; they go
    to the curveball section (recite shape, or cloze when the prompt has a
    blank). Everything else keeps the legacy exercise behaviour.
    """
    items: list[ExtractedQuestion] = []
    leftovers: list[ExtractedQuestion] = []
    if not isinstance(raw, list):
        return items, leftovers
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        question = str(entry.get("question") or "").strip()
        answer = str(entry.get("answer") or "").strip()[:6000]
        if not question or not answer:
            continue
        question = normalize_cloze_prompt(question)
        raw_kind = str(entry.get("kind") or "").strip().lower()
        raw_points = entry.get("key_points")
        points = (
            [_clean(point, 360) for point in raw_points if isinstance(point, str)][:8]
            if isinstance(raw_points, list)
            else []
        )
        points = [point for point in points if normalize(point) != normalize(answer)]
        cloze = is_cloze_question(str(entry.get("question") or ""), answer)
        # Printed alternatives are accepted spellings of the one blank, not
        # separate required points: keep them out of key_points.
        alternatives = list(dict.fromkeys(points))[:7] if cloze else []
        if cloze:
            points = [answer]
        else:
            points = _still_present(points, answer) or [answer[:120]]
        kind = "cloze" if cloze else ("recite" if raw_kind == "recite" else "transform")
        item = ExtractedQuestion(
            question=question,
            answer=answer,
            key_points=list(dict.fromkeys(points))[:8],
            required_words=answer.split()[:15] if cloze else [],
            source_question=question,
            source_answer=answer,
            accepts=alternatives,
            kind=kind,
        )
        if raw_kind in ("recite", "other", "unknown", "misc"):
            item.kind = "cloze" if cloze else "recite"
            leftovers.append(item)
        else:
            items.append(item)
        if len(items) + len(leftovers) >= _MAX_EXERCISES:
            break
    return items, leftovers


def _parse_exercises(raw: object) -> list[ExtractedQuestion]:
    return _parse_exercises_split(raw)[0]


async def _extract_exercises_split(
    source_text: str,
) -> tuple[list[ExtractedQuestion], list[ExtractedQuestion]]:
    """Pull printed exercises, separating curveball leftovers."""
    source = (source_text or "").strip()[:_EXERCISE_SOURCE_CHARS]
    if len(source) < 20:
        return [], []
    data = await chat_json(
        EXERCISE_SYSTEM,
        f"Material:\n\n{source}",
        max_tokens=4000,
        temperature=0.0,
        timeout_s=120.0,
    )
    if not data:
        return [], []
    return _parse_exercises_split(data.get("items"))


async def extract_exercises(source_text: str) -> list[ExtractedQuestion]:
    """Pull fill-blank and transformation exercises that carry printed answers."""
    return (await _extract_exercises_split(source_text))[0]


CURVEBALL_SYSTEM = """You create unseen practice questions from a textbook passage.

Create at most 6 items, mixing two kinds:
- kind "recite": a twist question the child answers by retelling the passage
  in their own words, for example "Explain in your own words why X happened."
  `answer` is 1-3 sentences copied from the passage. `key_points` are 3-8
  short phrases copied from the passage that the answer must contain.
- kind "cloze": take one sentence from the passage and replace one word with
  the word "dash". `question` is that sentence. `answer` is the replaced
  word. `key_points` is [answer]. List any other wording the passage itself
  allows in `accepts`; otherwise leave it empty.

Rules:
- Every answer word and key point must appear in the passage. Never invent
  facts, names, or numbers that are not in the passage.
- Prefer twists: ask "why", "what would happen if", or a changed detail,
  rather than copying a question the passage already asks.
- Never repeat a fill-blank the notes already printed when you can tell.

Return ONLY JSON in this shape:
{"items": [{"question": "...", "answer": "...", "key_points": ["..."], "kind": "recite|cloze", "accepts": ["..."]}]}
No prose outside the JSON.
"""


def _curveball_entry(entry: dict, haystack: str) -> ExtractedQuestion | None:
    """One generated twist, kept only if the textbook grounds every part."""
    question = _clean(entry.get("question"), 1500)
    answer = str(entry.get("answer") or "").strip()[:6000]
    if not question or not answer:
        return None
    raw_kind = str(entry.get("kind") or "").strip().lower()
    raw_points = entry.get("key_points")
    points = (
        [_clean(point, 360) for point in raw_points if isinstance(point, str)][:8]
        if isinstance(raw_points, list)
        else []
    )
    if raw_kind == "cloze" or is_cloze_question(question, answer):
        if normalize(answer) not in haystack:
            return None
        points = [answer]
        accepts = [
            _clean(value, 120)
            for value in (entry.get("accepts") or [])
            if isinstance(value, str)
            and _clean(value, 120)
            and normalize(value) in haystack
        ][:7]
        kind = "cloze"
    else:
        # The whole answer must be copied from the passage, and every
        # retained point must appear in both the passage and the answer.
        # Copied phrases beside an invented date or name fail here.
        answer_norm = normalize(answer)
        if answer_norm not in haystack:
            return None
        points = [
            point
            for point in points
            if normalize(point) in haystack and normalize(point) in answer_norm
        ]
        if not points:
            return None
        accepts = []
        kind = "recite"
    return ExtractedQuestion(
        question=normalize_cloze_prompt(question) if kind == "cloze" else question,
        answer=answer,
        key_points=list(dict.fromkeys(points))[:8],
        required_words=answer.split()[:15] if kind == "cloze" else [],
        source_question=question,
        source_answer=answer,
        accepts=accepts,
        kind=kind,
    )


def _parse_curveball(raw: object, textbook_text: str) -> list[ExtractedQuestion]:
    """Validate generated twists against the textbook they came from."""
    items: list[ExtractedQuestion] = []
    if not isinstance(raw, list) or not (textbook_text or "").strip():
        return items
    haystack = normalize(textbook_text)
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        item = _curveball_entry(entry, haystack)
        if item is not None:
            items.append(item)
        if len(items) >= 12:
            break
    return items


async def _generate_curveball(textbook_text: str) -> list[ExtractedQuestion]:
    """Create twist questions from the textbook for the curveball section."""
    source = (textbook_text or "").strip()[:_TEXTBOOK_CONTEXT_CHARS]
    if len(source) < 200:
        return []
    data = await chat_json(
        CURVEBALL_SYSTEM,
        f"Textbook:\n\n{source}",
        max_tokens=3000,
        temperature=0.0,
        timeout_s=120.0,
    )
    if not data:
        return []
    return _parse_curveball(data.get("items"), source)


def _dedupe_exercises(
    exercises: list[ExtractedQuestion], existing: list[ExtractedQuestion]
) -> list[ExtractedQuestion]:
    seen = {normalize(item.question) for item in existing}
    kept: list[ExtractedQuestion] = []
    for item in exercises:
        key = normalize(item.question)
        if key in seen:
            continue
        seen.add(key)
        kept.append(item)
    return kept


def _attribute_pages(
    items: list[ExtractedQuestion], transcripts: list[str]
) -> list[ExtractedQuestion]:
    """Tag each item with the uploaded page whose transcript contains it."""
    haystacks = [normalize(text) for text in transcripts]
    for item in items:
        needles = [
            normalize(item.source_answer or item.answer)[:200],
            normalize(item.answer)[:200],
        ]
        for needle in needles:
            if not needle:
                continue
            for index, haystack in enumerate(haystacks, start=1):
                if needle in haystack:
                    item.page_index = index
                    break
            if item.page_index:
                break
    return items


async def enrich_material(
    transcripts: list[str], questions: list[ExtractedQuestion]
) -> EnrichedMaterial:
    """Run segregation, correction, and unit splitting for one upload."""
    kinds, keys, content_kind, glossary = await segregate_pages(transcripts)
    primary = primary_chapter(kinds, keys)
    textbook_text = assemble_textbook(transcripts, kinds, keys, primary)
    corrected = _normalize_cloze_prompts(await correct_questions(questions, textbook_text))
    exercises, leftovers = await _extract_exercises_split("\n\n".join(transcripts))
    exercises = _dedupe_exercises(exercises, corrected)
    curveball = _dedupe_exercises(
        [*leftovers, *(await _generate_curveball(textbook_text))],
        [*corrected, *exercises],
    )[:12]
    corrected = _attribute_pages(corrected, transcripts)
    exercises = _attribute_pages(exercises, transcripts)
    curveball = _attribute_pages(curveball, transcripts)
    return EnrichedMaterial(
        pages=[
            PageInfo(index=i + 1, kind=kinds[i], transcript=text, chapter_key=keys[i])
            for i, text in enumerate(transcripts)
        ],
        textbook_text=textbook_text,
        content_kind=content_kind,
        glossary=glossary,
        units=recitation_units(textbook_text, content_kind),
        questions=corrected,
        exercises=exercises,
        curveball=curveball,
        chapters=chapter_groups(keys, primary),
    )


__all__ = [
    "CONTENT_KINDS",
    "PAGE_KINDS",
    "EnrichedMaterial",
    "GlossaryPair",
    "PageInfo",
    "RecitationUnit",
    "ChapterGroup",
    "assemble_textbook",
    "chapter_groups",
    "correct_questions",
    "enrich_material",
    "extract_exercises",
    "is_cloze_question",
    "normalize_cloze_prompt",
    "primary_chapter",
    "rasterize_pdf",
    "recitation_units",
    "segregate_pages",
    "split_page_transcripts",
]
