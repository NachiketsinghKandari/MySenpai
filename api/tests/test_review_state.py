"""The spaced-review ladder and its transport.

The ladder tests are pure (SimpleNamespace priors, like test_completion.py);
the API tests drive a real finalized session and read the due set back.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.database_models import Enrollment, QuestionProgress, User
from app.tutor.pedagogy.review_state import outcome_of, plan_step

NUTRITION = {"chapter_id": "chp-nutrition", "language": "en"}


def prior_row(repetitions: int = 0, lapses: int = 0):
    return SimpleNamespace(repetitions=repetitions, lapses=lapses)


def progress_row(**overrides):
    fields = dict(complete=False, chunk_states={}, attempts=1)
    fields.update(overrides)
    return SimpleNamespace(**fields)


def _now():
    return datetime.now(UTC)


# -- The ladder -------------------------------------------------------------


def test_a_clean_answer_opens_the_ladder():
    step = plan_step(None, "clean", now=_now())
    assert step.interval_days == 1
    assert step.repetitions == 1
    assert step.next_due_at > _now()


def test_consecutive_cleans_climb_the_ladder():
    step = plan_step(prior_row(repetitions=1), "clean", now=_now())
    assert step.interval_days == 3
    assert step.repetitions == 2
    assert step.lapses == 0


def test_the_ladder_caps_at_five_weeks():
    step = plan_step(prior_row(repetitions=9), "clean", now=_now())
    assert step.interval_days == 35


def test_a_partial_answer_is_due_today_and_keeps_progress():
    step = plan_step(prior_row(repetitions=2), "partial", now=_now())
    assert step.interval_days == 0
    assert step.repetitions == 2
    assert step.lapses == 0


def test_a_forgotten_answer_resets_and_counts_a_lapse():
    step = plan_step(prior_row(repetitions=3, lapses=0), "practice", now=_now())
    assert step.interval_days == 0
    assert step.repetitions == 0
    assert step.lapses == 1


def test_a_first_failure_is_not_counted_as_a_lapse():
    step = plan_step(prior_row(repetitions=0), "practice", now=_now())
    assert step.lapses == 0


def test_an_assisted_complete_is_partial_not_clean():
    row = progress_row(complete=True, chunk_states={"a": "assisted", "b": "correct"})
    assert outcome_of(row) == "partial"


def test_an_incomplete_question_is_practice():
    assert outcome_of(progress_row(complete=False)) == "practice"


# -- The transport ----------------------------------------------------------


def test_nothing_is_due_before_the_first_session(client: TestClient, headers):
    due = client.get("/api/review/due", headers=headers)
    assert due.status_code == 200, due.text
    assert due.json()["due_count"] == 0

    created = client.post("/api/review/sessions", headers=headers, json={})
    assert created.status_code == 409, created.text


def test_ending_a_session_halfway_makes_it_due(client: TestClient, headers):
    _ended_session_with_unfinished_answers(client, headers)

    due = client.get("/api/review/due", headers=headers).json()
    assert due["due_count"] >= 1

    created = client.post("/api/review/sessions", headers=headers, json={})
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["chapter"]["id"] == "review"
    assert body["chapter"]["question_count"] == due["due_count"]

    # Resuming returns the open session, not a freshly drawn set.
    again = client.post("/api/review/sessions", headers=headers, json={})
    assert again.json()["session_id"] == body["session_id"]

    state = client.get(f"/api/sessions/{body['session_id']}", headers=headers)
    assert state.status_code == 200, state.text
    assert state.json()["chapter"]["title"] == "Mixed review"


def test_a_clean_answer_is_due_tomorrow_not_today(client: TestClient, headers):
    session_id = _open_session(client, headers)
    _mark_all_covered(session_id)
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text

    due = client.get("/api/review/due", headers=headers).json()
    assert due["due_count"] == 0


def test_a_guided_answer_is_due_today_not_tomorrow(client: TestClient, headers):
    """A completion that needed the coach's help keeps its assisted trace
    through finalize, so the ladder holds it due today (partial), never
    pushing it a day out as a clean answer would."""
    session_id = _open_session(client, headers)
    _mark_all_covered(session_id, state="assisted")
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text

    due = client.get("/api/review/due", headers=headers).json()
    assert due["due_count"] >= 1


def test_a_teacher_sees_the_students_due_count(
    client: TestClient, headers, teacher_headers
):
    _ended_session_with_unfinished_answers(client, headers)

    with SessionLocal() as db:
        student_id = db.scalar(select(User.id).where(User.email == "aryan@mysenpai.app"))
    detail = client.get(f"/api/teacher/students/{student_id}", headers=teacher_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["review_due_count"] >= 1


def test_a_teacher_reads_review_sessions_with_no_chapter(
    client: TestClient, headers, teacher_headers
):
    """A review session must not 500 the teacher views it appears in.

    The summary row has no chapter at all, so both the student page and the
    class page have to serialize it.
    """
    _ended_session_with_unfinished_answers(client, headers)
    created = client.post("/api/review/sessions", headers=headers, json={})
    assert created.status_code == 200, created.text

    with SessionLocal() as db:
        student_id = db.scalar(select(User.id).where(User.email == "aryan@mysenpai.app"))
        class_id = db.scalar(
            select(Enrollment.classroom_id).where(
                Enrollment.student_id == student_id, Enrollment.status == "active"
            )
        )
    detail = client.get(f"/api/teacher/students/{student_id}", headers=teacher_headers)
    assert detail.status_code == 200, detail.text
    review_rows = [
        row for row in detail.json()["sessions"] if row["chapter_id"] is None
    ]
    assert review_rows, "the open review session is missing from the history"
    assert all(row["chapter_title"] == "Mixed review" for row in review_rows)

    # The rows are metadata only: no teacher passes the detail/audio gate
    # for a mixed set that may hold another teacher's chapters.
    review_id = created.json()["session_id"]
    detail_page = client.get(f"/api/teacher/sessions/{review_id}", headers=teacher_headers)
    assert detail_page.status_code == 404, detail_page.text
    audio_page = client.get(
        f"/api/teacher/sessions/{review_id}/audio/aud-missing", headers=teacher_headers
    )
    assert audio_page.status_code == 404, audio_page.text

    class_page = client.get(f"/api/teacher/classes/{class_id}", headers=teacher_headers)
    assert class_page.status_code == 200, class_page.text
    assert any(
        row["chapter_id"] is None for row in class_page.json()["recent_sessions"]
    )


def test_the_report_carries_personal_records(client: TestClient, headers):
    """The summary's records block: duration and exact points against history."""
    session_id = _ended_session_with_unfinished_answers(client, headers)
    state = client.get(f"/api/sessions/{session_id}", headers=headers).json()
    records = (state.get("summary") or {}).get("records")
    assert records is not None, state.get("summary")
    assert records["duration_seconds"] >= 1
    assert records["previous_fastest_seconds"] is None  # first run of this chapter

    second = _ended_session_with_unfinished_answers(client, headers)
    state = client.get(f"/api/sessions/{second}", headers=headers).json()
    records = (state.get("summary") or {}).get("records")
    assert records is not None
    assert records["previous_fastest_seconds"] >= 1
    assert records["points_exact"] >= 0


