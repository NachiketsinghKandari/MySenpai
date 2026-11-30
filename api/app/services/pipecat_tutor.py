from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
import threading
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

from pipecat.frames.frames import (
    EndFrame,
    Frame,
    InterimTranscriptionFrame,
    InterruptionFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    Chapter,
    LearningSession,
    Observation,
    Question,
    QuestionProgress,
    Turn,
    User,
    new_id,
    utcnow,
)
from ..serializers import chapter_summary, progress_out, question_out, session_state
from ..services.coaching import (
    advance_message,
    copy_for,
    decide,
    remaining_message,
    silence_may_advance,
)
from ..services.dialogue import (
    build_summary,
    chunk_labels,
    evaluate_answer,
    hint_text,
    is_question_covered,
    matched_labels,
    question_text,
)
from ..services.live_coach import LiveCoach
from ..services.decisions import DecisionGate
from ..services.object_storage import get_object_storage
from ..services.pipecat_frames import TutorEndFrame, TutorHintFrame, TutorSilenceFrame
from ..services.text import (
    count_words,
    merge_transcript,
    normalize,
    trailing_repeat_count,
)
from ..services.transcripts import save_session_transcript

SendJson = Callable[[dict], Awaitable[None]]

logger = logging.getLogger(__name__)


class WebSocketTTSSink(FrameProcessor):
    """Forward Pipecat TTS frames to the existing React client as JSON."""

    def __init__(
        self,
        send_json: SendJson,
        *,
        on_speaking_started: Callable[[], None] | None = None,
        on_speaking_finished: Callable[[float], None] | None = None,
        on_speaking_interrupted: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._send_json = send_json
        self._on_speaking_started = on_speaking_started
        self._on_speaking_finished = on_speaking_finished
        self._on_speaking_interrupted = on_speaking_interrupted
        self._clip_samples = 0
        self._clip_rate = 24000

    async def _send(self, payload: dict) -> None:
        try:
            await self._send_json(payload)
        except Exception:
            # The browser may have disconnected while TTS was still finishing.
            pass

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, TTSStartedFrame):
            self._clip_samples = 0
            self._clip_rate = 24000
            if self._on_speaking_started:
                self._on_speaking_started()
            await self._send({"type": "assistant.start"})
        elif isinstance(frame, TTSAudioRawFrame):
            self._clip_samples += len(frame.audio) // 2
            self._clip_rate = frame.sample_rate or self._clip_rate
            await self._send(
                {
                    "type": "assistant.audio",
                    "data": base64.b64encode(frame.audio).decode("ascii"),
                    "sampleRate": frame.sample_rate,
                }
            )
        elif isinstance(frame, TTSStoppedFrame):
            # TTS finishes generating long before the browser finishes playing.
            # Report the clip length so the tutor measures silence from the end
            # of the audio, not from the end of the download.
            duration_s = self._clip_samples / max(1, self._clip_rate)
            if self._on_speaking_finished:
                self._on_speaking_finished(duration_s)
            await self._send({"type": "assistant.end"})
        elif isinstance(frame, InterruptionFrame):
            self._clip_samples = 0
            if self._on_speaking_interrupted:
                self._on_speaking_interrupted()
            await self._send({"type": "assistant.stop"})

        await self.push_frame(frame, direction)


