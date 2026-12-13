"""Weekly streaks from activity days, and the XP tiers that feed them."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.database import SessionLocal
from app.database_models import (
    ActivityDay,
    Chapter,
    LearningSession,
    Question,
    QuestionProgress,
    Subject,
    User,
)
from app.time_utils import local_now
from app.tutor.pedagogy.completion import finalize_lesson
from app.tutor.pedagogy.grading import chunk_labels
from app.tutor.pedagogy.streak import StreakInfo, compute_streak, to_local_date

# Wednesday; its ISO week starts Monday 2026-01-05.
TODAY = date(2026, 1, 7)


def test_no_activity_days_is_zero_zero():
    assert compute_streak([], TODAY) == StreakInfo(streak_weeks=0, this_week_days=0)


def test_future_days_are_ignored():
    assert compute_streak([date(2026, 1, 8)], TODAY) == StreakInfo(0, 0)


def test_mon_tue_this_week_plus_previous_two_weeks():
    days = [
        date(2025, 12, 23),  # week of Mon 2025-12-22
        date(2025, 12, 30),  # week of Mon 2025-12-29
        date(2026, 1, 5),  # this Monday
        date(2026, 1, 6),  # this Tuesday
        date(2026, 1, 5),  # duplicate day still counts once
    ]
    assert compute_streak(days, TODAY) == StreakInfo(streak_weeks=3, this_week_days=2)


def test_grace_anchor_last_week_keeps_streak_alive():
    days = [date(2025, 12, 23), date(2025, 12, 30)]
    assert compute_streak(days, TODAY) == StreakInfo(streak_weeks=2, this_week_days=0)


def test_only_two_weeks_ago_is_broken():
    assert compute_streak([date(2025, 12, 23)], TODAY) == StreakInfo(0, 0)


def test_current_week_only_after_a_gap_is_one():
    days = [date(2025, 12, 23), date(2026, 1, 6)]  # nothing in the Dec 29 week
    assert compute_streak(days, TODAY) == StreakInfo(streak_weeks=1, this_week_days=1)


def test_weekend_activity_lights_its_week():
    sunday = date(2026, 1, 11)
    days = [date(2025, 12, 31), date(2026, 1, 10)]  # prev week, then Saturday
    assert compute_streak(days, sunday) == StreakInfo(streak_weeks=2, this_week_days=1)


def test_ist_boundary_rolls_the_local_date_forward():
    moment = datetime(2026, 1, 5, 19, 0, tzinfo=UTC)
    assert to_local_date(moment, ZoneInfo("Asia/Kolkata")) == date(2026, 1, 6)
    assert to_local_date(moment, "Asia/Kolkata") == date(2026, 1, 6)


def _create_session(client, headers) -> str:
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert response.status_code == 200, response.text
    return response.json()["session_id"]


def _first_question(session_id: str) -> tuple[str, Question]:
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session is not None
        question = db.scalar(
            select(Question)
            .where(Question.chapter_id == session.chapter_id)
            .order_by(Question.number)
        )
        assert question is not None
        return session.student_id, question


def _cover_first_question(session_id: str) -> str:
    student_id, question = _first_question(session_id)
    with SessionLocal() as db:
        progress = db.scalar(
            select(QuestionProgress).where(
                QuestionProgress.session_id == session_id,
                QuestionProgress.question_id == question.id,
            )
        )
        assert progress is not None
        progress.landed_labels = chunk_labels(question)
        progress.missing_labels = []
        progress.chunk_states = {}
        progress.complete = True
        db.commit()
    return student_id


def _partially_cover_first_question(session_id: str, landed_count: int = 3) -> str:
    student_id, question = _first_question(session_id)
    labels = chunk_labels(question)
    with SessionLocal() as db:
        progress = db.scalar(
            select(QuestionProgress).where(
                QuestionProgress.session_id == session_id,
                QuestionProgress.question_id == question.id,
            )
        )
        assert progress is not None
        progress.landed_labels = labels[:landed_count]
        progress.missing_labels = labels[landed_count:]
        progress.chunk_states = {}
        progress.complete = False
        db.commit()
    return student_id


def _finalize(session_id: str):
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session is not None
        return finalize_lesson(db, session)


def _activity_rows(user_id: str) -> list[ActivityDay]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(ActivityDay).where(ActivityDay.user_id == user_id)
            ).all()
        )


def test_finalize_records_one_activity_day_and_me_reports_the_streak(client, headers):
    session_id = _create_session(client, headers)
    user_id = _cover_first_question(session_id)
    assert _activity_rows(user_id) == []

    first = _finalize(session_id)
    assert first.finalized is True
    assert first.xp_earned == 10  # first-ever completion of the question

    rows = _activity_rows(user_id)
    assert len(rows) == 1
    assert rows[0].local_date == local_now().date()

    second = _finalize(session_id)
    assert second.finalized is False
    assert len(_activity_rows(user_id)) == 1

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    body = me.json()
    assert body["streak_weeks"] >= 1
    assert body["this_week_days"] >= 1
    assert "streak" not in body


def test_second_completion_of_same_question_awards_five(client, headers):
    first_session = _create_session(client, headers)
    _cover_first_question(first_session)
    assert _finalize(first_session).xp_earned == 10

    second_session = _create_session(client, headers)
    _cover_first_question(second_session)
    completion = _finalize(second_session)
    assert completion.finalized is True
    assert completion.xp_earned == 5


def test_activity_days_migration_backfills_completed_sessions(tmp_path, monkeypatch):
    import sqlalchemy as sa
    from alembic import command
    from sqlalchemy.orm import Session

    from app import database as db_module

    monkeypatch.setenv("APP_TIMEZONE", "Asia/Kolkata")
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'backfill.db'}")
    monkeypatch.setattr(db_module, "engine", engine)
    command.upgrade(db_module._alembic_config(), "0013_question_section")

    with Session(engine) as session:
        session.add_all(
            [
                Subject(id="sub-bf", name="Science", code="BF", class_level="Class 7"),
                User(
                    id="usr-bf",
                    name="Backfill",
                    email="backfill@example.com",
                    password_hash="h",
                ),
                Chapter(id="chp-bf", subject_id="sub-bf", class_level="Class 7", title="BF"),
            ]
        )
        session.flush()
        session.add_all(
            [
                LearningSession(
                    id="ses-bf-1",
                    student_id="usr-bf",
                    chapter_id="chp-bf",
                    status="completed",
                    completed_at=datetime(2026, 1, 5, 19, 0, tzinfo=UTC),
                ),
                LearningSession(
                    id="ses-bf-2",
                    student_id="usr-bf",
                    chapter_id="chp-bf",
                    status="completed",
                    completed_at=datetime(2026, 1, 5, 20, 30, tzinfo=UTC),
                ),
                LearningSession(
                    id="ses-bf-3",
                    student_id="usr-bf",
                    chapter_id="chp-bf",
                    status="completed",
                    completed_at=datetime(2026, 1, 4, 19, 0, tzinfo=UTC),
                ),
                LearningSession(
                    id="ses-bf-active",
                    student_id="usr-bf",
                    chapter_id="chp-bf",
                    status="active",
                ),
            ]
        )
        session.commit()

    command.upgrade(db_module._alembic_config(), "head")

    with engine.connect() as connection:
        rows = connection.execute(
            sa.text("SELECT user_id, local_date FROM activity_days ORDER BY local_date")
        ).all()
    # 19:00Z and 20:30Z on Jan 5 are both Jan 6 in Asia/Kolkata (one row);
    # Jan 4 19:00Z is Jan 5 local; the active session contributes nothing.
    assert [(row[0], str(row[1])) for row in rows] == [
        ("usr-bf", "2026-01-05"),
        ("usr-bf", "2026-01-06"),
    ]


def test_partial_completion_awards_proportional_xp(client, headers):
    session_id = _create_session(client, headers)
    _, question = _first_question(session_id)
    labels = chunk_labels(question)
    assert len(labels) == 6  # first nutrition question; 3 of 6 landed below

    _partially_cover_first_question(session_id, landed_count=3)
    completion = _finalize(session_id)

    row = completion.summary["questions"][0]
    assert row["complete"] is False
    assert len(row["landed"]) == 3
    assert len(row["chunks"]) == 6
    # floor(5 * 3 / 6 + 0.5) == 3
    assert completion.xp_earned == 3


def test_legacy_adoption_backfills_activity_days(tmp_path, monkeypatch):
    """Pre-Alembic DBs are stamped at head without running 0014.

    create_all makes the empty activity_days table; the legacy backfill
    must fill it from completed sessions (IST days, duplicates collapsed,
    active sessions and unknown students skipped).
    """
    import sqlalchemy as sa

    from app import database as db_module

    engine = sa.create_engine(f"sqlite:///{tmp_path / 'legacy-streak.db'}")
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "CREATE TABLE users (id VARCHAR(64) PRIMARY KEY, "
                "name VARCHAR(120), email VARCHAR(255), password_hash VARCHAR(255))"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO users VALUES ('usr-lg', 'Legacy', 'lg@example.com', 'h')"
            )
        )
        connection.execute(
            sa.text(
                "CREATE TABLE learning_sessions (id VARCHAR(64) PRIMARY KEY, "
                "student_id VARCHAR(64), chapter_id VARCHAR(64), "
                "status VARCHAR(20), completed_at DATETIME)"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO learning_sessions VALUES "
                "('ses-lg-1', 'usr-lg', 'chp-x', 'completed', '2026-01-05T19:00:00'), "
                "('ses-lg-2', 'usr-lg', 'chp-x', 'completed', '2026-01-05T20:30:00'), "
                "('ses-lg-3', 'usr-lg', 'chp-x', 'completed', '2026-01-04T19:00:00'), "
                "('ses-lg-4', 'usr-lg', 'chp-x', 'active', '2026-01-05T19:00:00'), "
                "('ses-lg-5', 'usr-ghost', 'chp-x', 'completed', '2026-01-05T19:00:00')"
            )
        )
    monkeypatch.setattr(db_module, "engine", engine)

    db_module.init_db()

    with engine.connect() as connection:
        rows = connection.execute(
            sa.text("SELECT user_id, local_date FROM activity_days ORDER BY local_date")
        ).all()
    assert [(row[0], str(row[1])) for row in rows] == [
        ("usr-lg", "2026-01-05"),
        ("usr-lg", "2026-01-06"),
    ]
