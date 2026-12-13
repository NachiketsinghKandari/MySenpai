from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import (
    PipelineParams,
    PipelineWorker,
    ProcessorUnusablePolicy,
)
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.transcriptions.language import Language
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)
from pipecat.workers.runner import WorkerRunner
from sqlalchemy.orm import Session

from ..settings import VoiceConfigError, get_settings
from ..database import get_db
from ..providers.contracts import SttRequest, TtsRequest
from ..providers.registry import LIVE_STT, LIVE_TTS, build_live_stt, build_live_tts
from ..voice.audio_maintenance import save_recorded_audio
from ..core.session_cost import SessionLedger
from ..tutor.language import LANGUAGES
from ..platform.object_storage import get_object_storage
from app.tutor.session.wire_serializer import MySenpaiFrameSerializer
from app.tutor.engine.tutor_processor import TutorProcessor, WebSocketTTSSink
from ..voice.voice_catalog import pace_for as voice_catalog_pace
from ..voice.session_recorder import (
    MicMixTap,
    QuestionAudioMixer,
    SessionAudioRecorder,
    TTSMixTap,
)
from ..voice.speech_gate import SpeechGateProcessor
from ..voice.voice_activity import create_vad
from ..voice.ws_admission import admit_voice_socket, reject_voice_socket

router = APIRouter(tags=["voice"])

logger = logging.getLogger(__name__)

# One live pipeline per learning session, process-local. A socket reconnect
# (tab refresh, a second tab, a dropped connection) otherwise leaves the old
# TutorProcessor alive next to the new one, and the two race their commits:
# the stale processor's identity-mapped progress overwrites the fresh grades.
# Claiming a session cancels the previous runner and waits for its handler to
# finish its pending writes (``done`` is set only after the transcript flush
# and DB close), and only then may the replacement load progress. The newest
# claim wins; a superseded handle aborts before it ever runs. The API runs as
# a single worker, so this registry is the whole truth.
_live_handles: dict[str, _LiveHandle] = {}
_live_handles_lock = asyncio.Lock()
# Reconnecting should feel instant, but a wedged cleanup must not wedge the
# replacement: after this long the new socket proceeds on committed rows and
# the finalize re-read guards the summary.
_CLAIM_WAIT_S = 15.0


class _LiveHandle:
    """One socket's claim on a learning session."""

    def __init__(self) -> None:
        self.runner: WorkerRunner | None = None
        self.done = asyncio.Event()
        self.superseded = False


async def claim_live_session(session_id: str) -> _LiveHandle:
    """Take the session over: cancel the old pipeline, await its writes."""
    handle = _LiveHandle()
    async with _live_handles_lock:
        previous = _live_handles.get(session_id)
        _live_handles[session_id] = handle
        if previous is not None:
            previous.superseded = True
    if previous is not None:
        logger.info(
            "Session %s: a newer socket replaced the previous live connection",
            session_id,
        )
        if previous.runner is not None:
            try:
                await previous.runner.cancel()
            except Exception:
                logger.exception(
                    "Session %s: cancelling the previous socket failed", session_id
                )
        try:
            await asyncio.wait_for(previous.done.wait(), timeout=_CLAIM_WAIT_S)
        except TimeoutError:
            logger.warning(
                "Session %s: previous socket cleanup outlived %.0fs; "
                "proceeding on committed rows",
                session_id,
                _CLAIM_WAIT_S,
            )
    return handle


def release_live_session(session_id: str, handle: _LiveHandle) -> None:
    """End a claim: unregister if still current, then signal writers done."""
    if _live_handles.get(session_id) is handle:
        del _live_handles[session_id]
    handle.done.set()


def _build_recorders(settings, session_id: str):
    """Mic, assistant and per-question recorders (all None when unavailable).

    Recording is an enhancement: a disk or storage problem must not stop the
    child from having the lesson, so any failure degrades to no recording.
    """
    if not settings.audio_recording_enabled:
        return None, None, None, None, None
    try:
        recorder = SessionAudioRecorder(
            session_id=session_id,
            storage=get_object_storage(),
            spool_dir=Path(settings.storage_local_dir) / "spool",
            upload_timeout_s=settings.audio_upload_timeout_s,
            track="mic",
            on_status=save_recorded_audio,
        )
        assistant_recorder = SessionAudioRecorder(
            session_id=session_id,
            storage=get_object_storage(),
            spool_dir=Path(settings.storage_local_dir) / "spool",
            upload_timeout_s=settings.audio_upload_timeout_s,
            track="assistant",
            on_status=save_recorded_audio,
        )
        mixer = QuestionAudioMixer(
            session_id=session_id,
            storage=get_object_storage(),
            spool_dir=Path(settings.storage_local_dir) / "spool",
            upload_timeout_s=settings.audio_upload_timeout_s,
            on_status=save_recorded_audio,
        )
        return recorder, assistant_recorder, mixer, MicMixTap(mixer), TTSMixTap(mixer)
    except Exception:
        logger.exception("Audio recording unavailable for session %s", session_id)
        return None, None, None, None, None


