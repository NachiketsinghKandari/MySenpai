from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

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
from ..services.dialogue import (
    build_summary,
    chunk_labels,
    evaluate_answer,
    hint_text,
    is_question_covered,
    question_text,
    silence_message,
)
from ..services.pipecat_frames import TutorEndFrame, TutorHintFrame, TutorSilenceFrame

SendJson = Callable[[dict], Awaitable[None]]

logger = logging.getLogger(__name__)


class WebSocketTTSSink(FrameProcessor):
    """Forward Pipecat TTS frames to the existing React client as JSON."""

    def __init__(self, send_json: SendJson, **kwargs) -> None:
        super().__init__(**kwargs)
        self._send_json = send_json

    async def _send(self, payload: dict) -> None:
        try:
            await self._send_json(payload)
        except Exception:
            # The browser may have disconnected while TTS was still finishing.
            pass

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, TTSStartedFrame):
            await self._send({"type": "assistant.start"})
        elif isinstance(frame, TTSAudioRawFrame):
            await self._send(
                {
                    "type": "assistant.audio",
                    "data": base64.b64encode(frame.audio).decode("ascii"),
                    "sampleRate": frame.sample_rate,
                }
            )
        elif isinstance(frame, TTSStoppedFrame):
            await self._send({"type": "assistant.end"})
        elif isinstance(frame, InterruptionFrame):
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
        self.started = False
        self.finished = False
        self._pending_stt = ""
        self._pending_timer: asyncio.Task | None = None
        self._vad_speaking = False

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

    async def speak(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        self._turn("assistant", text)
        self.db.commit()
        await self.send({"type": "assistant", "text": text, "streaming": True})
        await self.push_frame(
            TTSSpeakFrame(text=text, append_to_context=False),
            FrameDirection.DOWNSTREAM,
        )

    async def send_ready(self) -> None:
        await self.send(
            {
                "type": "ready",
                "session_id": self.session.id,
                "chapter": chapter_summary(self.db, self.chapter).model_dump(mode="json"),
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

    async def ask_current(self, intro: str = "") -> None:
        current = self._current()
        if not current:
            await self.finalize()
            return
        question, progress = current
        progress.missing_labels = [
            label for label in chunk_labels(question) if label not in (progress.landed_labels or [])
        ]
        self.session.current_question_index = self.index
        self.db.commit()
        await self.send(
            {
                "type": "question",
                "question": question_out(question).model_dump(mode="json"),
                "progress": progress_out(progress).model_dump(mode="json"),
                "index": self.index,
                "total": len(self.questions),
            }
        )
        prompt = question_text(question, self.session.language)
        text = f"{intro.strip()} {prompt}".strip() if intro.strip() else prompt
        await self.speak(text)

    async def handle_student_text(self, text: str, source: str = "sarvam") -> None:
        if self.session.status != "active" or self.finished:
            return
        text = (text or "").strip()
        if not text:
            return

        async with self.lock:
            current = self._current()
            if not current:
                await self.finalize()
                return
            question, progress = current

            self._turn("student", text)
            result = evaluate_answer(
                question,
                text,
                landed=list(progress.landed_labels or []),
                stage=progress.stage,
                attempts=progress.attempts,
            )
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
            self.db.commit()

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
                    "progress": progress_out(progress).model_dump(mode="json"),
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
                progress.missing_labels = []
                self.db.commit()
                self.index += 1
                self.session.current_question_index = self.index
                self.db.commit()
                if self.index < len(self.questions):
                    await self.ask_current(intro="Next question.")
                else:
                    await self.finalize()

    def _cancel_pending_timer(self) -> None:
        if self._pending_timer:
            self._pending_timer.cancel()
            self._pending_timer = None

    async def cleanup(self) -> None:
        self._cancel_pending_timer()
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
        text = self._pending_stt.strip()
        self._pending_stt = ""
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
        if text:
            await self.handle_student_text(text, source="deepgram")

    async def finalize(self) -> None:
        self._cancel_pending_timer()
        if self.finished or self.session.status == "completed":
            self.finished = True
            return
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
        self.finished = True
        await self.send(
            {
                "type": "summary",
                "session_id": self.session.id,
                "summary": summary,
                "xp_earned": self.session.xp_earned,
                "state": session_state(self.db, self.session).model_dump(mode="json"),
            }
        )

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, TranscriptionFrame):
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
                        {"type": "transcript.partial", "text": self._pending_stt}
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
            if self.stt_provider == "deepgram" and self._pending_stt and not self._vad_speaking:
                self._reset_pending_timer()
            await self.send({"type": "transcript.partial", "text": frame.text})
            return

        if isinstance(frame, VADUserStartedSpeakingFrame):
            # The child is talking again: a pending turn is not over.
            self._vad_speaking = True
            self._cancel_pending_timer()
            await self.send({"type": "speech.start"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, VADUserStoppedSpeakingFrame):
            # VAD stop is the reliable turn boundary. Arm a short confirmation
            # window; if speech restarts, VADUserStartedSpeakingFrame cancels it.
            self._vad_speaking = False
            self._reset_pending_timer()
            await self.send({"type": "speech.end"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, TutorHintFrame):
            current = self._current()
            if current:
                question, _ = current
                await self.speak(hint_text(question, self.session.language))
            return

        if isinstance(frame, TutorSilenceFrame):
            current = self._current()
            if current:
                question, progress = current
                await self.speak(
                    silence_message(
                        question,
                        landed=list(progress.landed_labels or []),
                        stage=progress.stage,
                    )
                )
            return

        if isinstance(frame, TutorEndFrame):
            await self.finalize()
            await self.push_frame(EndFrame(), direction)
            return

        await self.push_frame(frame, direction)


__all__ = ["TutorProcessor", "WebSocketTTSSink"]
