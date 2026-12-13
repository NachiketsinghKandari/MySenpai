"""The content funnel: one writer, derived fields recomputed every time."""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.content.question_write import (
    apply_question_content,
    check_language_switch,
    contested_label_tokens,
    recanonicalize_prompts,
)
from app.tutor.language.registry import prompt_text
from app.database import SessionLocal
from app.database_models import (
    Chapter,
    LearningSession,
    Question,
    QuestionProgress,
    Turn,
    User,
)
from app.tutor.pedagogy.slot_correction import merge_required_words
from app.tutor.session.transcripts import build_transcript


def _apply(db, question, **overrides):
    fields = {
        "chapter_language": "en",
        "prompt": question.prompt,
        "answer": question.expected_answer,
        "key_points": list(question.key_points or []),
    }
    fields.update(overrides)
    return apply_question_content(db, question, **fields)


def _chunk(question, label):
    return next(chunk for chunk in question.recall_chunks if chunk["label"] == label)


def test_reapplying_a_seeded_question_preserves_accepts_spoken_traps_and_follow_up():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        traps_before = list(question.traps or [])
        follow_up_before = question.follow_up
        key_points_before = list(question.key_points or [])

        _apply(db, question)

        chunk = _chunk(question, "uses sunlight")
        assert chunk["spoken"] == "sunlight"
        assert {"dhoop", "suraj ki roshni"} <= set(chunk["accepts"])
        assert question.key_points == key_points_before
        assert question.traps == traps_before
        assert question.follow_up == follow_up_before


def test_a_point_matching_by_accepts_or_spoken_keeps_the_old_label():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None

        _apply(db, question, key_points=["dhoop"])
        assert [chunk["label"] for chunk in question.recall_chunks] == ["uses sunlight"]

        _apply(db, question, key_points=["sunlight"])
        chunk = _chunk(question, "uses sunlight")
        assert chunk["spoken"] == "sunlight"
        assert "dhoop" in chunk["accepts"]


def test_explicit_chunk_spoken_replaces_the_stored_wording():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        chunks = [dict(chunk) for chunk in question.recall_chunks]
        target = next(c for c in chunks if c["label"] == "uses sunlight")
        target["spoken"] = "sunshine"

        _apply(db, question, recall_chunks=chunks)

        assert _chunk(question, "uses sunlight")["spoken"] == "sunshine"


def test_language_round_trip_preserves_the_english_prompt():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        english = question.prompt
        hindi = question.prompt_hi
        assert english and hindi and english != hindi
        english_answer = question.expected_answer
        english_points = list(question.key_points)
        question.expected_answer = "प्रकाश संश्लेषण में पौधे सूर्य के प्रकाश से भोजन बनाते हैं।"
        question.key_points = ["सूर्यप्रकाश", "भोजन"]

        check_language_switch("en", "hi", [question])
        recanonicalize_prompts([question], "hi", "en")
        assert question.prompt == hindi
        assert question.prompt_en == english
        assert prompt_text(question, "en") == english
        assert prompt_text(question, "hi") == hindi

        # Switching back must pass the script check on the preserved original.
        question.expected_answer = english_answer
        question.key_points = english_points
        check_language_switch("hi", "en", [question])
        recanonicalize_prompts([question], "en", "hi")
        assert question.prompt == english


def test_language_switch_requires_answers_and_points_in_the_target_script():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None

        # The English answer and points must not silently become a Hindi
        # chapter with English content.
        with pytest.raises(ValueError, match="answers"):
            check_language_switch("en", "hi", [question])

        question.expected_answer = (
            "प्रकाश संश्लेषण में पौधे सूर्य के प्रकाश से भोजन बनाते हैं।"
        )
        with pytest.raises(ValueError, match="key points"):
            check_language_switch("en", "hi", [question])

        question.key_points = ["सूर्यप्रकाश", "भोजन"]
        check_language_switch("en", "hi", [question])


def test_language_switch_allows_language_neutral_answers():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        question.expected_answer = "100"
        question.key_points = ["42", "50%"]
        check_language_switch("en", "hi", [question])


