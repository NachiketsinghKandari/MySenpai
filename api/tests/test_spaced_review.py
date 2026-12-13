"""Spaced review P0+P1: ladder, outcomes, due queue, finalize exactly-once."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import sqlalchemy as sa
from alembic import command
from factories import register
from factories import settings as make_settings
from sqlalchemy import select

from app import database as db_module
from app.database import SessionLocal
from app.database_models import (
    ActivityDay,
    Chapter,
    Classroom,
    Enrollment,
    LearningSession,
    Question,
    QuestionProgress,
    QuestionReviewState,
    Subject,
    Turn,
    User,
)
from app.session_questions import ordered_session_questions
from app.tutor.pedagogy.completion import finalize_lesson
from app.tutor.pedagogy.grading import chunk_labels
from app.tutor.pedagogy.review_state import (
    INTERVAL_LADDER_DAYS,
    REVIEW_MINUTE_CAPS,
    classify_outcome,
    interval_for_repetitions,
    ladder_step,
    select_due_questions,
)

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def _utc(moment):
    if moment is None:
        return None
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


# -- ladder policy (pure) ----------------------------------------------------


def test_ladder_first_clean_is_one_day_and_caps_at_thirty():
    assert INTERVAL_LADDER_DAYS == (1, 3, 7, 14, 30)
    assert interval_for_repetitions(1) == 1
    assert interval_for_repetitions(2) == 3
    assert interval_for_repetitions(3) == 7
    assert interval_for_repetitions(4) == 14
    assert interval_for_repetitions(5) == 30
    assert interval_for_repetitions(9) == 30

    step = ladder_step(outcome="clean", repetitions=0, lapses=2, now=NOW)
    assert step.repetitions == 1
    assert step.lapses == 2
    assert step.interval_days == 1
    assert step.next_due_at == NOW + timedelta(days=1)


def test_ladder_successive_cleans_climb_and_miss_resets():
    step = ladder_step(outcome="clean", repetitions=1, lapses=0, now=NOW)
    assert (step.repetitions, step.interval_days) == (2, 3)
    step = ladder_step(outcome="clean", repetitions=4, lapses=0, now=NOW)
    assert (step.repetitions, step.interval_days) == (5, 30)
    step = ladder_step(outcome="clean", repetitions=8, lapses=1, now=NOW)
    assert (step.repetitions, step.interval_days) == (9, 30)

    for outcome in ("partial", "practice"):
        step = ladder_step(outcome=outcome, repetitions=4, lapses=1, now=NOW)
        assert step.repetitions == 0
        assert step.lapses == 2
        assert step.interval_days == 1
        assert step.next_due_at == NOW + timedelta(days=1)


# -- outcome classification ---------------------------------------------------


def _fake_question(labels=("a", "b", "c")):
    return SimpleNamespace(
        recall_chunks=[{"label": label, "spoken": label} for label in labels],
        kind="recall",
    )


def _progress(*, landed=(), missing=(), states=None, complete=False):
    return SimpleNamespace(
        landed_labels=list(landed),
        missing_labels=list(missing),
        chunk_states=dict(states or {}),
        complete=complete,
    )


def test_classify_clean_from_independent_landed():
    progress = _progress(
        landed=("a", "b", "c"), states={"a": "correct", "b": "correct", "c": "correct"}
    )
    assert classify_outcome(_fake_question(), progress) == "clean"


def test_classify_within_budget_assisted_completion_is_clean():
    # Stored semantics: complete=True (assisted points upgraded on success).
    progress = _progress(
        landed=("a", "b", "c"),
        states={"a": "correct", "b": "assisted", "c": "assisted"},
        complete=True,
    )
    assert classify_outcome(_fake_question(), progress) == "clean"


def test_classify_partial_when_some_independent_points_landed():
    progress = _progress(
        landed=("a",),
        missing=("b", "c"),
        states={"a": "correct", "b": "missing", "c": "near"},
    )
    assert classify_outcome(_fake_question(), progress) == "partial"


def test_classify_practiced_only_is_never_clean():
    progress = _progress(
        landed=(),
        missing=("a", "b", "c"),
        states={"a": "practiced", "b": "practiced", "c": "practiced"},
    )
    assert classify_outcome(_fake_question(), progress) == "practice"


def test_classify_readback_is_practice_even_with_some_landed():
    progress = _progress(
        landed=("a",),
        missing=("b", "c"),
        states={"a": "correct", "b": "practiced", "c": "practiced"},
    )
    assert classify_outcome(_fake_question(), progress) == "practice"


def test_classify_nothing_landed_is_practice():
    progress = _progress(missing=("a", "b", "c"), states={"a": "missing"})
    assert classify_outcome(_fake_question(), progress) == "practice"
    assisted = _progress(
        landed=("a",), missing=("b", "c"), states={"a": "assisted"}, complete=False
    )
    assert classify_outcome(_fake_question(), assisted) == "practice"


def test_classify_chunkless_question_is_practice():
    assert classify_outcome(_fake_question(labels=()), _progress()) == "practice"


# -- synthetic due-queue fixtures --------------------------------------------


def _student(client):
    headers, body = register(client, "student")
    return headers, body["id"]


def _subject(db, subject_id, name, order):
    db.add(
        Subject(
            id=subject_id,
            name=name,
            code=subject_id.upper().replace("-", "")[:20],
            class_level="Class 7",
            sort_order=order,
        )
    )


def _chapter(db, chapter_id, *, subject_id, title, language="en", published=True,
             visibility="library", teacher_id=None, created_by=None, sort_order=0):
    db.add(
        Chapter(
            id=chapter_id,
            subject_id=subject_id,
            class_level="Class 7",
            title=title,
            language=language,
            published=published,
            visibility=visibility,
            teacher_id=teacher_id,
            created_by=created_by,
            sort_order=sort_order,
        )
    )


def _question(db, question_id, chapter_id, number, *, chunks=("point",), kind="recall"):
    db.add(
        Question(
            id=question_id,
            chapter_id=chapter_id,
            number=number,
            kind=kind,
            prompt=f"Question {number}?",
            expected_answer="An answer.",
            recall_chunks=[{"label": label, "spoken": label} for label in chunks],
            key_points=list(chunks),
        )
    )


def _state(db, student_id, question_id, *, due_at, practised_at=None, session_id=None):
    db.add(
        QuestionReviewState(
            student_id=student_id,
            question_id=question_id,
            next_due_at=due_at,
            interval_days=1,
            repetitions=1,
            lapses=0,
            last_practised_at=practised_at or (due_at - timedelta(days=2)),
            last_outcome="clean",
            last_session_id=session_id,
        )
    )


def _seed_due(db, student_id):
    """Two subjects/chapters due, plus decoys that must never appear."""
    db.add(User(id="usr-rev-other-teacher", name="Other Teacher",
                email="other-rev@test", password_hash="hash", role="teacher"))
    _subject(db, "sub-rev-sci", "Science", 2)
    _subject(db, "sub-rev-math", "Maths", 1)
    _chapter(db, "chp-rev-fractions", subject_id="sub-rev-math", title="Fractions", sort_order=2)
    _chapter(db, "chp-rev-nutrition", subject_id="sub-rev-sci", title="Nutrition", sort_order=1)
    _chapter(db, "chp-rev-hidden", subject_id="sub-rev-sci", title="Hidden", published=False)
    _chapter(db, "chp-rev-draft", subject_id="sub-rev-sci", title="Draft", visibility="class",
             teacher_id="usr-rev-other-teacher")
    for number in (1, 2, 3):
        _question(db, f"q-rev-q{number}", "chp-rev-nutrition", number)
    _question(db, "q-rev-q4", "chp-rev-fractions", 1)
    _question(db, "q-rev-hidden", "chp-rev-hidden", 1)
    _question(db, "q-rev-private", "chp-rev-draft", 1)
    _question(db, "q-rev-chunkless", "chp-rev-nutrition", 4, chunks=())
    _question(db, "q-rev-never", "chp-rev-nutrition", 5)
    _question(db, "q-rev-future", "chp-rev-nutrition", 6)
    db.flush()
    session = LearningSession(student_id=student_id, chapter_id="chp-rev-nutrition")
    db.add(session)
    db.flush()
    due = NOW - timedelta(days=1)
    for qid in ("q-rev-q1", "q-rev-q2", "q-rev-q3", "q-rev-q4", "q-rev-hidden",
                "q-rev-private", "q-rev-chunkless"):
        _state(db, student_id, qid, due_at=due, session_id=session.id)
    _state(db, student_id, "q-rev-future", due_at=NOW + timedelta(days=3), session_id=session.id)
    db.commit()
    return session.id


def test_due_endpoint_empty_for_new_student(client):
    headers, _ = _student(client)
    response = client.get("/api/review/due", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "total_due": 0,
        "selectable_count": 0,
        "question_caps": {"5": 5, "10": 10},
        "mix_subject_names": [],
        "subjects": [],
        "chapters": [],
    }
    assert REVIEW_MINUTE_CAPS == {5: 5, 10: 10}


def test_due_endpoint_counts_by_subject_and_chapter(client):
    headers, user_id = _student(client)
    with SessionLocal() as db:
        _seed_due(db, user_id)

    response = client.get("/api/review/due", headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    # 3 nutrition + 1 fractions; hidden (unpublished), private (another
    # teacher's class), chunkless, future and never-practised are excluded.
    assert payload["total_due"] == 4
    # All seeded due chapters are English, so selectable == due here.
    assert payload["selectable_count"] == 4
    assert payload["subjects"] == [
        {"subject_id": "sub-rev-math", "name": "Maths", "due_count": 1, "selectable_count": 1},
        {"subject_id": "sub-rev-sci", "name": "Science", "due_count": 3, "selectable_count": 3},
    ]
    assert payload["chapters"] == [
        {
            "chapter_id": "chp-rev-nutrition",
            "title": "Nutrition",
            "subject_id": "sub-rev-sci",
            "subject_name": "Science",
            "language": "en",
            "due_count": 3,
        },
        {
            "chapter_id": "chp-rev-fractions",
            "title": "Fractions",
            "subject_id": "sub-rev-math",
            "subject_name": "Maths",
            "language": "en",
            "due_count": 1,
        },
    ]
    assert payload["mix_subject_names"] == ["Science", "Maths"]


def test_due_endpoint_includes_own_personal_chapter(client):
    headers, user_id = _student(client)
    with SessionLocal() as db:
        _subject(db, "sub-rev-own", "Own", 1)
        _chapter(db, "chp-rev-own", subject_id="sub-rev-own", title="Mine",
                 visibility="personal", created_by=user_id)
        _question(db, "q-rev-own", "chp-rev-own", 1)
        db.flush()
        session = LearningSession(student_id=user_id, chapter_id="chp-rev-own")
        db.add(session)
        db.flush()
        _state(db, user_id, "q-rev-own", due_at=NOW - timedelta(days=1), session_id=session.id)
        db.commit()

    payload = client.get("/api/review/due", headers=headers).json()
    assert payload["total_due"] == 1
    assert payload["chapters"][0]["chapter_id"] == "chp-rev-own"


def test_due_endpoint_forbids_teachers(client, teacher_headers):
    response = client.get("/api/review/due", headers=teacher_headers)
    assert response.status_code == 403


def test_select_due_questions_scope_filters_and_caps(client):
    _, user_id = _student(client)
    with SessionLocal() as db:
        _seed_due(db, user_id)
        user = db.get(User, user_id)
        mix = [q.id for q in select_due_questions(db, user, "mix", None, 5, NOW)]
        by_subject = [q.id for q in select_due_questions(
            db, user, "subject", "sub-rev-sci", 10, NOW)]
        by_chapter = [q.id for q in select_due_questions(
            db, user, "chapter", "chp-rev-fractions", 10, NOW)]
    assert mix == ["q-rev-q1", "q-rev-q2", "q-rev-q3", "q-rev-q4"]
    assert by_subject == ["q-rev-q1", "q-rev-q2", "q-rev-q3"]
    assert by_chapter == ["q-rev-q4"]


def test_select_due_questions_most_overdue_first_and_single_language(client):
    _, user_id = _student(client)
    with SessionLocal() as db:
        _subject(db, "sub-rev-hin", "Hindi", 1)
        _chapter(db, "chp-rev-hin", subject_id="sub-rev-hin", title="Kahani", language="hi")
        _chapter(db, "chp-rev-en", subject_id="sub-rev-hin", title="Essay", language="en")
        _question(db, "q-rev-hin-old", "chp-rev-hin", 1)
        _question(db, "q-rev-en-mid", "chp-rev-en", 1)
        _question(db, "q-rev-en-new", "chp-rev-en", 2)
        db.flush()
        session = LearningSession(student_id=user_id, chapter_id="chp-rev-hin")
        db.add(session)
        db.flush()
        _state(db, user_id, "q-rev-hin-old", due_at=NOW - timedelta(days=9), session_id=session.id)
        _state(db, user_id, "q-rev-en-mid", due_at=NOW - timedelta(days=5), session_id=session.id)
        _state(db, user_id, "q-rev-en-new", due_at=NOW - timedelta(days=1), session_id=session.id)
        db.commit()
        user = db.get(User, user_id)
        selected = [q.id for q in select_due_questions(db, user, "mix", None, 10, NOW)]
    # Most-overdue is Hindi, so the whole set is Hindi (single language).
    assert selected == ["q-rev-hin-old"]


def test_select_due_questions_caps_at_minutes(client):
    _, user_id = _student(client)
    with SessionLocal() as db:
        _subject(db, "sub-rev-cap", "Cap", 1)
        _chapter(db, "chp-rev-cap", subject_id="sub-rev-cap", title="Cap")
        db.flush()
        session = LearningSession(student_id=user_id, chapter_id="chp-rev-cap")
        db.add(session)
        db.flush()
        for number in range(1, 8):
            _question(db, f"q-rev-cap{number}", "chp-rev-cap", number)
        db.flush()
        for number in range(1, 8):
            _state(db, user_id, f"q-rev-cap{number}",
                   due_at=NOW - timedelta(days=number), session_id=session.id)
        db.commit()
        user = db.get(User, user_id)
        five = [q.id for q in select_due_questions(db, user, "mix", None, 5, NOW)]
        ten = [q.id for q in select_due_questions(db, user, "mix", None, 10, NOW)]
    assert five == ["q-rev-cap7", "q-rev-cap6", "q-rev-cap5", "q-rev-cap4", "q-rev-cap3"]
    assert ten == [f"q-rev-cap{n}" for n in (7, 6, 5, 4, 3, 2, 1)]


# -- session question ordering -----------------------------------------------


def test_ordered_session_questions_position_then_number_nulls_last(client, headers):
    created = client.post(
        "/api/sessions", headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        questions = ordered_session_questions(db, session)
        assert [q.number for q in questions] == sorted(q.number for q in questions)
        rows = db.scalars(
            select(QuestionProgress).where(QuestionProgress.session_id == session_id)
        ).all()
        by_question = {row.question_id: row for row in rows}
        # Reverse the first three by position; leave the rest NULL.
        ordered_ids = [q.id for q in questions]
        by_question[ordered_ids[0]].position = 2
        by_question[ordered_ids[1]].position = 1
        by_question[ordered_ids[2]].position = 0
        db.commit()
        reordered = ordered_session_questions(db, session)
        assert [q.id for q in reordered[:3]] == list(reversed(ordered_ids[:3]))
        assert [q.id for q in reordered[3:]] == ordered_ids[3:]


# -- finalize: summary fields + exactly-once upsert ---------------------------


def _prepare_finalize(db, session):
    questions = db.scalars(
        select(Question).where(Question.chapter_id == session.chapter_id)
        .order_by(Question.number)
    ).all()
    first = db.scalar(select(QuestionProgress).where(
        QuestionProgress.session_id == session.id,
        QuestionProgress.question_id == questions[0].id,
    ))
    first.landed_labels = chunk_labels(questions[0])
    first.missing_labels = []
    first.complete = True
    first.attempts = 2
    second = db.scalar(select(QuestionProgress).where(
        QuestionProgress.session_id == session.id,
        QuestionProgress.question_id == questions[1].id,
    ))
    labels = chunk_labels(questions[1])
    second.landed_labels = labels[:1]
    second.missing_labels = labels[1:]
    second.chunk_states = {labels[0]: "correct"} if labels else {}
    second.attempts = 1
    db.add_all([
        Turn(session_id=session.id, speaker="student", text="one two three four"),
        Turn(session_id=session.id, speaker="student", text="five six"),
        Turn(session_id=session.id, speaker="assistant", text="tutor words not counted"),
    ])
    db.commit()
    return questions[0].id, questions[1].id, questions[2].id


def test_finalize_upserts_review_once_and_enriches_summary(client, headers):
    created = client.post(
        "/api/sessions", headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    session_id = created.json()["session_id"]
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        user_id = session.student_id
        clean_qid, partial_qid, untouched_qid = _prepare_finalize(db, session)
        before_xp = int(db.scalar(select(User.xp).where(User.id == user_id)) or 0)

    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    summary = ended.json()["summary"]
    assert summary["words_said"] == 6
    assert summary["subject_names"] == ["Science"]
    first_row = summary["questions"][0]
    assert first_row["chapter_id"] == "chp-nutrition"
    assert first_row["chapter_title"] == "Nutrition in Plants"
    assert first_row["subject_name"] == "Science"

    with SessionLocal() as db:
        states = {
            row.question_id: row
            for row in db.scalars(select(QuestionReviewState)).all()
            if row.last_session_id == session_id
        }
        assert set(states) == {clean_qid, partial_qid}
        assert untouched_qid not in states
        clean = states[clean_qid]
        assert (clean.repetitions, clean.lapses, clean.interval_days) == (1, 0, 1)
        assert clean.last_outcome == "clean"
        assert _utc(clean.last_clean_at) is not None
        partial = states[partial_qid]
        assert (partial.repetitions, partial.lapses, partial.interval_days) == (0, 1, 1)
        assert partial.last_outcome == "partial"
        assert partial.last_clean_at is None
        completed_at = _utc(db.get(LearningSession, session_id).completed_at)
        assert _utc(clean.next_due_at) == completed_at + timedelta(days=1)
        assert len(db.scalars(select(ActivityDay).where(ActivityDay.user_id == user_id)).all()) == 1
        # Tiered XP (PR #26): 10 first completion + 1 scaled partial.
        assert int(db.scalar(select(User.xp).where(User.id == user_id)) or 0) == before_xp + 11

    # Second /end is the losing caller: no second ladder step, no second XP.
    again = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert again.status_code == 200, again.text
    with SessionLocal() as db:
        rows = [r for r in db.scalars(select(QuestionReviewState)).all()
                if r.last_session_id == session_id]
        assert len(rows) == 2
        assert {r.question_id: r.repetitions for r in rows}[clean_qid] == 1
        # Tiered XP (PR #26): 10 first completion + 1 scaled partial.
        assert int(db.scalar(select(User.xp).where(User.id == user_id)) or 0) == before_xp + 11
        assert len(db.scalars(select(ActivityDay).where(ActivityDay.user_id == user_id)).all()) == 1


def test_finalize_lesson_direct_second_call_does_not_re_upsert(client, headers):
    created = client.post(
        "/api/sessions", headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    session_id = created.json()["session_id"]
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        clean_qid, _, _ = _prepare_finalize(db, session)
        first = finalize_lesson(db, session)
        assert first.finalized is True
        second_session = db.get(LearningSession, session_id)
        second = finalize_lesson(db, second_session)
        assert second.finalized is False
        rows = [r for r in db.scalars(select(QuestionReviewState)).all()
                if r.question_id == clean_qid]
    assert len(rows) == 1
    assert rows[0].repetitions == 1


# -- backfill -----------------------------------------------------------------


def test_review_backfill_replays_idempotently(client, headers):
    from app.review_backfill import run_backfill

    created = client.post(
        "/api/sessions", headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    session_id = created.json()["session_id"]
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        clean_qid, partial_qid, _ = _prepare_finalize(db, session)
        result = finalize_lesson(db, session)
        assert result.finalized is True
        completed_at = session.completed_at
        # Wipe states, then replay twice: repetitions must not double.
        db.query(QuestionReviewState).delete()
        db.commit()
        summary1 = run_backfill(db)
        db.expire_all()
        summary2 = run_backfill(db)
        rows = {r.question_id: r for r in db.scalars(select(QuestionReviewState)).all()
                if r.question_id in (clean_qid, partial_qid)}
        assert summary1["sessions"] >= 1
        assert summary2["sessions"] == summary1["sessions"]
        assert rows[clean_qid].repetitions == 1
        assert rows[clean_qid].last_outcome == "clean"
        assert rows[partial_qid].lapses == 1
        assert _utc(rows[clean_qid].last_practised_at) == _utc(completed_at)


# -- migration -----------------------------------------------------------------


def test_migration_0009_upgrades_0008_and_backfills_positions(tmp_path, monkeypatch):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'rev.db'}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()
    command.upgrade(config, "0008_upload_jobs")

    def columns(table):
        with engine.connect() as connection:
            return {row[1] for row in connection.execute(
                sa.text(f"PRAGMA table_info('{table}')"))}

    with engine.begin() as connection:
        connection.execute(sa.text(
            "INSERT INTO users (id, name, email, password_hash, role, avatar_tone, "
            "streak, xp, created_at) VALUES ('usr-1', 'Kid', 'kid@test', 'hash', "
            "'student', 'teal', 0, 0, '2026-12-12 00:00:00')"))
        connection.execute(sa.text(
            "INSERT INTO subjects (id, name, code, class_level, is_language, "
            "configurable, sort_order) VALUES ('sub-1', 'Science', 'SCI', '7', 0, 1, 1)"))
        connection.execute(sa.text(
            "INSERT INTO chapters (id, subject_id, class_level, title, summary, "
            "language, emoji, published, visibility, sort_order) VALUES "
            "('chp-1', 'sub-1', '7', 'T', 'S', 'en', 'x', 1, 'library', 1)"))
        for number in (3, 1, 2):
            connection.execute(sa.text(
                "INSERT INTO questions (id, chapter_id, number, kind, prompt, "
                "expected_answer, recall_chunks, key_points, traps, origin, "
                "content_version) VALUES (:qid, 'chp-1', :num, 'recall', 'What?', "
                "'An answer.', '[]', '[]', '[]', 'seed', 1)"
            ), {"qid": f"q-{number}", "num": number})
        connection.execute(sa.text(
            "INSERT INTO learning_sessions (id, student_id, chapter_id, status, "
            "language, current_question_index, xp_earned, started_at) VALUES "
            "('ses-1', 'usr-1', 'chp-1', 'active', 'en', 0, 0, '2026-12-12 00:00:00')"))
        for number in (3, 1, 2):
            connection.execute(sa.text(
                "INSERT INTO question_progress (id, session_id, question_id, stage, "
                "attempts, landed_labels, missing_labels, chunk_states, "
                "correction_tries, complete, updated_at) VALUES (:pid, 'ses-1', :qid, "
                "'ask', 0, '[]', '[]', '{}', '{}', 0, '2026-12-12 00:00:00')"
            ), {"pid": f"prg-{number}", "qid": f"q-{number}"})

    command.upgrade(config, "head")

    with engine.connect() as connection:
        version = connection.execute(
            sa.text("SELECT version_num FROM alembic_version")).scalar_one()
        assert version == "0014_activity_days"
        assert {"kind", "review_scope", "review_scope_id", "review_minutes"} <= columns(
            "learning_sessions")
        assert "position" in columns("question_progress")
        assert "question_review_states" in {
            row[0] for row in connection.execute(
                sa.text("SELECT name FROM sqlite_master WHERE type='table'"))}
        kind = connection.execute(
            sa.text("SELECT kind FROM learning_sessions WHERE id='ses-1'")).scalar_one()
        assert kind == "chapter"
        positions = dict(connection.execute(sa.text(
            "SELECT question_id, position FROM question_progress")).all())
        assert positions == {"q-1": 0, "q-2": 1, "q-3": 2}


# -- P2: mixed-chapter review sessions ----------------------------------------
#
# Seed helpers above build due questions against a fixed NOW; POST /api/sessions
# selects against the real clock, so the P2 seeds use real-now-minus-days.

_REV_MEERA = "usr-meera"
_REV_LATA = "usr-lata"


def _enrolled_student(client):
    """A fresh student enrolled with both seeded teachers (Meera + Lata)."""
    headers, body = register(client, "student")
    student_id = body["id"]
    with SessionLocal() as db:
        for index, classroom_id in enumerate(("cls-7b", "cls-7b-hindi")):
            db.add(
                Enrollment(
                    id=f"enr-rev-p2-{student_id[-4:]}-{index}",
                    classroom_id=classroom_id,
                    student_id=student_id,
                    status="active",
                    source="seed",
                )
            )
        db.commit()
    return headers, student_id


def _seed_mixed_review(db, student_id):
    """Alpha (Meera) + Beta (Lata) English chapters due in mixed order."""
    now = datetime.now(UTC)
    _subject(db, "sub-rev-mix-sci", "Alpha Science", 1)
    _subject(db, "sub-rev-mix-math", "Beta Maths", 2)
    _chapter(
        db, "chp-rev-mix-a", subject_id="sub-rev-mix-sci", title="Alpha Chapter",
        visibility="class", teacher_id=_REV_MEERA, sort_order=1,
    )
    _chapter(
        db, "chp-rev-mix-b", subject_id="sub-rev-mix-math", title="Beta Chapter",
        visibility="class", teacher_id=_REV_LATA, sort_order=2,
    )
    _question(db, "q-rev-mix-a1", "chp-rev-mix-a", 1, chunks=("evaporation", "condensation"))
    _question(db, "q-rev-mix-a2", "chp-rev-mix-a", 2, chunks=("photosynthesis", "oxygen"))
    _question(db, "q-rev-mix-b1", "chp-rev-mix-b", 1, chunks=("gravity", "orbit"))
    db.flush()
    for question_id, prompt in (
        ("q-rev-mix-a1", "Alpha question one?"),
        ("q-rev-mix-a2", "Alpha question two?"),
        ("q-rev-mix-b1", "Beta question one?"),
    ):
        db.get(Question, question_id).prompt = prompt
    db.flush()
    session = LearningSession(student_id=student_id, chapter_id="chp-rev-mix-a")
    db.add(session)
    db.flush()
    _state(db, student_id, "q-rev-mix-a1",
           due_at=now - timedelta(days=5), practised_at=now - timedelta(days=6),
           session_id=session.id)
    _state(db, student_id, "q-rev-mix-b1",
           due_at=now - timedelta(days=3), practised_at=now - timedelta(days=4),
           session_id=session.id)
    _state(db, student_id, "q-rev-mix-a2",
           due_at=now - timedelta(days=1), practised_at=now - timedelta(days=2),
           session_id=session.id)
    db.commit()
    return session.id


def _progress_positions(session_id):
    with SessionLocal() as db:
        rows = db.execute(
            select(QuestionProgress.question_id, QuestionProgress.position)
            .where(QuestionProgress.session_id == session_id)
            .order_by(QuestionProgress.position)
        ).all()
    return rows


def test_review_create_validation_matrix(client, headers, teacher_headers):
    student_headers, _ = _student(client)
    bad_requests = [
        {},
        {"kind": "chapter"},
        {"kind": "bogus", "chapter_id": "chp-nutrition"},
        {"kind": "review", "chapter_id": "chp-nutrition"},
        {"kind": "review", "assignment_id": "asg-anything"},
        {"kind": "review", "scope": "subject"},
        {"kind": "review", "scope": "chapter"},
        {"kind": "review", "scope": "mix", "scope_id": "sub-science-7"},
        {"kind": "review", "minutes": 7},
        {"kind": "review", "scope": "bogus"},
        {"kind": "chapter", "chapter_id": "chp-nutrition",
         "scope": "subject", "scope_id": "sub-science-7"},
    ]
    for payload in bad_requests:
        response = client.post("/api/sessions", headers=student_headers, json=payload)
        assert response.status_code == 422, (payload, response.text)

    # Scope targets the student cannot see are 404, not 409.
    for payload in (
        {"kind": "review", "scope": "subject", "scope_id": "sub-nope"},
        # Science exists but its only chapter is Meera's class set, and this
        # student is not enrolled with her.
        {"kind": "review", "scope": "subject", "scope_id": "sub-science-7"},
        {"kind": "review", "scope": "chapter", "scope_id": "chp-hindi-eidgah"},
        {"kind": "review", "scope": "chapter", "scope_id": "sub-science-7"},
    ):
        response = client.post("/api/sessions", headers=student_headers, json=payload)
        assert response.status_code == 404, (payload, response.text)

    # Visible scope with nothing due (the seeded student sees Science).
    response = client.post(
        "/api/sessions", headers=headers,
        json={"kind": "review", "scope": "subject", "scope_id": "sub-science-7"},
    )
    assert response.status_code == 409, response.text
    assert response.json() == {"detail": "Nothing is due for review right now."}
    response = client.post(
        "/api/sessions", headers=student_headers, json={"kind": "review"}
    )
    assert response.status_code == 409, response.text
    assert response.json() == {"detail": "Nothing is due for review right now."}

    # Review creation is a student surface, like GET /api/review/due.
    response = client.post(
        "/api/sessions", headers=teacher_headers, json={"kind": "review"}
    )
    assert response.status_code == 403, response.text


def test_review_create_caps_and_stamps_positions(client):
    headers, student_id = _student(client)
    now = datetime.now(UTC)
    with SessionLocal() as db:
        _subject(db, "sub-rev-p2cap", "CapP2", 1)
        _chapter(db, "chp-rev-p2cap", subject_id="sub-rev-p2cap", title="CapP2")
        db.flush()
        session = LearningSession(student_id=student_id, chapter_id="chp-rev-p2cap")
        db.add(session)
        db.flush()
        for number in range(1, 7):
            _question(db, f"q-rev-p2cap{number}", "chp-rev-p2cap", number)
        db.flush()
        for number in range(1, 7):
            _state(db, student_id, f"q-rev-p2cap{number}",
                   due_at=now - timedelta(days=7 - number), session_id=session.id)
        db.commit()

    created = client.post(
        "/api/sessions", headers=headers, json={"kind": "review", "minutes": 5}
    )
    assert created.status_code == 200, created.text
    payload = created.json()
    assert payload["kind"] == "review"
    assert payload["review_scope"] == "mix"
    assert payload["review_scope_id"] is None
    assert payload["minutes"] == 5
    assert payload["total_questions"] == 5
    # One distinct chapter in the snapshot, so `chapter` names it.
    assert payload["chapter"]["title"] == "CapP2"
    assert [c["title"] for c in payload["chapters"]] == ["CapP2"]
    # Six due at five minutes: exactly the five most overdue, positions 0..4.
    assert _progress_positions(payload["session_id"]) == [
        (f"q-rev-p2cap{number}", position)
        for position, number in enumerate((1, 2, 3, 4, 5))
    ]


def test_review_exact_scope_reuse_and_chapter_reuse(client, headers):
    student_headers, student_id = _enrolled_student(client)
    with SessionLocal() as db:
        _seed_mixed_review(db, student_id)

    def create(payload, hdrs=student_headers):
        response = client.post("/api/sessions", headers=hdrs, json=payload)
        assert response.status_code == 200, response.text
        return response.json()

    mix = create({"kind": "review", "minutes": 5})
    assert mix["total_questions"] == 3
    assert mix["chapter"] is None
    assert [c["title"] for c in mix["chapters"]] == ["Alpha Chapter", "Beta Chapter"]
    assert _progress_positions(mix["session_id"]) == [
        ("q-rev-mix-a1", 0), ("q-rev-mix-b1", 1), ("q-rev-mix-a2", 2),
    ]
    # Same exact scope reuses the active session (minutes do not fork it).
    assert create({"kind": "review", "minutes": 10})["session_id"] == mix["session_id"]

    by_subject = create({"kind": "review", "scope": "subject", "scope_id": "sub-rev-mix-sci"})
    assert by_subject["session_id"] != mix["session_id"]
    assert by_subject["total_questions"] == 2
    assert by_subject["review_scope_id"] == "sub-rev-mix-sci"
    assert [c["title"] for c in by_subject["chapters"]] == ["Alpha Chapter"]
    assert by_subject["chapter"]["title"] == "Alpha Chapter"
    again = create({"kind": "review", "scope": "subject", "scope_id": "sub-rev-mix-sci"})
    assert again["session_id"] == by_subject["session_id"]

    by_chapter = create({"kind": "review", "scope": "chapter", "scope_id": "chp-rev-mix-b"})
    assert by_chapter["session_id"] not in (mix["session_id"], by_subject["session_id"])
    assert by_chapter["total_questions"] == 1
    assert by_chapter["chapter"]["title"] == "Beta Chapter"
    again = create({"kind": "review", "scope": "chapter", "scope_id": "chp-rev-mix-b"})
    assert again["session_id"] == by_chapter["session_id"]

    # Chapter create-or-reuse is untouched, and never collides with a
    # chapter-scoped review session for the same chapter.
    chapter = create({"kind": "chapter", "chapter_id": "chp-rev-mix-b"})
    assert chapter["session_id"] != by_chapter["session_id"]
    assert chapter["kind"] == "chapter"
    assert chapter["chapter"]["id"] == "chp-rev-mix-b"
    assert chapter["minutes"] is None
    assert create({"kind": "chapter", "chapter_id": "chp-rev-mix-b"})["session_id"] == (
        chapter["session_id"]
    )

    # Chapter sessions now stamp positions in question-number order too.
    seeded = create({"chapter_id": "chp-nutrition"}, hdrs=headers)
    assert seeded["kind"] == "chapter"
    assert seeded["chapter"]["id"] == "chp-nutrition"
    assert [c["id"] for c in seeded["chapters"]] == ["chp-nutrition"]
    assert seeded["total_questions"] == 6
    with SessionLocal() as db:
        rows = db.execute(
            select(Question.number, QuestionProgress.position)
            .join(Question, Question.id == QuestionProgress.question_id)
            .where(QuestionProgress.session_id == seeded["session_id"])
            .order_by(QuestionProgress.position)
        ).all()
    assert [position for _, position in rows] == list(range(6))
    assert [number for number, _ in rows] == sorted(number for number, _ in rows)
    assert create({"chapter_id": "chp-nutrition"}, hdrs=headers)["session_id"] == (
        seeded["session_id"]
    )


def test_recorder_number_uses_position_for_review():
    from app.tutor.engine.tutor_processor import TutorProcessor

    tutor = object.__new__(TutorProcessor)
    tutor.index = 2
    question = SimpleNamespace(number=7)
    tutor.session = SimpleNamespace(kind="review")
    assert tutor._recorder_number(question) == 3
    tutor.session = SimpleNamespace(kind="chapter")
    assert tutor._recorder_number(question) == 7
    tutor.session = SimpleNamespace()
    assert tutor._recorder_number(question) == 7


def test_deepgram_keyterms_come_from_review_snapshot(client):
    from app.providers.contracts import SttRequest
    from app.providers.deepgram.streaming_stt import _keyterms

    headers, student_id = _enrolled_student(client)
    with SessionLocal() as db:
        _seed_mixed_review(db, student_id)
    created = client.post("/api/sessions", headers=headers, json={"kind": "review"})
    assert created.status_code == 200, created.text
    with SessionLocal() as db:
        session = db.get(LearningSession, created.json()["session_id"])
        terms = _keyterms(
            SttRequest(language="en", settings=make_settings(), db=db, session=session)
        )
    assert "Alpha Chapter" in terms
    assert "evaporation" in terms
    assert "gravity" in terms


def test_review_ws_mixed_chapters_end_to_end(client):
    headers, student_id = _enrolled_student(client)
    token = headers["Authorization"].split()[1]
    with SessionLocal() as db:
        _seed_mixed_review(db, student_id)
        first_state = db.scalar(
            select(QuestionReviewState).where(
                QuestionReviewState.question_id == "q-rev-mix-a1"
            )
        )
        first_state.repetitions = 2
        before_xp = int(db.scalar(select(User.xp).where(User.id == student_id)) or 0)
        db.commit()

    created = client.post("/api/sessions", headers=headers, json={"kind": "review"})
    assert created.status_code == 200, created.text
    payload = created.json()
    session_id = payload["session_id"]
    assert payload["chapter"] is None
    assert [c["title"] for c in payload["chapters"]] == ["Alpha Chapter", "Beta Chapter"]
    assert payload["question"]["chapter_title"] == "Alpha Chapter"
    assert payload["question"]["subject_name"] == "Alpha Science"
    assert payload["question"]["subject_id"] == "sub-rev-mix-sci"
    assert payload["progress"]["review_repetitions"] == 2
    assert payload["progress"]["review_last_practised_at"] is not None

    answers = {
        "q-rev-mix-a1": "Evaporation and condensation move water through the air.",
        "q-rev-mix-b1": "Gravity pulls the Moon into orbit around Earth.",
        "q-rev-mix-a2": "Photosynthesis releases oxygen into the air.",
    }
    expected_sources = [
        ("q-rev-mix-a1", "Alpha Chapter", "Alpha Science"),
        ("q-rev-mix-b1", "Beta Chapter", "Beta Maths"),
        ("q-rev-mix-a2", "Alpha Chapter", "Alpha Science"),
    ]
    url = f"/ws/pipecat/sessions/{session_id}?token={token}"
    with client.websocket_connect(url) as socket:

        def drain_until(wanted):
            for _ in range(60):
                event = socket.receive_json()
                if event["type"] == "answer.reveal":
                    socket.send_json({
                        "type": "playback.done",
                        "question_id": event["question_id"],
                        "reveal_id": event["reveal_id"],
                        "reason": "ended",
                    })
                    continue
                if event["type"] == wanted:
                    return event
            raise AssertionError(f"never received {wanted}")

        ready = socket.receive_json()
        assert ready["type"] == "ready"
        assert ready["kind"] == "review"
        assert ready["review_scope"] == "mix"
        assert ready["minutes"] == 5
        assert ready["total"] == 3
        assert ready["chapter"] is None
        assert [c["title"] for c in ready["chapters"]] == ["Alpha Chapter", "Beta Chapter"]

        socket.send_json({"type": "ready"})
        for index, (question_id, chapter_title, subject_name) in enumerate(expected_sources):
            question_event = drain_until("question")
            assert question_event["index"] == index, question_event
            assert question_event["total"] == 3
            question_payload = question_event["question"]
            assert question_payload["id"] == question_id, question_payload
            assert question_payload["chapter_title"] == chapter_title
            assert question_payload["subject_name"] == subject_name
            assert question_payload["chapter_id"] in ("chp-rev-mix-a", "chp-rev-mix-b")
            assert "review_last_practised_at" in question_event["progress"]
            socket.send_json(
                {"type": "transcript", "text": answers[question_id], "final": True}
            )
            progress_event = drain_until("progress")
            assert progress_event["progress"]["question_id"] == question_id
            if index == 0:
                assert progress_event["progress"]["review_repetitions"] == 2
        summary_event = drain_until("summary")
        assert summary_event["xp_earned"] == 0
        summary = summary_event["summary"]
        assert summary["total_questions"] == 3
        assert summary["completed_questions"] == 3
        assert summary["subject_names"] == ["Alpha Science", "Beta Maths"]
        assert summary["words_said"] == 22
        assert [row["chapter_title"] for row in summary["questions"]] == [
            "Alpha Chapter", "Beta Chapter", "Alpha Chapter",
        ]

    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session.status == "completed"
        assert session.xp_earned == 0
        assert int(db.scalar(select(User.xp).where(User.id == student_id)) or 0) == before_xp
        assert len(db.scalars(select(ActivityDay).where(ActivityDay.user_id == student_id)).all()) == 1
        states = {
            row.question_id: row
            for row in db.scalars(select(QuestionReviewState)).all()
            if row.question_id in answers
        }
        assert (states["q-rev-mix-a1"].repetitions, states["q-rev-mix-a1"].interval_days) == (3, 7)
        assert states["q-rev-mix-a1"].last_session_id == session_id
        assert _utc(states["q-rev-mix-a1"].next_due_at) == _utc(
            session.completed_at
        ) + timedelta(days=7)
        assert states["q-rev-mix-b1"].repetitions == 2
        assert states["q-rev-mix-a2"].repetitions == 2

    # Second /end is frozen: no second ladder step, no XP, no streak change.
    again = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert again.status_code == 200, again.text
    assert again.json()["xp_earned"] == 0
    assert again.json()["kind"] == "review"
    assert again.json()["chapter"] is None
    assert again.json()["total_questions"] == 3
    with SessionLocal() as db:
        state = db.scalar(
            select(QuestionReviewState).where(
                QuestionReviewState.question_id == "q-rev-mix-a1"
            )
        )
        assert state.repetitions == 3
        assert int(db.scalar(select(User.xp).where(User.id == student_id)) or 0) == before_xp
        assert len(db.scalars(select(ActivityDay).where(ActivityDay.user_id == student_id)).all()) == 1


def _finalize_mixed_review(client, headers, student_id):
    """Create the mixed review, mark both teachers' questions, finalize it."""
    created = client.post("/api/sessions", headers=headers, json={"kind": "review"})
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    with SessionLocal() as db:
        alpha = db.get(Question, "q-rev-mix-a1")
        alpha_progress = db.scalar(
            select(QuestionProgress).where(
                QuestionProgress.session_id == session_id,
                QuestionProgress.question_id == alpha.id,
            )
        )
        alpha_progress.landed_labels = chunk_labels(alpha)
        alpha_progress.missing_labels = []
        alpha_progress.chunk_states = {
            label: "correct" for label in chunk_labels(alpha)
        }
        alpha_progress.complete = True
        alpha_progress.attempts = 2
        beta = db.get(Question, "q-rev-mix-b1")
        beta_progress = db.scalar(
            select(QuestionProgress).where(
                QuestionProgress.session_id == session_id,
                QuestionProgress.question_id == beta.id,
            )
        )
        beta_labels = chunk_labels(beta)
        beta_progress.landed_labels = beta_labels[:1]
        beta_progress.missing_labels = beta_labels[1:]
        beta_progress.chunk_states = {beta_labels[0]: "correct"}
        beta_progress.attempts = 1
        db.add_all([
            Turn(session_id=session_id, question_id=alpha.id, speaker="student",
                 text="meera own words here"),
            Turn(session_id=session_id, question_id=alpha.id, speaker="assistant",
                 text="alpha tutor line"),
            Turn(session_id=session_id, question_id=beta.id, speaker="student",
                 text="lata own words here"),
            Turn(session_id=session_id, question_id=beta.id, speaker="assistant",
                 text="beta tutor line"),
        ])
        db.commit()
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    return session_id


