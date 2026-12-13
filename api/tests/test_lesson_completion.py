"""Lesson close is one operation, even when two transports race it."""

from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal
from app.database_models import LearningSession, Question, QuestionProgress, User
from app.tutor.pedagogy.grading import chunk_labels
from app.tutor.pedagogy.completion import finalize_lesson, streak_ending_today


def _create_session(client, headers) -> str:
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert response.status_code == 200, response.text
    return response.json()["session_id"]


def _xp(db, user_id: str) -> int:
    return int(db.scalar(select(User.xp).where(User.id == user_id)) or 0)


def _streak(db, user_id: str) -> int:
    return int(db.scalar(select(User.streak).where(User.id == user_id)) or 0)


def test_streak_counts_consecutive_days_and_weekends_rest():
    from datetime import date, timedelta

    monday = date(2026, 12, 7)  # Monday
    assert monday.weekday() == 0
    # No prior practice: today alone lights the streak.
    assert streak_ending_today(set(), monday) == 1
    # Friday -> Monday is one run (weekend neither counts nor breaks).
    assert streak_ending_today({monday - timedelta(days=3)}, monday) == 2
    # Saturday practice still counts; the Sunday rest does not break it.
    assert streak_ending_today({monday - timedelta(days=2)}, monday) == 2
    # A missed weekday (Friday) breaks the run, older days do not rescue it.
    assert streak_ending_today({monday - timedelta(days=5)}, monday) == 1
    # Three straight school days.
    assert (
        streak_ending_today(
            {monday - timedelta(days=1), monday - timedelta(days=2)}, monday
        )
        == 3
    )


def _cover_first_question(session_id: str) -> str:
    """Mark one question complete and return the student id."""
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session is not None
        question = db.scalar(
            select(Question)
            .where(Question.chapter_id == session.chapter_id)
            .order_by(Question.number)
        )
        progress = db.scalar(
            select(QuestionProgress).where(
                QuestionProgress.session_id == session.id,
                QuestionProgress.question_id == question.id,
            )
        )
        progress.landed_labels = chunk_labels(question)
        progress.missing_labels = []
        progress.complete = True
        db.commit()
        return session.student_id


def test_finalize_lesson_awards_xp_once_even_when_called_twice(client, headers):
    session_id = _create_session(client, headers)
    user_id = _cover_first_question(session_id)

    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        before = _xp(db, user_id)
        first = finalize_lesson(db, session)
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        after_first = _xp(db, user_id)
        second = finalize_lesson(db, session)
    with SessionLocal() as db:
        after_second = _xp(db, user_id)

    assert first.finalized is True
    assert second.finalized is False
    assert first.xp_earned == 10
    assert second.xp_earned == 10
    assert after_first == before + 10
    assert after_second == after_first
    assert first.summary["total_questions"] == 6
    # The streak is written by the same exactly-once close: one practised
    # day, and the losing second call cannot count it again.
    with SessionLocal() as db:
        assert _streak(db, user_id) == 1


def test_socket_completion_then_http_end_does_not_award_twice(client, auth, headers):
    session_id = _create_session(client, headers)
    user_id = _cover_first_question(session_id)

    with SessionLocal() as db:
        before = _xp(db, user_id)

    url = f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_json({"type": "ready"})
        assert socket.receive_json()["type"] == "question"
        assert socket.receive_json()["type"] == "assistant"
        socket.send_json({"type": "end"})
        summary = socket.receive_json()
        while summary["type"] != "summary":
            summary = socket.receive_json()

    with SessionLocal() as db:
        after_socket = _xp(db, user_id)
        closed = db.get(LearningSession, session_id)
        assert closed.cost is not None
        assert closed.cost["status"] == "measured"

    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    assert ended.json()["xp_earned"] == summary["xp_earned"]

    with SessionLocal() as db:
        after_http = _xp(db, user_id)

    assert summary["xp_earned"] == 10
    assert after_socket == before + 10
    assert after_http == after_socket


def test_finalize_lesson_rereads_progress_committed_by_another_connection(client, headers):
    """A stale identity map must not build the summary from pre-grade rows.

    Two sockets for one learning session each hold their own Session. The
    stale one finalizing used to summarize the progress it loaded at connect
    time, wiping grades the other connection had already committed.
    """
    session_id = _create_session(client, headers)

    with SessionLocal() as db:
        stale_session = db.get(LearningSession, session_id)
        stale_rows = db.scalars(
            select(QuestionProgress).where(
                QuestionProgress.session_id == session_id
            )
        ).all()
        assert stale_rows and all(not row.landed_labels for row in stale_rows)

        # The other connection grades and commits while this one idles.
        _cover_first_question(session_id)

        completion = finalize_lesson(db, stale_session)

    assert completion.finalized is True
    assert completion.summary["completed_questions"] == 1
    assert completion.summary["strengths"], completion.summary
    assert completion.xp_earned == 10