class TutorProcessor(FrameProcessor):
    """Recitation state machine on top of Pipecat's STT/VAD/TTS pipeline."""

    def __init__(
        self,
        *,
        db: Session,
        user: User,
        session: LearningSession,
        send_json: SendJson,
        voice_provider: str = "sarvam",
        stt_provider: str = "sarvam",
        turn_silence_s: float = 2.0,
        idle_coach_s: float = 6.0,
        on_question_start: Callable[[str, int], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.db = db
        self.user = user
        self.session = session
        self.send_json = send_json
        self.voice_provider = voice_provider
        self.stt_provider = stt_provider
        self.turn_silence_s = turn_silence_s
        self.idle_coach_s = idle_coach_s
        self.on_question_start = on_question_start
        self.tutor_name = get_settings().tutor_name
        self.chapter = db.get(Chapter, session.chapter_id)
        if not self.chapter:
            raise RuntimeError("Chapter missing")
        self.questions = list(
            db.scalars(
                select(Question)
                .where(Question.chapter_id == self.chapter.id)
                .order_by(Question.number)
            ).all()
        )
        self.progress: dict[str, QuestionProgress] = {
            row.question_id: row
            for row in db.scalars(
                select(QuestionProgress).where(QuestionProgress.session_id == session.id)
            ).all()
        }
        self.index = min(session.current_question_index, max(0, len(self.questions) - 1))
        self.lock = asyncio.Lock()
        # Every session owns one SQLAlchemy Session. A threading lock (not an
        # asyncio one) is what keeps it single-threaded even if a worker thread
        # outlives the coroutine that started it, which is exactly what happens
        # when the socket closes mid-commit.
        self._db_lock = threading.Lock()
        self.started = False
        self.finished = False
        self._pending_stt = ""
        self._last_interim = ""
        self._last_interim_at = 0.0
        self._pending_timer: asyncio.Task | None = None
        self._vad_speaking = False
        self._assistant_speaking = False
        self._idle_timer: asyncio.Task | None = None
        self._last_spoken_at = 0.0
        self._playback_ends_at = 0.0
        self._last_student_text = ""
        self._awaiting_echo = False
        # Exact-duplicate guard for a Deepgram final that lands just after the
        # confirmation flush already graded the same turn.
        self._graded_turn_text = ""
        self._graded_turn_at = 0.0
        # Duplex audio: the mic keeps streaming while Senpai speaks, so the
        # pipeline has to distinguish the child from its own voice.
        self._last_assistant_text = ""
        # The line used for the echo guard. Coaching lines are deliberately
        # excluded: the child is supposed to repeat "Next: ...", so treating
        # that repeat as speaker bleed would discard the answer.
        self._echo_reference = ""
        self._assistant_stopped_at = 0.0
        self._playback_task: asyncio.Task | None = None
        self._vad_was_echo = False
        # Live coaching. The model only nudges; it never grades or advances.
        self.live_coach = LiveCoach()
        # System-1 gate. In shadow mode it only logs what it would do; the
        # deterministic ladder still speaks. Flip after the logs are tuned.
        self.decision = DecisionGate()
        self._decision_task: asyncio.Task | None = None
        self._last_decision_at = 0.0
        # Turn shape for the decision state: how long this thought has been
        # running and how many finalised segments it took.
        self._turn_started_at: float | None = None
        self._segment_count = 0
        # Turns and observations are held here and written in batches. One
        # commit per exchange is a Turso round trip in the audio path.
        self._pending_turns: list[dict] = []
        self._pending_obs: list[dict] = []
        self._coach_task: asyncio.Task | None = None
        self._last_coach_line = ""
        self._last_coach_at = 0.0
        self._pause_nudge_at = 0.0
        # Every coaching line said about the current question. `_last_coach_line`
        # alone lets an A -> B -> A pattern repeat A.
        self._said_lines: set[str] = set()
        self._coach_question_id: str | None = None
        # The ladder lives in observations, so a reconnect resumes where the
        # child left off without a schema change.
        self._coach_steps = self._load_coach_steps()
        # End the construction reads' implicit transaction before the greeting
        # is synthesised. commit() (not rollback) keeps the loaded objects
        # usable; rollback would expire session/chapter/questions.
        if self.db.in_transaction():
            self.db.commit()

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

    def coach_step(self, question_id: str) -> int:
        return int(self._coach_steps.get(question_id, 0))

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

    def live_heard(self, text: str) -> list[str]:
        """Which expected points the current partial already covers."""
        current = self._current()
        if not current or not text.strip():
            return []
        return matched_labels(current[0].recall_chunks, text)

    async def send(self, payload: dict) -> None:
        try:
            await self.send_json(payload)
        except Exception:
            # The browser may have closed while TTS was finishing.
            pass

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

    def _current(self) -> tuple[Question, QuestionProgress] | None:
        while self.index < len(self.questions):
            question = self.questions[self.index]
            progress = self.progress.get(question.id)
            if progress and not progress.complete:
                return question, progress
            self.index += 1
        return None

    def _record_assistant_turn(self, text: str) -> None:
        self._turn("assistant", text)

    async def speak(self, text: str, *, echo_reference: bool = True) -> None:
        text = (text or "").strip()
        if not text:
            return
        self._last_assistant_text = text
        # Questions and greetings are the lines most likely to bleed back
        # through the speakers. Nudges and hints are repeated by the child, so
        # they must not become the echo reference.
        if echo_reference:
            self._echo_reference = text
        else:
            # Any coaching/feedback line is something the child may repeat.
            key = normalize(text)
            if key in self._said_lines:
                logger.info("Skipped repeated coach line: %r", text[:60])
                return
            self._said_lines.add(key)
            self._last_coach_line = text
        await self.send({"type": "assistant", "text": text, "streaming": True})
        # Queue the audio before the write. One Turso round trip in front of
        # every line is audible; the transcript row can land a moment later.
        await self.push_frame(
            TTSSpeakFrame(text=text, append_to_context=False),
            FrameDirection.DOWNSTREAM,
        )
        try:
            await self._run_db(lambda: self._record_assistant_turn(text))
        except Exception:
            # A missing transcript line is better than a silent tutor.
            logger.exception("Could not record the assistant turn")

    async def send_ready(self) -> None:
        chapter_payload = await self._run_db(
            lambda: chapter_summary(self.db, self.chapter).model_dump(mode="json")
        )
        await self.send(
            {
                "type": "ready",
                "session_id": self.session.id,
                "chapter": chapter_payload,
                "language": self.session.language,
                "voice_provider": self.voice_provider,
                "stt_provider": self.stt_provider,
                "total": len(self.questions),
            }
        )

    async def start_conversation(self) -> None:
        if self.started:
            return
        self.started = True
        await self.send_ready()
        intro = (
            f"Hi {self.user.name}. I am {self.tutor_name}. "
            f"Let's recite {self.chapter.title}. "
            "Take your time. I will help you build the answer."
        )
        await self.ask_current(intro=intro)

    def _prepare_question(self, question: Question, progress: QuestionProgress) -> tuple[dict, dict]:
        progress.missing_labels = [
            label for label in chunk_labels(question) if label not in (progress.landed_labels or [])
        ]
        self.session.current_question_index = self.index
        self.db.commit()
        return (
            question_out(question).model_dump(mode="json"),
            progress_out(progress).model_dump(mode="json"),
        )

    async def ask_current(self, intro: str = "") -> None:
        current = self._current()
        if not current:
            await self.finalize()
            return
        question, progress = current
        self._reset_live_coach(question.id)
        question_payload, progress_payload = await self._run_db(
            lambda: self._prepare_question(question, progress)
        )
        await self.send(
            {
                "type": "question",
                "question": question_payload,
                "progress": progress_payload,
                "index": self.index,
                "total": len(self.questions),
            }
        )
        prompt = question_text(question, self.session.language)
        text = f"{intro.strip()} {prompt}".strip() if intro.strip() else prompt
        if self.on_question_start:
            # A new question gets its own recording segment. The callback is
            # synchronous: it seals the previous segment and starts a new one.
            self.on_question_start(question.id, question.number)
        await self.speak(text)

    def _apply_student_turn(
        self,
        question: Question,
        progress: QuestionProgress,
        text: str,
        source: str,
    ) -> tuple[Any, dict]:
        """Grade one turn and persist everything it changed. Runs in a thread."""
        self._turn("student", text)
        result = evaluate_answer(
            question,
            text,
            landed=list(progress.landed_labels or []),
            stage=progress.stage,
            attempts=progress.attempts,
            coach_step=self.coach_step(question.id),
            previous_text=self._last_student_text,
            awaiting_echo=self._awaiting_echo,
            language=self.session.language,
        )
        self._last_student_text = text
        previous_landed = set(progress.landed_labels or [])
        progress.stage = result.stage
        progress.attempts = int(result.meta.get("attempts", progress.attempts + 1))
        progress.landed_labels = result.landed
        progress.missing_labels = result.missing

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
        return result, progress_out(progress).model_dump(mode="json")

    # -- duplex audio -----------------------------------------------------

    def _echo_window_open(self) -> bool:
        grace = max(0, get_settings().echo_guard_ms) / 1000.0
        return self._assistant_speaking or (
            time.monotonic() - self._assistant_stopped_at
        ) < grace

    def _is_echo(self, text: str) -> bool:
        """True when the transcript is the tutor's own voice coming back.

        Browser echo cancellation removes most of it; this catches the tail on
        laptop speakers and the first words after a clip ends. The test is
        deliberately narrow: only a verbatim, contiguous run of the tutor's
        line counts. Recitation answers reuse the question's vocabulary, so a
        token-overlap rule wrongly swallowed real answers ("plants make food")
        whenever Senpai was still playing. Cutting off a child is worse than
        letting one echo through: a false negative only costs a repeated word,
        a false positive loses the whole turn.
        """
        if not text.strip() or not self._echo_reference or not self._echo_window_open():
            return False
        spoken = normalize(text)
        assistant = normalize(self._echo_reference)
        if not spoken or not assistant:
            return False
        spoken_tokens = spoken.split()
        if len(spoken_tokens) < 2:
            return False
        if spoken == assistant:
            return True
        # A contiguous fragment of Senpai's line is the signature of speaker
        # bleed. Do not use bag-of-words overlap: answers share those words.
        if spoken in assistant:
            return True
        assistant_tokens = assistant.split()
        if len(spoken_tokens) >= 3 and (
            assistant_tokens[: len(spoken_tokens)] == spoken_tokens
            or assistant_tokens[-len(spoken_tokens):] == spoken_tokens
        ):
            return True
        return False

    async def _maybe_barge_in(self, text: str, min_words: int = 1) -> bool:
        """Cut Senpai off once the child's words are actually transcribed."""
        if not self._assistant_speaking or not text.strip() or self._is_echo(text):
            return False
        # A one-word interim is usually speaker bleed or a cough. Wait for a
        # second word so the tutor is not cut off by his own first syllable.
        if len(text.split()) < min_words:
            return False
        logger.info("Barge-in after %r", text[:60])
        self._cancel_playback_end()
        self._assistant_speaking = False
        self._assistant_stopped_at = time.monotonic()
        await self.send({"type": "speech.start"})
        await self.push_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        return True

    # -- live coaching ----------------------------------------------------

    def _cancel_live_coach(self) -> None:
        if self._coach_task:
            self._coach_task.cancel()
            self._coach_task = None

    def _reset_live_coach(self, question_id: str | None) -> None:
        self._cancel_live_coach()
        self._coach_question_id = question_id
        self._last_coach_line = ""
        self._last_coach_at = 0.0
        self._said_lines.clear()

    def _schedule_live_coach(self, partial: str) -> None:
        # No words, no nudge. Silence is the idle coach's job; a pause nudge
        # with an empty transcript would name a missing part the child has not
        # even attempted, and a one-word "okay" is not a stall.
        if self.finished or count_words(partial) < get_settings().live_coach_min_words:
            return
        self._cancel_live_coach()
        self._coach_task = asyncio.create_task(self._run_live_coach(partial))

    def _schedule_decision(self, partial: str) -> None:
        """Evaluate the Jev gate in the background (shadow mode only)."""
        if self.decision.mode != "shadow" or self.finished:
            return
        if self._decision_task and not self._decision_task.done():
            return
        now = time.monotonic()
        if now - self._last_decision_at < self.decision.interval_s:
            return
        self._last_decision_at = now
        self._decision_task = asyncio.create_task(self._run_shadow_decision(partial))

    def _decision_state(
        self, question: Question, progress: Any, partial: str
    ) -> dict[str, Any]:
        """Everything Jev is allowed to see. Counting stays in Python."""
        heard = merge_transcript(self._pending_stt, self._last_interim or partial)
        landed = list(progress.landed_labels or [])
        missing = [label for label in chunk_labels(question) if label not in landed]
        return {
            "question": question.prompt,
            "expected_ideas": missing or chunk_labels(question),
            "said": heard,
            "silent_ms": max(0, int((time.monotonic() - self._last_interim_at) * 1000)),
            "attempts": progress.attempts,
            "last_tutor_line": self._last_coach_line,
            "already_nudged": self._last_coach_line if self._pause_nudge_at else "",
            "language": self.session.language,
            "grade": self.chapter.class_level,
            "elapsed_ms": (
                int((time.monotonic() - self._turn_started_at) * 1000)
                if self._turn_started_at
                else None
            ),
            "segment_count": self._segment_count,
            "repeat_count": trailing_repeat_count(heard),
        }

    async def _run_shadow_decision(self, partial: str) -> None:
        current = self._current()
        if not current or self.finished or self.session.status != "active":
            return
        question, progress = current
        try:
            decision = await self.decision.decide(
                **self._decision_state(question, progress, partial)
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # never let a shadow call break a session
            logger.warning("Shadow decision failed: %s", exc.__class__.__name__)
            return
        log = logger.info if decision.action != "wait" else logger.debug
        log(
            "shadow decision q=%s action=%s complete=%.2f stuck=%.2f mode=%s "
            "conf=%.2f %dms",
            question.id,
            decision.action,
            decision.complete,
            decision.stuck,
            decision.mode,
            decision.confidence,
            decision.latency_ms,
        )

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

    async def _run_live_coach(self, partial: str) -> None:
        try:
            await self._run_live_coach_body(partial)
        except asyncio.CancelledError:
            raise
        except Exception:
            # Never let a coach failure die as an unretrieved task exception.
            logger.exception("Live coach failed")

    async def _run_live_coach_body(self, partial: str) -> None:
        """A 1.5 s mid-answer pause gets one short "what is left" line.

        This is deliberately deterministic: no "let's build it together", no
        restarting the explanation, and no repeated line. It never grades the
        turn or advances the question.
        """
        try:
            await asyncio.sleep(max(0.2, get_settings().pause_nudge_s))
        except asyncio.CancelledError:
            return
        self._coach_task = None
        if (
            self.finished
            or self.session.status != "active"
            or self._assistant_speaking
            or self._vad_speaking
        ):
            return
        current = self._current()
        if not current:
            return
        question, progress = current
        if self._coach_question_id != question.id:
            self._reset_live_coach(question.id)
        if time.monotonic() - self._last_coach_at < get_settings().live_coach_cooldown_s:
            return

        landed = list(progress.landed_labels or [])
        for label in matched_labels(question.recall_chunks, partial):
            if label not in landed:
                landed.append(label)
        missing = [label for label in chunk_labels(question) if label not in landed]
        if missing:
            line = remaining_message(
                question,
                landed=landed,
                missing=missing,
                language=self.session.language,
            )
        elif progress.stage != "retell":
            line = copy_for(self.session.language)["retell_ask"].format(
                count=len(chunk_labels(question))
            )
        else:
            return
        if not line:
            return
        if normalize(line) in self._said_lines:
            # Do not nag with a sentence this question already used.
            return
        if self._vad_speaking or self._assistant_speaking:
            return

        if self.decision.mode == "decision":
            decision = await self.decision.decide(
                **self._decision_state(question, progress, partial)
            )
            if decision.action == "grade":
                logger.info(
                    "decision: grade instead of nudge (complete=%.2f mode=%s %dms)",
                    decision.complete,
                    decision.mode,
                    decision.latency_ms,
                )
                if self.stt_provider == "deepgram" and self._pending_stt:
                    await self._commit_pending_stt()
                return
            if decision.action == "wait" and not decision.degraded:
                logger.info(
                    "decision: wait through the pause (complete=%.2f mode=%s %dms)",
                    decision.complete,
                    decision.mode,
                    decision.latency_ms,
                )
                return
            # nudge, or a failed call: fall through to the deterministic line.
            logger.info(
                "decision: nudge (complete=%.2f mode=%s %dms%s)",
                decision.complete,
                decision.mode,
                decision.latency_ms,
                ", degraded" if decision.degraded else "",
            )

        pause_ms = max(0, int((time.monotonic() - self._last_interim_at) * 1000))
        self._last_coach_at = time.monotonic()
        self._last_coach_line = line
        self._pause_nudge_at = time.monotonic()
        # The nudge is answering this pause, so the delayed Deepgram commit
        # must not grade it as the child's turn.
        self._cancel_pending_timer()
        await self._run_db(lambda: self._record_pause_nudge(question, line, pause_ms))
        logger.info(
            "pause nudge question=%s pause=%dms say=%r",
            question.id,
            pause_ms,
            line,
        )
        await self.speak(line, echo_reference=False)

    async def handle_student_text(self, text: str, source: str = "sarvam") -> None:
        if self.session.status != "active" or self.finished:
            return
        text = (text or "").strip()
        if not text:
            return
        # This turn is closing; the next decision starts a new turn shape.
        self._turn_started_at = None
        self._segment_count = 0
        if self._is_echo(text):
            logger.info("Dropped echo turn (%s): %r", source, text[:60])
            return
        normalized = normalize(text)
        if source not in {"typed", "browser"}:
            # Deepgram's final can land just after our confirmation flush. If
            # it repeats the turn we already graded, do not count it twice.
            if (
                normalized
                and normalized == self._graded_turn_text
                and time.monotonic() - self._graded_turn_at < 6.0
            ):
                logger.info("Dropped duplicate turn: %r", text[:60])
                return
            self._graded_turn_text = normalized
            self._graded_turn_at = time.monotonic()
        self._cancel_idle()

        async with self.lock:
            current = self._current()
            if not current:
                await self.finalize()
                return
            question, progress = current

            result, progress_payload = await self._run_db(
                lambda: self._apply_student_turn(question, progress, text, source)
            )

            coach_reason = result.meta.get("coach_reason")
            if coach_reason:
                logger.info(
                    "coach question=%s step=%d reason=%s missing=%d landed=%d",
                    question.id,
                    int(result.meta.get("coach_step", 0)),
                    coach_reason,
                    len(result.missing),
                    len(result.landed),
                )

            logger.debug(
                "Graded %s: landed=%d missing=%d attempts=%d trap=%s source=%s",
                question.id,
                len(result.landed),
                len(result.missing),
                progress.attempts,
                bool(result.trap),
                source,
            )

            await self.send(
                {
                    "type": "transcript.final",
                    "text": text,
                    "source": source,
                }
            )
            await self.send(
                {
                    "type": "progress",
                    "progress": progress_payload,
                    "index": self.index,
                    "total": len(self.questions),
                }
            )
            if result.trap:
                await self.send({"type": "trap", "trap": result.trap})
            await self.send({"type": "thinking"})
            # If the 1.5 s pause nudge already named the missing part, do not
            # repeat it when the final transcript lands. Traps, completions and
            # forced advances still get their own line.
            recent_nudge = time.monotonic() - self._pause_nudge_at < 2.5
            same_as_last = normalize(result.assistant_text) in self._said_lines
            if same_as_last:
                logger.info("Skipped repeated line: %r", result.assistant_text[:60])
            elif result.trap or result.complete or result.advance or not recent_nudge:
                await self.speak(result.assistant_text, echo_reference=False)

            if result.complete or result.advance:
                # The answer was modelled / complete and the echo is spent.
                # Close the question and move the index in one commit.
                self._awaiting_echo = False
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=result.complete
                    )
                )
                await self._advance("Next question.", advanced=True)

    def _advance_index(self, *, commit: bool = True) -> None:
        self.index += 1
        self.session.current_question_index = self.index
        if commit:
            self.db.commit()

    async def _advance(self, intro: str, *, advanced: bool = False) -> None:
        self._cancel_idle()
        self._turn_started_at = None
        self._segment_count = 0
        if not advanced:
            await self._run_db(self._advance_index)
        if self.index < len(self.questions):
            await self.ask_current(intro=intro)
        else:
            await self.finalize()

    def on_assistant_started(self) -> None:
        """Senpai started speaking: the child is listening, not stalling."""
        self._assistant_speaking = True
        self._cancel_playback_end()
        self._cancel_live_coach()
        self._cancel_idle()

    def on_assistant_finished(self, duration_s: float = 0.0) -> None:
        """TTS stopped *generating*; the browser is still playing the clip.

        The mic is open the whole time, so `_assistant_speaking` must stay true
        until playback actually ends. Otherwise the last words of the clip are
        transcribed and graded as the child's answer.
        """
        clip = max(0.0, float(duration_s or 0.0))
        now = time.monotonic()
        self._playback_ends_at = max(now, self._playback_ends_at) + clip
        self._last_spoken_at = self._playback_ends_at
        self._assistant_speaking = True
        self._schedule_playback_end(self._playback_ends_at - now)
        self._arm_idle(self._playback_ends_at - now + self.idle_coach_s)

    def _schedule_playback_end(self, delay: float) -> None:
        self._cancel_playback_end()
        self._playback_task = asyncio.create_task(self._end_playback_after(max(0.0, delay)))

    def _cancel_playback_end(self) -> None:
        if self._playback_task:
            self._playback_task.cancel()
            self._playback_task = None

    async def _end_playback_after(self, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        self._playback_task = None
        self._assistant_speaking = False
        self._assistant_stopped_at = time.monotonic()
        # A nudge spoken over a pause must not eat the turn it answered. If the
        # child's final already arrived, grade it once Tara is quiet.
        if self._pending_stt and not self._vad_speaking:
            self._reset_pending_timer()

    def on_assistant_interrupted(self) -> None:
        """Playback was cut short: the child is talking now."""
        self._cancel_playback_end()
        self._assistant_speaking = False
        self._assistant_stopped_at = time.monotonic()
        self._playback_ends_at = time.monotonic()
        self._last_spoken_at = self._playback_ends_at
        self._arm_idle(self.idle_coach_s)

    def _arm_idle(self, delay: float | None = None) -> None:
        self._cancel_idle()
        if self.idle_coach_s <= 0 or self.finished or self.session.status != "active":
            return
        wait = self.idle_coach_s if delay is None else max(0.0, delay)
        self._idle_timer = asyncio.create_task(self._idle_then_coach(wait))

    def _cancel_idle(self) -> None:
        if self._idle_timer:
            self._idle_timer.cancel()
            self._idle_timer = None

    async def _idle_then_coach(self, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        self._idle_timer = None
        if self.finished or self._vad_speaking or self._assistant_speaking:
            return
        if self._pending_stt.strip():
            return
        if self._pending_timer and not self._pending_timer.done():
            return
        await self._coach_on_silence()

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

    def _close_progress(
        self, question: Question, progress: QuestionProgress, *, commit: bool = True
    ) -> None:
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
        self._close_progress(question, progress, commit=False)
        self._advance_index(commit=False)
        self.db.commit()

    async def _coach_on_silence(self) -> None:
        try:
            await self._coach_on_silence_body()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Idle coach failed")

    async def _coach_on_silence_body(self) -> None:
        """The child has not spoken. Offer the next rung instead of waiting."""
        async with self.lock:
            current = self._current()
            if not current:
                return
            question, progress = current
            landed = list(progress.landed_labels or [])
            missing = [label for label in chunk_labels(question) if label not in landed]
            if not missing:
                return
            # A child who has not tried yet gets the cue, then the next part,
            # then the model. After that, do not sit in dead air: record the
            # gap and move on without credit (complete=False).
            if self.coach_step(question.id) >= 3 and not silence_may_advance(progress.attempts):
                line = advance_message(
                    question, missing=missing, language=self.session.language
                )
                self._pending_obs.append(
                    {
                        "id": new_id("obs"),
                        "session_id": self.session.id,
                        "question_id": question.id,
                        "kind": "coach",
                        "label": "unanswered",
                        "note": ", ".join(missing),
                        "created_at": utcnow(),
                    }
                )
                self._last_coach_line = line
                self._said_lines.add(normalize(line))
                logger.info(
                    "coach question=%s reason=unanswered missing=%d (moving on)",
                    question.id,
                    len(missing),
                )
                await self.speak(line, echo_reference=False)
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=False
                    )
                )
                await self._advance("Next question.", advanced=True)
                return
            decision = decide(
                question,
                landed=landed,
                missing=missing,
                stage=progress.stage,
                step=self.coach_step(question.id),
                language=self.session.language,
                default_cue=hint_text(question, self.session.language),
                reason="silence",
            )
            if not decision.text:
                return
            if normalize(decision.text) in self._said_lines:
                return
            self._coach_steps[question.id] = decision.step
            self._awaiting_echo = decision.awaiting_echo
            self._last_coach_line = decision.text
            await self._run_db(lambda: self._record_coach(question, decision))
            logger.info(
                "coach question=%s step=%d reason=%s missing=%d landed=%d (silence)",
                question.id,
                decision.step,
                decision.reason,
                len(missing),
                len(landed),
            )
            await self.speak(decision.text, echo_reference=False)
            if decision.complete:
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=True
                    )
                )
                await self._advance("Next question.", advanced=True)
            elif decision.advance:
                if not silence_may_advance(progress.attempts):
                    # Nothing was attempted, so there is nothing to close.
                    self._awaiting_echo = False
                    return
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=False
                    )
                )
                await self._advance("Next question.", advanced=True)

    def _cancel_pending_timer(self) -> None:
        if self._pending_timer:
            self._pending_timer.cancel()
            self._pending_timer = None

    async def cleanup(self) -> None:
        pending = [
            task
            for task in (
                self._pending_timer,
                self._idle_timer,
                self._coach_task,
                self._playback_task,
                self._decision_task,
            )
            if task is not None
        ]
        for task in pending:
            task.cancel()
        self._pending_timer = None
        self._idle_timer = None
        self._coach_task = None
        self._playback_task = None
        self._decision_task = None
        if pending:
            # Let them unwind before the decision client and Session go away.
            await asyncio.gather(*pending, return_exceptions=True)
        await self.decision.close()
        await super().cleanup()

    def _reset_pending_timer(self) -> None:
        self._cancel_pending_timer()
        if self.stt_provider == "deepgram" and self._pending_stt:
            self._pending_timer = asyncio.create_task(self._flush_pending_stt())

    async def _flush_pending_stt(self) -> None:
        try:
            await asyncio.sleep(self.turn_silence_s)
        except asyncio.CancelledError:
            return
        # Deepgram's own final for the last segment can land after this window.
        # The live partial is the only record of those words, so use it.
        text = merge_transcript(self._pending_stt, self._last_interim)
        if not text or self.finished or self.session.status != "active":
            self._pending_stt = ""
            self._last_interim = ""
            return
        # Normal path on the English side: VAD said the child stopped and no
        # speech restarted within the confirmation window.
        logger.info(
            "Deepgram turn confirmed after %.1fs of silence (%d chars).",
            self.turn_silence_s,
            len(text),
        )
        try:
            await self.handle_student_text(text, source="deepgram")
        except Exception:
            # Do not swallow the utterance. Put it back so the next final or
            # turn includes it; the duplicate guard prevents a double grade.
            logger.exception("Could not grade the confirmed turn; keeping it")
            self._pending_stt = text
            return
        self._pending_stt = ""
        self._last_interim = ""

    async def _commit_pending_stt(self) -> None:
        self._cancel_pending_timer()
        text = self._pending_stt.strip()
        self._pending_stt = ""
        self._last_interim = ""
        if text:
            await self.handle_student_text(text, source="deepgram")

    def _finalize_state(self) -> dict:
        """Close the session and build the summary payload. Runs in a thread."""
        self._flush_pending(commit=False)
        progress_rows = list(self.progress.values())
        progress_map = {
            row.question_id: {
                "landed": list(row.landed_labels or []),
                "missing": list(row.missing_labels or []),
                "complete": bool(row.complete),
            }
            for row in progress_rows
        }
        summary = build_summary(self.questions, progress_map)
        by_id = {question.id: question for question in self.questions}
        covered = [
            row
            for row in progress_rows
            if row.question_id in by_id
            and is_question_covered(
                by_id[row.question_id],
                landed=list(row.landed_labels or []),
                missing=list(row.missing_labels or []),
                complete=bool(row.complete),
            )
        ]
        self.session.summary = summary
        self.session.status = "completed"
        self.session.completed_at = datetime.now(timezone.utc)
        self.session.xp_earned = 10 * len(covered)
        self.user.xp += self.session.xp_earned
        self.db.commit()
        self._turn("system", "Session complete.", kind="summary")
        self.db.commit()
        return {
            "type": "summary",
            "session_id": self.session.id,
            "summary": summary,
            "xp_earned": self.session.xp_earned,
            "state": session_state(self.db, self.session).model_dump(mode="json"),
        }

    async def finalize(self) -> None:
        self._cancel_pending_timer()
        self._cancel_idle()
        self._cancel_live_coach()
        self._cancel_playback_end()
        if self.finished or self.session.status == "completed":
            self.finished = True
            return
        # Set the flag before the await so a racing EndFrame cannot close twice.
        self.finished = True
        payload = await self._run_db(self._finalize_state)
        await self.send(payload)

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, TranscriptionFrame):
            self._cancel_idle()
            text = frame.text.strip()
            if not text:
                return
            self._last_interim_at = time.monotonic()

            if frame.user_id not in {"typed", "browser"}:
                if self._is_echo(text):
                    self._pending_stt = ""
                    self._last_interim = ""
                    logger.info("Dropped echo final: %r", text[:60])
                    return
                await self._maybe_barge_in(text)
                if self._assistant_speaking and self._vad_was_echo:
                    # Tara is still audible and this segment started as her
                    # echo. A real barge-in clears _assistant_speaking above.
                    logger.info("Dropped Tara's own audio from the turn: %r", text[:60])
                    return

            # Deepgram emits a final segment at natural phrase boundaries, not
            # only at the end of the child's turn. Accumulate segments until
            # speech_final/from_finalize, otherwise the first comma-length pause
            # truncates the answer.
            if self.stt_provider == "deepgram" and frame.user_id not in {"typed", "browser"}:
                result = frame.result
                speech_final = bool(getattr(result, "speech_final", False)) if result else False
                from_finalize = bool(getattr(result, "from_finalize", False)) if result else False
                logger.debug(
                    "Deepgram final (speech_final=%s from_finalize=%s): %r",
                    speech_final,
                    from_finalize,
                    text,
                )
                self._pending_stt = f"{self._pending_stt} {text}".strip()
                self._segment_count += 1
                if speech_final or from_finalize:
                    logger.debug(
                        "Committing Deepgram turn (%s) with %d chars.",
                        "speech_final" if speech_final else "from_finalize",
                        len(self._pending_stt),
                    )
                    await self._commit_pending_stt()
                else:
                    await self.send(
                        {
                            "type": "transcript.partial",
                            "text": self._pending_stt,
                            "heard": self.live_heard(self._pending_stt),
                        }
                    )
                    # Only arm the confirmation window while the child is not
                    # speaking; VAD start cancels it otherwise.
                    if not self._vad_speaking:
                        self._reset_pending_timer()
                return

            source = frame.user_id if frame.user_id in {"typed", "browser"} else self.stt_provider
            await self.handle_student_text(text, source=source)
            return

        if isinstance(frame, InterimTranscriptionFrame):
            self._cancel_idle()
            live = frame.text.strip()
            if not live or self._is_echo(live):
                return
            self._last_interim_at = time.monotonic()
            await self._maybe_barge_in(live, min_words=2)
            if self._assistant_speaking and self._vad_was_echo:
                # Still Tara's audio. Barge-in above had its chance; do not let
                # the nudge leak into the child's answer.
                return
            self._last_interim = live
            if self._turn_started_at is None:
                self._turn_started_at = time.monotonic()
            if self.stt_provider == "deepgram" and self._pending_stt and not self._vad_speaking:
                self._reset_pending_timer()
            await self.send(
                {
                    "type": "transcript.partial",
                    "text": frame.text,
                    "heard": self.live_heard(frame.text),
                }
            )
            self._schedule_live_coach(frame.text)
            self._schedule_decision(frame.text)
            return

        if isinstance(frame, VADUserStartedSpeakingFrame):
            # The child is talking again: a pending turn is not over.
            self._vad_speaking = True
            self._vad_was_echo = self._assistant_speaking
            if not self._assistant_speaking:
                # Only real child speech cancels the pending Deepgram commit.
                # Tara's own nudge leaking into the open mic must not drop the
                # answer we already heard.
                self._cancel_pending_timer()
            self._cancel_idle()
            self._cancel_live_coach()
            if not self._vad_was_echo:
                await self.send({"type": "speech.start"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, VADUserStoppedSpeakingFrame):
            # VAD stop is the reliable turn boundary. Arm a short confirmation
            # window; if speech restarts, VADUserStartedSpeakingFrame cancels it.
            self._vad_speaking = False
            self._cancel_idle()
            self._reset_pending_timer()
            if not (self._vad_was_echo and self._assistant_speaking):
                await self.send({"type": "speech.end"})
                self._schedule_live_coach(
                    merge_transcript(self._pending_stt, self._last_interim)
                )
            self._vad_was_echo = False
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, TutorHintFrame):
            current = self._current()
            if current:
                question, _ = current
                self._cancel_idle()
                await self.speak(
                    hint_text(question, self.session.language), echo_reference=False
                )
            return

        if isinstance(frame, TutorSilenceFrame):
            # Browser fallback nudge. The server already coaches silence on its
            # own timer, so ignore this if Senpai spoke recently.
            self._cancel_idle()
            if time.monotonic() - self._last_spoken_at < self.idle_coach_s:
                return
            await self._coach_on_silence()
            return

        if isinstance(frame, TutorEndFrame):
            await self.finalize()
            await self.push_frame(EndFrame(), direction)
            return

        await self.push_frame(frame, direction)


__all__ = ["TutorProcessor", "WebSocketTTSSink"]
