"""Spaced review P0+P1: ladder, outcomes, due queue, finalize exactly-once."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import sqlalchemy as sa
from alembic import command
from factories import register
from sqlalchemy import select

from app import database as db_module
from app.database import SessionLocal
from app.database_models import (
    Chapter,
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
    assert payload["subjects"] == [
        {"subject_id": "sub-rev-math", "name": "Maths", "due_count": 1},
        {"subject_id": "sub-rev-sci", "name": "Science", "due_count": 3},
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
        assert int(db.scalar(select(User.streak).where(User.id == user_id)) or 0) == 1
        assert int(db.scalar(select(User.xp).where(User.id == user_id)) or 0) == before_xp + 10

    # Second /end is the losing caller: no second ladder step, no second XP.
    again = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert again.status_code == 200, again.text
    with SessionLocal() as db:
        rows = [r for r in db.scalars(select(QuestionReviewState)).all()
                if r.last_session_id == session_id]
        assert len(rows) == 2
        assert {r.question_id: r.repetitions for r in rows}[clean_qid] == 1
        assert int(db.scalar(select(User.xp).where(User.id == user_id)) or 0) == before_xp + 10
        assert int(db.scalar(select(User.streak).where(User.id == user_id)) or 0) == 1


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
        assert version == "0009_spaced_review"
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