async def reject_unconfigured_providers(
    websocket: WebSocket,
    db: Session,
    session_id: str,
    tts_provider: str,
    stt_provider: str,
) -> bool:
    """Close the socket when a resolved provider cannot run live here."""
    configured = (tts_provider in LIVE_TTS or tts_provider == "browser") and (
        stt_provider in LIVE_STT or stt_provider == "browser"
    )
    if configured:
        return False
    db.close()
    logger.error(
        "Rejected voice session %s: resolved tts=%s stt=%s",
        session_id,
        tts_provider,
        stt_provider,
    )
    await reject_voice_socket(
        websocket, "The selected voice providers are not configured.", 4403
    )
    return True


# One registry, two live STT views. Sarvam uses the region-tagged code; Nova-3
# streams the base tag ("hi", "mr") and rejects the region-tagged variant at
# the WebSocket handshake. Hinglish stays on en-IN for Deepgram: the grader
# expects Roman-script tokens, and hi-IN would return Devanagari.
STT_LANGUAGES = {code: Language(p.stt_sarvam) for code, p in LANGUAGES.items()}
DEEPGRAM_LANGUAGES = {
    code: Language(p.stt_deepgram) for code, p in LANGUAGES.items()
}


@router.websocket("/ws/pipecat/sessions/{session_id}")
async def pipecat_voice_session(
    websocket: WebSocket,
    session_id: str,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    settings = get_settings()
    admission = await admit_voice_socket(
        websocket=websocket,
        db=db,
        session_id=session_id,
        token=token,
        settings=settings,
    )
    if admission is None:
        db.close()
        return
    user, session = admission.user, admission.session

    language = session.language if session.language in STT_LANGUAGES else "en"
    try:
        tts_provider, stt_provider = settings.resolve_voice_providers(language)
    except VoiceConfigError as exc:
        db.close()
        logger.error("Rejected voice session %s: %s", session_id, exc)
        await reject_voice_socket(websocket, str(exc), 4403)
        return

    if await reject_unconfigured_providers(
        websocket, db, session_id, tts_provider, stt_provider
    ):
        return

    logger.info(
        "Voice session %s: language=%s stt=%s tts=%s vad=%s tts_pace=%.2f",
        session_id,
        language,
        stt_provider,
        tts_provider,
        settings.vad_provider,
        voice_catalog_pace(language, settings),
    )

    await websocket.accept()
    # Take the session over before building the tutor: the previous socket's
    # runner is cancelled and its pending writes finish before this socket
    # loads progress, so it can never resume from a stale snapshot.
    live_handle = await claim_live_session(session_id)
    try:

        ledger = SessionLedger()

        async def send_json(payload: dict) -> None:
            await websocket.send_json(payload)

        transport = FastAPIWebsocketTransport(
            websocket,
            FastAPIWebsocketParams(
                audio_in_enabled=True,
                audio_out_enabled=False,
                audio_in_sample_rate=16000,
                serializer=MySenpaiFrameSerializer(),
                # Session ownership is enforced above; local development uses
                # several localhost origins.
                allowed_origins=[],
                session_timeout=None,
            ),
        )

        # Browser providers are the keyless fallback: the browser sends text
        # transcripts and speaks the text the tutor returns. Everything else uses
        # the streaming services.
        stt = (
            None
            if stt_provider == "browser"
            else build_live_stt(
                stt_provider,
                SttRequest(language=language, settings=settings, db=db, session=session),
            )
        )

        # The cache lives inside the TTS service. It has to: Pipecat's TTSService
        # queues any TTS frames arriving from upstream into an audio context that
        # only it plays, so a separate processor in front of it would emit audio
        # into a void. With the cache off it is a pass-through that still counts
        # characters for the cost ledger.
        tts = (
            None
            if tts_provider == "browser"
            else build_live_tts(
                tts_provider,
                TtsRequest(language=language, settings=settings, ledger=ledger),
            )
        )

        vad = None
        gate = None
        if stt is not None:
            vad = VADProcessor(vad_analyzer=create_vad(settings))
            gate = SpeechGateProcessor(
                preroll_ms=settings.stt_preroll_ms,
                tail_ms=settings.stt_tail_ms,
                ledger=ledger,
                forward_all=not settings.stt_gate_enabled,
            )
        recorder, assistant_recorder, mixer, mic_tap, tts_tap = _build_recorders(
            settings, session.id
        )

        tutor = TutorProcessor(
            db=db,
            user=user,
            session=session,
            send_json=send_json,
            voice_provider=tts_provider,
            stt_provider=stt_provider,
            turn_silence_s=settings.deepgram_turn_silence_s,
            idle_coach_s=settings.coach_idle_s,
            on_question_start=mixer.start_question if mixer is not None else None,
            ledger=ledger,
        )
        if gate is not None:
            tutor.on_speaking_changed = gate.set_assistant_speaking
        if tts is not None:
            # The answer is known when the question is asked. Warm its clip while
            # the child is thinking so the reveal does not start with storage I/O.
            tutor.prefetch = tts.prefetch
            tutor.clip_for = tts.clip_for
            tutor.play_clip = tts.play_clip
        sink = WebSocketTTSSink(
            send_json,
            on_speaking_started=tutor.on_assistant_started,
            on_speaking_finished=tutor.on_assistant_finished,
            on_speaking_interrupted=tutor.on_assistant_interrupted,
        )

        processors = [transport.input()]
        if recorder is not None:
            processors.append(recorder)
        if mic_tap is not None:
            processors.append(mic_tap)
        # Local VAD runs on every streaming provider. Deepgram gets
        # NonFinalizingDeepgramSTT so a VAD stop cannot end the utterance early;
        # Sarvam consumes the frames to place its own turn boundaries. The gate
        # forwards the child's speech (and only that) to the provider, and the TTS
        # service itself plays a compiled line from storage instead of calling
        # Sarvam. Browser mode has neither service: text frames go straight to the
        # tutor and the browser speaks the reply.
        if stt is not None and vad is not None and gate is not None:
            processors.extend([vad, gate, stt])
        processors.append(tutor)
        if tts is not None:
            processors.append(tts)
            if tts_tap is not None:
                processors.append(tts_tap)
            if assistant_recorder is not None:
                processors.append(assistant_recorder)
        processors.append(sink)
        pipeline = Pipeline(processors)
        # 30 idle minutes, not Pipecat's 10: a paused child may step away,
        # and the DB session (create-or-reuse, committed progress) resumes
        # on reconnect even after the worker is gone.
        worker = PipelineWorker(
            pipeline,
            params=PipelineParams(enable_metrics=True),
            idle_timeout_secs=1800,
            processor_unusable_policy=ProcessorUnusablePolicy.END,
        )
        runner = WorkerRunner(handle_sigint=False)
        live_handle.runner = runner
        await runner.add_workers(worker)

        @transport.event_handler("on_client_connected")
        async def on_client_connected(_transport, _client) -> None:
            await tutor.start_conversation()

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(_transport, _client) -> None:
            await runner.cancel()

    except BaseException:
        # Setup failed before the runner cleanup could release the claim;
        # never leave the next socket waiting on a dead handle.
        release_live_session(session_id, live_handle)
        raise
    try:
        if live_handle.superseded:
            # A newer socket claimed this session while this one was being
            # built. The finally below releases the claim and closes the DB.
            return
        await runner.run()
    except WebSocketDisconnect:
        pass
    finally:
        await runner.cancel()
        # No background tutor task may touch the DB after this point; the
        # request-scoped session closes as soon as the handler returns.
        await tutor.shutdown()
        # Upload the recordings while the handler is still alive. A failed
        # upload is moved to pending/ and retried later; it never blocks the
        # transcript or the next session.
        for track in (recorder, assistant_recorder):
            if track is not None:
                try:
                    await track.finalize()
                except Exception:
                    logger.exception("Could not finalize a recorded track")
        if mixer is not None:
            try:
                await mixer.finalize()
            except Exception:
                logger.exception("Could not finalize the per-question recordings")
        # The transcript is the durable record of the conversation; write it
        # before the DB session closes.
        try:
            await tutor.save_transcript()
        except Exception:
            logger.exception("Could not save the session transcript")
        try:
            cost = ledger.snapshot(settings, stt_provider)
            await tutor.save_cost(cost)
            logger.info(
                "Session %s cost: %.2f INR (%.2f INR/min): tts %.2f (saved %.2f), "
                "stt %.2f for %sms, llm %.2f over %s calls",
                session_id,
                cost["inr"],
                cost["inr_per_minute"],
                cost["breakdown_inr"]["tts"],
                cost["cache_saved_inr"],
                cost["breakdown_inr"]["stt"],
                int(cost["stt_seconds"] * 1000),
                cost["breakdown_inr"]["llm"],
                cost["llm_calls"],
            )
        except Exception:
            logger.exception("Could not record the session cost")
        # Never close the Session while a worker thread may still be committing.
        try:
            await tutor.close_db()
        finally:
            # Only now are this socket's writes durable. A replacement claim
            # waits on this signal before loading progress.
            release_live_session(session_id, live_handle)