def test_a_three_day_old_due_set_carries_overdue_days(client: TestClient, headers):
    """The home card's nudge: days since the oldest due question passed."""
    from app.database_models import QuestionReviewState

    _ended_session_with_unfinished_answers(client, headers)
    with SessionLocal() as db:
        for row in db.scalars(select(QuestionReviewState)).all():
            row.next_due_at = datetime.now(UTC) - timedelta(days=4)
        db.commit()
    due = client.get("/api/review/due", headers=headers).json()
    assert due["overdue_days"] >= 3


def _open_session(client: TestClient, headers) -> str:
    """One open chapter session, with a progress row per chapter question."""
    created = client.post("/api/sessions", headers=headers, json=NUTRITION)
    assert created.status_code == 200, created.text
    return created.json()["session_id"]


def _ended_session_with_unfinished_answers(client: TestClient, headers) -> str:
    """Answer one question, finish nothing: every touched question is due now."""
    session_id = _open_session(client, headers)
    with SessionLocal() as db:
        for row in db.scalars(
            select(QuestionProgress).where(QuestionProgress.session_id == session_id)
        ).all():
            row.attempts = 1
            row.complete = False
        db.commit()
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    return session_id


def _mark_all_covered(session_id: str, *, state: str = "correct") -> None:
    """Cover every question in ``state``: correct is due tomorrow, assisted today."""
    from app.database_models import Question

    with SessionLocal() as db:
        for row in db.scalars(
            select(QuestionProgress).where(QuestionProgress.session_id == session_id)
        ).all():
            question = db.get(Question, row.question_id)
            labels = [chunk["label"] for chunk in (question.recall_chunks or [])]
            row.attempts = 1
            row.complete = True
            row.landed_labels = labels
            row.missing_labels = []
            row.chunk_states = {label: state for label in labels}
        db.commit()
