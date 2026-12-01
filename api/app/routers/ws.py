from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..db import get_db
from ..deps import user_from_ws_token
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
    answer_matches_expected,
    build_summary,
    chunk_labels,
    evaluate_answer,
    hint_text,
    is_question_covered,
    matched_labels,
    question_text,
    silence_message,
    spoken_points,
)
from ..services.coaching import copy_for
from ..services.sarvam import SarvamError, SarvamSTT, SarvamTTS
from ..services.text import merge_transcript, normalize

router = APIRouter(tags=["voice"])
logger = logging.getLogger(__name__)


class VoiceRunner:
    def __init__(
        self,
        *,
        websocket: WebSocket,
        db: Session,
        user: User,
        session: LearningSession,
        settings: Settings,
    ) -> None:
        self.websocket = websocket
        self.db = db
        self.user = user
        self.session = session
        self.settings = settings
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
        self.generation = 0
        self.stt: SarvamSTT | None = None
        self.stt_task: asyncio.Task | None = None
        self.tts: SarvamTTS | None = None
        if settings.resolve_tts_provider() == "sarvam":
            self.tts = SarvamTTS(settings)
        # Resolve for the session language: a forced Deepgram setting keeps
        # this legacy path on Sarvam only when Sarvam is actually selected.
        if settings.resolve_stt_provider(session.language) == "sarvam":
            # Saaras uses BCP-47 codes or "auto"; the app's short language keys
            # are for UI/TTS selection, not STT connection parameters.
            self.stt = SarvamSTT(settings)
        self._readback_mode = False
        self._readback_text = ""
        self._readback_target = ""
        self._coach_steps: dict[str, int] = {}
        self._last_student_text = ""

    async def send(self, payload: dict) -> None:
        try:
            await self.websocket.send_json(payload)
        except (WebSocketDisconnect, RuntimeError):
            raise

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
        generation = self.generation
        audio_b64: str | None = None
        mime: str | None = None
        tts_error: str | None = None
        if self.tts:
            try:
                audio, mime = await self.tts.synthesize(text, self.session.language)
                if generation != self.generation:
                    return
                audio_b64 = base64.b64encode(audio).decode("ascii")
            except SarvamError as exc:
                tts_error = str(exc)
            except Exception as exc:  # pragma: no cover - provider/network dependent
                tts_error = str(exc)
        if generation != self.generation:
            return
        self._turn("assistant", text)
        self._commit()
        await self.send(
            {
                "type": "assistant",
                "text": text,
                "audio": audio_b64,
                "mime": mime,
                "tts_error": tts_error,
            }
        )

    async def ask_current(self, intro: str = "") -> None:
        current = self._current()
        if not current:
            await self.finalize()
            return
        question, progress = current
        prompt = question_text(question, self.session.language)
        progress.missing_labels = [
            label for label in chunk_labels(question) if label not in (progress.landed_labels or [])
        ]
        self.session.current_question_index = self.index
        self._commit()
        await self.send(
            {
                "type": "question",
                "question": question_out(question).model_dump(mode="json"),
                "progress": progress_out(progress).model_dump(mode="json"),
                "index": self.index,
                "total": len(self.questions),
            }
        )
        lead = intro.strip()
        text = f"{lead} {prompt}".strip() if lead else prompt
        await self.speak(text)

    async def _start_readback(self, question: Question, progress: QuestionProgress) -> bool:
        answer = str(getattr(question, "expected_answer", "") or "").strip()
        if not answer:
            answer = " ".join(spoken_points(question)).strip()
        if not answer:
            return False
        self._readback_mode = True
        self._readback_text = ""
        self._readback_target = answer
        await self.send(
            {
                "type": "answer.reveal",
                "question_id": question.id,
                "answer": answer,
                "points": spoken_points(question),
                "mode": "say",
            }
        )
        await self.speak(answer)
        return True

    async def handle_readback_done(self, text: str) -> None:
        logger.info("readback.done mode=%s text=%r", self._readback_mode, text[:80])
        if not self._readback_mode:
            # Mirror the live path: a queued model answer must never be filed
            # as the child's answer to the next question.
            logger.info("Ignored readback message outside read-along mode.")
            return
        text = merge_transcript(self._readback_text, text).strip()
        if not text:
            # A client that reports "done" with no heard text must not leave the
            # session swallowing every later answer as readback.
            self._readback_mode = False
            self._readback_text = ""
            self._readback_target = ""
            return
        self._readback_mode = False
        self._readback_text = ""
        target = self._readback_target
        self._readback_target = ""
        async with self.lock:
            current = self._current()
            if not current:
                return
            question, progress = current
            labels = chunk_labels(question)
            covered = set(matched_labels(question.recall_chunks, text))
            if normalize(text) == normalize(target) or answer_matches_expected(
                text, getattr(question, "expected_answer", "")
            ):
                covered = set(labels)
            previous = set(progress.landed_labels or [])
            merged = previous | covered
            progress.landed_labels = [label for label in labels if label in merged]
            progress.missing_labels = [
                label for label in labels if label not in progress.landed_labels
            ]
            progress.complete = not progress.missing_labels
            self._turn("student", text)
            for label in progress.landed_labels:
                if label in previous:
                    continue
                self.db.add(
                    Observation(
                        session_id=self.session.id,
                        question_id=question.id,
                        kind="landed",
                        label=label,
                    )
                )
            progress_payload = progress_out(progress).model_dump(mode="json")
            closed_index = self.index
            if progress.complete:
                progress.missing_labels = []
            self._coach_steps[question.id] = 0
            self._last_student_text = ""
            self._commit()
            self.index += 1
            self.session.current_question_index = self.index
            self._commit()
        await self.send({"type": "transcript.final", "text": text, "source": "readback"})
        await self.send(
            {
                "type": "progress",
                "progress": progress_payload,
                "index": closed_index,
                "total": len(self.questions),
            }
        )
        if self.index < len(self.questions):
            await self.ask_current(
                intro=copy_for(self.session.language).get(
                    "next_question", "Next question."
                )
            )
        else:
            await self.finalize()

    async def handle_student_text(self, text: str, source: str = "sarvam") -> None:
        if self.session.status != "active":
            return
        text = (text or "").strip()
        if not text:
            return
        if self._readback_mode:
            self._readback_text = merge_transcript(self._readback_text, text)
            await self.send({"type": "readback.result", "text": text})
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
                coach_step=self._coach_steps.get(question.id, 0),
                previous_text=self._last_student_text,
                language=self.session.language,
            )
            previous_landed = set(progress.landed_labels or [])
            progress.stage = result.stage
            progress.attempts = int(result.meta.get("attempts", progress.attempts + 1))
            progress.landed_labels = result.landed
            progress.missing_labels = result.missing
            self._last_student_text = text
            if any(label not in previous_landed for label in result.landed):
                self._coach_steps[question.id] = 0
            if result.meta.get("coach_reason"):
                self._coach_steps[question.id] = int(
                    result.meta.get("coach_step", self._coach_steps.get(question.id, 0))
                )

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
            self._commit()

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
            reveal_answer = ""
            reveal_follow_up = ""
            if result.meta.get("reveal"):
                reveal_answer = str(question.expected_answer or "").strip()
                reveal_follow_up = str(result.meta.get("follow_up") or "").strip()
            if (
                result.meta.get("awaiting_echo")
                and not reveal_answer
                and await self._start_readback(question, progress)
            ):
                return
            if reveal_answer:
                await self.send(
                    {
                        "type": "answer.reveal",
                        "question_id": question.id,
                        "answer": reveal_answer,
                        "points": spoken_points(question),
                    }
                )
                await self.speak(reveal_answer)
                # This path sends the audio in one clip after synthesis; the
                # browser needs the reading time before the next prompt.
                await asyncio.sleep(max(2.0, len(reveal_answer.split()) / 2.2 + 1.0))
                await self.send({"type": "answer.reveal.end"})
                # The client fades the answer and brings the mic back in 220ms.
                await asyncio.sleep(0.28)
                if reveal_follow_up:
                    await self.speak(reveal_follow_up)
                    return
            else:
                await self.speak(result.assistant_text)

            if result.complete:
                progress.complete = True
                progress.missing_labels = []
                self._commit()
                self.index += 1
                self.session.current_question_index = self.index
                self._commit()
                if self.index < len(self.questions):
                    await self.ask_current(
                        intro=copy_for(self.session.language).get(
                            "next_question", "Next question."
                        )
                    )
                else:
                    await self.finalize()
            else:
                # Keep the student's current question, but push updated progress
                # back to the UI. The next answer continues the same question.
                pass

    async def on_stt_event(self, event: dict) -> None:
        kind = event.get("event")
        if kind == "transcript.partial":
            await self.send({"type": "transcript.partial", "text": event.get("text", "")})
        elif kind == "transcript.final":
            text = (event.get("text") or "").strip()
            if text:
                await self.handle_student_text(text, source="sarvam")
        elif kind == "vad.speech_start":
            self.generation += 1
            await self.send({"type": "speech.start"})
        elif kind == "vad.speech_end":
            await self.send({"type": "speech.end"})
        elif kind == "error":
            await self.send(
                {
                    "type": "provider.error",
                    "message": event.get("message", "Speech recognition error."),
                    "fatal": bool(event.get("is_fatal")),
                }
            )

    async def run(self) -> None:
        await self.send(
            {
                "type": "ready",
                "session_id": self.session.id,
                "chapter": chapter_summary(self.db, self.chapter).model_dump(mode="json"),
                "language": self.session.language,
                "voice_provider": "sarvam" if self.tts else "browser",
                "stt_provider": "sarvam" if self.stt else "browser",
                "total": len(self.questions),
            }
        )

        if self.stt:
            self.stt_task = asyncio.create_task(self._run_stt())
            # Give the provider socket a moment to connect before the browser
            # starts streaming PCM frames.
            await asyncio.sleep(0.2)

        intro = copy_for(self.session.language)["greet"].format(
            name=self.user.name,
            tutor=self.settings.tutor_name,
            chapter=self.chapter.title,
        )
        await self.speak(intro)
        await self.ask_current()

        try:
            while True:
                raw = await self.websocket.receive_text()
                try:
                    message = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                kind = message.get("type")
                if kind == "audio" and self.stt:
                    data = message.get("data", "")
                    try:
                        await self.stt.send_audio(base64.b64decode(data))
                    except Exception:
                        pass
                elif kind == "transcript":
                    if message.get("final", True):
                        await self.handle_student_text(
                            str(message.get("text", "")),
                            source=str(message.get("source", "browser")),
                        )
                elif kind == "readback":
                    await self.handle_readback_done(str(message.get("text", "")))
                elif kind == "repeat":
                    current = self._current()
                    if current:
                        question, _ = current
                        await self.speak(question_text(question, self.session.language))
                elif kind == "silence":
                    current = self._current()
                    if current:
                        question, progress = current
                        await self.speak(
                            silence_message(
                                question,
                                landed=list(progress.landed_labels or []),
                                stage=progress.stage,
                                step=self._coach_steps.get(question.id, 0),
                                language=self.session.language,
                            )
                        )
                elif kind == "hint":
                    current = self._current()
                    if current:
                        question, _ = current
                        await self.speak(hint_text(question, self.session.language))
                elif kind == "interrupt":
                    self.generation += 1
                    await self.send({"type": "speech.stop"})
                elif kind == "end":
                    await self.finalize()
                    break
        except WebSocketDisconnect:
            pass
        finally:
            await self.cleanup()

    async def _run_stt(self) -> None:
        assert self.stt is not None
        try:
            await self.stt.run(self.on_stt_event)
        except Exception as exc:  # pragma: no cover - provider dependent
            with contextlib.suppress(Exception):
                await self.send(
                    {
                        "type": "provider.error",
                        "message": f"Speech recognition disconnected: {exc}",
                        "fatal": True,
                    }
                )

    async def finalize(self) -> None:
        if self.session.status == "completed":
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
        self._commit()
        self._turn("system", "Session complete.", kind="summary")
        self._commit()
        await self.send(
            {
                "type": "summary",
                "session_id": self.session.id,
                "summary": summary,
                "xp_earned": self.session.xp_earned,
                "state": session_state(self.db, self.session).model_dump(mode="json"),
            }
        )

    def _commit(self) -> None:
        """Commit, and reset a session the server rolled back underneath us."""
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    async def cleanup(self) -> None:
        if self.stt:
            await self.stt.close()
        if self.stt_task:
            try:
                await asyncio.wait_for(self.stt_task, timeout=2.0)
            except (asyncio.TimeoutError, Exception):
                pass
            if not self.stt_task.done():
                self.stt_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.stt_task
        with contextlib.suppress(Exception):
            self.db.rollback()
        self.db.close()


@router.websocket("/ws/sessions/{session_id}")
async def voice_session(
    websocket: WebSocket,
    session_id: str,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    settings = get_settings()
    user = user_from_ws_token(db, token)
    if not user:
        await websocket.accept()
        await websocket.send_json({"type": "error", "message": "Sign in first."})
        await websocket.close(code=4401)
        db.close()
        return
    session = db.get(LearningSession, session_id)
    if not session or session.student_id != user.id:
        await websocket.accept()
        await websocket.send_json({"type": "error", "message": "Session not found."})
        await websocket.close(code=4404)
        db.close()
        return

    await websocket.accept()
    try:
        runner = VoiceRunner(
            websocket=websocket,
            db=db,
            user=user,
            session=session,
            settings=settings,
        )
        await runner.run()
    except Exception as exc:  # pragma: no cover - last-resort socket guard
        with contextlib.suppress(Exception):
            await websocket.send_json({"type": "error", "message": str(exc)})
    finally:
        db.close()