def test_editing_a_non_english_prompt_clears_the_preserved_english():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        recanonicalize_prompts([question], "hi", "en")
        assert question.prompt_en

        # An answer-only edit keeps the preserved English question.
        _apply(
            db, question, chapter_language="hi", prompt=question.prompt_hi,
            answer="Edited answer only.",
        )
        assert question.prompt_en

        # Editing the Hindi question invalidates the English beside it.
        _apply(
            db, question, chapter_language="hi",
            prompt="पौधे खाना कैसे बनाते हैं?",
            answer="Edited answer only.",
        )
        assert question.prompt_en is None
        with pytest.raises(ValueError):
            check_language_switch("hi", "en", [question])


def test_a_prompt_change_clears_variants_traps_and_follow_up():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        assert question.prompt_hi

        _apply(db, question, key_points=["sunlight", "oxygen"])
        assert question.prompt_hi
        assert question.traps
        assert question.follow_up

        _apply(
            db,
            question,
            prompt="What is photosynthesis in plants?",
            key_points=["sunlight", "oxygen"],
        )
        assert question.prompt == "What is photosynthesis in plants?"
        assert question.prompt_hi is None
        assert question.prompt_hinglish is None
        assert question.prompt_mr is None
        assert question.traps == []
        assert question.follow_up is None


def test_progress_is_remapped_pruned_and_recomputed_to_the_complement():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        student = db.scalars(select(User).where(User.role == "student")).first()
        assert question is not None and student is not None
        trap_claim = question.traps[0]["wrong_claim"]
        session = LearningSession(
            id="ses-funnel-test",
            student_id=student.id,
            chapter_id=question.chapter_id,
            language="en",
        )
        db.add(session)
        db.add(
            QuestionProgress(
                id="prg-funnel-test",
                session_id=session.id,
                question_id=question.id,
                stage="collect",
                attempts=4,
                complete=False,
                landed_labels=["uses sunlight", "takes in water", "deleted label"],
                missing_labels=["stale missing"],
                chunk_states={
                    "uses sunlight": "correct",
                    "takes in water": "correct",
                    "gone": "wrong",
                },
                correction_tries={
                    "uses sunlight": 2,
                    "gone": 1,
                    f"__trap__:{trap_claim}": 1,
                },
            )
        )
        db.commit()

        points = [p for p in (question.key_points or []) if p != "water"]
        points.append("brand new point")
        _apply(db, question, key_points=points)

        progress = db.get(QuestionProgress, "prg-funnel-test")
        assert progress is not None
        surviving = [chunk["label"] for chunk in question.recall_chunks]
        assert progress.landed_labels == ["uses sunlight"]
        assert progress.missing_labels == [
            label for label in surviving if label != "uses sunlight"
        ]
        assert "brand new point" in progress.missing_labels
        assert "takes in water" not in progress.chunk_states
        assert "gone" not in progress.chunk_states
        assert progress.chunk_states["uses sunlight"] == "correct"
        assert progress.correction_tries["uses sunlight"] == 2
        assert "gone" not in progress.correction_tries
        assert progress.correction_tries[f"__trap__:{trap_claim}"] == 1
        assert progress.complete is False
        assert progress.attempts == 4
        assert progress.stage == "collect"

        _apply(
            db,
            question,
            prompt="What is photosynthesis in plants?",
            key_points=list(question.key_points or []),
        )
        assert question.traps == []
        assert progress.landed_labels == ["uses sunlight"]
        assert f"__trap__:{trap_claim}" not in progress.correction_tries
        assert progress.complete is False
        assert progress.attempts == 4
        assert progress.stage == "collect"


