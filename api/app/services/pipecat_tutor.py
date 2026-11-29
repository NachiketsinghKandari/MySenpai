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
    TTSAudioRawFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
    TTSSpeakFrame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from sqlalchemy import select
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
)
from ..serializers import chapter_summary, progress_out, question_out, session_state
from ..services.coaching import decide, silence_may_advance
from ..services.dialogue import (
    build_summary,
    chunk_labels,
    evaluate_answer,
    hint_text,
    is_question_covered,
    matched_labels,
    question_text,
)
from ..services.text import merge_transcript
from ..services.pipecat_frames import TutorEndFrame, TutorHintFrame, TutorSilenceFrame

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
        self._pending_timer: asyncio.Task | None = None
        self._vad_speaking = False
        self._assistant_speaking = False
        self._idle_timer: asyncio.Task | None = None
        self._last_spoken_at = 0.0
        self._playback_ends_at = 0.0
        self._last_student_text = ""
        self._awaiting_echo = False
        # The ladder lives in observations, so a reconnect resumes where the
        # child left off without a schema change.
        self._coach_steps = self._load_coach_steps()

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
            return work()

    async def close_db(self) -> None:
        """Close this session's Session after any worker thread is finished."""
        await asyncio.to_thread(self._close_db_locked)

    def _close_db_locked(self) -> None:
        with self._db_lock:
            self.db.close()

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
        self.db.add(
            Turn(
                session_id=self.session.id,
                question_id=question_id,
                speaker=speaker,
                kind=kind,
                text=text.strip(),
            )
        )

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
        self.db.commit()

    async def speak(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        await self._run_db(lambda: self._record_assistant_turn(text))
        await self.send({"type": "assistant", "text": text, "streaming": True})
        await self.push_frame(
            TTSSpeakFrame(text=text, append_to_context=False),
            FrameDirection.DOWNSTREAM,
        )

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
            self.db.add(
                Observation(
                    session_id=self.session.id,
                    question_id=question.id,
                    kind="landed",
                    label=label,
                )
            )
            # New understanding resets the stall ladder.
            self._coach_steps[question.id] = 0
        if result.trap:
            self.db.add(
                Observation(
                    session_id=self.session.id,
                    question_id=question.id,
                    kind="misconception",
                    label=result.trap.get("wrong_claim", "misconception"),
                    note=result.trap.get("correction"),
                )
            )
        coach_reason = result.meta.get("coach_reason")
        if coach_reason:
            self._coach_steps[question.id] = int(
                result.meta.get("coach_step", self.coach_step(question.id))
            )
            self.db.add(
                Observation(
                    session_id=self.session.id,
                    question_id=question.id,
                    kind="coach",
                    label=coach_reason,
                    note=result.assistant_text,
                )
            )
        self._awaiting_echo = bool(result.meta.get("awaiting_echo"))
        self.db.commit()
        return result, progress_out(progress).model_dump(mode="json")

    async def handle_student_text(self, text: str, source: str = "sarvam") -> None:
        if self.session.status != "active" or self.finished:
            return
        text = (text or "").strip()
        if not text:
            return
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
            await self.speak(result.assistant_text)

            if result.complete:
                progress.complete = True
                self._awaiting_echo = False
                await self._run_db(lambda: self._close_progress(question, progress))
                await self._advance("Next question.")
            elif result.advance:
                # The answer was modelled and the echo is spent. Move on with
                # the gaps recorded, rather than asking a fourth time.
                self._awaiting_echo = False
                await self._run_db(lambda: self._close_progress(question, progress))
                await self._advance("Next question.")

    def _advance_index(self) -> None:
        self.index += 1
        self.session.current_question_index = self.index
        self.db.commit()

    async def _advance(self, intro: str) -> None:
        self._cancel_idle()
        await self._run_db(self._advance_index)
        if self.index < len(self.questions):
            await self.ask_current(intro=intro)
        else:
            await self.finalize()

    def on_assistant_started(self) -> None:
        """Senpai started speaking: the child is listening, not stalling."""
        self._assistant_speaking = True
        self._cancel_idle()

    def on_assistant_finished(self, duration_s: float = 0.0) -> None:
        """Senpai stopped *generating*: schedule the end of real silence.

        The browser is still playing the clip, so the countdown starts after
        `duration_s`. Clips queue in the browser, so a second clip is appended
        to the projected end instead of replacing it.
        """
        self._assistant_speaking = False
        clip = max(0.0, float(duration_s or 0.0))
        now = time.monotonic()
        self._playback_ends_at = max(now, self._playback_ends_at) + clip
        self._last_spoken_at = self._playback_ends_at
        self._arm_idle(self._playback_ends_at - now + self.idle_coach_s)

    def on_assistant_interrupted(self) -> None:
        """Playback was cut short: the child is talking now."""
        self._assistant_speaking = False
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
        self.db.add(
            Observation(
                session_id=self.session.id,
                question_id=question.id,
                kind="coach",
                label=decision.reason,
                note=decision.text,
            )
        )
        self.db.commit()

    def _close_progress(self, question: Question, progress: QuestionProgress) -> None:
        progress.missing_labels = []
        self._awaiting_echo = False
        self._coach_steps[question.id] = 0
        self.db.commit()

    async def _coach_on_silence(self) -> None:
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
            # then the model, and then quiet. Silence never advances a question:
            # otherwise stepping away burns the whole chapter unattended.
            if self.coach_step(question.id) >= 3 and not silence_may_advance(progress.attempts):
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
            self._coach_steps[question.id] = decision.step
            self._awaiting_echo = decision.awaiting_echo
            await self._run_db(lambda: self._record_coach(question, decision))
            logger.info(
                "coach question=%s step=%d reason=%s missing=%d landed=%d (silence)",
                question.id,
                decision.step,
                decision.reason,
                len(missing),
                len(landed),
            )
            await self.speak(decision.text)
            if decision.complete:
                progress.complete = True
                await self._run_db(lambda: self._close_progress(question, progress))
                await self._advance("Next question.")
            elif decision.advance:
                if not silence_may_advance(progress.attempts):
                    # Nothing was attempted, so there is nothing to close.
                    self._awaiting_echo = False
                    return
                await self._run_db(lambda: self._close_progress(question, progress))
                await self._advance("Next question.")

    def _cancel_pending_timer(self) -> None:
        if self._pending_timer:
            self._pending_timer.cancel()
            self._pending_timer = None

    async def cleanup(self) -> None:
        self._cancel_pending_timer()
        self._cancel_idle()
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
        self._pending_stt = ""
        self._last_interim = ""
        if text and not self.finished and self.session.status == "active":
            # Normal path on the English side: VAD said the child stopped and
            # no speech restarted within the confirmation window.
            logger.info(
                "Deepgram turn confirmed after %.1fs of silence (%d chars).",
                self.turn_silence_s,
                len(text),
            )
            await self.handle_student_text(text, source="deepgram")

    async def _commit_pending_stt(self) -> None:
        self._cancel_pending_timer()
        text = self._pending_stt.strip()
        self._pending_stt = ""
        self._last_interim = ""
        if text:
            await self.handle_student_text(text, source="deepgram")

    def _finalize_state(self) -> dict:
        """Close the session and build the summary payload. Runs in a thread."""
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
            if live:
                self._last_interim = live
            if self.stt_provider == "deepgram" and self._pending_stt and not self._vad_speaking:
                self._reset_pending_timer()
            await self.send(
                {
                    "type": "transcript.partial",
                    "text": frame.text,
                    "heard": self.live_heard(frame.text),
                }
            )
            return

        if isinstance(frame, VADUserStartedSpeakingFrame):
            # The child is talking again: a pending turn is not over.
            self._vad_speaking = True
            self._cancel_pending_timer()
            self._cancel_idle()
            await self.send({"type": "speech.start"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, VADUserStoppedSpeakingFrame):
            # VAD stop is the reliable turn boundary. Arm a short confirmation
            # window; if speech restarts, VADUserStartedSpeakingFrame cancels it.
            self._vad_speaking = False
            self._cancel_idle()
            self._reset_pending_timer()
            await self.send({"type": "speech.end"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, TutorHintFrame):
            current = self._current()
            if current:
                question, _ = current
                self._cancel_idle()
                await self.speak(hint_text(question, self.session.language))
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
