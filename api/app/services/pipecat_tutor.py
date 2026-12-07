from __future__ import annotations

import asyncio
import base64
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
    is_next_request,
    is_stop_request,
    needs_practice_message,
    nudge_budget,
    remaining_message,
    silence_may_advance,
)
from ..services.comparison_coach import check_comparison_mistake
from ..services.dialogue import (
    answer_matches_question,
    build_summary,
    chunk_labels,
    evaluate_answer,
    hint_text,
    is_comparison_question,
    is_question_covered,
    matched_labels,
    question_text,
    spoken_points,
)
from ..services.live_coach import LiveCoach
from ..services.object_storage import get_object_storage
from ..services.pipecat_frames import (
    TutorEndFrame,
    TutorHintFrame,
    TutorReadbackFrame,
    TutorReadyFrame,
    TutorRepeatFrame,
    TutorSilenceFrame,
)
from ..services.question_content import model_answer
from ..services.text import (
    count_words,
    merge_transcript,
    normalize,
)
from ..services.transcripts import save_session_transcript
from .speech_text import pause_parts as _pause_parts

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

# Words a child rarely ends a finished thought on. If a transcript stops here,
# the confirmation window stays long: the thought is visibly unfinished.
_TRAILING_OPEN_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "because",
    "but",
    "by",
    "for",
    "from",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "like",
    "of",
    "on",
    "or",
    "so",
    "than",
    "that",
    "the",
    "then",
    "to",
    "uh",
    "um",
    "was",
    "were",
    "which",
    "while",
    "with",
}


def transcript_looks_complete(text: str) -> bool:
    """True when a partial reads like a finished thought, not a mid-clause.

    Deepgram's interims often carry no punctuation, so this uses the only
    signal available: enough words, ending on something other than a
    conjunction, preposition or filler. It is a latency hint, never a grade.
    """
    words = normalize(text).split()
    if len(words) < 5:
        return False
    # Only the last two words matter: "for making food" is a finished thought
    # even though "for" appears inside it, while "in which plants" is not.
    return not any(word in _TRAILING_OPEN_WORDS for word in words[-2:])