def test_selectable_counts_partition_by_first_language():
    from app.routers.review import _selectable_counts

    def cand(language, sid):
        return SimpleNamespace(
            chapter=SimpleNamespace(language=language),
            subject=SimpleNamespace(id=sid),
        )

    # Most-overdue first: mix and Science sessions speak English, so the
    # Hindi-due questions behind them are not selectable in this round.
    candidates = [
        cand("en", "sci"), cand("hi", "sci"), cand("en", "math"),
        cand("hi", "math"), cand("hi", "math"),
    ]
    mix, per_subject = _selectable_counts(candidates)
    assert mix == 2
    assert per_subject == {"sci": 1, "math": 1}
    assert _selectable_counts([]) == (0, {})


def _store_review_audio(session_id, question_id, tmp_path, seconds: float = 0.25):
    import asyncio
    import wave

    from app.database_models import SessionAudio, new_id
    from app.platform.object_storage import audio_key, get_object_storage

    recording_id = new_id("aud")
    key = audio_key(session_id, recording_id, track="mic", question_number=None)
    source = tmp_path / f"{recording_id}.wav"
    with wave.open(str(source), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * int(16000 * seconds))
    storage = get_object_storage()
    asyncio.run(storage.put_file(key, source))
    with SessionLocal() as db:
        db.add(SessionAudio(
            id=recording_id, session_id=session_id, question_id=question_id,
            object_key=key, storage_backend=storage.backend,
            byte_size=source.stat().st_size, duration_ms=int(seconds * 1000),
            sample_rate=16000, status="stored", track="mic", question_number=None,
            expires_at=datetime.now(UTC) + timedelta(days=30),
        ))
        db.commit()
    return recording_id


