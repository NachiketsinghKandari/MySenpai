from __future__ import annotations

import asyncio
import base64
import logging
import time
from collections.abc import Awaitable, Callable
from types import SimpleNamespace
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
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.settings import get_settings
from app.database_models import (
    Chapter,
    LearningSession,
    Question,
    QuestionProgress,
    User,
    new_id,
    utcnow,
)
from app.api_serializers import chapter_summary, progress_out, session_state
from ..pedagogy.coaching import (
    ContinuationSpan,
    advance_message,
    continuation_span,
    copy_for,
    is_next_request,
    is_stop_request,
    needs_practice_message,
    nudge_budget,
    silence_may_advance,
)
from ..pedagogy.comparison import check_comparison_mistake
from ..pedagogy.continuation import advances_answer
from ..pedagogy.grading import (
    chunk_labels,
    hint_text,
    is_comparison_question,
    matched_labels,
    question_text,
    spoken_points,
)
from ..pedagogy.completion import finalize_lesson
from ..pedagogy.lesson_policy import plan_completion
from ..pedagogy.terminal import decide_with_terminal
from .continuation import play_continuation_span
from ..session.control_frames import (
    TutorEndFrame,
    TutorHintFrame,
    TutorReadbackFrame,
    TutorReadyFrame,
    TutorRepeatFrame,
    TutorSilenceFrame,
)
from ..pedagogy.question_content import display_points, model_answer
from ..pedagogy.readback import settle_readback
from app.tutor.text_utils import (
    append_segment,
    count_words,
    merge_transcript,
    normalize,
)
from ..session.session_writer import SessionWriter
from app.voice.speech_text import pause_parts as _pause_parts

SendJson = Callable[[dict], Awaitable[None]]

logger = logging.getLogger(__name__)

# A single word is normally too likely to be speaker bleed to cut Tara off.
# These words are the exception: a child saying "wait" or "stop" means it, and
# waiting for a second word lets the endpointed final delay the interruption by
# two seconds. The echo check still drops the tutor's own version of the word.
_BARGE_WORDS = {
    "wait",
    "stop",
    "no",
    "but",
    "actually",
    "hold",
    "listen",
    "hey",
    "please",
    "ruko",
    "bas",
    "nahi",
    "arre",
}

def same_turn_text(candidate: str, graded: str) -> bool:
    """True when ``candidate`` is the same child turn as ``graded``.

    Deepgram can send an interim final and a polished final for one utterance;
    grading both double-counts the turn.
    """
    left = normalize(candidate)
    right = normalize(graded)
    if not left or not right:
        return False
    if left == right:
        return True
    left_words = left.split()
    right_words = right.split()
    if not left_words or not right_words:
        return False
    # A single word is a real answer on its own ("oxygen"). Only the exact
    # match above may drop it.
    if len(left_words) < 2 or len(right_words) < 2:
        return False
    short, long = (
        (left_words, right_words)
        if len(left_words) <= len(right_words)
        else (right_words, left_words)
    )
    if f" {' '.join(short)} " in f" {' '.join(long)} ":
        return True
    left_set, right_set = set(left_words), set(right_words)
    return len(left_set & right_set) / max(len(left_set), len(right_set)) >= 0.85


def pause_parts(text: str) -> list[str]:
    """Split one spoken line at a single natural beat.

    The implementation lives in `speech_text` so the offline audio compiler
    splits exactly the same way. Kept as a module-level alias because the tutor
    and its tests call it here.
    """
    return _pause_parts(text)