def test_kind_and_bag_follow_comparison_transitions_and_chapter_language():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None
        comparison = SimpleNamespace(
            left=SimpleNamespace(label="Sunlight side", points=["sunlight"]),
            right=SimpleNamespace(label="Gas side", points=["oxygen"]),
        )

        _apply(db, question, key_points=None, comparison=comparison)
        assert question.kind == "compare"
        assert question.required_words is None
        assert {chunk.get("side") for chunk in question.recall_chunks} == {"left", "right"}
        assert all(chunk.get("pair") == 1 for chunk in question.recall_chunks)

        _apply(db, question, key_points=["sunlight", "oxygen"])
        assert question.kind == "recall"
        assert all(
            "group" not in chunk and "side" not in chunk and "pair" not in chunk
            for chunk in question.recall_chunks
        )
        expected = merge_required_words(
            question.expected_answer, question.key_points, None, "en"
        )
        assert question.required_words == expected

        _apply(db, question, chapter_language="hi")
        expected_hi = merge_required_words(
            question.expected_answer, question.key_points, None, "hi"
        )
        assert question.required_words == expected_hi


def test_authored_chunks_derive_key_points_and_filter_dead_implied_by():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None

        _apply(
            db,
            question,
            key_points=None,
            recall_chunks=[
                {
                    "label": "alpha point",
                    "accepts": ["alpha"],
                    "spoken": "alpha spoken",
                    "implied_by": ["beta point", "dead label", "alpha point"],
                },
                {
                    "label": "beta point",
                    "accepts": ["beta", "BETA"],
                    "spoken": "beta spoken",
                    "implied_by": ["alpha point"],
                },
            ],
        )

        assert question.key_points == ["alpha spoken", "beta spoken"]
        assert _chunk(question, "alpha point")["implied_by"] == ["beta point"]
        assert _chunk(question, "beta point")["implied_by"] == ["alpha point"]
        assert _chunk(question, "beta point")["accepts"] == ["beta"]

        with pytest.raises(ValueError, match="listed twice"):
            _apply(
                db,
                question,
                key_points=None,
                recall_chunks=[
                    {"label": "same point", "accepts": [], "spoken": "one"},
                    {"label": "Same Point", "accepts": [], "spoken": "two"},
                ],
            )
        with pytest.raises(ValueError, match="needs a label"):
            _apply(
                db,
                question,
                key_points=None,
                recall_chunks=[{"label": " ", "accepts": [], "spoken": "one"}],
            )
        with pytest.raises(ValueError, match="at least one key point"):
            _apply(db, question, key_points=None, recall_chunks=[])


def test_matched_chunk_implied_by_unions_base_and_old():
    with SessionLocal() as db:
        chapter = Chapter(
            id="chp-funnel-implied",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="Implied union chapter",
            summary="",
            language="en",
            sort_order=98,
        )
        question = Question(
            id="q-funnel-implied",
            chapter_id=chapter.id,
            number=1,
            kind="recall",
            prompt="What do plants do?",
            expected_answer="Alpha beta gamma points.",
            recall_chunks=[],
            key_points=[],
            traps=[],
        )
        db.add(chapter)
        db.add(question)
        db.commit()

        def authored(alpha_implied):
            return [
                {
                    "label": "alpha point",
                    "accepts": ["alpha"],
                    "spoken": "alpha spoken",
                    "implied_by": alpha_implied,
                },
                {"label": "beta point", "accepts": ["beta"], "spoken": "beta spoken"},
                {"label": "gamma point", "accepts": ["gamma"], "spoken": "gamma spoken"},
            ]

        _apply(db, question, key_points=None, recall_chunks=authored(["beta point"]))
        assert _chunk(question, "alpha point")["implied_by"] == ["beta point"]

        _apply(
            db,
            question,
            key_points=None,
            recall_chunks=authored(["gamma point", "dead label", "alpha point"]),
        )
        # Existing-first union; dead targets and self are filtered by the funnel.
        assert _chunk(question, "alpha point")["implied_by"] == [
            "beta point",
            "gamma point",
        ]
        assert "implied_by" not in _chunk(question, "beta point")
        assert "implied_by" not in _chunk(question, "gamma point")


def test_zero_and_duplicate_points_are_rejected():
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None

        with pytest.raises(ValueError, match="at least one key point"):
            _apply(db, question, key_points=[])
        with pytest.raises(ValueError, match="listed twice"):
            _apply(db, question, key_points=["sunlight", "Sunlight"])