def test_generic_audio_routes_never_leak_other_teachers_review_audio(
    client, teacher_headers, lata_headers, tmp_path
):
    headers, student_id = _enrolled_student(client)
    with SessionLocal() as db:
        _seed_mixed_review(db, student_id)
    session_id = _finalize_mixed_review(client, headers, student_id)

    lata_recording = _store_review_audio(session_id, "q-rev-mix-b1", tmp_path)
    # Meera owns no stored recording yet: neither the preferred-audio route
    # nor the segment route may hand her Lata's comment (PR #16 P1).
    preferred = client.get(f"/api/sessions/{session_id}/audio", headers=teacher_headers)
    assert preferred.status_code == 404, preferred.text
    segment = client.get(
        f"/api/sessions/{session_id}/audio/{lata_recording}", headers=teacher_headers
    )
    assert segment.status_code == 404, segment.text
    assert client.get(
        f"/api/sessions/{session_id}/audio/{lata_recording}", headers=lata_headers
    ).status_code == 200
    assert client.get(
        f"/api/sessions/{session_id}/audio/{lata_recording}", headers=headers
    ).status_code == 200

    meera_recording = _store_review_audio(session_id, "q-rev-mix-a1", tmp_path)
    assert client.get(
        f"/api/sessions/{session_id}/audio/{meera_recording}", headers=teacher_headers
    ).status_code == 200
    assert client.get(
        f"/api/sessions/{session_id}/audio/{meera_recording}", headers=lata_headers
    ).status_code == 404


