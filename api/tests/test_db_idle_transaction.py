from __future__ import annotations

import threading

import pytest

from app.tutor.engine.tutor_processor import TutorProcessor


class _FakeDB:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def in_transaction(self) -> bool:
        return True

    def commit(self) -> None:
        self.calls.append("commit")

    def rollback(self) -> None:
        self.calls.append("rollback")


def _tutor() -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor.db = _FakeDB()
    tutor._db_lock = threading.Lock()
    return tutor


def test_read_step_does_not_touch_the_session():
    """Committing after a read flushes buffered progress; rollback expires it."""
    tutor = _tutor()

    assert tutor._run_db_locked(lambda: 7) == 7
    assert tutor.db.calls == []


def test_failed_step_rolls_back_the_poisoned_session():
    tutor = _tutor()

    def boom() -> None:
        raise RuntimeError("stream was idle for too long")

    with pytest.raises(RuntimeError):
        tutor._run_db_locked(boom)

    assert tutor.db.calls == ["rollback"]


def test_idle_transaction_is_treated_as_a_disconnect():
    """The pool must discard the connection; the server already rolled back."""
    from app.turso_dialect import TursoDialect

    dialect = TursoDialect()
    error = Exception(
        "SQLite error: interactive transaction was rolled back because the "
        "stream was idle for too long; retry the transaction"
    )

    assert dialect.is_disconnect(error, None, None) is True


def test_close_and_advance_is_one_commit():
    """A failure between closing and advancing used to re-ask a graded question."""
    from types import SimpleNamespace

    class _CommitDB:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def commit(self) -> None:
            self.calls.append("commit")

    tutor = object.__new__(TutorProcessor)
    tutor.db = _CommitDB()
    tutor._awaiting_echo = True
    tutor._coach_steps = {}
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor.index = 0
    tutor.questions = [1, 2]
    tutor.session = SimpleNamespace(current_question_index=0)
    progress = SimpleNamespace(missing_labels=["left"], complete=False)
    question = SimpleNamespace(id="q1")

    tutor._close_and_advance(question, progress, complete=True)

    assert progress.complete is True
    assert progress.missing_labels == []
    assert tutor.index == 1
    assert tutor.session.current_question_index == 1
    assert tutor.db.calls == ["commit"]