def test_explicit_variants_mirror_the_canonical_prompt_for_a_hindi_chapter():
    with SessionLocal() as db:
        chapter = Chapter(
            id="chp-funnel-hi",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="हिंदी अध्याय",
            summary="",
            language="hi",
            sort_order=96,
        )
        question = Question(
            id="q-funnel-hi",
            chapter_id=chapter.id,
            number=1,
            kind="recall",
            prompt="Supplied prompt",
            expected_answer="पौधे सूर्य के प्रकाश से भोजन बनाते हैं।",
            recall_chunks=[],
            key_points=[],
            traps=[],
        )
        db.add(chapter)
        db.add(question)
        db.commit()

        hindi_prompt = "प्रकाश संश्लेषण क्या है?"
        _apply(
            db,
            question,
            chapter_language="hi",
            prompt="Supplied prompt",
            answer="पौधे सूर्य के प्रकाश से भोजन बनाते हैं।",
            key_points=["सूर्य का प्रकाश"],
            variants={
                "hi": hindi_prompt,
                "hinglish": "Photosynthesis kya hota hai?",
                "mr": None,
            },
            traps=[],
            follow_up=None,
        )

        assert question.prompt == hindi_prompt
        assert question.prompt_hi == hindi_prompt
        assert question.prompt_hinglish == "Photosynthesis kya hota hai?"
        assert question.prompt_mr is None


def test_the_transcript_uses_the_session_language_prompt():
    with SessionLocal() as db:
        chapter = Chapter(
            id="chp-funnel-transcript",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="Hindi chapter",
            summary="",
            language="hi",
            sort_order=97,
        )
        question = Question(
            id="q-funnel-transcript",
            chapter_id=chapter.id,
            number=1,
            kind="recall",
            prompt="Canonical English prompt",
            prompt_hi="कैननिकल हिंदी प्रश्न यहाँ है",
            expected_answer="पौधे सूर्य के प्रकाश से भोजन बनाते हैं।",
            recall_chunks=[],
            key_points=[],
            traps=[],
        )
        student = db.scalars(select(User).where(User.role == "student")).first()
        assert student is not None
        session = LearningSession(
            id="ses-funnel-transcript",
            student_id=student.id,
            chapter_id=chapter.id,
            language="hi",
        )
        db.add(chapter)
        db.add(question)
        db.add(session)
        db.commit()
        db.add(
            Turn(
                id="turn-funnel-transcript",
                session_id=session.id,
                question_id=question.id,
                speaker="student",
                kind="final",
                text="पौधे भोजन बनाते हैं।",
            )
        )
        db.commit()

        payload = build_transcript(db, session, student)

        assert payload["turns"][0]["question"] == "कैननिकल हिंदी प्रश्न यहाँ है"
        assert payload["turns"][0]["question"] != "Canonical English prompt"


def test_contested_label_tokens_flags_invisible_required_tokens():
    assert contested_label_tokens(["which plants glow"], "en") == ["which"]
    assert contested_label_tokens(["where plants grow"], "en") == ["where"]
    assert contested_label_tokens(["into the river"], "en") == ["into"]
    assert contested_label_tokens(["make their own food"], "en") == ["own"]
    assert contested_label_tokens(["not use sunlight"], "en") == ["not"]


def test_contested_label_tokens_clean_label_has_none():
    assert contested_label_tokens(["uses sunlight"], "en") == []


def test_contested_label_logs_a_warning_but_still_writes_the_row(caplog):
    with SessionLocal() as db:
        question = db.get(Question, "q-photosynthesis")
        assert question is not None

        with caplog.at_level(logging.WARNING, logger="app.content.question_write"):
            _apply(db, question, key_points=["which plants glow", "uses sunlight"])

        assert "contested label tokens" in caplog.text
        assert "'which'" in caplog.text
        # Log-only: the row is still written, with no rejection.
        assert _chunk(question, "which plants glow")["label"] == "which plants glow"