def test_teacher_filtered_review_visibility(client, teacher_headers, lata_headers):
    from app.tutor.session.transcripts import build_transcript

    headers, student_id = _enrolled_student(client)
    with SessionLocal() as db:
        _seed_mixed_review(db, student_id)
    session_id = _finalize_mixed_review(client, headers, student_id)

    # Meera sees only Alpha: counts, progress, turns and summary all filtered.
    response = client.get(f"/api/teacher/sessions/{session_id}", headers=teacher_headers)
    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["session"]["kind"] == "review"
    assert detail["session"]["review_scope"] == "mix"
    assert detail["session"]["chapter_id"] is None
    assert detail["session"]["chapter_title"] is None
    assert detail["session"]["subject_names"] == ["Alpha Science"]
    assert detail["session"]["completed_questions"] == 1
    # Alpha contributes two snapshot questions (a1 practised, a2 not yet).
    assert detail["session"]["total_questions"] == 2
    assert [row["question_id"] for row in detail["progress"]] == [
        "q-rev-mix-a1", "q-rev-mix-a2",
    ]
    assert [turn["text"] for turn in detail["turns"]] == [
        "meera own words here", "alpha tutor line",
    ]
    assert "lata own words" not in response.text
    assert "Beta Chapter" not in response.text
    assert detail["summary"]["subject_names"] == ["Alpha Science"]
    assert detail["summary"]["completed_questions"] == 1
    assert detail["summary"]["total_questions"] == 2
    assert detail["summary"]["words_said"] == 4
    assert [row["question_id"] for row in detail["summary"]["questions"]] == [
        "q-rev-mix-a1", "q-rev-mix-a2",
    ]
    # The stored whole-review next_step names Beta's missing point (orbit);
    # Meera's filtered summary must rebuild it from her own rows only.
    assert "orbit" not in response.text.lower()
    assert detail["summary"]["next_step"].startswith("Practise this point first:")

    # Lata sees only Beta, with her own filtered counts (0 of 1 complete).
    response = client.get(f"/api/teacher/sessions/{session_id}", headers=lata_headers)
    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["session"]["subject_names"] == ["Beta Maths"]
    assert detail["session"]["completed_questions"] == 0
    assert detail["session"]["total_questions"] == 1
    assert [row["question_id"] for row in detail["progress"]] == ["q-rev-mix-b1"]
    assert [turn["text"] for turn in detail["turns"]] == [
        "lata own words here", "beta tutor line",
    ]
    assert "meera own words" not in response.text

    # A teacher the student is not enrolled with gets the chapter 404.
    outsider_headers, _ = register(client, "teacher")
    response = client.get(f"/api/teacher/sessions/{session_id}", headers=outsider_headers)
    assert response.status_code == 404, response.text

    # Enrolled with the teacher, but she owns no snapshot chapter: still 404.
    loner_headers, loner = register(client, "teacher")
    with SessionLocal() as db:
        db.add(Classroom(id="cls-rev-loner", name="Loner class", class_level="Class 7",
                         subject="None", join_code="LONE-1", teacher_id=loner["id"]))
        db.add(Enrollment(id="enr-rev-loner", classroom_id="cls-rev-loner",
                          student_id=student_id, status="active", source="seed"))
        db.commit()
    response = client.get(f"/api/teacher/sessions/{session_id}", headers=loner_headers)
    assert response.status_code == 404, response.text

    # List views carry the same filtered slice.
    student_detail = client.get(
        f"/api/teacher/students/{student_id}", headers=teacher_headers
    ).json()
    review_rows = [s for s in student_detail["sessions"] if s["session_id"] == session_id]
    assert len(review_rows) == 1
    assert review_rows[0]["kind"] == "review"
    assert review_rows[0]["total_questions"] == 2
    assert review_rows[0]["subject_names"] == ["Alpha Science"]
    assert all(row["chapter_id"] for row in student_detail["chapters"])
    assert all(row["session_id"] != session_id for row in student_detail["chapters"])

    overview = client.get("/api/teacher/overview", headers=teacher_headers).json()
    review_rows = [s for s in overview["recent_sessions"] if s["session_id"] == session_id]
    assert review_rows and review_rows[0]["total_questions"] == 2

    meera_class = client.get("/api/teacher/classes/cls-7b", headers=teacher_headers).json()
    assert any(s["session_id"] == session_id for s in meera_class["recent_sessions"])
    lata_class = client.get(
        "/api/teacher/classes/cls-7b-hindi", headers=lata_headers
    ).json()
    lata_rows = [s for s in lata_class["recent_sessions"] if s["session_id"] == session_id]
    assert lata_rows and lata_rows[0]["subject_names"] == ["Beta Maths"]

    # The stored transcript artifact itself is unfiltered (it is the record).
    with SessionLocal() as db:
        payload = build_transcript(
            db, db.get(LearningSession, session_id), db.get(User, student_id)
        )
    assert payload["kind"] == "review"
    assert payload["chapter"]["title"] == "Spaced review"
    assert [c["title"] for c in payload["chapters"]] == ["Alpha Chapter", "Beta Chapter"]
    assert {turn["question"] for turn in payload["turns"]} == {
        "Alpha question one?", "Beta question one?",
    }

    # Chapter-session teacher views are unchanged.
    chapter_created = client.post(
        "/api/sessions", headers=headers, json={"chapter_id": "chp-nutrition"}
    )
    assert chapter_created.status_code == 200, chapter_created.text
    chapter_session_id = chapter_created.json()["session_id"]
    client.post(f"/api/sessions/{chapter_session_id}/end", headers=headers)
    detail = client.get(
        f"/api/teacher/sessions/{chapter_session_id}", headers=teacher_headers
    ).json()
    assert detail["session"]["kind"] == "chapter"
    assert detail["session"]["chapter_id"] == "chp-nutrition"
    assert detail["session"]["chapter_title"] == "Nutrition in Plants"
    assert detail["session"]["subject_names"] == ["Science"]
    assert detail["session"]["total_questions"] == 6
    assert len(detail["progress"]) == 6
    response = client.get(
        f"/api/teacher/sessions/{chapter_session_id}", headers=lata_headers
    )
    assert response.status_code == 404, response.text


