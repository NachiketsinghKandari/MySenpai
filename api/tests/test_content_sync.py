from __future__ import annotations

import pytest

from app.database import SessionLocal
from app.database_models import Question
from app.seed import QUESTION_CONTENT_VERSION, QUESTIONS, sync_authored_questions

PHOTOSYNTHESIS = QUESTIONS[0]


def test_question_content_version_needs_a_bump_when_seed_content_changes():
    # Deliberate canary, not behaviour coverage (the tests below cover that):
    # bumping seed content without bumping the version must fail here first.
    assert QUESTION_CONTENT_VERSION == 6


@pytest.fixture(autouse=True)
def restore_question():
    yield
    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        if question is not None:
            question.prompt = PHOTOSYNTHESIS["prompt"]
            question.origin = "seed"
            question.content_version = QUESTION_CONTENT_VERSION
            db.commit()


def test_content_sync_restores_a_stale_seed_question():
    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        assert question is not None
        question.prompt = "stale prompt"
        question.origin = "seed"
        question.content_version = 0
        db.commit()

    assert sync_authored_questions() > 0

    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        assert question is not None
        assert question.prompt == PHOTOSYNTHESIS["prompt"]
        assert question.origin == "seed"
        assert question.content_version == QUESTION_CONTENT_VERSION


def test_content_sync_never_overwrites_a_teacher_edit():
    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        assert question is not None
        question.prompt = "teacher's own wording"
        question.origin = "teacher"
        question.content_version = 0
        db.commit()

    sync_authored_questions()

    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        assert question is not None
        assert question.prompt == "teacher's own wording"
        assert question.origin == "teacher"


def test_content_sync_leaves_a_current_seed_row_alone():
    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        assert question is not None
        question.prompt = "current prompt"
        question.origin = "seed"
        question.content_version = QUESTION_CONTENT_VERSION
        db.commit()

    sync_authored_questions()

    with SessionLocal() as db:
        question = db.get(Question, PHOTOSYNTHESIS["id"])
        assert question is not None
        assert question.prompt == "current prompt"