class WebSocketTTSSink(FrameProcessor):
    """Forward Pipecat TTS frames to the existing React client as JSON."""

    def __init__(
        self,
        send_json: SendJson,
        *,
        on_speaking_started: Callable[[], None] | None = None,
        on_speaking_finished: Callable[[float, float], None] | None = None,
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
        self._clip_started_at = 0.0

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
            self._clip_started_at = time.monotonic()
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
            # The browser now plays from the first chunk, so playback began
            # ``lead_s`` ago; the remaining audio is what the tutor should wait
            # for. The lead also tells it when the mic is clear again, instead
            # of keeping the echo guard on after the clip is over.
            duration_s = self._clip_samples / max(1, self._clip_rate)
            lead_s = (
                max(0.0, time.monotonic() - self._clip_started_at)
                if self._clip_started_at
                else 0.0
            )
            if self._on_speaking_finished:
                self._on_speaking_finished(duration_s, lead_s)
            await self._send({"type": "assistant.end"})
        elif isinstance(frame, InterruptionFrame):
            self._clip_samples = 0
            if self._on_speaking_interrupted:
                self._on_speaking_interrupted()
            await self._send({"type": "assistant.stop"})

        await self.push_frame(frame, direction)


class TutorProcessor(SessionWriter, FrameProcessor):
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
        ledger=None,
        **kwargs,
    ) -> None:
        super().__init__(
            db=db,
            user=user,
            session=session,
            stt_provider=stt_provider,
            voice_provider=voice_provider,
            **kwargs,
        )
        self.send_json = send_json
        self.turn_silence_s = turn_silence_s
        self.idle_coach_s = idle_coach_s
        self.on_question_start = on_question_start
        self.ledger = ledger
        # The speech gate opens and closes with playback. Wired by the router;
        # None keeps the tutor usable in tests.
        self.on_speaking_changed: Callable[[bool], None] | None = None
        # Load the answer clip while the child is still answering. Wired by
        # the router to the cached TTS service; None keeps tests isolated.
        self.prefetch: Callable[[str], Awaitable[None]] | None = None
        # The same cached clips carry the canonical word marks for the reveal.
        self.clip_for: Callable[[str], Awaitable[Any]] | None = None
        self._prefetch_task: asyncio.Task | None = None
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
        # The browser can send its ready frame while the first question is
        # still being serialized. Speaking before that frame is sent loses the
        # question on the client, so `on_client_ready` waits for this event.
        self._question_ready = asyncio.Event()
        # The ready watchdog is a task like the rest; shutdown must own it so
        # it cannot speak into a closed socket.
        self._ready_task: asyncio.Task | None = None
        self._pending_stt = ""
        self._last_interim = ""
        self._last_interim_at = 0.0
        self._last_speech_end_at = 0.0
        self._pending_timer: asyncio.Task | None = None
        self._pending_deadline = 0.0
        self._pending_armed_at = 0.0
        self._pending_armed_text = ""
        # Deepgram can hold speech_final while the VAD hears the child; remember
        # it so the VAD stop commits instead of charging a second silence window.
        self._pending_speech_final = False
        self._nudge_task: asyncio.Task | None = None
        # One id per turned-over transcript. A grade bumps the epoch; a
        # confirmation armed before that grade is stale and must not fire.
        self._grade_epoch = 0
        self._pending_epoch = 0
        self._vad_speaking = False
        # Last time the child started speaking. Deliberately survives VAD stop:
        # a transcript that arrives after the child finished must not interrupt
        # a reply that started later.
        self._vad_started_at = 0.0
        self._assistant_speaking = False
        self._assistant_started_at = 0.0
        self._idle_timer: asyncio.Task | None = None
        self._last_spoken_at = 0.0
        self._playback_ends_at = 0.0
        self._last_student_text = ""
        self._awaiting_echo = False
        # A stuck turn is not closed with a one-line stem. Tara models the whole
        # answer and the child reads it back; normal grading is paused until
        # the client confirms the read-along is finished.
        self._readback_mode = False
        self._readback_text = ""
        self._readback_target = ""
        # A caught repeat must not sit open forever. The cap is the hard stop
        # after which the question is recorded for practice and the lesson
        # moves on, even if the child never says the model answer.
        self._readback_cap_task: asyncio.Task | None = None
        self._readback_cap_s = 20.0
        # Duplicate guard for Deepgram's interim final plus polished final for
        # the same child turn.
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
        # Bumped when Senpai is cut off. `speak()` compares it across the gap
        # between two parts of one line: without it the second part was queued
        # after the barge-in and Tara resumed over the child.
        self._speech_epoch = 0
        self._playback_task: asyncio.Task | None = None
        self._vad_was_echo = False
        # A mid-answer pause gets one deterministic nudge; it never grades or
        # advances the question.
        self._coach_task: asyncio.Task | None = None
        self._last_coach_line = ""
        self._last_coach_at = 0.0
        self._pause_nudge_at = 0.0
        # The pause nudge and the silence ladder used to name the same missing
        # point twice in different words (a long line, then "Next: X."). This
        # key identifies one ask: the missing point plus how much has landed.
        self._nudge_key: tuple[str, int] | None = None
        self._nudge_at = 0.0
        self._nudge_count = 0
        # End-of-question reveal. A finished answer is shown and spoken, and a
        # shaky answer is offered once more as a read-along. These fields keep
        # the clip and the next prompt in the right order.
        self._advance_after_reveal: str | None = None
        self._follow_up_after_reveal: str = ""
        self._reveal_task: asyncio.Task | None = None
        # The browser unlocks playback and resolves the mic prompt after the
        # socket opens. The first question must wait for that, or its opening
        # words play into a suspended audio context and are lost.
        self._asked_first = False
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

    def coach_step(self, question_id: str) -> int:
        return int(self._coach_steps.get(question_id, 0))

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



    def _current(self) -> tuple[Question, QuestionProgress] | None:
        while self.index < len(self.questions):
            question = self.questions[self.index]
            progress = self.progress.get(question.id)
            if progress and not progress.complete:
                return question, progress
            self.index += 1
        return None


    async def speak(
        self,
        text: str,
        *,
        echo_reference: bool = True,
        pause_s: float = 0.0,
        parts: list[str] | None = None,
        repeatable: bool = False,
        reveal: bool = False,
        record: bool = True,
    ) -> None:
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
            if key in self._said_lines and not repeatable:
                logger.info("Skipped repeated coach line: %r", text[:60])
                return
            self._said_lines.add(key)
            self._last_coach_line = text
        if getattr(self, "voice_provider", "sarvam") == "browser":
            # The browser owns speech synthesis in the keyless fallback. Send
            # the whole line once so the client can speak it, and keep the
            # tutor's playback clock moving without a TTS service.
            payload = {"type": "assistant", "text": text, "audio": None, "mime": None}
            if reveal:
                payload["reveal"] = True
            await self.send(payload)
            self.on_assistant_started()
            self.on_assistant_finished(max(1.0, len(text.split()) / 2.5), 0.0)
        else:
            payload = {"type": "assistant", "text": text, "streaming": True}
            if reveal:
                # The client buffers this clip as a whole so the word clock can
                # be computed from the finished PCM. An explicit flag is
                # sturdier than matching the text against the reveal event.
                payload["reveal"] = True
            await self.send(payload)
            # Queue the audio before the write. One Turso round trip in front
            # of every line is audible; the transcript row can land later.
            segments = parts or (pause_parts(text) if pause_s > 0 else [text])
            segments = [segment for segment in segments if segment.strip()]
            epoch = self._speech_epoch
            for index, segment in enumerate(segments):
                if index and pause_s > 0:
                    # The next frame is not queued yet, so this gap survives
                    # even when the provider synthesizes faster than real time.
                    await asyncio.sleep(pause_s)
                if epoch != self._speech_epoch:
                    # The child interrupted during the gap. Queueing the rest
                    # of the line now would start a fresh clip over their answer.
                    logger.info("Stopped remaining parts after a barge-in.")
                    return
                await self.push_frame(
                    TTSSpeakFrame(text=segment, append_to_context=False),
                    FrameDirection.DOWNSTREAM,
                )
        if record:
            try:
                await self._run_db(lambda: self._record_assistant_turn(text))
            except Exception:
                # A missing transcript line is better than a silent tutor.
                logger.exception("Could not record the assistant turn")

    async def _deliver_completion(
        self,
        question: Question,
        progress: QuestionProgress,
        result: Any,
    ) -> bool:
        """Speak the finished answer, then move on or ask for a repeat.

        A clean answer already contains every point, so the next question is
        the acknowledgment; replaying the model answer or a fixed praise line
        only adds latency and repeats itself across the chapter. A small gap
        gets the model answer once, without a read-along. A mostly missing
        answer stays open for one spoken repeat, which the client's read-along
        panel already knows how to collect.
        """
        plan = getattr(result, "completion", None)
        if plan is None or not plan.answer:
            return False
        if plan.reason == "clean":
            closed_index = self.index
            await self._run_db(
                lambda: self._close_and_advance(
                    question, progress, complete=result.complete
                )
            )
            closed_payload = progress_out(progress, question).model_dump(mode="json")
            await self.send(
                {
                    "type": "progress",
                    "progress": closed_payload,
                    "index": closed_index,
                    "total": len(self.questions),
                }
            )
            # No reveal and no spoken verdict: ask the next question now.
            await self._advance("", advanced=True)
            return True
        mode = "say" if plan.ask_repeat else "show"
        reveal = {
            "type": "answer.reveal",
            "question_id": question.id,
            "answer": plan.answer,
            "points": display_points(question),
            "mode": mode,
        }
        reveal.update(await self._answer_marks(plan.answer))
        await self.send(reveal)
        # Record the model answer under the question it belongs to. The index
        # advances before the clip is spoken, so recording inside `speak()`
        # would file it under the next question.
        self._turn("assistant", plan.answer)
        if plan.ask_repeat:
            # The question stays current until the child repeats the answer or
            # the cap closes it. `handle_readback_done` owns the close.
            self._readback_mode = True
            self._readback_text = ""
            self._readback_target = plan.answer
            self._awaiting_echo = True
            self._graded_turn_text = ""
            self._graded_turn_at = 0.0
        else:
            # Close now, but do not ask the next question until the reveal clip
            # has played. `on_assistant_finished` schedules that advance.
            closed_index = self.index
            await self._run_db(
                lambda: self._close_and_advance(
                    question, progress, complete=result.complete
                )
            )
            closed_payload = progress_out(progress, question).model_dump(mode="json")
            await self.send(
                {
                    "type": "progress",
                    "progress": closed_payload,
                    "index": closed_index,
                    "total": len(self.questions),
                }
            )
            self._advance_after_reveal = "next"
            self._follow_up_after_reveal = ""
            self._cancel_reveal_advance()
        await self.speak(
            plan.answer,
            echo_reference=False,
            repeatable=True,
            reveal=True,
            record=False,
        )
        return True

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
        # Arm the watchdog before any DB work. Preparing the question commits
        # to Turso, and a slow round trip must not leave the session with no
        # spoken first turn and no fallback.
        self._ready_task = asyncio.create_task(self._start_after_client_ready())
        await self.send_ready()
        # Show the first question immediately so the screen is never blank, but
        # do not speak it until the browser has unlocked playback and resolved
        # the mic prompt. Speaking into a suspended audio context loses the
        # opening words, which is exactly what the first live test heard.
        await self.ask_current(speak=False)

    async def on_client_ready(self) -> None:
        """The browser is listening and its audio context is running."""
        if self._asked_first or self.session.status != "active" or self.finished:
            return
        ready = getattr(self, "_question_ready", None)
        if ready is not None:
            await ready.wait()
        if self._asked_first or self.session.status != "active" or self.finished:
            return
        self._asked_first = True
        current = self._current()
        if not current:
            await self.finalize()
            return
        question, _progress = current
        if self.on_question_start:
            self.on_question_start(question.id, question.number)
        await self.speak_question_prompt(question)

    async def speak_question_prompt(self, question: Question) -> None:
        """Speak the prompt in the same sentence parts the compiler stores."""
        prompt = question_text(question, self.session.language)
        parts = _pause_parts(prompt)
        await self.speak(
            prompt,
            parts=parts if len(parts) > 1 else None,
            pause_s=0.45 if len(parts) > 1 else 0.0,
        )

    async def _start_after_client_ready(self, delay: float = 15.0) -> None:
        """A watchdog for an old client that never sends the ready frame."""
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        if self._asked_first:
            return
        logger.info("Client did not send ready; speaking the first question anyway.")
        await self.on_client_ready()

    async def shutdown(self) -> None:
        """Stop every background task before the router closes the DB session."""
        self.finished = True
        names = (
            "_ready_task",
            "_prefetch_task",
            "_playback_task",
            "_reveal_task",
            "_idle_timer",
            "_readback_cap_task",
            "_pending_timer",
            "_nudge_task",
            "_coach_task",
        )
        tasks = [getattr(self, name, None) for name in names]
        for task in tasks:
            if task is not None and not task.done():
                task.cancel()
        for task in tasks:
            if task is None:
                continue
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001 - shutdown must finish
                logger.debug("Tutor background task failed during shutdown", exc_info=True)


    def _prefetch_answer(self, question: Question) -> None:
        """Warm the full answer's clip while the child is still answering."""
        prefetch = self.prefetch
        if prefetch is None:
            return
        answer = model_answer(question)
        if not answer:
            return
        if self._prefetch_task is not None and not self._prefetch_task.done():
            self._prefetch_task.cancel()
        self._prefetch_task = asyncio.create_task(
            self._prefetch_safely(prefetch, answer)
        )

    async def _prefetch_safely(
        self, prefetch: Callable[[str], Awaitable[None]], text: str
    ) -> None:
        try:
            await prefetch(text)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - a warm cache is never required
            logger.debug("Answer prefetch failed", exc_info=True)

    async def _answer_marks(self, answer: str) -> dict:
        """The reveal envelope for the answer, already warmed by prefetch."""
        clip_for = getattr(self, "clip_for", None)
        if clip_for is None or not answer:
            return {}
        try:
            clip = await clip_for(answer)
        except Exception:  # noqa: BLE001 - the client can fall back to PCM
            logger.debug("Answer clip lookup failed for the reveal", exc_info=True)
            return {}
        if clip is None:
            return {}
        marks = clip.words
        return {
            "marks": marks.as_dict(),
            "duration_ms": marks.duration_ms,
            "text_sha256": marks.text_sha256,
            "marks_source": marks.source,
        }

    async def ask_current(self, intro: str = "", *, speak: bool = True) -> None:
        current = self._current()
        if not current:
            self._question_ready.set()
            await self.finalize()
            return
        question, progress = current
        self._reset_pause_nudge(question.id)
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
        self._question_ready.set()
        # The answer text is known now. Put its audio in the session cache so
        # the reveal is a hit, not a storage round trip in front of the child.
        self._prefetch_answer(question)
        if not speak:
            return
        prompt = question_text(question, self.session.language)
        intro = intro.strip()
        if intro:
            text = f"{intro} {prompt}"
        else:
            text = prompt
        if self.on_question_start:
            # A new question gets its own recording segment. The callback is
            # synchronous: it seals the previous segment and starts a new one.
            self.on_question_start(question.id, question.number)
        if intro:
            # A greeting or a "let's move on" beat needs air before the
            # question. Keep one assistant bubble, but separate speech frames.
            await self.speak(
                text,
                parts=[intro, *_pause_parts(prompt)],
                pause_s=0.45,
            )
        else:
            await self.speak_question_prompt(question)


    # -- duplex audio -----------------------------------------------------

    def _echo_window_open(self) -> bool:
        grace = max(0, get_settings().echo_guard_ms) / 1000.0
        return self._assistant_speaking or (
            time.monotonic() - self._assistant_stopped_at
        ) < grace

    def _is_echo(self, text: str) -> bool:
        """True when the transcript is the tutor's own voice coming back.

        Only a verbatim, contiguous run counts: recitation answers reuse the
        question's vocabulary, so token overlap would swallow real answers.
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

    def _belongs_to_graded_turn(self) -> bool:
        """True when the current speech began before the last grade.

        A late polished final for the graded turn must not join the next one.
        """
        if not self._vad_started_at or not self._graded_turn_at:
            return False
        return self._vad_started_at < self._graded_turn_at

    def _barge_in_is_live(self) -> bool:
        """True when the child started speaking while (or after) Tara did.

        A final that arrives after the child finished is a transcript of an
        earlier turn. It must never interrupt the reply that started later:
        that is how a stale "photosynthesis." cut off a fresh sentence.
        """
        if not self._vad_started_at or not self._assistant_started_at:
            return False
        return self._vad_started_at >= self._assistant_started_at - 0.15

    def _short_barge(self, text: str) -> bool:
        """A one-word interruption that is worth acting on immediately."""
        words = normalize(text).split()
        if len(words) != 1 or words[0] not in _BARGE_WORDS:
            return False
        # If Tara is saying the same word, this is more likely her own audio
        # returning through the speakers than the child interrupting.
        return words[0] not in normalize(self._echo_reference or "").split()

    async def _maybe_barge_in(self, text: str, min_words: int = 1) -> bool:
        """Cut Senpai off once the child's words are actually transcribed."""
        if not self._assistant_speaking or not text.strip() or self._is_echo(text):
            return False
        # A one-word interim is usually speaker bleed or a cough. Wait for a
        # second word so the tutor is not cut off by his own first syllable,
        # unless the word is an explicit interruption ("wait", "stop", "no").
        if len(text.split()) < min_words and not self._short_barge(text):
            return False
        if not self._barge_in_is_live():
            logger.info("Ignored late transcript during playout: %r", text[:60])
            return False
        waited = max(0.0, time.monotonic() - self._vad_started_at)
        logger.info("Barge-in after %.2fs: %r", waited, text[:60])
        self._cancel_playback_end()
        self._speech_epoch += 1
        self._assistant_speaking = False
        self._assistant_stopped_at = time.monotonic()
        await self.send({"type": "speech.start"})
        await self.push_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        return True

    # -- pause nudge ------------------------------------------------------

    def _reset_pause_nudge(self, question_id: str | None) -> None:
        self._cancel_pause_nudge()
        self._coach_question_id = question_id
        self._last_coach_line = ""
        self._last_coach_at = 0.0
        self._nudge_key = None
        self._nudge_at = 0.0
        self._nudge_count = 0
        self._said_lines.clear()
        # Question boundary. Turn text and the duplicate guard belong to the
        # question that just closed; carrying them into the next one made the
        # repetition check compare a fresh answer with the previous question.
        self._last_student_text = ""
        self._graded_turn_text = ""
        self._graded_turn_at = 0.0

    async def _check_comparison_pause(self, question: Question, heard: str) -> None:
        """Correct a wrongly stated comparison point, or say nothing.

        The child may take either side first and may interleave the points. A
        point they have not reached yet is not an error, so this never falls
        back to the deterministic missing-point nudge. A slow or failed check
        is silent; the final turn still grades and asks for what is missing.
        """
        started = time.monotonic()
        # Throttle from the start of the call, not from the spoken line. A
        # second pause body must not start its own model call while this one is
        # still in flight.
        self._last_coach_at = started
        ledger = getattr(self, "ledger", None)
        if ledger is not None:
            ledger.count_llm()
        correction = await check_comparison_mistake(
            question,
            heard,
            language=self.session.language,
            timeout_s=min(
                0.9,
                getattr(get_settings(), "semantic_grader_timeout_s", 1.2),
            ),
        )
        now = time.monotonic()
        if correction is None:
            return
        if self.finished or self.session.status != "active":
            return
        if self._vad_speaking or self._assistant_speaking or self.lock.locked():
            return
        line = correction.say
        if normalize(line) in self._said_lines:
            return
        if self._last_coach_line and normalize(line) == normalize(
            self._last_coach_line
        ):
            return
        pause_ms = max(0, int((now - self._last_interim_at) * 1000))
        self._last_coach_line = line
        self._pause_nudge_at = now
        # The correction answers this pause, so the delayed Deepgram commit
        # must not also grade it as the child's turn.
        self._cancel_pending_timer()
        await self._run_db(lambda: self._record_pause_nudge(question, line, pause_ms))
        if (
            self.finished
            or self.session.status != "active"
            or self._vad_speaking
            or self._assistant_speaking
            or self.lock.locked()
        ):
            logger.info("Skipped comparison correction: speech resumed or session closed.")
            return
        logger.info(
            "comparison correction question=%s point=%r say=%r",
            question.id,
            correction.point,
            line,
        )
        await self.speak(line, echo_reference=False, pause_s=0.3)

    async def _run_pause_nudge_body(self, partial: str) -> bool:
        """Handle a mid-answer pause; return True when the caller must wait.

        Recall uses the deterministic ladder. A comparison stays quiet unless
        a point was just stated wrongly, because either side may come first.
        """
        if (
            self.finished
            or self.session.status != "active"
            or self._assistant_speaking
            or self._vad_speaking
        ):
            return False
        current = self._current()
        if not current:
            return False
        question, progress = current
        if self._coach_question_id != question.id:
            self._reset_pause_nudge(question.id)

        heard = merge_transcript(self._pending_stt, self._last_interim or partial)
        landed = list(progress.landed_labels or [])
        for label in matched_labels(question.recall_chunks, heard):
            if label not in landed:
                landed.append(label)
        missing = [label for label in chunk_labels(question) if label not in landed]
        if not missing:
            # Every point is already said. Let the final turn close it; asking
            # for a retell over a pause is a nag.
            return False
        # A comparison gets the comparison coach: it is the only model call on
        # this pause, and it decides whether a point was stated *wrongly*. A
        # comparison point that has not been said yet is not a mistake, so the
        # deterministic missing-point nudge must never run. Either way the
        # answer stays open, so the same fragment is not graded as a turn.
        if is_comparison_question(question):
            await self._check_comparison_pause(question, heard)
            return True
        # Only a fragment on the answer's track gets the overlap. A complete
        # answer (the continuation is empty) or an off-track one is graded;
        # that is where the verdict and the next point belong. This is the
        # plan's single rule: continuation and not complete -> nudge, else
        # grade.
        span = continuation_span(question, heard, language=self.session.language)
        if span is None:
            return False
        line = span.text
        if count_words(heard) < get_settings().pause_nudge_min_words:
            # A breath or a single word is not a stall; grade it normally so
            # the too-short path gives the child the point's own words.
            return False
        if time.monotonic() - self._last_coach_at < get_settings().pause_nudge_cooldown_s:
            return False
        # The span, not just the point, identifies the stall. A child who
        # stalls twice at the same word hears the same continuation once more;
        # a third deadline on it is graded instead of nagged.
        first_key = (missing[0], len(landed), span.start)
        now = time.monotonic()
        count = getattr(self, "_nudge_count", 0)
        if self._nudge_key == first_key and now - self._nudge_at < 20:
            if count >= 2:
                return False
        else:
            count = 0
        if self._vad_speaking or self._assistant_speaking or self.lock.locked():
            return False

        pause_ms = max(0, int((time.monotonic() - self._last_interim_at) * 1000))
        self._nudge_key = first_key
        self._nudge_at = time.monotonic()
        self._nudge_count = count + 1
        delay = max(
            0.0,
            float(getattr(get_settings(), "pause_nudge_delay_s", 0.0) or 0.0),
        )
        self._cancel_pause_nudge()
        if delay <= 0:
            await self._speak_pause_nudge(question, span, line, pause_ms, heard)
        else:
            self._nudge_task = asyncio.create_task(
                self._speak_pause_nudge_after(
                    delay, question, span, line, pause_ms, heard
                )
            )
        return True

    async def _speak_pause_nudge_after(
        self,
        delay: float,
        question: Question,
        span: ContinuationSpan | None,
        line: str,
        pause_ms: int,
        heard: str,
    ) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        self._nudge_task = None
        await self._speak_pause_nudge(question, span, line, pause_ms, heard)

    async def _speak_pause_nudge(
        self,
        question: Question,
        span: ContinuationSpan | None,
        line: str,
        pause_ms: int,
        heard: str,
    ) -> None:
        if (
            self.finished
            or self.session.status != "active"
            or self._vad_speaking
            or self._assistant_speaking
            or self.lock.locked()
        ):
            logger.info("Skipped pause nudge: speech resumed.")
            return
        current = merge_transcript(self._pending_stt, self._last_interim)
        if current.strip() and normalize(current) != normalize(heard):
            logger.info("Skipped pause nudge: the child added words.")
            return
        self._last_coach_at = time.monotonic()
        self._last_coach_line = line
        self._pause_nudge_at = time.monotonic()
        await self._run_db(lambda: self._record_pause_nudge(question, line, pause_ms))
        if self._vad_speaking or self._assistant_speaking or self.lock.locked():
            # The child resumed, or a reply started, during the DB round trip.
            # Do not talk over them; let the grade path take the turn.
            logger.info("Skipped pause nudge: speech resumed.")
            return
        logger.info(
            "pause nudge question=%s pause=%dms say=%r",
            question.id,
            pause_ms,
            line,
        )
        # A warm, aligned answer clip makes the overlap a byte slice: no
        # provider call and no storage read inside the child's pause. Any
        # doubt (no clip, envelope marks, a token mismatch) falls back to
        # live speech.
        played = False
        if span is not None:
            played = await self._play_continuation_span(question, span, line)
        if not played:
            await self.speak(
                line,
                echo_reference=False,
                pause_s=0.3,
                repeatable=self._nudge_count >= 2,
            )

    def _cancel_pause_nudge(self) -> None:
        task = getattr(self, "_nudge_task", None)
        if task and not task.done():
            task.cancel()
        self._nudge_task = None

    async def _play_continuation_span(
        self, question: Question, span: ContinuationSpan, line: str
    ) -> bool:
        """Play the preloaded answer slice for a continuation, if it is safe."""
        return await play_continuation_span(self, question, span, line)

    async def handle_student_text(self, text: str, source: str = "sarvam") -> None:
        if self.session.status != "active" or self.finished:
            return
        text = (text or "").strip()
        if not text:
            return
        if self._readback_mode:
            if is_stop_request(text):
                # "Stop" is a session command even while the answer is on
                # screen. It must not be filed as a failed read-back.
                self._cancel_readback_cap()
                self._readback_mode = False
                self._readback_text = ""
                self._readback_target = ""
                self._awaiting_echo = False
                await self.send(
                    {"type": "transcript.final", "text": text, "source": source}
                )
                await self.speak(
                    copy_for(self.session.language).get(
                        "stop", "Okay. Let's stop here."
                    ),
                    echo_reference=False,
                )
                await self.finalize()
                return
            if is_next_request(text):
                await self._skip_readback(text)
                return
            if self._assistant_speaking:
                # The child repeats the model answer aloud. While Tara is still
                # audible the mic is mostly hearing *her*, and accepting that as
                # the read-along marked whole questions complete without the
                # child saying anything.
                logger.debug("Ignored readback text while Senpai is speaking.")
                return
            # The child is reading the model answer back. Deepgram commits a
            # segment at each pause, so append instead of replacing; otherwise
            # only the last clause survives and every earlier word is marked
            # missed. Do not grade or advance until the client says it is done.
            self._readback_text = merge_transcript(self._readback_text, text)
            self._arm_readback_cap()
            logger.debug(
                "Readback heard (%s): %r", source, self._readback_text[-160:]
            )
            await self.send(
                {"type": "readback.result", "text": self._readback_text}
            )
            return
        if self._is_echo(text):
            logger.info("Dropped echo turn (%s): %r", source, text[:60])
            return
        if not normalize(text):
            # A "." or "..." final is not a turn. Grading it burned an attempt.
            return
        if is_stop_request(text):
            # The child asked to leave. "Can we stop?" used to be filed as a
            # too-short answer and the tutor kept prompting, which reads as
            # being ignored. Close the session instead. Checked after the echo
            # guard so Tara's own "let's stop here" line cannot end the lesson.
            await self.send(
                {"type": "transcript.final", "text": text, "source": source}
            )
            await self.speak(
                copy_for(self.session.language).get("stop", "Okay. Let's stop here."),
                echo_reference=False,
            )
            await self.finalize()
            return
        normalized = normalize(text)
        if source not in {"typed", "browser"}:
            # Deepgram emits a cheap final and then the polished final for the
            # same utterance. Grading both double-counts the turn, and the
            # second grade interrupts the reply the first one produced.
            if (
                normalized
                and time.monotonic() - self._graded_turn_at < 8.0
                and same_turn_text(text, self._graded_turn_text)
            ):
                logger.info("Dropped duplicate turn: %r", text[:60])
                # Drop the leftover too. A polished final that lands after the
                # interim was graded must not merge into the next answer.
                self._pending_stt = ""
                self._last_interim = ""
                return
            self._graded_turn_text = normalized
            self._graded_turn_at = time.monotonic()
        # Anything that reaches the grader invalidates a confirmation that was
        # armed for an earlier fragment of this turn.
        self._grade_epoch += 1
        started_at = time.monotonic()
        self._cancel_idle()

        async with self.lock:
            current = self._current()
            if not current:
                await self.finalize()
                return
            question, progress = current
            if (
                progress.stage == "followup"
                and source not in {"typed", "browser"}
                and self._last_student_text
                and same_turn_text(text, self._last_student_text)
            ):
                # A polished duplicate of the main answer often lands just as
                # the follow-up is asked. It is not an answer to the follow-up;
                # grading it closed the extra question without the child saying
                # anything.
                logger.info("Dropped duplicate main answer during the follow-up.")
                return
            grade_started = time.monotonic()
            result, progress_payload = await self._run_db(
                lambda: self._apply_student_turn(
                    question,
                    progress,
                    text,
                    source,
                )
            )
            logger.info(
                "Turn graded in %.0fms (grade=%.0fms source=%s)",
                (time.monotonic() - started_at) * 1000,
                (time.monotonic() - grade_started) * 1000,
                source,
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
            # Repeating a near miss must still get a correction. The first
            # correction may be the point's words already, so the repeat is
            # intentional rather than a loop.
            repeat_attempt = (
                (result.meta.get("correction_tries") or {}).get(
                    result.pending_label or "", 0
                )
                >= 2
            )
            if await self._deliver_completion(question, progress, result):
                # The next question is scheduled by the reveal clip, or by the
                # child's repeat. Do not also speak the short verdict line.
                return

            same_as_last = (
                normalize(result.assistant_text) in self._said_lines
                and not repeat_attempt
            )
            if same_as_last:
                logger.info("Skipped repeated line: %r", result.assistant_text[:60])
            elif result.assistant_text:
                if result.stage == "followup" and result.meta.get("follow_up"):
                    # Speak two compiled clips instead of one uncached
                    # concatenation: the verdict and the follow-up intro.
                    copy = copy_for(self.session.language)
                    intro = copy["followup_intro"].format(
                        follow_up=result.meta["follow_up"]
                    )
                    await self.speak(
                        result.assistant_text,
                        echo_reference=False,
                        pause_s=0.35,
                        parts=[copy["complete"], intro],
                        repeatable=repeat_attempt,
                    )
                else:
                    # A graded continuation is the same span the pause nudge
                    # already slices from the stored answer. Play the slice
                    # here too instead of synthesizing the line again.
                    span = continuation_span(
                        question, text, language=self.session.language
                    )
                    played = False
                    if span is not None and normalize(span.text) == normalize(
                        result.assistant_text
                    ):
                        played = await self._play_continuation_span(
                            question, span, result.assistant_text
                        )
                    if not played:
                        await self.speak(
                            result.assistant_text,
                            echo_reference=False,
                            pause_s=0.3,
                            repeatable=repeat_attempt,
                        )

            if result.complete or result.advance:
                # Every point landed (or the correction budget is spent). Close
                # and move on; there is no whole-answer retell in this flow.
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=result.complete
                    )
                )
                await self._advance("", advanced=True)


    async def _advance(self, intro: str, *, advanced: bool = False) -> None:
        self._cancel_idle()
        self._cancel_pending_timer()
        self._cancel_pause_nudge()
        self._advance_after_reveal = None
        self._follow_up_after_reveal = ""
        self._cancel_reveal_advance()
        # A turn that ends the question must not leave its words in the buffers:
        # they would be merged into the first answer of the next question.
        self._pending_stt = ""
        self._last_interim = ""
        self._pending_speech_final = False
        if not advanced:
            await self._run_db(self._advance_index)
        if self.index < len(self.questions):
            await self.ask_current(intro=intro)
        else:
            await self.finalize()

    def on_assistant_started(self) -> None:
        """Senpai started speaking: the child is listening, not stalling."""
        if self.finished:
            return
        self._assistant_speaking = True
        self._assistant_started_at = time.monotonic()
        self._cancel_playback_end()
        self._cancel_idle()
        notify = getattr(self, "on_speaking_changed", None)
        if notify:
            notify(True)

    def on_assistant_finished(self, duration_s: float = 0.0, lead_s: float = 0.0) -> None:
        """TTS stopped *generating*; the browser is still playing the clip.

        The mic is open the whole time, so `_assistant_speaking` must stay true
        until playback actually ends. Otherwise the last words of the clip are
        transcribed and graded as the child's answer. A normal line streams
        from its first chunk, so ``lead_s`` of it has already played; the
        reveal is buffered by the client and starts only now.
        """
        if self.finished:
            return
        clip = max(0.0, float(duration_s or 0.0))
        now = time.monotonic()
        if self._advance_after_reveal:
            playback_s = clip
        else:
            playback_s = max(0.0, clip - max(0.0, float(lead_s or 0.0)))
        self._playback_ends_at = max(now, self._playback_ends_at) + playback_s
        self._last_spoken_at = self._playback_ends_at
        self._assistant_speaking = True
        self._schedule_playback_end(self._playback_ends_at - now)
        if self._advance_after_reveal:
            # The next question waits for the answer clip, not for the idle
            # coach. The exact clip length is better than the fallback estimate.
            self._schedule_reveal_advance(clip)
        elif self._readback_mode:
            # The read-along starts when the clip ends. Start the cap clock
            # then, not while the child is still listening to the model.
            self._arm_readback_cap(
                self._playback_ends_at - time.monotonic() + self._readback_cap_s
            )
        else:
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
        notify = getattr(self, "on_speaking_changed", None)
        if notify:
            notify(False)
        # A nudge spoken over a pause must not eat the turn it answered. If the
        # child's final already arrived, grade it once Tara is quiet. Start
        # from the child's speech end, not from Tara's playback end, or every
        # nudge adds another full window.
        if self._pending_stt and not self._vad_speaking:
            if self._pending_speech_final:
                await self._commit_pending_stt()
            else:
                self._reset_pending_timer(started_at=self._last_speech_end_at)

    def _cancel_reveal_advance(self) -> None:
        if self._reveal_task:
            self._reveal_task.cancel()
            self._reveal_task = None

    def _schedule_reveal_advance(self, clip_s: float) -> None:
        """Wait for the answer clip, then ask the next question."""
        self._cancel_reveal_advance()
        self._reveal_task = asyncio.create_task(
            self._advance_after_reveal_delay(max(0.25, clip_s) + 0.25)
        )

    async def _advance_after_reveal_delay(self, delay: float) -> None:
        try:
            await asyncio.sleep(max(0.0, delay))
        except asyncio.CancelledError:
            return
        self._reveal_task = None
        action = self._advance_after_reveal
        follow_up = self._follow_up_after_reveal
        self._advance_after_reveal = None
        self._follow_up_after_reveal = ""
        if not action or self.finished or self.session.status != "active":
            return
        if self._vad_speaking or self._assistant_speaking:
            # Someone is talking (the child barged in, or the follow-up is
            # still playing). Do not start the next prompt over them; keep the
            # intent and check again shortly.
            self._advance_after_reveal = action
            self._follow_up_after_reveal = follow_up
            self._reveal_task = asyncio.create_task(
                self._advance_after_reveal_delay(0.8)
            )
            return
        await self.send({"type": "answer.reveal.end"})
        # Give the client its exit beat: the answer words fade and the mic
        # travels back before the next prompt arrives.
        await asyncio.sleep(0.28)
        if action == "followup":
            if follow_up:
                await self.speak(follow_up, echo_reference=True)
            return
        await self._advance("", advanced=True)

    def on_assistant_interrupted(self) -> None:
        """Playback was cut short: the child is talking now."""
        self._cancel_playback_end()
        self._speech_epoch += 1
        self._assistant_speaking = False
        self._assistant_stopped_at = time.monotonic()
        self._playback_ends_at = time.monotonic()
        self._last_spoken_at = self._playback_ends_at
        notify = getattr(self, "on_speaking_changed", None)
        if notify:
            notify(False)
        if self._advance_after_reveal:
            # The question is already closed. Do not leave the child looking at
            # a stopped reveal; move on a beat after the interruption.
            self._cancel_reveal_advance()
            self._reveal_task = asyncio.create_task(
                self._advance_after_reveal_delay(0.4)
            )
            return
        if self._readback_mode:
            # The child cut the model short, probably to repeat it. Start the
            # bounded window now; an interrupted read-along has no other timer.
            self._arm_readback_cap()
            return
        self._arm_idle(self.idle_coach_s)

    def _arm_idle(self, delay: float | None = None) -> None:
        self._cancel_idle()
        if (
            self.idle_coach_s <= 0
            or self.finished
            or self.session.status != "active"
            or self._advance_after_reveal
            or self._readback_mode
        ):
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
        if self.finished or self._advance_after_reveal or self._readback_mode:
            return
        if (
            self._vad_speaking
            or self._assistant_speaking
            or self._pending_stt.strip()
            or (self._pending_timer and not self._pending_timer.done())
        ):
            # A pause is transient. Returning here without re-arming once left
            # the child in silence for the rest of the question.
            self._arm_idle(2.0)
            return
        await self._coach_on_silence()


    def _arm_readback_cap(self, delay: float | None = None) -> None:
        """Give the child a bounded window to repeat the model answer."""
        self._cancel_readback_cap()
        cap_s = float(getattr(self, "_readback_cap_s", 20.0))
        self._readback_cap_task = asyncio.create_task(
            self._readback_cap_after(cap_s if delay is None else max(0.5, float(delay)))
        )

    def _cancel_readback_cap(self) -> None:
        task = getattr(self, "_readback_cap_task", None)
        if task:
            task.cancel()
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
            question, progress = current
            self._readback_mode = False
            self._readback_text = ""
            self._readback_target = ""
            self._awaiting_echo = False
            self._turn("system", "Read-back cap reached.")
            await self.speak(
                needs_practice_message(self.session.language),
                echo_reference=False,
            )
            await self._run_db(
                lambda: self._close_and_advance(
                    question, progress, complete=False
                )
            )
        await self._advance("", advanced=True)

    async def _start_readback(self, question: Question, progress: QuestionProgress) -> bool:
        """Model the whole answer and wait for the child to read it back.

        Returns False when the question has no written answer to model, so the
        caller can fall back to the ordinary coaching line.
        """
        answer = str(getattr(question, "expected_answer", "") or "").strip()
        if not answer:
            # Uploaded chapters sometimes have no written answer. The key
            # points are still a usable read-along target, and a child who says
            # "I don't know" must not be left without the model.
            answer = " ".join(spoken_points(question)).strip()
        if not answer:
            return False
        self._readback_mode = True
        self._readback_text = ""
        self._readback_target = answer
        self._awaiting_echo = True
        # A delayed duplicate of the turn that triggered this readback must not
        # be mistaken for the child reading.
        self._graded_turn_text = ""
        self._graded_turn_at = 0.0
        reveal = {
            "type": "answer.reveal",
            "question_id": question.id,
            "answer": answer,
            "points": display_points(question),
            "mode": "say",
        }
        reveal.update(await self._answer_marks(answer))
        await self.send(reveal)
        # The answer is the read-along target. It is not the echo guard; the
        # child is supposed to repeat it, so that guard must stay out of the way.
        await self.speak(answer, echo_reference=False)
        self._echo_reference = ""
        return True

    async def handle_readback_done(self, text: str) -> None:
        """Close a read-along question and move on.

        The client owns when the read-along is finished (the child taps Next),
        so the STT pipeline never grades this text on its own.
        """
        if not self._readback_mode:
            # A duplicate or queued `readback` message can arrive after the
            # mode closed. Grading it would file the model answer as the
            # child's answer to whatever question is current.
            logger.info("Ignored readback message outside read-along mode.")
            return
        self._cancel_readback_cap()
        # The server has the whole read-along even when the client's last
        # partial was only the final clause; prefer the fuller transcript.
        text = merge_transcript(self._readback_text, text).strip()
        if not text:
            self._readback_mode = False
            self._readback_text = ""
            self._readback_target = ""
            self._awaiting_echo = False
            return
        self._readback_mode = False
        self._readback_text = ""
        target = self._readback_target
        self._readback_target = ""
        self._awaiting_echo = False
        async with self.lock:
            current = self._current()
            if not current:
                return
            question, progress = current
            settlement = settle_readback(question, progress, text, target)
            progress.landed_labels = settlement.landed
            progress.missing_labels = settlement.missing
            progress.complete = settlement.complete
            self._turn("student", text)
            for label in settlement.newly_landed:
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
            progress_payload = progress_out(progress, question).model_dump(mode="json")
            closed_index = self.index
            await self._run_db(
                lambda: self._close_and_advance(
                    question, progress, complete=settlement.complete
                )
            )
        await self.send({"type": "transcript.final", "text": text, "source": "readback"})
        await self.send(
            {
                "type": "progress",
                "progress": progress_payload,
                "index": closed_index,
                "total": len(self.questions),
            }
        )
        if not settlement.complete:
            await self.speak(
                needs_practice_message(self.session.language),
                echo_reference=False,
            )
        await self._advance("", advanced=True)

    async def _skip_readback(self, text: str) -> None:
        """The child asked for the next question during a read-along.

        Stop the model answer, close the current question without credit, and
        move on. The model answer remains in the transcript; the child chose
        not to repeat it.
        """
        logger.info("Skipped readback on request: %r", text[:80])
        self._cancel_readback_cap()
        self._readback_mode = False
        self._readback_text = ""
        self._readback_target = ""
        self._awaiting_echo = False
        self._turn("student", text)
        await self.push_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        async with self.lock:
            current = self._current()
            if not current:
                return
            question, progress = current
            await self._run_db(
                lambda: self._close_and_advance(
                    question, progress, complete=False
                )
            )
        await self._advance("", advanced=True)



    async def _coach_on_silence(self) -> None:
        try:
            await self._coach_on_silence_body()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Idle coach failed")

    async def _coach_on_silence_body(self) -> None:
        """The child has not spoken. Offer the next rung instead of waiting."""
        if self._readback_mode:
            return
        async with self.lock:
            current = self._current()
            if not current:
                return
            question, progress = current
            landed = list(progress.landed_labels or [])
            missing = [label for label in chunk_labels(question) if label not in landed]
            if not missing:
                return
            # The model has already been offered. After that, do not sit in
            # dead air: record the gap and move on without credit
            # (complete=False).
            if self.coach_step(question.id) > nudge_budget(missing):
                if not silence_may_advance(progress.attempts):
                    # Nothing was attempted, so there is nothing to close.
                    # Hold the question open instead of walking the chapter
                    # unattended; the child may have stepped away.
                    return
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
                await self.speak(line, echo_reference=False, pause_s=0.3)
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=False
                    )
                )
                await self._advance("", advanced=True)
                return
            step = self.coach_step(question.id)
            first_key = (missing[0], len(landed))
            if (
                self._nudge_key == first_key
                and time.monotonic() - self._nudge_at < 30
            ):
                # The pause nudge already named this point in a longer line.
                # Escalate instead of saying the same ask in fewer words.
                step = max(step, 2)
            decision = decide_with_terminal(
                question,
                states=dict(getattr(progress, "chunk_states", None) or {}),
                landed=landed,
                missing=missing,
                stage=progress.stage,
                step=step,
                language=self.session.language,
                reason="silence",
                attempts=progress.attempts,
            )
            if not decision.text:
                return
            duplicate = normalize(decision.text) in self._said_lines
            if duplicate and not (decision.complete or decision.advance):
                return
            self._nudge_key = first_key
            self._nudge_at = time.monotonic()
            self._coach_steps[question.id] = decision.step
            self._last_coach_line = decision.text
            await self._run_db(lambda: self._record_coach(question, decision))
            logger.info(
                "coach q=%s step=%d reason=%s missing=%d landed=%d (silence)",
                question.id, decision.step, decision.reason, len(missing), len(landed),
            )
            if decision.advance:
                if not silence_may_advance(progress.attempts):
                    self._awaiting_echo = False
                    return
                plan = plan_completion(question,
                    states=dict(getattr(progress, "chunk_states", None) or {}),
                    correction_tries=dict(getattr(progress, "correction_tries", None) or {}),
                    missing=missing)
                if plan and await self._deliver_completion(
                    question, progress,
                    SimpleNamespace(completion=plan, complete=False),
                ):
                    return
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=False
                    )
                )
                await self._advance("", advanced=True)
                return
            if not duplicate:
                await self.speak(decision.text, echo_reference=False, pause_s=0.3)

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
                self._readback_cap_task,
                self._prefetch_task,
                self._reveal_task,
            )
            if task is not None
        ]
        for task in pending:
            task.cancel()
        self._pending_timer = None
        self._idle_timer = None
        self._coach_task = None
        self._playback_task = None
        self._readback_cap_task = None
        self._prefetch_task = None
        self._reveal_task = None
        self._advance_after_reveal = None
        self._follow_up_after_reveal = ""
        if pending:
            # Let them unwind before the Session goes away.
            await asyncio.gather(*pending, return_exceptions=True)
        await super().cleanup()

    def _transcript_advanced(self, before: str, after: str) -> bool:
        """True when new words move the child further into the answer."""
        if not str(after or "").strip():
            return False
        current = self._current()
        if not current:
            return normalize(after) != normalize(before)
        question, _ = current
        return advances_answer(
            question, before, after, language=self.session.language
        )

    def _reset_pending_timer(self, *, started_at: float | None = None) -> None:
        current = merge_transcript(self._pending_stt, self._last_interim)
        if not current:
            return
        if self._pending_timer and not self._pending_timer.done():
            if not self._transcript_advanced(self._pending_armed_text, current):
                # A duplicate final, a filler or a repeated fragment must not
                # buy another full silence window.
                return
        self._cancel_pending_timer()
        now = time.monotonic()
        if started_at is not None and started_at <= 0:
            started_at = None
        start = now if started_at is None else min(started_at, now)
        self._pending_epoch = self._grade_epoch
        self._pending_armed_at = now
        self._pending_armed_text = current
        self._pending_deadline = max(now, start + self.turn_silence_s)
        self._pending_timer = asyncio.create_task(self._flush_pending_stt())

    async def _decide_pending(self, text: str) -> None:
        """One decision at the turn deadline: nudge a pause or grade a turn.

        Both providers end the turn at the same 2.0 s pause. A mid-answer
        fragment gets the deterministic nudge and the turn stays open; a
        finished or off-track answer is graded. This is the only place the
        pause is interpreted, so a thinking pause is never graded by one
        provider and helped by the other.
        """
        self._cancel_pause_nudge()
        if await self._run_pause_nudge_body(text):
            # Keep the buffer. The child continues from here, and the next
            # deadline grades the whole turn with the prefix intact; a nudge
            # is not a reason to forget the words already said.
            self._pending_speech_final = False
            return
        try:
            await self.handle_student_text(text, source=self.stt_provider)
        except Exception:
            # Do not swallow the utterance. Put it back so the next final or
            # turn includes it; the duplicate guard prevents a double grade.
            logger.exception("Could not grade the turn; keeping it")
            self._pending_stt = text
            return
        self._pending_speech_final = False
        # A final can arrive while the grade is in flight; keep anything that
        # was appended after the snapshot instead of wiping the next clause.
        pending = self._pending_stt.strip()
        if not pending or text.strip().startswith(pending):
            self._pending_stt = ""
        self._last_interim = ""

    def _arm_confirmation_after_final(self) -> None:
        current = merge_transcript(self._pending_stt, self._last_interim)
        if not self._pending_timer or self._transcript_advanced(
            self._pending_armed_text, current
        ):
            self._reset_pending_timer()

    def _restart_pending_if_advanced(self) -> bool:
        """Restart the pause only when later words advance the answer."""
        if self._last_interim_at <= self._pending_armed_at:
            return False
        current = merge_transcript(self._pending_stt, self._last_interim)
        if not self._transcript_advanced(self._pending_armed_text, current):
            return False
        self._reset_pending_timer()
        return True

    async def _flush_pending_stt(self) -> None:
        window = self.turn_silence_s
        delay = max(0.0, self._pending_deadline - time.monotonic())
        try:
            await asyncio.sleep(delay)
            grace = float(getattr(get_settings(), "stt_final_grace_s", 0.0) or 0.0)
            if grace > 0:
                # The local deadline and Deepgram's endpointing are a near tie.
                # Always give the provider's final one short window: a
                # speech_final can itself be a truncated segment, with the tail
                # arriving just after it.
                await asyncio.sleep(grace)
        except asyncio.CancelledError:
            return
        self._pending_timer = None
        if self._grade_epoch != self._pending_epoch:
            # A final already graded this turn. Grading the leftover fragment
            # again is what re-asked a question and cut off the answer it had
            # just started.
            leftover = merge_transcript(self._pending_stt, self._last_interim)
            if not leftover.strip():
                self._pending_stt = ""
                self._last_interim = ""
                return
            if same_turn_text(leftover, self._graded_turn_text):
                logger.info(
                    "Skipped stale confirmation duplicate: %r", leftover[:60]
                )
                self._pending_stt = ""
                self._last_interim = ""
                return
            # New words said after the grade: they belong to the next turn.
            logger.info("Confirmation restarted for words after the last grade.")
            self._reset_pending_timer()
            return
        if self._vad_speaking:
            # A late VAD stop or a stuck timer must not grade a child who is
            # still talking. Re-arm from the current pause.
            logger.info("Turn backstop held: the child is still speaking.")
            self._reset_pending_timer()
            return
        if self._restart_pending_if_advanced():
            return
        # The provider's own final for the last segment can land after this
        # window. The live partial is the only record of those words.
        text = merge_transcript(self._pending_stt, self._last_interim)
        if not text or self.finished or self.session.status != "active":
            self._pending_stt = ""
            self._last_interim = ""
            return
        if self._assistant_speaking:
            # Senpai is speaking, so this is not the end of the child's turn.
            # Re-arm instead of returning: leaving no timer stranded the answer
            # until the child spoke again (or forever, after a barge-in).
            self._reset_pending_timer()
            return
        logger.info(
            "Turn backstop after %.1fs (%d chars).", window, len(text)
        )
        await self._decide_pending(text)

    async def _commit_pending_stt(self) -> None:
        self._cancel_pending_timer()
        text = merge_transcript(self._pending_stt, self._last_interim)
        if not text.strip():
            self._pending_stt = ""
            self._last_interim = ""
            self._pending_speech_final = False
            return
        # Decide on the snapshot without clearing it first: a nudge keeps the
        # words for the eventual grade, and a grade clears them below.
        await self._decide_pending(text)

    def _finalize_state(self) -> dict:
        """Close the session and build the summary payload. Runs in a thread."""
        # If the child ended the session mid read-along, keep what Deepgram
        # heard. It never reached handle_readback_done, so it is not recorded
        # yet, and the teacher's transcript should still show it.
        if self._readback_text.strip():
            self._turn("student", self._readback_text.strip())
        self._flush_pending(commit=False)
        if self.ledger is not None:
            # The summary is the client's close signal. Record the measured
            # cost before sending it, so a socket close cannot race the write.
            self.session.cost = self.ledger.snapshot(get_settings(), self.stt_provider)
        completion = finalize_lesson(self.db, self.session)
        if completion.finalized:
            self._turn("system", "Session complete.", kind="summary")
            self.db.commit()
        return {
            "type": "summary",
            "session_id": self.session.id,
            "summary": completion.summary,
            "xp_earned": completion.xp_earned,
            "state": session_state(self.db, self.session).model_dump(mode="json"),
        }

    async def finalize(self) -> None:
        self._cancel_pending_timer()
        self._cancel_pause_nudge()
        self._cancel_idle()
        self._cancel_playback_end()
        self._cancel_reveal_advance()
        self._advance_after_reveal = None
        self._follow_up_after_reveal = ""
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

            if self._readback_mode:
                # Read-along audio is deliberately exempt from the echo and
                # barge-in guards: the child is supposed to repeat the answer.
                await self.handle_student_text(
                    text, source=frame.user_id if frame.user_id in {"typed", "browser"} else self.stt_provider
                )
                return

            if frame.user_id not in {"typed", "browser"}:
                if self._is_echo(text):
                    self._pending_stt = ""
                    self._last_interim = ""
                    logger.info("Dropped echo final: %r", text[:60])
                    return
                await self._maybe_barge_in(text, min_words=2)
                if self._assistant_speaking and self._vad_was_echo:
                    # Tara is still audible and this segment started as her
                    # echo. A real barge-in clears _assistant_speaking above.
                    logger.info("Dropped Tara's own audio from the turn: %r", text[:60])
                    return
                if self._assistant_speaking and not self._vad_speaking:
                    # Tara is replying and the child is quiet: this is a late
                    # segment for the turn already graded. Keeping it glued
                    # this answer onto the next one.
                    logger.info("Ignored late final during playout: %r", text[:60])
                    return
                if self._belongs_to_graded_turn():
                    # Same rule, but it also covers the gap before Tara starts.
                    logger.info("Ignored final from the graded turn: %r", text[:60])
                    self._pending_stt = ""
                    self._last_interim = ""
                    return

            # A provider final is a segment, not always the end of the turn:
            # Deepgram emits one at natural phrase boundaries, and Sarvam emits
            # one when its endpointing fires. Accumulate segments and let the
            # single deadline decide, otherwise a comma-length pause truncates
            # the answer.
            if frame.user_id not in {"typed", "browser"}:
                result = frame.result
                speech_final = bool(getattr(result, "speech_final", False)) if result else False
                from_finalize = bool(getattr(result, "from_finalize", False)) if result else False
                # Sarvam has no speech_final flag: its final already means the
                # provider heard 2.0 s of silence, so it is the turn deadline.
                is_final = speech_final or from_finalize or self.stt_provider != "deepgram"
                if is_final:
                    # The turn is complete by the provider's own clock. If the
                    # VAD still hears the child, hold this and commit at the
                    # VAD stop instead of waiting a second full window.
                    self._pending_speech_final = True
                logger.debug(
                    "Provider final (speech_final=%s from_finalize=%s): %r",
                    speech_final,
                    from_finalize,
                    text,
                )
                self._pending_stt = append_segment(self._pending_stt, text)
                # The interim that preceded this final has been superseded;
                # keeping it made merge_transcript repeat the same clause when
                # the provider's formatting differs from its interim.
                self._last_interim = ""
                # A final only ends the turn when the local VAD agrees the
                # child is quiet. A provider endpointing can fire inside a
                # thinking pause; committing there grades half an answer.
                if is_final and not self._vad_speaking:
                    logger.debug(
                        "Committing provider turn with %d chars.",
                        len(self._pending_stt),
                    )
                    await self._commit_pending_stt()
                else:
                    if self._vad_speaking:
                        logger.debug(
                            "Holding provider final: the child is still speaking."
                        )
                    partial = (
                        merge_transcript(self._readback_text, self._pending_stt)
                        if self._readback_mode
                        else self._pending_stt
                    )
                    await self.send(
                        {
                            "type": "transcript.partial",
                            "text": partial,
                            "heard": self.live_heard(partial),
                        }
                    )
                    # A final that adds no forward words must not extend a
                    # pause; VAD start cancels the window while speaking.
                    if not self._vad_speaking:
                        self._arm_confirmation_after_final()
                return

            source = frame.user_id if frame.user_id in {"typed", "browser"} else self.stt_provider
            await self.handle_student_text(text, source=source)
            return

        if isinstance(frame, InterimTranscriptionFrame):
            self._cancel_idle()
            live = frame.text.strip()
            if not live:
                return
            if self._readback_mode:
                # Same rule for live partials: show the whole read-along so far,
                # not just the segment Deepgram happens to be revising.
                combined = merge_transcript(self._readback_text, frame.text)
                await self.send(
                    {
                        "type": "transcript.partial",
                        "text": combined,
                        "heard": self.live_heard(combined),
                    }
                )
                return
            if not live or self._is_echo(live):
                return
            self._last_interim_at = time.monotonic()
            await self._maybe_barge_in(live, min_words=2)
            if self._assistant_speaking and self._vad_was_echo:
                # Still Tara's audio. Barge-in above had its chance; do not let
                # the nudge leak into the child's answer.
                return
            if self._assistant_speaking and not self._vad_speaking:
                # A partial for the turn that was just graded. It must not be
                # merged into the next answer once Tara has started replying.
                return
            if self._belongs_to_graded_turn():
                return
            self._last_interim = live
            if self._pending_stt and not self._vad_speaking:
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
            self._vad_started_at = time.monotonic()
            self._vad_was_echo = self._assistant_speaking
            # A held provider final did not end the turn after all.
            self._pending_speech_final = False
            if not self._assistant_speaking:
                # Only real child speech cancels the pending Deepgram commit.
                # Tara's own nudge leaking into the open mic must not drop the
                # answer we already heard.
                self._cancel_pending_timer()
                self._cancel_pause_nudge()
            self._cancel_idle()
            if not self._vad_was_echo:
                await self.send({"type": "speech.start"})
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, VADUserStoppedSpeakingFrame):
            # VAD stop is the reliable turn boundary. If Deepgram already sent
            # its speech_final while the VAD was still speaking, commit that
            # now instead of charging a second full silence window. Otherwise
            # arm the backstop from the actual speech end.
            self._vad_speaking = False
            self._last_speech_end_at = time.monotonic() - max(
                0.0, float(getattr(frame, "stop_secs", 0.0) or 0.0)
            )
            self._cancel_idle()
            # Always let the one deadline finish, even when a provider final
            # was held. The deadline is anchored at speech end, so this does
            # not add a second full window; it only gives the tail a chance.
            self._reset_pending_timer(started_at=self._last_speech_end_at)
            if not (self._vad_was_echo and self._assistant_speaking):
                await self.send({"type": "speech.end"})
            self._vad_was_echo = False
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, TutorReadyFrame):
            await self.on_client_ready()
            return

        if isinstance(frame, TutorReadbackFrame):
            await self.handle_readback_done(frame.text)
            return

        if isinstance(frame, TutorRepeatFrame):
            current = self._current()
            if current:
                question, _ = current
                await self.speak_question_prompt(question)
            return

        if isinstance(frame, TutorHintFrame):
            current = self._current()
            if current:
                question, _ = current
                self._cancel_idle()
                await self.speak(
                    hint_text(question, self.session.language),
                    echo_reference=False,
                    pause_s=0.3,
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