def test_home_recent_review_row_renders_from_summary(client):
    headers, student_id = _enrolled_student(client)
    with SessionLocal() as db:
        _seed_mixed_review(db, student_id)
    session_id = _finalize_mixed_review(client, headers, student_id)

    home = client.get("/api/home", headers=headers)
    assert home.status_code == 200, home.text
    rows = [r for r in home.json()["recent_sessions"] if r["session_id"] == session_id]
    assert len(rows) == 1
    row = rows[0]
    assert row["chapter"] is None
    assert row["kind"] == "review"
    assert row["subject_names"] == ["Alpha Science", "Beta Maths"]
    assert row["summary"]["subject_names"] == ["Alpha Science", "Beta Maths"]
    assert row["xp_earned"] == 0


def test_migration_0010_nullable_chapter_roundtrip(tmp_path, monkeypatch):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'rev0010.db'}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = db_module._alembic_config()
    command.upgrade(config, "0011_spaced_review")

    def chapter_notnull(connection):
        rows = connection.execute(
            sa.text("PRAGMA table_info('learning_sessions')")).all()
        return {row[1]: row[3] for row in rows}["chapter_id"]

    with engine.begin() as connection:
        connection.execute(sa.text(
            "INSERT INTO users (id, name, email, password_hash, role, avatar_tone, "
            "streak, xp, created_at) VALUES ('usr-1', 'Kid', 'kid@test', 'hash', "
            "'student', 'teal', 0, 0, '2026-12-12 00:00:00')"))
        connection.execute(sa.text(
            "INSERT INTO subjects (id, name, code, class_level, is_language, "
            "configurable, sort_order) VALUES ('sub-1', 'Science', 'SCI', '7', 0, 1, 1)"))
        connection.execute(sa.text(
            "INSERT INTO chapters (id, subject_id, class_level, title, summary, "
            "language, emoji, published, visibility, sort_order) VALUES "
            "('chp-1', 'sub-1', '7', 'T', 'S', 'en', 'x', 1, 'library', 1)"))
        connection.execute(sa.text(
            "INSERT INTO learning_sessions (id, student_id, chapter_id, status, "
            "language, current_question_index, xp_earned, started_at) VALUES "
            "('ses-chapter', 'usr-1', 'chp-1', 'completed', 'en', 0, 0, "
            "'2026-12-12 00:00:00')"))
        assert chapter_notnull(connection) == 1

    command.upgrade(config, "head")
    with engine.begin() as connection:
        assert chapter_notnull(connection) == 0
        connection.execute(sa.text(
            "INSERT INTO learning_sessions (id, student_id, chapter_id, status, "
            "language, current_question_index, xp_earned, started_at, kind, "
            "review_scope, review_minutes) VALUES "
            "('ses-review', 'usr-1', NULL, 'active', 'en', 0, 0, "
            "'2026-12-13 00:00:00', 'review', 'mix', 5)"))

    command.downgrade(config, "0011_spaced_review")
    with engine.connect() as connection:
        assert connection.execute(
            sa.text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "0011_spaced_review")
        assert chapter_notnull(connection) == 1
        ids = {row[0] for row in connection.execute(
            sa.text("SELECT id FROM learning_sessions"))}
        assert ids == {"ses-chapter"}

    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.execute(
            sa.text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "0014_activity_days")
        assert chapter_notnull(connection) == 0
        ids = {row[0] for row in connection.execute(
            sa.text("SELECT id FROM learning_sessions"))}
        assert ids == {"ses-chapter"}