def same_turn_text(candidate: str, graded: str) -> bool:
    """True when ``candidate`` is the same child turn as ``graded``.

    Deepgram emits a cheap interim final and then the polished final for one
    utterance. Grading both double-counts the turn and, worse, the second one
    can barge in on the reply the first one already produced. Punctuation and
    a filler word or two are the usual differences, so compare on normalised
    tokens with a tolerant overlap.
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
        ledger=None,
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
        # Live coaching. The model only nudges; it never grades or advances.
        self.live_coach = LiveCoach()
        # Turns and observations are held here and written in batches. One
        # commit per exchange is a Turso round trip in the audio path.
        self._pending_turns: list[dict] = []
        self._pending_obs: list[dict] = []
        self._coach_task: asyncio.Task | None = None
        self._last_coach_line = ""
        self._last_coach_at = 0.0
        self._pause_nudge_at = 0.0
        # The pause nudge and the silence ladder used to name the same missing
        # point twice in different words (a long line, then "Next: X."). This
        # key identifies one ask: the missing point plus how much has landed.
        self._nudge_key: tuple[str, int] | None = None
        self._nudge_at = 0.0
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
        payload = {"type": "assistant", "text": text, "streaming": True}
        if reveal:
            # The client buffers this clip as a whole so the word clock can be
            # computed from the finished PCM. An explicit flag is sturdier than
            # matching the text against the reveal event.
            payload["reveal"] = True
        await self.send(payload)
        # Queue the audio before the write. One Turso round trip in front of
        # every line is audible; the transcript row can land a moment later.
        segments = parts or (pause_parts(text) if pause_s > 0 else [text])
        segments = [segment for segment in segments if segment.strip()]
        epoch = self._speech_epoch
        for index, segment in enumerate(segments):
            if index and pause_s > 0:
                # The next frame is not queued yet, so this gap survives even
                # when the provider synthesizes faster than real time.
                await asyncio.sleep(pause_s)
            if epoch != self._speech_epoch:
                # The child interrupted during the gap. Queueing the rest of
                # the line now would start a fresh clip over their answer.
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
        """Show and speak the finished answer, then move on or ask for a repeat.

        A clean answer gets the full answer as a read-back and the next question
        follows the clip. A shaky or capped answer gets the same read-back, but
        stays open for one spoken repeat; the client's read-along panel already
        knows how to collect it.
        """
        plan = getattr(result, "completion", None)
        if plan is None or not plan.answer:
            return False
        mode = "say" if plan.ask_repeat else "show"
        reveal = {
            "type": "answer.reveal",
            "question_id": question.id,
            "answer": plan.answer,
            "points": spoken_points(question),
            "mode": mode,
        }
        reveal.update(await self._answer_marks(plan.answer))
        await self.send(reveal)
        # Record the model answer under the question it belongs to. In the
        # clean path the index advances before the clip is spoken, so recording
        # inside `speak()` would file it under the next question.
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
        await self.send_ready()
        # Show the first question immediately so the screen is never blank, but
        # do not speak it until the browser has unlocked playback and resolved
        # the mic prompt. Speaking into a suspended audio context loses the
        # opening words, which is exactly what the first live test heard.
        await self.ask_current(speak=False)
        asyncio.create_task(self._start_after_client_ready())

    async def on_client_ready(self) -> None:
        """The browser is listening and its audio context is running."""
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
        await self.speak(question_text(question, self.session.language))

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

    def _prepare_question(self, question: Question, progress: QuestionProgress) -> tuple[dict, dict]:
        progress.missing_labels = [
            label for label in chunk_labels(question) if label not in (progress.landed_labels or [])
        ]
        self.session.current_question_index = self.index
        self.db.commit()
        return (
            question_out(question).model_dump(mode="json"),
            progress_out(progress, question).model_dump(mode="json"),
        )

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
            # question. Keep one assistant bubble, but two speech frames.
            await self.speak(text, parts=[intro, prompt], pause_s=0.45)
        else:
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

    def _belongs_to_graded_turn(self) -> bool:
        """True when the current speech began before the last grade.

        Deepgram's polished final for a turn can arrive after that turn was
        already graded, sometimes before Tara has started her reply. Its text
        is the answer we just handled, so accumulating it glues two turns
        together. The speech onset is the reliable discriminator: a genuinely
        new answer begins after the previous grade.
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
        self._nudge_key = None
        self._nudge_at = 0.0
        self._said_lines.clear()
        # Question boundary. Turn text and the duplicate guard belong to the
        # question that just closed; carrying them into the next one made the
        # repetition check compare a fresh answer with the previous question.
        self._last_student_text = ""
        self._graded_turn_text = ""
        self._graded_turn_at = 0.0

    def _schedule_live_coach(self, partial: str) -> None:
        # No words, no nudge. Silence is the idle coach's job; a pause nudge
        # with an empty transcript would name a missing part the child has not
        # even attempted, and a one-word "okay" is not a stall.
        if self.finished or count_words(partial) < get_settings().live_coach_min_words:
            return
        self._cancel_live_coach()
        self._coach_task = asyncio.create_task(self._run_live_coach(partial))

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

    async def _run_live_coach(self, partial: str) -> None:
        task = asyncio.current_task()
        try:
            await self._run_live_coach_body(partial)
        except asyncio.CancelledError:
            raise
        except Exception:
            # Never let a coach failure die as an unretrieved task exception.
            logger.exception("Live coach failed")
        finally:
            # Keep the task reachable for the whole body. Clearing it as soon
            # as the timer woke meant a grade could no longer stop a nudge that
            # was still in flight, and the child heard the hint *and* the
            # verdict for the same turn.
            if self._coach_task is task:
                self._coach_task = None

    async def _run_live_coach_body(self, partial: str) -> None:
        """A mid-answer pause gets one short line or none at all.

        For a normal recall answer this is deliberately deterministic: no
        "let's build it together", no restarting the explanation, and no
        repeated line. It never grades the turn or advances the question.

        A comparison is the exception. The child may take either side first, so
        a point that is not said yet is not a gap to name. The comparison coach
        is the only model call on that pause, and it speaks only to correct a
        point the child just stated wrongly.
        """
        try:
            await asyncio.sleep(max(0.2, get_settings().pause_nudge_s))
        except asyncio.CancelledError:
            return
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

        heard = merge_transcript(self._pending_stt, self._last_interim or partial)
        landed = list(progress.landed_labels or [])
        for label in matched_labels(question.recall_chunks, heard):
            if label not in landed:
                landed.append(label)
        missing = [label for label in chunk_labels(question) if label not in landed]
        comparison = is_comparison_question(question)
        # A comparison gets the comparison coach: it is the only model call on
        # this pause, and it decides whether a point was stated *wrongly*. A
        # comparison point that has not been said yet is not a mistake, so the
        # deterministic missing-point nudge must never run.
        if comparison:
            await self._check_comparison_pause(question, heard)
            return
        if not missing:
            # Every point is already said. Stay quiet and let the final turn
            # close it; asking for a retell over a pause is a nag.
            return
        first_key = (missing[0], len(landed))
        now = time.monotonic()
        if self._nudge_key == first_key and now - self._nudge_at < 20:
            # This exact gap was named moments ago. A shorter wording of the
            # same ask is still the same ask.
            return
        line = remaining_message(
            question,
            landed=landed,
            missing=missing,
            language=self.session.language,
            attempts=progress.attempts,
        )
        if not line:
            return
        if normalize(line) in self._said_lines:
            # Do not nag with a sentence this question already used.
            return
        if self._vad_speaking or self._assistant_speaking or self.lock.locked():
            return

        pause_ms = max(0, int((time.monotonic() - self._last_interim_at) * 1000))
        self._last_coach_at = time.monotonic()
        self._last_coach_line = line
        self._pause_nudge_at = time.monotonic()
        self._nudge_key = first_key
        self._nudge_at = self._pause_nudge_at
        # The nudge is answering this pause, so the delayed Deepgram commit
        # must not grade it as the child's turn.
        self._cancel_pending_timer()
        await self._run_db(lambda: self._record_pause_nudge(question, line, pause_ms))
        if self._vad_speaking or self._assistant_speaking or self.lock.locked():
            # The child resumed, or a reply started, during the DB round trip.
            # Do not talk over them. A grade holding the lock already has the
            # turn; a second hint for the same pause would land as the verdict.
            logger.info("Skipped pause nudge: speech resumed.")
            return
        logger.info(
            "pause nudge question=%s pause=%dms say=%r",
            question.id,
            pause_ms,
            line,
        )
        await self.speak(line, echo_reference=False, pause_s=0.3)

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
        # A grade is starting, so a pause nudge armed for the same pause must
        # not speak: the child gets Tara's verdict, not a hint and a verdict.
        self._cancel_live_coach()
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
            # If the pause nudge already named the missing part, do not
            # repeat it when the final transcript lands. Traps, corrections,
            # completions and forced advances still get their own line.
            recent_nudge = time.monotonic() - self._pause_nudge_at < 2.5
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
            elif (
                result.trap
                or result.pending_label
                or result.complete
                or result.advance
                or not recent_nudge
            ):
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

    def _advance_index(self, *, commit: bool = True) -> None:
        self.index += 1
        self.session.current_question_index = self.index
        if commit:
            self.db.commit()

    async def _advance(self, intro: str, *, advanced: bool = False) -> None:
        self._cancel_idle()
        self._cancel_pending_timer()
        self._advance_after_reveal = None
        self._follow_up_after_reveal = ""
        self._cancel_reveal_advance()
        # A turn that ends the question must not leave its words in the buffers:
        # they would be merged into the first answer of the next question.
        self._pending_stt = ""
        self._last_interim = ""
        if not advanced:
            await self._run_db(self._advance_index)
        if self.index < len(self.questions):
            await self.ask_current(intro=intro)
        else:
            await self.finalize()

    def on_assistant_started(self) -> None:
        """Senpai started speaking: the child is listening, not stalling."""
        self._assistant_speaking = True
        self._assistant_started_at = time.monotonic()
        self._cancel_playback_end()
        self._cancel_live_coach()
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
        # child's final already arrived, grade it once Tara is quiet.
        if self._pending_stt and not self._vad_speaking:
            self._reset_pending_timer()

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

    def _schedule_reveal_fallback(self, text: str) -> None:
        """Advance by estimate when TTSStoppedFrame never arrives."""
        if self._reveal_task and not self._reveal_task.done():
            return
        words = max(1, len((text or "").split()))
        self._cancel_reveal_advance()
        self._reveal_task = asyncio.create_task(
            self._advance_after_reveal_delay(words / 2.2 + 1.5)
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
            self._close_and_advance(question, progress, complete=False)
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
            "points": spoken_points(question),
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
            complete = not progress.missing_labels
            progress.complete = complete
            self._turn("student", text)
            for label in progress.landed_labels:
                if label in previous:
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
            progress_payload = progress_out(progress, question).model_dump(mode="json")
            closed_index = self.index
            self._close_and_advance(question, progress, complete=complete)
        await self.send({"type": "transcript.final", "text": text, "source": "readback"})
        await self.send(
            {
                "type": "progress",
                "progress": progress_payload,
                "index": closed_index,
                "total": len(self.questions),
            }
        )
        if not complete:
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
            self._close_and_advance(question, progress, complete=False)
        await self._advance("", advanced=True)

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
            decision = decide(
                question,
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
            if normalize(decision.text) in self._said_lines:
                return
            self._nudge_key = first_key
            self._nudge_at = time.monotonic()
            self._coach_steps[question.id] = decision.step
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
            await self.speak(decision.text, echo_reference=False, pause_s=0.3)
            if decision.complete:
                await self._run_db(
                    lambda: self._close_and_advance(
                        question, progress, complete=True
                    )
                )
                await self._advance("", advanced=True)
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
                await self._advance("", advanced=True)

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
        self._reveal_task = None
        self._advance_after_reveal = None
        self._follow_up_after_reveal = ""
        if pending:
            # Let them unwind before the Session goes away.
            await asyncio.gather(*pending, return_exceptions=True)
        await super().cleanup()

    def _confirm_window_s(self) -> float:
        """How long to wait after the child stops before grading the interim.

        One deadline per turn, armed at the VAD stop. A late Deepgram segment
        used to restart it, which added the whole window again to every
        answer. A partial that already reads as a finished thought gets the
        shorter window; a mid-clause stop keeps the patient one.
        """
        text = merge_transcript(self._pending_stt, self._last_interim)
        fast = min(get_settings().turn_confirm_fast_s, self.turn_silence_s)
        return fast if transcript_looks_complete(text) else self.turn_silence_s

    def _reset_pending_timer(self) -> None:
        if self._pending_timer and not self._pending_timer.done():
            # Already waiting on this turn. Re-arming here is what turned a
            # 2.4 s deadline into 4.1 s plus another segment.
            return
        self._cancel_pending_timer()
        if self.stt_provider != "deepgram":
            return
        if not merge_transcript(self._pending_stt, self._last_interim):
            return
        self._pending_epoch = self._grade_epoch
        self._pending_timer = asyncio.create_task(self._flush_pending_stt())

    async def _flush_pending_stt(self) -> None:
        window = self._confirm_window_s()
        try:
            await asyncio.sleep(window)
        except asyncio.CancelledError:
            return
        self._pending_timer = None
        if self._grade_epoch != self._pending_epoch:
            # A Deepgram final already graded this turn.
            # Grading the leftover fragment again is what re-asked a question
            # and cut off the answer it had just started.
            leftover = merge_transcript(self._pending_stt, self._last_interim)
            if not leftover.strip():
                # Nothing new was said after the grade: stop, do not re-arm.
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
            self._pending_epoch = self._grade_epoch
            self._pending_timer = asyncio.create_task(self._flush_pending_stt())
            return
        # Deepgram's own final for the last segment can land after this window.
        # The live partial is the only record of those words, so use it.
        text = merge_transcript(self._pending_stt, self._last_interim)
        if not text or self.finished or self.session.status != "active":
            self._pending_stt = ""
            self._last_interim = ""
            return
        if self._assistant_speaking:
            # Senpai is speaking, so this is not the end of the child's turn.
            # Re-arm instead of returning: leaving no timer stranded the answer
            # until the child spoke again (or forever, after a barge-in).
            self._pending_epoch = self._grade_epoch
            self._pending_timer = asyncio.create_task(self._flush_pending_stt())
            return
        # Normal path on the English side: VAD said the child stopped and no
        # speech restarted within the confirmation window.
        logger.info(
            "Deepgram turn confirmed after %.1fs of silence (%d chars).",
            window,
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
        # A final can arrive while the grade is in flight; keep anything that
        # was appended after the snapshot instead of wiping the next clause.
        if self._pending_stt.strip() == text.strip():
            self._pending_stt = ""
        self._last_interim = ""

    async def _commit_pending_stt(self) -> None:
        self._cancel_pending_timer()
        text = self._pending_stt.strip()
        self._pending_stt = ""
        self._last_interim = ""
        if not text:
            return
        try:
            await self.handle_student_text(text, source="deepgram")
        except Exception:
            # Same rule as the confirmation path: a failed grade must not
            # delete what the child said.
            logger.exception("Could not grade the committed turn; keeping it")
            self._pending_stt = text

    def _finalize_state(self) -> dict:
        """Close the session and build the summary payload. Runs in a thread."""
        # If the child ended the session mid read-along, keep what Deepgram
        # heard. It never reached handle_readback_done, so it is not recorded
        # yet, and the teacher's transcript should still show it.
        if self._readback_text.strip():
            self._turn("student", self._readback_text.strip())
        self._flush_pending(commit=False)
        progress_rows = list(self.progress.values())
        progress_map = {
            row.question_id: {
                "landed": list(row.landed_labels or []),
                "missing": list(row.missing_labels or []),
                "chunk_states": dict(row.chunk_states or {}),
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
                # The interim that preceded this final has been superseded;
                # keeping it made merge_transcript repeat the same clause when
                # Deepgram's formatting differs from its interim.
                self._last_interim = ""
                # A final only ends the turn when the local VAD agrees the
                # child is quiet. Deepgram's endpointing can fire inside a
                # thinking pause; committing there grades half an answer.
                if (speech_final or from_finalize) and not self._vad_speaking:
                    logger.debug(
                        "Committing Deepgram turn (%s) with %d chars.",
                        "speech_final" if speech_final else "from_finalize",
                        len(self._pending_stt),
                    )
                    await self._commit_pending_stt()
                else:
                    if self._vad_speaking:
                        logger.debug(
                            "Holding Deepgram final: the child is still speaking."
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
            return

        if isinstance(frame, VADUserStartedSpeakingFrame):
            # The child is talking again: a pending turn is not over.
            self._vad_speaking = True
            self._vad_started_at = time.monotonic()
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
            # _vad_started_at is kept: the barge-in guard needs to know when
            # this turn's speech began, even after it ends.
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
                await self.speak(question_text(question, self.session.language))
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
