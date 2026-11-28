from __future__ import annotations

import asyncio
import base64
import contextlib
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
    is_question_covered,
    question_text,
    silence_message,
)
from ..services.pipecat_frames import TutorEndFrame, TutorSilenceFrame

SendJson = Callable[[dict], Awaitable[None]]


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
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.db = db
        self.user = user
        self.session = session
        self.send_json = send_json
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
                "voice_provider": "sarvam",
                "stt_provider": "sarvam",
                "total": len(self.questions),
            }
        )

    async def start_conversation(self) -> None:
        if self.started:
            return
        self.started = True
        await self.send_ready()
        intro = (
            f"Hi {self.user.name}. Let's recite {self.chapter.title}. "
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
                    await self.ask_current(intro="Next idea.")
                else:
                    await self.finalize()

    async def finalize(self) -> None:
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
            source = frame.user_id if frame.user_id in {"typed", "browser"} else "sarvam"
            await self.handle_student_text(frame.text, source=source)
            return

        if isinstance(frame, InterimTranscriptionFrame):
            await self.send({"type": "transcript.partial", "text": frame.text})
            return

        if isinstance(frame, VADUserStartedSpeakingFrame):
            await self.send({"type": "speech.start"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, VADUserStoppedSpeakingFrame):
            await self.send({"type": "speech.end"})
            await self.push_frame(frame, direction)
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
