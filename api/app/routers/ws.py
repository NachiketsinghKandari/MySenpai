"""Browser-voice transport.

Kept alongside the Pipecat socket because it is the keyless demo path. Both
sockets use the shared Origin policy and lesson-completion service; new
cross-cutting rules belong in a service, not in one router.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging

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
from ..services.coaching import copy_for, needs_practice_message
from ..services.cost import SessionLedger
from ..services.dialogue import (
    answer_matches_question,
    chunk_labels,
    evaluate_answer,
    hint_text,
    matched_labels,
    question_text,
    silence_message,
    spoken_points,
)
from ..services.lesson_completion import finalize_lesson
from ..services.sarvam import SarvamError, SarvamSTT, SarvamTTS
from ..services.text import merge_transcript, normalize
from ..services.tts_assets import lookup_clip
from ..services.voice_origin import origin_allowed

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
        self.ledger = SessionLedger()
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
        if settings.resolve_tts_provider(session.language) == "sarvam":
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
        self._readback_cap_task: asyncio.Task | None = None
        self._readback_cap_s = 25.0
        self._reveal_task: asyncio.Task | None = None
        self._ready_task: asyncio.Task | None = None
        self._started = False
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

    async def speak(self, text: str, *, reveal: bool = False) -> None:
        text = (text or "").strip()
        if not text:
            return
        generation = self.generation
        audio_b64: str | None = None
        mime: str | None = None
        tts_error: str | None = None
        if self.tts:
            clip = None
            try:
                clip = await lookup_clip(text, self.session.language, self.settings)
            except Exception:
                logger.debug("TTS cache lookup failed", exc_info=True)
            if clip is not None:
                audio = clip.to_wav()
                mime = "audio/wav"
                self.ledger.count_speech(text, cached=True)
                if generation != self.generation:
                    return
                audio_b64 = base64.b64encode(audio).decode("ascii")
            else:
                try:
                    audio, mime = await self.tts.synthesize(text, self.session.language)
                    self.ledger.count_speech(text, cached=False)
                    if generation != self.generation:
                        return
                    audio_b64 = base64.b64encode(audio).decode("ascii")
                except SarvamError as exc:
                    logger.warning("Sarvam speech failed: %s", exc)
                    tts_error = "The spoken voice is unavailable."
                except Exception:  # pragma: no cover - provider/network dependent
                    logger.exception("Unexpected speech failure")
                    tts_error = "The spoken voice is unavailable."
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
                "reveal": reveal,
            }
        )

    async def _reveal_payload(
        self,
        *,
        question_id: str,
        answer: str,
        points: list[str],
        mode: str,
    ) -> dict:
        """The reveal event, with the canonical envelope when a clip exists."""
        payload = {
            "type": "answer.reveal",
            "question_id": question_id,
            "answer": answer,
            "points": points,
            "mode": mode,
        }
        try:
            clip = await lookup_clip(answer, self.session.language, self.settings)
        except Exception:  # noqa: BLE001 - the client falls back to PCM
            logger.debug("Reveal clip lookup failed", exc_info=True)
            return payload
        if clip is None:
            return payload
        marks = clip.words
        payload.update(
            {
                "marks": marks.as_dict(),
                "duration_ms": marks.duration_ms,
                "text_sha256": marks.text_sha256,
                "marks_source": marks.source,
            }
        )
        return payload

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
                "progress": progress_out(progress, question).model_dump(mode="json"),
                "index": self.index,
                "total": len(self.questions),
            }
        )
        lead = intro.strip()
        text = f"{lead} {prompt}".strip() if lead else prompt
        await self.speak(text)

    async def _move_to_next(self) -> None:
        if self.index < len(self.questions):
            await self.ask_current(
                intro=copy_for(self.session.language).get(
                    "next_question", "Next question."
                )
            )
        else:
            await self.finalize()

    async def start_once(self) -> None:
        """Speak the first question after the browser says it can play audio."""
        if self._started or self.session.status != "active":
            return
        self._started = True
        await self.ask_current()

    async def _start_after_ready(self, delay: float = 15.0) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        if not self._started:
            logger.info("Client did not send ready; starting the first question anyway.")
            await self.start_once()

    def _arm_readback_cap(self, delay: float | None = None) -> None:
        self._cancel_readback_cap()
        self._readback_cap_task = asyncio.create_task(
            self._readback_cap_after(
                self._readback_cap_s if delay is None else max(0.5, float(delay))
            )
        )

    def _cancel_readback_cap(self) -> None:
        if self._readback_cap_task:
            self._readback_cap_task.cancel()
            self._readback_cap_task = None

    async def _readback_cap_after(self, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        self._readback_cap_task = None
        if not self._readback_mode:
            return
        async with self.lock:
            current = self._current()
            if not current:
                return
            _question, _progress = current
            self._readback_mode = False
            self._readback_text = ""
            self._readback_target = ""
            self._turn("system", "Read-back cap reached.")
            await self.speak(needs_practice_message(self.session.language))
            self._commit()
            self.index += 1
            self.session.current_question_index = self.index
            self._commit()
        await self._move_to_next()

    async def _finish_reveal_after(self, answer: str, delay: float) -> None:
        try:
            await asyncio.sleep(max(0.5, delay))
        except asyncio.CancelledError:
            return
        self._reveal_task = None
        await self.send({"type": "answer.reveal.end"})
        await self._move_to_next()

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
            await self._reveal_payload(
                question_id=question.id,
                answer=answer,
                points=spoken_points(question),
                mode="say",
            )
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
        self._cancel_readback_cap()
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
            if normalize(text) == normalize(target) or answer_matches_question(
                question, text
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
            progress_payload = progress_out(progress, question).model_dump(mode="json")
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
        if not progress_payload.get("complete", True):
            await self.speak(needs_practice_message(self.session.language))
        await self._move_to_next()

    async def handle_student_text(self, text: str, source: str = "sarvam") -> None:
        if self.session.status != "active":
            return
        text = (text or "").strip()
        if not text:
            return
        if self._readback_mode:
            self._readback_text = merge_transcript(self._readback_text, text)
            self._arm_readback_cap()
            await self.send({"type": "readback.result", "text": self._readback_text})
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
                chunk_states=dict(progress.chunk_states or {}),
                correction_tries=dict(progress.correction_tries or {}),
            )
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
                    "progress": progress_out(progress, question).model_dump(mode="json"),
                    "index": self.index,
                    "total": len(self.questions),
                }
            )
            if result.trap:
                await self.send({"type": "trap", "trap": result.trap})
            await self.send({"type": "thinking"})

            plan = getattr(result, "completion", None)
            if plan is not None and plan.answer:
                mode = "say" if plan.ask_repeat else "show"
                await self.send(
                    await self._reveal_payload(
                        question_id=question.id,
                        answer=plan.answer,
                        points=spoken_points(question),
                        mode=mode,
                    )
                )
                if mode == "say":
                    # Stay on this question until the child repeats the model
                    # or the cap closes it for practice.
                    self._readback_mode = True
                    self._readback_text = ""
                    self._readback_target = plan.answer
                    self._arm_readback_cap()
                    await self.speak(plan.answer, reveal=True)
                    return
                # Clean completion: close the question, let the answer play,
                # then send the reveal exit before the next prompt.
                if result.complete:
                    progress.complete = True
                    progress.missing_labels = []
                closed_index = self.index
                self._commit()
                self.index += 1
                self.session.current_question_index = self.index
                self._commit()
                await self.send(
                    {
                        "type": "progress",
                        "progress": progress_out(progress, question).model_dump(
                            mode="json"
                        ),
                        "index": closed_index,
                        "total": len(self.questions),
                    }
                )
                await self.speak(plan.answer, reveal=True)
                delay = max(2.0, len(plan.answer.split()) / 2.2 + 0.8)
                if self._reveal_task:
                    self._reveal_task.cancel()
                self._reveal_task = asyncio.create_task(
                    self._finish_reveal_after(plan.answer, delay)
                )
                return

            await self.speak(result.assistant_text)

            if result.complete or result.advance:
                if result.complete:
                    progress.complete = True
                    progress.missing_labels = []
                self._commit()
                self.index += 1
                self.session.current_question_index = self.index
                self._commit()
                await self._move_to_next()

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

        # Start with the first question only after the browser can play audio;
        # the setup screen already introduced the chapter. The watchdog keeps
        # an old client from waiting forever.
        self._ready_task = asyncio.create_task(self._start_after_ready())

        try:
            while True:
                raw = await self.websocket.receive_text()
                try:
                    message = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                kind = message.get("type")
                if kind == "ready":
                    await self.start_once()
                elif kind == "audio" and self.stt:
                    data = message.get("data", "")
                    try:
                        audio = base64.b64decode(data)
                        # Browser capture is 16-bit mono PCM at 16 kHz.
                        self.ledger.count_listening(len(audio) / 2 / 16_000)
                        await self.stt.send_audio(audio)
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
        except Exception:  # pragma: no cover - provider dependent
            logger.exception("Speech recognition disconnected")
            with contextlib.suppress(Exception):
                await self.send(
                    {
                        "type": "provider.error",
                        "message": "Speech recognition disconnected.",
                        "fatal": True,
                    }
                )

    async def finalize(self) -> None:
        if self.session.status == "completed":
            return
        completion = finalize_lesson(self.db, self.session)
        if not completion.finalized:
            return
        self.session.cost = self.ledger.snapshot(
            self.settings, "sarvam" if self.stt else "browser"
        )
        self._turn("system", "Session complete.", kind="summary")
        self._commit()
        await self.send(
            {
                "type": "summary",
                "session_id": self.session.id,
                "summary": completion.summary,
                "xp_earned": completion.xp_earned,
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
        for task in (
            getattr(self, "_readback_cap_task", None),
            getattr(self, "_reveal_task", None),
            getattr(self, "_ready_task", None),
        ):
            if task and not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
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
        if self.session.cost is None:
            try:
                self.session.cost = self.ledger.snapshot(
                    self.settings, "sarvam" if self.stt else "browser"
                )
                self._commit()
            except Exception:
                logger.exception("Could not record the session cost")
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

    origin = websocket.headers.get("origin")
    if not origin_allowed(origin, settings):
        logger.warning("Rejected browser voice session %s from origin %s", session_id, origin)
        await websocket.accept()
        await websocket.send_json(
            {
                "type": "error",
                "message": "This page is not allowed to open a voice session.",
            }
        )
        await websocket.close(code=4403)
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
