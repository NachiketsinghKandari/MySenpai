"""Persistence for one live recitation session.

``TutorProcessor`` owns the conversation state machine. This mixin owns the
SQLAlchemy Session, the buffered transcript and observation writes, and the
hand-off to a worker thread. Keeping the two apart lets the voice loop read as
protocol while the database ordering stays in one testable place.

The mixin deliberately keeps the attribute names the tutor already used
(``_pending_turns``, ``_pending_obs``, ``_db_lock``). Tests build a tutor with
``object.__new__`` and set those fields directly; inheritance keeps those
tests honest without a second, fake writer.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from ..models import (
    LearningSession,
    Observation,
    Question,
    QuestionProgress,
    Turn,
    User,
    new_id,
    utcnow,
)
from ..serializers import progress_out, question_out
from .dialogue import chunk_labels, evaluate_answer
from .object_storage import get_object_storage
from .transcripts import save_session_transcript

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
            if row.kind == "landed":
                steps[row.question_id] = 0
            elif row.kind == "coach":
                steps[row.question_id] = steps.get(row.question_id, 0) + 1
        return steps

    async def _run_db(self, work: Callable[[], Any]) -> Any:
        """Run one synchronous database step on a worker thread.

        The app talks to Turso over HTTP, so a commit is a network round trip.
        Running it on the event loop would pause the audio pipeline of every
        other child in the room. The threading lock keeps this session's
        Session single-threaded, which is all SQLAlchemy requires.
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

    def _flush_pending(self, *, commit: bool = True) -> None:
        """Write buffered turns and observations in two statements.

        A live turn used to commit a row per assistant line, per grade and per
        observation, each a Turso round trip. Batching keeps the audio path
        free of database latency; durability moves to the question boundary
        and to session close.
        """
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
    ) -> tuple[Any, dict]:
        """Grade one turn and persist everything it changed. Runs in a thread."""
        self._turn("student", text)
        landed_before = list(progress.landed_labels or [])
        missing_before = [
            label for label in chunk_labels(question) if label not in landed_before
        ]
        coach_step = self.coach_step(question.id)
        # The pause nudge may already have named this point ("चिमटा?").
        # Asking its cue immediately afterwards would repeat the answer-then-
        # question contradiction across two turns. Escalate to the model instead.
        if (
            missing_before
            and self._nudge_key == (missing_before[0], len(landed_before))
            and time.monotonic() - self._nudge_at < 30
        ):
            coach_step = max(coach_step, 2)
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
            self._pending_obs.append(
                {
                    "id": new_id("obs"),
                    "session_id": self.session.id,
                    "question_id": question.id,
                    "kind": "landed",
                    "label": label,
                    "note": None,
                    "created_at": utcnow(),
                }
            )
            # New understanding resets the stall ladder.
            self._coach_steps[question.id] = 0
        if result.trap:
            self._pending_obs.append(
                {
                    "id": new_id("obs"),
                    "session_id": self.session.id,
                    "question_id": question.id,
                    "kind": "misconception",
                    "label": result.trap.get("wrong_claim", "misconception"),
                    "note": result.trap.get("correction"),
                    "created_at": utcnow(),
                }
            )
        coach_reason = result.meta.get("coach_reason")
        if coach_reason:
            self._coach_steps[question.id] = int(
                result.meta.get("coach_step", self.coach_step(question.id))
            )
            self._pending_obs.append(
                {
                    "id": new_id("obs"),
                    "session_id": self.session.id,
                    "question_id": question.id,
                    "kind": "coach",
                    "label": coach_reason,
                    "note": result.assistant_text,
                    "created_at": utcnow(),
                }
            )
        self._awaiting_echo = bool(result.meta.get("awaiting_echo"))
        return result, progress_out(progress, question).model_dump(mode="json")

    def _record_live_coach(self, question: Question, decision: Any) -> None:
        self.db.add(
            Observation(
                session_id=self.session.id,
                question_id=question.id,
                kind="live_coach",
                label=decision.action,
                note=decision.say,
            )
        )
        self.db.commit()

    def _record_pause_nudge(self, question: Question, line: str, pause_ms: int) -> None:
        self._pending_obs.append(
            {
                "id": new_id("obs"),
                "session_id": self.session.id,
                "question_id": question.id,
                "kind": "pause",
                "label": f"pause:{pause_ms}",
                "note": line,
                "created_at": utcnow(),
            }
        )

    def _record_coach(self, question: Question, decision: Any) -> None:
        self._pending_obs.append(
            {
                "id": new_id("obs"),
                "session_id": self.session.id,
                "question_id": question.id,
                "kind": "coach",
                "label": decision.reason,
                "note": decision.text,
                "created_at": utcnow(),
            }
        )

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
            question_out(question).model_dump(mode="json"),
            progress_out(progress, question).model_dump(mode="json"),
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
        self._coach_steps[question.id] = 0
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
