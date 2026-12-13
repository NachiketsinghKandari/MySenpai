"""Tests for the second-stage upload pipeline (segregate/correct/structure)."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.content import material_pipeline as pipeline
from app.content.ingestion import Comparison, ComparisonSide, ExtractedQuestion
from app.database import SessionLocal
from app.database_models import Chapter, MaterialImage, Question, User


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": "meera@mysenpai.app", "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# --- split_page_transcripts ---------------------------------------------------


def test_split_page_transcripts_reads_markers_in_order():
    joined = "--- Page 1 ---\nFirst page text.\n\n--- Page 2 ---\nSecond page."
    assert pipeline.split_page_transcripts(joined) == [
        "First page text.",
        "Second page.",
    ]


def test_split_page_transcripts_handles_unreadable_and_plain_text():
    joined = "--- Page 1 (unreadable) ---\n\n--- Page 2 ---\nReadable."
    assert pipeline.split_page_transcripts(joined) == ["", "Readable."]
    assert pipeline.split_page_transcripts("just pasted text") == ["just pasted text"]
    assert pipeline.split_page_transcripts("  ") == []


# --- recitation_units --------------------------------------------------------


def test_recitation_units_split_poem_into_stanzas():
    text = "Rain is falling gently\nOn the green green ground\n\nSing sing sing\nAll day long"
    units = pipeline.recitation_units(text, "poem")
    assert [unit.label for unit in units] == ["Stanza 1", "Stanza 2"]
    assert units[0].lines == ["Rain is falling gently", "On the green green ground"]
    assert units[1].text == "Sing sing sing\nAll day long"


def test_recitation_units_split_prose_into_paragraphs_and_skip_tiny_blocks():
    text = (
        "The river flows slowly through the village and past the old stone bridge.\n\n"
        "Short.\n\n"
        "Children gather on its banks every morning to watch the boats go by."
    )
    units = pipeline.recitation_units(text, "prose")
    assert [unit.label for unit in units] == ["Paragraph 1", "Paragraph 2"]
    assert pipeline.recitation_units("", "poem") == []


# --- segregate_pages ----------------------------------------------------------


def test_segregate_falls_back_to_notes_when_model_is_absent(monkeypatch):
    async def no_model(system, user, **kwargs):
        return None

    monkeypatch.setattr(pipeline, "chat_json", no_model)
    kinds, keys, content_kind, glossary = asyncio.run(pipeline.segregate_pages(["a", "b"]))
    assert kinds == ["notes", "notes"]
    assert keys == ["chapter-1", "chapter-1"]
    assert content_kind == "prose"
    assert glossary == []


def test_segregate_parses_kinds_glossary_and_dedupes(monkeypatch):
    async def fake(system, user, **kwargs):
        assert "--- Page 1 ---" in user
        return {
            "pages": [
                {"page": 1, "kind": "textbook"},
                {"page": 2, "kind": "notes"},
                {"page": 3, "kind": "stray"},
                {"page": 9, "kind": "textbook"},
            ],
            "content_kind": "poem",
            "glossary": [
                {"word": " उत्सव ", "meaning": "समारोह"},
                {"word": "उत्सव", "meaning": "duplicate entry"},
                {"word": "", "meaning": "nowhere"},
            ],
        }

    monkeypatch.setattr(pipeline, "chat_json", fake)
    kinds, keys, content_kind, glossary = asyncio.run(
        pipeline.segregate_pages(["t1", "n1", "s1"])
    )
    assert kinds == ["textbook", "notes", "stray"]
    assert keys == ["chapter-1", "chapter-1", "chapter-1"]
    assert content_kind == "poem"
    assert [(pair.word, pair.meaning) for pair in glossary] == [("उत्सव", "समारोह")]


def test_assemble_textbook_keeps_only_textbook_pages_in_order():
    text = pipeline.assemble_textbook(
        ["book one", "handwritten", "book two", ""], ["textbook", "notes", "textbook", "textbook"]
    )
    assert text == "book one\n\nbook two"


# --- correct_questions --------------------------------------------------------


def _mangalyaan_item() -> ExtractedQuestion:
    return ExtractedQuestion(
        question="What is the meaning of the word Mangalyaan?",
        answer="The word Mangal means mass and yaan means craft.",
        key_points=["Mangal means mass", "yaan means craft"],
        required_words=["mass"],
        source_question="What is the meaning of the word Mangalyaan?",
        source_answer="The word Mangal means mass and yaan means craft.",
    )


def test_correct_questions_fixes_spelling_and_keeps_original(monkeypatch):
    async def fake(system, user, **kwargs):
        assert "means mass" in user  # the handwritten original reached the model
        return {
            "items": [
                {
                    "index": 0,
                    "question": "What is the meaning of the word Mangalyaan?",
                    "answer": "The word Mangal means Mars and yaan means craft.",
                    "key_points": ["Mangal means Mars", "yaan means craft"],
                }
            ]
        }

    monkeypatch.setattr(pipeline, "chat_json", fake)
    original = _mangalyaan_item()
    [fixed] = asyncio.run(pipeline.correct_questions([original], "Mangal means Mars"))
    assert fixed.answer == "The word Mangal means Mars and yaan means craft."
    assert fixed.source_answer == "The word Mangal means mass and yaan means craft."
    assert fixed.needs_review is True
    assert fixed.source_key_points == ["Mangal means mass", "yaan means craft"]
    assert fixed.source_required_words == ["mass"]
    assert fixed.required_words == []
    assert fixed.key_points == ["Mangal means Mars", "yaan means craft"]
    # The caller's item is never mutated in place.
    assert original.answer.endswith("means mass and yaan means craft.")


def test_correct_questions_noops_without_model_json(monkeypatch):
    async def no_model(system, user, **kwargs):
        return None

    monkeypatch.setattr(pipeline, "chat_json", no_model)
    original = _mangalyaan_item()
    [result] = asyncio.run(pipeline.correct_questions([original], ""))
    assert result is original


def test_correct_questions_never_touches_comparisons(monkeypatch):
    async def must_not_be_called(system, user, **kwargs):  # pragma: no cover
        raise AssertionError("comparison items must skip correction")

    monkeypatch.setattr(pipeline, "chat_json", must_not_be_called)
    item = ExtractedQuestion(
        question="Distinguish between a solid and a liquid.",
        answer="Solid: holds its shape. Liquid: flows.",
        comparison=Comparison(
            left=ComparisonSide(label="Solid", points=["holds its shape"]),
            right=ComparisonSide(label="Liquid", points=["flows"]),
        ),
    )
    [result] = asyncio.run(pipeline.correct_questions([item], "textbook"))
    assert result is item


# --- import endpoint ----------------------------------------------------------


def _question_payload() -> dict:
    return {
        "question": "What is photosynthesis?",
        "answer": "Photosynthesis is how green plants make food using sunlight, water and carbon dioxide.",
        "key_points": ["green plants make food", "sunlight"],
    }


def test_import_stores_textbook_glossary_units_and_discards(client: TestClient):
    headers = _login(client)
    with SessionLocal() as db:
        meera = db.scalar(select(User).where(User.email == "meera@mysenpai.app"))
        assert meera is not None
        for index in (1, 2):
            db.add(
                MaterialImage(
                    user_id=meera.id,
                    upload_id="mat-pipeline-test",
                    object_key=f"materials/test/pipeline-{index}.jpg",
                    content_type="image/jpeg",
                    storage_backend="local",
                    byte_size=10,
                    original_name=f"page{index}.jpg",
                    page_index=index,
                    page_kind="notes",
                )
            )
        db.commit()

    response = client.post(
        "/api/materials/import",
        headers=headers,
        json={
            "title": "Pipeline chapter",
            "subject_id": "sub-science-7",
            "upload_id": "mat-pipeline-test",
            "questions": [_question_payload()],
            "textbook_text": "Photosynthesis is the process by which plants make food.",
            "content_kind": "prose",
            "glossary": [{"word": "photosynthesis", "meaning": "making food using light"}],
            "units": [
                {"label": "Paragraph 1", "lines": ["Photosynthesis is the process by which plants make food."]}
            ],
            "discarded_page_indexes": [2],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["unit_count"] == 1
    assert body["image_count"] == 1

    with SessionLocal() as db:
        chapter = db.get(Chapter, body["chapter_id"])
        assert chapter is not None
        assert chapter.textbook_text.startswith("Photosynthesis is the process")
        assert chapter.content_kind == "prose"
        assert chapter.glossary == [
            {"word": "photosynthesis", "meaning": "making food using light"}
        ]
        questions = db.scalars(
            select(Question).where(Question.chapter_id == chapter.id).order_by(Question.number)
        ).all()
        assert [q.kind for q in questions] == ["recall", "recite"]
        assert questions[1].prompt == "Recite paragraph 1"
        images = db.scalars(
            select(MaterialImage).where(MaterialImage.upload_id == "mat-pipeline-test")
        ).all()
        by_index = {image.page_index: image for image in images}
        assert by_index[1].discarded is False
        assert by_index[2].discarded is True
        assert by_index[2].chapter_id == chapter.id


def test_import_rejects_unknown_content_kind(client: TestClient):
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Pipeline chapter",
            "subject_id": "sub-science-7",
            "questions": [_question_payload()],
            "content_kind": "essay",
        },
    )
    assert response.status_code == 400, response.text
    assert "prose or poem" in response.json()["detail"]


# --- cloze / exercises ---------------------------------------------------------


def test_normalize_cloze_prompt_writes_dash_for_every_blank_marker():
    assert (
        pipeline.normalize_cloze_prompt("The cat jumped ____ the table.")
        == "The cat jumped dash the table."
    )
    assert (
        pipeline.normalize_cloze_prompt("She put the book ( ) the shelf.")
        == "She put the book dash the shelf."
    )
    assert pipeline.normalize_cloze_prompt("No blank here.") == "No blank here."


def test_is_cloze_question_needs_blank_and_short_answer():
    assert pipeline.is_cloze_question("Jumped ____ the table.", "over")
    assert pipeline.is_cloze_question("Jumped dash the table.", "on")
    assert not pipeline.is_cloze_question("Jumped ____ the table.", "A very long answer here now")
    assert not pipeline.is_cloze_question("What jumped?", "over")


def test_extract_exercises_normalizes_cloze_and_keeps_printed_alternatives(monkeypatch):
    async def fake(system, user, **kwargs):
        return {
            "items": [
                {
                    "question": "The cat jumped ____ the table.",
                    "answer": "over",
                    "key_points": ["over", "on"],
                },
                {
                    "question": "Change to passive voice: She writes a letter.",
                    "answer": "A letter is written by her.",
                    "key_points": ["A letter is written by her"],
                },
                {"question": "", "answer": "skipped"},
            ]
        }

    monkeypatch.setattr(pipeline, "chat_json", fake)
    items = asyncio.run(pipeline.extract_exercises("material with printed exercises"))
    assert [item.question for item in items] == [
        "The cat jumped dash the table.",
        "Change to passive voice: She writes a letter.",
    ]
    assert items[0].key_points == ["over"]
    assert items[0].accepts == ["on"]
    assert items[0].required_words == ["over"]
    assert items[1].key_points == ["A letter is written by her."]


def test_extract_exercises_falls_back_to_empty_without_model(monkeypatch):
    async def no_model(system, user, **kwargs):
        return None

    monkeypatch.setattr(pipeline, "chat_json", no_model)
    assert asyncio.run(pipeline.extract_exercises("material with printed exercises")) == []


def test_enrich_dedupes_exercises_against_extracted_questions(monkeypatch):
    existing = ExtractedQuestion(
        question="What is photosynthesis?",
        answer="Photosynthesis is how plants make food.",
        key_points=["plants make food"],
    )

    async def fake(system, user, **kwargs):
        if "sort photographed" in system:
            return {
                "pages": [
                    {"page": 1, "kind": "textbook"},
                    {"page": 2, "kind": "notes"},
                ],
                "content_kind": "prose",
                "glossary": [],
            }
        if "fix a student's" in system:
            return {
                "items": [
                    {
                        "index": 0,
                        "question": existing.question,
                        "answer": existing.answer,
                        "key_points": existing.key_points,
                    }
                ]
            }
        return {
            "items": [
                {"question": existing.question, "answer": existing.answer, "key_points": []},
                {"question": "The cat jumped ____ the table.", "answer": "over", "key_points": ["over"]},
            ]
        }

    monkeypatch.setattr(pipeline, "chat_json", fake)
    enriched = asyncio.run(pipeline.enrich_material(["book page", "notebook page"], [existing]))
    assert len(enriched.questions) == 1
    assert [item.question for item in enriched.exercises] == ["The cat jumped dash the table."]


def test_import_cloze_kind_persists_without_touching_recall(client: TestClient):
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Cloze chapter",
            "subject_id": "sub-science-7",
            "questions": [
                _question_payload(),
                {
                    "question": "The cat jumped dash the table.",
                    "answer": "over",
                    "key_points": ["over"],
                    "accepts": ["on"],
                    "kind": "cloze",
                },
            ],
        },
    )
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        stored = db.scalars(
            select(Question)
            .where(Question.chapter_id == response.json()["chapter_id"])
            .order_by(Question.number)
        ).all()
    assert [q.kind for q in stored] == ["recall", "cloze"]
    assert stored[1].expected_answer == "over"
    assert stored[1].recall_chunks[0]["accepts"] == ["over", "on"]


# --- chapter grouping ----------------------------------------------------------


def test_primary_chapter_prefers_most_textbook_pages_and_groups_order():
    kinds = ["textbook", "notes", "textbook", "textbook"]
    keys = ["gender", "gender", "mangalyaan", "mangalyaan"]
    primary = pipeline.primary_chapter(kinds, keys)
    assert primary == "mangalyaan"
    groups = pipeline.chapter_groups(keys, primary)
    assert [(g.key, g.page_indexes, g.is_primary) for g in groups] == [
        ("mangalyaan", [3, 4], True),
        ("gender", [1, 2], False),
    ]
    text = pipeline.assemble_textbook(
        ["g book", "g notes", "m book one", "m book two"], kinds, keys, primary
    )
    assert text == "m book one\n\nm book two"


# --- PDF rasterizer ------------------------------------------------------------


class _FakePixmap:
    def tobytes(self, kind: str) -> bytes:
        return b"png-bytes"


class _FakePage:
    def __init__(self, width: float = 800, height: float = 1000):
        self.rect = type("Rect", (), {"width": width, "height": height})()

    def get_pixmap(self, dpi=None, matrix=None):
        return _FakePixmap()


class _FakeDocument:
    def __init__(self, pages: int):
        self.page_count = pages
        self._pages = [_FakePage() for _ in range(pages)]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        return iter(self._pages)


def test_rasterize_pdf_renders_pages_and_enforces_cap(monkeypatch):
    import sys
    import types

    fake_module = types.ModuleType("pymupdf")
    fake_module.Matrix = lambda x, y: (x, y)
    fake_module.open = lambda stream, filetype: _FakeDocument(2)  # noqa: ARG005
    monkeypatch.setitem(sys.modules, "pymupdf", fake_module)
    assert pipeline.rasterize_pdf(b"%PDF", max_pages=60) == [
        (b"png-bytes", "image/png"),
        (b"png-bytes", "image/png"),
    ]
    with pytest.raises(ValueError, match="at most"):
        pipeline.rasterize_pdf(b"%PDF", max_pages=1)


def test_rasterize_pdf_without_library_is_a_clear_error(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "pymupdf", None)
    with pytest.raises(ValueError, match="not installed"):
        pipeline.rasterize_pdf(b"%PDF", max_pages=60)


# --- background extract jobs + PDF uploads --------------------------------------


def _install_extract_fakes(monkeypatch, *, explode: bool = False):
    from app.content.ingestion import ExtractionResult
    from app.platform.llm_client import LLMError
    from app.routers import materials

    async def fake_transcribe(images, language=None):
        return "--- Page 1 ---\nThe word Mangal means Mars."

    async def fake_extract(source, **kwargs):
        if explode:
            raise LLMError("model is down")
        return ExtractionResult(
            title="Job chapter",
            questions=[
                ExtractedQuestion(
                    question="What does Mangal mean?",
                    answer="Mangal means Mars.",
                    key_points=["Mangal means Mars"],
                )
            ],
            source_chars=len(source),
        )

    async def fake_enrich(transcripts, questions):
        return pipeline.EnrichedMaterial(
            pages=[pipeline.PageInfo(index=1, kind="notes", transcript="t")],
            textbook_text="The word Mangal means Mars.",
            content_kind="prose",
            questions=questions,
        )

    monkeypatch.setattr(materials, "transcribe_images", fake_transcribe)
    monkeypatch.setattr(materials, "extract_questions", fake_extract)
    monkeypatch.setattr(materials, "enrich_material", fake_enrich)


def test_extract_job_runs_in_background_and_reports_result(client: TestClient, monkeypatch):
    _install_extract_fakes(monkeypatch)
    headers = _login(client)
    response = client.post(
        "/api/materials/extract-job",
        headers=headers,
        data={"title": "Job chapter"},
        files=[("files", ("page.jpg", b"fake-jpeg", "image/jpeg"))],
    )
    assert response.status_code == 200, response.text
    job_id = response.json()["job_id"]
    status = client.get(f"/api/materials/extract-jobs/{job_id}", headers=headers)
    assert status.status_code == 200, status.text
    body = status.json()
    assert body["status"] == "done"
    assert body["result"]["title"] == "Job chapter"
    assert body["result"]["textbook_text"].startswith("The word Mangal")


def test_extract_job_failure_is_reported_for_polling(client: TestClient, monkeypatch):
    _install_extract_fakes(monkeypatch, explode=True)
    headers = _login(client)
    response = client.post(
        "/api/materials/extract-job",
        headers=headers,
        data={"title": "Job chapter"},
        files=[("files", ("page.jpg", b"fake-jpeg", "image/jpeg"))],
    )
    assert response.status_code == 200, response.text
    status = client.get(
        f"/api/materials/extract-jobs/{response.json()['job_id']}", headers=headers
    )
    assert status.json()["status"] == "failed"
    assert "model is down" in status.json()["error"]


def test_pdf_upload_is_rasterized_into_pages(client: TestClient, monkeypatch):
    _install_extract_fakes(monkeypatch)
    from app.routers import materials

    monkeypatch.setattr(
        materials,
        "rasterize_pdf",
        lambda data, max_pages: [(b"png-1", "image/png"), (b"png-2", "image/png")],
    )
    response = client.post(
        "/api/materials/extract",
        headers=_login(client),
        data={"title": "PDF chapter"},
        files=[("files", ("chapter.pdf", b"%PDF-fake", "application/pdf"))],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["images"]) == 2
    assert body["images"][0]["page_index"] == 1


# --- Greptile review fixes -----------------------------------------------------


def test_short_cloze_answer_imports(client: TestClient):
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Short cloze chapter",
            "subject_id": "sub-science-7",
            "questions": [
                {
                    "question": "The cat is dash the table.",
                    "answer": "in",
                    "key_points": ["in"],
                    "accepts": ["on"],
                    "kind": "cloze",
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        stored = db.scalars(
            select(Question).where(Question.chapter_id == response.json()["chapter_id"])
        ).all()
    assert stored[0].kind == "cloze"
    assert stored[0].recall_chunks[0]["accepts"] == ["in", "on"]


def test_cloze_stopword_answer_matches_only_for_cloze_kind():
    from types import SimpleNamespace

    from app.tutor.pedagogy.grading import assess_chunks

    chunks = [{"label": "in", "spoken": "in", "accepts": ["in", "on"]}]
    cloze = SimpleNamespace(kind="cloze", recall_chunks=chunks, traps=[])
    recall = SimpleNamespace(kind="recall", recall_chunks=chunks, traps=[])
    assert assess_chunks(cloze, "in")["in"] == "correct"
    assert assess_chunks(cloze, "on")["in"] == "correct"
    assert assess_chunks(recall, "in")["in"] == "missing"


def test_recitation_preserves_long_and_repeated_lines(client: TestClient):
    long_line = " ".join(["river"] * 150)
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Poem chapter",
            "subject_id": "sub-science-7",
            "questions": [_question_payload()],
            "units": [
                {
                    "label": "Stanza 1",
                    "lines": ["Sing sing sing", long_line, "Sing sing sing", "Sing sing sing"],
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["unit_count"] >= 1
    with SessionLocal() as db:
        stored = db.scalars(
            select(Question)
            .where(Question.chapter_id == response.json()["chapter_id"], Question.kind == "recite")
            .order_by(Question.number)
        ).all()
    joined = "\n".join(q.expected_answer for q in stored)
    assert long_line in joined
    assert joined.count("Sing sing sing") == 3


def test_stale_job_expires_on_status_read(client: TestClient):
    from datetime import datetime, timedelta, timezone

    from app.database_models import UploadJob

    headers = _login(client)
    with SessionLocal() as db:
        meera = db.scalar(select(User).where(User.email == "meera@mysenpai.app"))
        assert meera is not None
        old = datetime.now(timezone.utc) - timedelta(minutes=50)
        job = UploadJob(
            user_id=meera.id,
            upload_id="mat-stale",
            status="running",
            stage="reading",
            created_at=old,
            updated_at=old,
        )
        db.add(job)
        db.commit()
        job_id = job.id
    status = client.get(f"/api/materials/extract-jobs/{job_id}", headers=headers)
    assert status.status_code == 200, status.text
    assert status.json()["status"] == "failed"
    assert "interrupted" in status.json()["error"]


def test_attribute_pages_finds_containing_transcript():
    found = ExtractedQuestion(
        question="What does Mangal mean?",
        answer="Mangal means Mars.",
        source_answer="Mangal means Mars.",
    )
    missing = ExtractedQuestion(question="Other?", answer="Not on any page here.")
    pipeline._attribute_pages([found, missing], ["Unrelated first page.", "Answer: Mangal means Mars."])
    assert found.page_index == 2
    assert missing.page_index == 0


def test_rasterize_pdf_rejects_huge_page(monkeypatch):
    import sys
    import types

    class HugeDocument:
        page_count = 1

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __iter__(self):
            return iter([_FakePage(width=4000, height=1000)])

    fake_module = types.ModuleType("pymupdf")
    fake_module.open = lambda stream, filetype: HugeDocument()  # noqa: ARG005
    monkeypatch.setitem(sys.modules, "pymupdf", fake_module)
    with pytest.raises(ValueError, match="too large"):
        pipeline.rasterize_pdf(b"%PDF", max_pages=60)


# --- Chapter sections: curveball, speech, narration, submissions --------------


def _student_login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": "aryan@mysenpai.app", "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _delete_chapter(chapter_id: str) -> None:
    from app.database_models import ChapterSubmission

    with SessionLocal() as db:
        for row in db.scalars(
            select(ChapterSubmission).where(ChapterSubmission.chapter_id == chapter_id)
        ).all():
            db.delete(row)
        chapter = db.get(Chapter, chapter_id)
        if chapter:
            db.delete(chapter)
        db.commit()


def test_exercise_leftovers_become_curveball():
    exercises, leftovers = pipeline._parse_exercises_split(
        [
            {"question": "The cat is dash the mat.", "answer": "on", "key_points": ["on"], "kind": "cloze"},
            {"question": "Why did the river flood?", "answer": "Heavy rain filled the river banks.", "key_points": ["heavy rain"], "kind": "recite"},
            {"question": "Odd one out?", "answer": "Something else entirely here.", "key_points": ["something"], "kind": "other"},
        ]
    )
    assert [item.kind for item in exercises] == ["cloze"]
    assert [item.kind for item in leftovers] == ["recite", "recite"]


def test_curveball_twists_must_come_from_the_textbook():
    textbook = (
        "The river flooded because heavy rain filled its banks in July. "
        "Villagers moved boats to higher ground."
    )
    items = pipeline._parse_curveball(
        [
            {"question": "The river flooded because heavy rain dash its banks.", "answer": "filled", "key_points": ["filled"], "kind": "cloze", "accepts": ["filled", "poured"]},
            {"question": "The dam held back the sea.", "answer": "waves", "key_points": ["waves"], "kind": "cloze"},
            {"question": "Why did villagers move boats?", "answer": "Villagers moved boats to higher ground.", "key_points": ["higher ground", "not in the answer at all"], "kind": "recite"},
            {"question": "Invented fact?", "answer": "The moon landing happened in the village.", "key_points": ["moon landing"], "kind": "recite"},
            {"question": "When did villagers move boats?", "answer": "Villagers moved boats to higher ground in 1999.", "key_points": ["higher ground"], "kind": "recite"},
            {"question": "No points?", "answer": "Villagers moved boats to higher ground.", "key_points": [], "kind": "recite"},
        ],
        textbook,
    )
    assert [item.kind for item in items] == ["cloze", "recite"]
    # Only accepts that appear in the textbook survive.
    assert items[0].accepts == ["filled"]
    # Points must appear in the answer as well as the passage.
    assert items[1].key_points == ["higher ground"]


def test_speech_parts_bullets_and_prose():
    from app.content.unit_import import speech_parts

    bullets = speech_parts("- Water is life\n- Trees give shade\nand clean air")
    assert [prompt for prompt, _lines, _points in bullets] == ["Speech point 1", "Speech point 2"]
    assert "and clean air" in bullets[1][1][0]
    prose = speech_parts("First paragraph of the speech.\n\nSecond paragraph follows here.")
    assert prose
    assert all(prompt.startswith("Recite your speech") for prompt, _l, _p in prose)


def test_narration_paragraphs_chunk_long_blocks():
    from app.routers.chapter_additions import _narration_paragraphs

    long_block = " ".join(["word"] * 300)
    paragraphs = _narration_paragraphs(f"Short one.\n\n{long_block}")
    assert paragraphs[0] == "Short one."
    assert all(len(paragraph) <= 800 for paragraph in paragraphs[1:])
    assert " ".join(paragraphs[1:]) == long_block


def test_speech_import_creates_private_speech_questions(client: TestClient):
    response = client.post(
        "/api/materials/import-speech",
        headers=_student_login(client),
        json={
            "title": "My speech on water",
            "subject_id": "sub-science-7",
            "text": (
                "- Water is precious for every living thing on earth\n"
                "- We must stop wasting water at home and school\n"
                "- Save water today for a better tomorrow"
            ),
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["part_count"] == 3
    try:
        with SessionLocal() as db:
            chapter = db.get(Chapter, body["chapter_id"])
            assert chapter.visibility == "personal"
            stored = db.scalars(
                select(Question).where(Question.chapter_id == chapter.id)
            ).all()
        assert [question.kind for question in stored] == ["speech"] * 3
    finally:
        _delete_chapter(body["chapter_id"])


def _import_chapter(client: TestClient, headers: dict[str, str], **extra) -> str:
    payload = {
        "title": "Section modes chapter",
        "subject_id": "sub-science-7",
        "questions": [_question_payload()],
        "textbook_text": "Original textbook paragraph about plants and sunlight.",
        "glossary": [{"word": "leaf", "meaning": "part of plant"}],
    }
    payload.update(extra)
    response = client.post("/api/materials/import", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()["chapter_id"]


def test_existing_chapter_import_modes_and_student_refusal(client: TestClient):
    headers = _login(client)
    chapter_id = _import_chapter(client, headers)
    try:
        second = client.post(
            "/api/materials/import",
            headers=headers,
            json={
                "title": "Ignored title",
                "chapter_id": chapter_id,
                "subject_id": "sub-science-7",
                "questions": [
                    {
                        "question": "What do the roots do?",
                        "answer": "Roots drink water from the soil.",
                        "key_points": ["drink water"],
                    }
                ],
                "textbook_text": "Replaced textbook paragraph about roots.",
                "glossary": [{"word": "root", "meaning": "underground part"}],
                "section_modes": {
                    "textbook": "replace",
                    "questions": "append",
                    "glossary": "append",
                },
            },
        )
        assert second.status_code == 200, second.text
        assert second.json()["chapter_id"] == chapter_id
        assert second.json()["question_count"] == 1
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            assert chapter.textbook_text == "Replaced textbook paragraph about roots."
            assert {pair["word"] for pair in chapter.glossary} == {"leaf", "root"}
            numbers = [
                question.number
                for question in db.scalars(
                    select(Question)
                    .where(Question.chapter_id == chapter_id)
                    .order_by(Question.number)
                ).all()
            ]
        assert numbers == [1, 2]
        refused = client.post(
            "/api/materials/import",
            headers=_student_login(client),
            json={
                "title": "Student attempt",
                "chapter_id": chapter_id,
                "subject_id": "sub-science-7",
                "questions": [_question_payload()],
            },
        )
        assert refused.status_code == 403, refused.text
    finally:
        _delete_chapter(chapter_id)


def test_student_submission_approved_appends_to_chapter(client: TestClient):
    teacher = _login(client)
    chapter_id = _import_chapter(client, teacher)
    try:
        created = client.post(
            "/api/materials/submissions",
            headers=_student_login(client),
            json={
                "chapter_id": chapter_id,
                "payload": {
                    "title": "Student addition",
                    "subject_id": "sub-science-7",
                    "questions": [_question_payload()],
                },
            },
        )
        assert created.status_code == 201, created.text
        submission_id = created.json()["id"]
        listing = client.get(
            f"/api/materials/chapters/{chapter_id}/submissions", headers=teacher
        )
        assert listing.status_code == 200, listing.text
        assert [row["status"] for row in listing.json()] == ["pending"]
        approved = client.post(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}/approve",
            headers=teacher,
            json={"section_modes": {"questions": "append"}},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"
        with SessionLocal() as db:
            count = len(
                db.scalars(
                    select(Question).where(Question.chapter_id == chapter_id)
                ).all()
            )
        assert count == 2
        again = client.post(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}/approve",
            headers=teacher,
            json={},
        )
        assert again.status_code == 409, again.text
    finally:
        _delete_chapter(chapter_id)


def test_narration_endpoint_returns_textbook_paragraphs(client: TestClient):
    headers = _login(client)
    chapter_id = _import_chapter(
        client, headers, textbook_text="First paragraph here.\n\nSecond paragraph follows."
    )
    try:
        response = client.get(
            f"/api/materials/chapters/{chapter_id}/narration", headers=headers
        )
        assert response.status_code == 200, response.text
        assert response.json()["paragraphs"] == [
            "First paragraph here.",
            "Second paragraph follows.",
        ]
    finally:
        _delete_chapter(chapter_id)


def _chapter_rows(chapter_id: str) -> list[Question]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(Question)
                .where(Question.chapter_id == chapter_id)
                .order_by(Question.number)
            ).all()
        )


def _reimport(client, headers, chapter_id, *, questions, curveball, modes):
    response = client.post(
        "/api/materials/import",
        headers=headers,
        json={
            "title": "Section replace",
            "chapter_id": chapter_id,
            "subject_id": "sub-science-7",
            "questions": questions,
            "curveball": curveball,
            "section_modes": modes,
        },
    )
    assert response.status_code == 200, response.text
    return response


def test_section_replace_only_touches_its_own_section(client: TestClient):
    headers = _login(client)
    chapter_id = _import_chapter(
        client,
        headers,
        questions=[
            {
                "question": "What do leaves do?",
                "answer": "Leaves make food for the plant.",
                "key_points": ["make food"],
            }
        ],
        units=[
            {
                "label": "Paragraph 1",
                "lines": ["Plants are green.", "Leaves catch sunlight."],
            }
        ],
        curveball=[
            {
                "question": "Why twist one?",
                "answer": "Because leaves catch sunlight for food.",
                "key_points": ["catch sunlight"],
                "kind": "recite",
            }
        ],
    )
    try:
        rows = _chapter_rows(chapter_id)
        assert [(row.section, row.kind) for row in rows] == [
            ("questions", "recall"),
            ("curveball", "recite"),
            ("units", "recite"),
        ]
        _reimport(
            client,
            headers,
            chapter_id,
            questions=[_question_payload()],
            curveball=[
                {
                    "question": "Why twist two?",
                    "answer": "Because roots drink water from soil.",
                    "key_points": ["drink water"],
                    "kind": "recite",
                }
            ],
            modes={
                "textbook": "keep",
                "questions": "keep",
                "glossary": "keep",
                "units": "keep",
                "curveball": "replace",
            },
        )
        rows = _chapter_rows(chapter_id)
        prompts = [row.prompt for row in rows]
        assert "What do leaves do?" in prompts
        assert "Why twist one?" not in prompts
        assert "Why twist two?" in prompts
        assert any(prompt.startswith("Recite") for prompt in prompts)
        assert [row.number for row in rows] == list(range(1, len(rows) + 1))

        _reimport(
            client,
            headers,
            chapter_id,
            questions=[
                {
                    "question": "What do roots do?",
                    "answer": "Roots drink water from the soil.",
                    "key_points": ["drink water"],
                }
            ],
            curveball=[],
            modes={
                "textbook": "keep",
                "questions": "replace",
                "glossary": "keep",
                "units": "keep",
                "curveball": "keep",
            },
        )
        rows = _chapter_rows(chapter_id)
        prompts = [row.prompt for row in rows]
        assert "What do leaves do?" not in prompts
        assert "What do roots do?" in prompts
        assert "Why twist two?" in prompts
        assert any(prompt.startswith("Recite") for prompt in prompts)
        assert [row.number for row in rows] == list(range(1, len(rows) + 1))
    finally:
        _delete_chapter(chapter_id)


def test_student_submission_modes_are_teacher_only(client: TestClient):
    teacher = _login(client)
    chapter_id = _import_chapter(client, teacher)
    try:
        student = _student_login(client)
        created = client.post(
            "/api/materials/submissions",
            headers=student,
            json={
                "chapter_id": chapter_id,
                "payload": {
                    "title": "Student addition",
                    "subject_id": "sub-science-7",
                    "questions": [_question_payload()],
                    "textbook_text": "Student replacement textbook text.",
                    "section_modes": {
                        "textbook": "replace",
                        "questions": "replace",
                    },
                },
            },
        )
        assert created.status_code == 201, created.text
        submission_id = created.json()["id"]
        detail = client.get(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}",
            headers=teacher,
        )
        assert detail.status_code == 200, detail.text
        assert detail.json()["textbook_text"] == "Student replacement textbook text."
        assert detail.json()["questions"][0]["question"] == "What is photosynthesis?"
        refused = client.get(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}",
            headers=student,
        )
        assert refused.status_code == 403, refused.text
        approved = client.post(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}/approve",
            headers=teacher,
            json={},
        )
        assert approved.status_code == 200, approved.text
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            # The student's replace choices were discarded: textbook kept,
            # questions appended.
            assert (
                chapter.textbook_text
                == "Original textbook paragraph about plants and sunlight."
            )
        assert len(_chapter_rows(chapter_id)) == 2
    finally:
        _delete_chapter(chapter_id)


def test_submission_to_a_teacherless_chapter_is_refused(client: TestClient):
    with SessionLocal() as db:
        db.add(
            Chapter(
                id="chp-submission-no-teacher-test",
                subject_id="sub-science-7",
                class_level="Class 7",
                title="Library chapter",
                summary="No teacher owns this.",
                language="en",
                published=True,
                teacher_id=None,
                visibility="library",
                sort_order=96,
            )
        )
        db.commit()
    try:
        response = client.post(
            "/api/materials/submissions",
            headers=_student_login(client),
            json={
                "chapter_id": "chp-submission-no-teacher-test",
                "payload": {
                    "title": "Student addition",
                    "subject_id": "sub-science-7",
                    "questions": [_question_payload()],
                },
            },
        )
        assert response.status_code == 400, response.text
    finally:
        with SessionLocal() as db:
            chapter = db.get(Chapter, "chp-submission-no-teacher-test")
            if chapter:
                db.delete(chapter)
                db.commit()


def test_pending_submission_survives_many_decided_ones(client: TestClient):
    from datetime import timedelta

    from app.database_models import ChapterSubmission
    from app.database_models import utcnow

    teacher = _login(client)
    chapter_id = _import_chapter(client, teacher)
    try:
        student_id = "usr-aryan"
        with SessionLocal() as db:
            db.add(
                ChapterSubmission(
                    chapter_id=chapter_id,
                    student_id=student_id,
                    payload={},
                    status="pending",
                    created_at=utcnow() - timedelta(days=30),
                )
            )
            for _ in range(55):
                db.add(
                    ChapterSubmission(
                        chapter_id=chapter_id,
                        student_id=student_id,
                        payload={},
                        status="rejected",
                    )
                )
            db.commit()
        listing = client.get(
            f"/api/materials/chapters/{chapter_id}/submissions", headers=teacher
        )
        assert listing.status_code == 200, listing.text
        rows = listing.json()
        assert rows[0]["status"] == "pending"
        assert sum(1 for row in rows if row["status"] == "pending") == 1
    finally:
        _delete_chapter(chapter_id)


def test_section_only_reimport_needs_no_ordinary_questions(client: TestClient):
    headers = _login(client)
    chapter_id = _import_chapter(client, headers)
    try:
        only_units = client.post(
            "/api/materials/import",
            headers=headers,
            json={
                "title": "Units only",
                "chapter_id": chapter_id,
                "subject_id": "sub-science-7",
                "questions": [],
                "units": [
                    {
                        "label": "Paragraph 1",
                        "lines": ["Plants are green.", "Leaves catch sunlight."],
                    }
                ],
                "section_modes": {"questions": "keep", "units": "append"},
            },
        )
        assert only_units.status_code == 200, only_units.text
        assert only_units.json()["unit_count"] >= 1
        prompts = [row.prompt for row in _chapter_rows(chapter_id)]
        assert "What is photosynthesis?" in prompts
        assert any(prompt.startswith("Recite") for prompt in prompts)
        empty = client.post(
            "/api/materials/import",
            headers=headers,
            json={
                "title": "Nothing at all",
                "chapter_id": chapter_id,
                "subject_id": "sub-science-7",
                "questions": [],
            },
        )
        assert empty.status_code == 400, empty.text
    finally:
        _delete_chapter(chapter_id)


def test_section_only_chapter_detects_language_from_textbook(client: TestClient):
    headers = _login(client)
    response = client.post(
        "/api/materials/import",
        headers=headers,
        json={
            "title": "Hindi textbook only",
            "subject_id": "sub-hindi-7",
            "questions": [],
            "textbook_text": (
                "भारत एक विशाल देश है। यहाँ के लोग बहुत मेहनती हैं "
                "और प्रकृति से प्रेम करते हैं।"
            ),
            "glossary": [{"word": "प्रकृति", "meaning": "nature"}],
        },
    )
    assert response.status_code == 200, response.text
    chapter_id = response.json()["chapter_id"]
    try:
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            assert chapter is not None
            assert chapter.language == "hi"
    finally:
        _delete_chapter(chapter_id)


def test_rejected_submission_cannot_be_approved_afterwards(client: TestClient):
    teacher = _login(client)
    chapter_id = _import_chapter(client, teacher)
    try:
        created = client.post(
            "/api/materials/submissions",
            headers=_student_login(client),
            json={
                "chapter_id": chapter_id,
                "payload": {
                    "title": "Student addition",
                    "subject_id": "sub-science-7",
                    "questions": [_question_payload()],
                },
            },
        )
        assert created.status_code == 201, created.text
        submission_id = created.json()["id"]
        rejected = client.post(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}/reject",
            headers=teacher,
        )
        assert rejected.status_code == 200, rejected.text
        approved = client.post(
            f"/api/materials/chapters/{chapter_id}/submissions/{submission_id}/approve",
            headers=teacher,
            json={},
        )
        assert approved.status_code == 409, approved.text
        assert len(_chapter_rows(chapter_id)) == 1
    finally:
        _delete_chapter(chapter_id)


def test_speech_parts_keep_introduction_and_long_lines():
    from app.content.unit_import import speech_parts

    intro = speech_parts(
        "Welcome everyone to our assembly today.\n- Water is life\n- Trees give shade"
    )
    assert [prompt for prompt, _lines, _points in intro] == [
        "Speech introduction",
        "Speech point 1",
        "Speech point 2",
    ]
    assert "Welcome everyone" in " ".join(intro[0][1])

    long_text = " ".join(f"word{i}" for i in range(6000))
    parts = speech_parts(long_text)
    assert len(parts) > 1
    joined = " ".join(line for _prompt, lines, _points in parts for line in lines)
    assert joined.split()[-1] == "word5999"
    assert all(len(points) <= 8 for _prompt, _lines, points in parts)
    assert all(len("\n".join(lines)) <= 24000 for _prompt, lines, _points in parts)
