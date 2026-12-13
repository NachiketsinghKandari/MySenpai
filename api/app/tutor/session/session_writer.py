"""Persistence for one live recitation session.

The mixin owns the SQLAlchemy session, buffered writes and the worker-thread
hand-off; ``TutorProcessor`` owns conversation state. Tests build it with
``object.__new__`` and set the same private fields.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.api_serializers import progress_out, question_out
from app.database_models import (
    LearningSession,
    Observation,
    Question,
    QuestionProgress,
    Turn,
    User,
    new_id,
    utcnow,
)
from app.platform.object_storage import get_object_storage
from app.tutor.session.transcripts import save_session_transcript

from ..pedagogy.grading import chunk_labels, evaluate_answer

logger = logging.getLogger(__name__)


class SessionWriter:
    """The database half of a live session."""

    def __init__(
        self,
        *,
        db: Session,
        user: User,
        session: LearningSession,
        stt_provider: str,
        voice_provider: str,
        **kwargs: Any,
    ) -> None:
        # In TutorProcessor's MRO the next class is Pipecat's FrameProcessor,
        # which still needs its own initialisation.
        super().__init__(**kwargs)
        self.db = db
        self.user = user
        self.session = session
        self.stt_provider = stt_provider
        self.voice_provider = voice_provider
        # Every session owns one SQLAlchemy Session. A threading lock (not an
        # asyncio one) is what keeps it single-threaded even if a worker thread
        # outlives the coroutine that started it, which is exactly what happens
        # when the socket closes mid-commit.
        self._db_lock = threading.Lock()
        # The request-scoped close must take the same lock; a worker thread can
        # still be committing when the websocket handler returns.
        self.db.info["mysenpai_db_lock"] = self._db_lock
        # Turns and observations are held here and written in batches. One
        # commit per exchange is a Turso round trip in the audio path.
        self._pending_turns: list[dict] = []
        self._pending_obs: list[dict] = []

    def _load_coach_steps(self) -> dict[str, int]:
        steps: dict[str, int] = {}
        rows = self.db.scalars(
            select(Observation)
            .where(Observation.session_id == self.session.id)
            .order_by(Observation.created_at)
        ).all()
        for row in rows:
            if row.question_id is None:
                continue
            # Legacy hint rows from pre-deploy sessions still count; no new hint rows are written.
            # Landed points never reset the count; only a new question
            # (a different question_id) starts its own count.
            if row.kind in {"coach", "pause", "hint"}:
                steps[row.question_id] = steps.get(row.question_id, 0) + 1
        return steps

    async def _run_db(self, work: Callable[[], Any]) -> Any:
        """Run one synchronous database step off the event loop.

        Turso commits are HTTP round trips; the lock keeps the session
        single-threaded.
        """
        return await asyncio.to_thread(self._run_db_locked, work)

    def _run_db_locked(self, work: Callable[[], Any]) -> Any:
        with self._db_lock:
            try:
                return work()
            except Exception:
                # A failed flush leaves the Session poisoned: every later
                # statement raises PendingRollbackError until it is reset.
                self.db.rollback()
                raise
            # No commit here on purpose. Reads do not open a server
            # transaction with this driver, and a commit after every read
            # would flush the in-memory progress the buffer is meant to hold.
            # Writes commit at the question boundary and at session close.

    async def close_db(self) -> None:
        """Close this session's Session after any worker thread is finished."""
        await asyncio.to_thread(self._close_db_locked)

    def _close_db_locked(self) -> None:
        with self._db_lock:
            try:
                self._flush_pending()
            except Exception:
                logger.exception("Could not flush buffered turns before close")
                self.db.rollback()
            self.db.close()

    async def save_cost(self, cost: dict) -> None:
        """Write the measured price of this session before the DB closes."""

        def write() -> None:
            self.session.cost = cost
            self.db.commit()

        await self._run_db(write)

    async def save_transcript(self) -> None:
        """Upload transcript.json + .txt before this DB session closes."""
        try:
            await self._run_db(self._flush_pending)
        except Exception:
            logger.exception("Could not flush buffered turns for %s", self.session.id)
        try:
            await save_session_transcript(
                db=self.db,
                session=self.session,
                user=self.user,
                storage=get_object_storage(),
                run_db=self._run_db,
                stt_provider=self.stt_provider,
                tts_provider=self.voice_provider,
            )
        except Exception:
            # Losing the artifact is bad, but never as bad as losing the
            # session close path after the audio has already uploaded.
            logger.exception("Could not save transcript for %s", self.session.id)

    def _turn(self, speaker: str, text: str, kind: str = "final") -> None:
        if not text.strip():
            return
        question_id = (
            self.questions[self.index].id
            if 0 <= self.index < len(self.questions)
            else None
        )
        self._pending_turns.append(
            {
                "id": new_id("trn"),
                "session_id": self.session.id,
                "question_id": question_id,
                "speaker": speaker,
                "kind": kind,
                "text": text.strip(),
                "created_at": utcnow(),
            }
        )

    def _observe(
        self,
        question: Question,
        kind: str,
        label: str,
        note: str | None = None,
    ) -> None:
        """Buffer one observation row; flushed at the question boundary."""
        self._pending_obs.append(
            {
                "id": new_id("obs"),
                "session_id": self.session.id,
                "question_id": question.id,
                "kind": kind,
                "label": label,
                "note": note,
                "created_at": utcnow(),
            }
        )

    def _unlink_missing_questions(self, pending: list[dict]) -> None:
        """Clear question links a teacher removed under this live session.

        The tutor holds its questions in memory, so buffered turns can
        reference a question deleted mid-lesson; inserting them verbatim
        would fail the foreign-key check and lose the flush. The text
        stays, unlinked, matching how removal treats saved history.
        """
        ids = {row["question_id"] for row in pending if row.get("question_id")}
        if not ids:
            return
        existing = set(
            self.db.scalars(select(Question.id).where(Question.id.in_(ids))).all()
        )
        for row in pending:
            if row.get("question_id") not in existing:
                row["question_id"] = None

    def _flush_pending(self, *, commit: bool = True) -> None:
        """Write buffered turns and observations in two statements.

        A live turn used to commit a row per assistant line, per grade and per
        observation, each a Turso round trip. Batching keeps the audio path
        free of database latency; durability moves to the question boundary
        and to session close.
        """
        self._unlink_missing_questions(self._pending_turns)
        self._unlink_missing_questions(self._pending_obs)
        if self._pending_turns:
            self.db.execute(insert(Turn).values(self._pending_turns))
            self._pending_turns = []
        if self._pending_obs:
            self.db.execute(insert(Observation).values(self._pending_obs))
            self._pending_obs = []
        if commit:
            self.db.commit()

    def _record_assistant_turn(self, text: str) -> None:
        self._turn("assistant", text)

    def _apply_student_turn(
        self,
        question: Question,
        progress: QuestionProgress,
        text: str,
        source: str,
        *,
        force_practice: bool = False,
    ) -> tuple[Any, dict]:
        """Grade one turn and persist everything it changed. Runs in a thread."""
        self._turn("student", text)
        landed_before = list(progress.landed_labels or [])
        coach_step = self.coach_step(question.id)
        result = evaluate_answer(
            question,
            text,
            landed=landed_before,
            stage=progress.stage,
            attempts=progress.attempts,
            coach_step=coach_step,
            previous_text=self._last_student_text,
            language=self.session.language,
            chunk_states=dict(progress.chunk_states or {}),
            correction_tries=dict(progress.correction_tries or {}),
            force_practice=force_practice,
        )
        self._last_student_text = text
        previous_landed = set(progress.landed_labels or [])
        progress.stage = result.stage
        progress.attempts = int(result.meta.get("attempts", progress.attempts + 1))
        progress.landed_labels = result.landed
        progress.missing_labels = result.missing
        progress.chunk_states = dict(
            result.meta.get("chunk_states") or result.chunk_states or {}
        )
        progress.correction_tries = dict(
            result.meta.get("correction_tries") or {}
        )

        for label in result.landed:
            if label in previous_landed:
                continue
            self._observe(question, "landed", label)
        if result.trap:
            self._observe(
                question,
                "misconception",
                result.trap.get("wrong_claim", "misconception"),
                result.trap.get("correction"),
            )
        # The coach observation is recorded by the engine only after the
        # coaching line was successfully emitted (see assistance.py); grading
        # alone spends nothing, and its rung never overwrites the count of
        # emitted assists.
        self._awaiting_echo = bool(result.meta.get("awaiting_echo"))
        return result, self._progress_payload(progress, question)

    def _record_pause_nudge(self, question: Question, line: str, pause_ms: int) -> None:
        self._observe(question, "pause", f"pause:{pause_ms}", line)

    def _record_coach(self, question: Question, decision: Any) -> None:
        self._observe(question, "coach", decision.reason, decision.text)

    def _progress_payload(
        self, progress: QuestionProgress, question: Question
    ) -> dict:
        """Progress wire payload, with the review schedule when one exists."""
        states = getattr(self, "review_states", {}) or {}
        return progress_out(
            progress, question, review_state=states.get(question.id)
        ).model_dump(mode="json")

    def _question_payload(self, question: Question) -> dict:
        """Question wire payload, with chapter/subject provenance."""
        sources = getattr(self, "_question_sources", {}) or {}
        return question_out(
            question, source=sources.get(question.id)
        ).model_dump(mode="json")

    def _prepare_question(
        self, question: Question, progress: QuestionProgress
    ) -> tuple[dict, dict]:
        progress.missing_labels = [
            label
            for label in chunk_labels(question)
            if label not in (progress.landed_labels or [])
        ]
        self.session.current_question_index = self.index
        self.db.commit()
        return (
            self._question_payload(question),
            self._progress_payload(progress, question),
        )

    def _advance_index(self, *, commit: bool = True) -> None:
        self.index += 1
        self.session.current_question_index = self.index
        if commit:
            self.db.commit()

    def _close_progress(
        self,
        question: Question,
        progress: QuestionProgress,
        *,
        complete: bool = False,
        commit: bool = True,
    ) -> None:
        # A partial readback still closes the question, but the summary must
        # remember what was missed. Clearing it unconditionally made an
        # incomplete readback look complete in the saved session.
        if complete:
            progress.missing_labels = []
        self._awaiting_echo = False
        if commit:
            self.db.commit()

    def _close_and_advance(
        self, question: Question, progress: QuestionProgress, *, complete: bool
    ) -> None:
        """Close the question and move the index in one transaction.

        Two separate commits used to leave a graded question open if the
        second failed, so it was asked again forever.
        """
        if complete:
            progress.complete = True
        self._flush_pending(commit=False)
        self._close_progress(question, progress, complete=complete, commit=False)
        self._advance_index(commit=False)
        self.db.commit()
