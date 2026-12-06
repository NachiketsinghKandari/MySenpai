from __future__ import annotations

import logging
import re
from pathlib import Path

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import (
    PipelineParams,
    PipelineWorker,
    ProcessorUnusablePolicy,
)
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.transcriptions.language import Language
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)
from pipecat.workers.runner import WorkerRunner
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import VoiceConfigError, get_settings
from ..db import get_db
from ..deps import user_from_ws_token
from ..models import Chapter, LearningSession, Question
from ..services.audio_maintenance import save_recorded_audio
from ..services.deepgram_stt import NonFinalizingDeepgramSTT, build_keyterms
from ..services.object_storage import get_object_storage
from ..services.pipecat_json import MySenpaiFrameSerializer
from ..services.pipecat_tutor import TutorProcessor, WebSocketTTSSink
from ..services.session_recorder import (
    MicMixTap,
    QuestionAudioMixer,
    SessionAudioRecorder,
    TTSMixTap,
)
from ..services.vad import create_vad

router = APIRouter(tags=["voice"])

logger = logging.getLogger(__name__)


class RecoveringSarvamTTSService(SarvamTTSService):
    """Sarvam's WebSocket can reject one long answer and then stop speaking.

    The text itself is valid: the same answer succeeds over REST and on a fresh
    socket. The long-lived session is what goes bad after an interruption. On
    the first server-side TTS error, throw the socket away and reconnect so the
    next line still has a voice instead of the pipeline writing the service off
    after three silent contexts.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._recovering = False

    async def push_error(self, error_msg: str, *args, **kwargs):
        await super().push_error(error_msg, *args, **kwargs)
        if self._recovering or not error_msg.startswith("TTS Error:"):
            return
        self._recovering = True
        self.create_task(self._recover_after_tts_error(), name="sarvam-tts-recover")

    async def _recover_after_tts_error(self) -> None:
        try:
            await self._disconnect()
            await self._connect()
            await self.set_usable(True)
            logger.info("Reconnected Sarvam TTS after a server error")
        except Exception:
            logger.exception("Could not reconnect Sarvam TTS")
        finally:
            self._recovering = False

STT_LANGUAGES = {
    "en": Language.EN_IN,
    "hi": Language.HI_IN,
    "hinglish": Language.HI_IN,
    "mr": Language.MR_IN,
}

# Deepgram needs an explicit language per session. Hinglish stays on en-IN:
# the grader expects Roman-script tokens, and hi-IN would return Devanagari.
# Nova-3 streams Hindi and Marathi under the base tags ("hi", "mr"); the
# region-tagged "hi-IN" variant is rejected at the WebSocket handshake.
DEEPGRAM_LANGUAGES = {
    "en": Language.EN_IN,
    "hi": Language.HI,
    "hinglish": Language.EN_IN,
    "mr": Language.MR,
}

TTS_LANGUAGES = {
    # English chapters use the Hinglish companion voice: the material is
    # Indian classroom English with Indian names, and the hi-IN model handles
    # that better than the pure en-IN edtech voice.
    "en": "hi-IN",
    "hi": "hi-IN",
    "hinglish": "hi-IN",
    "mr": "mr-IN",
}

TTS_VOICES = {
    "en": "ishita_enhi_companion",
    "hi": "aparna_hi_customer",
    "hinglish": "ishita_enhi_companion",
    "mr": "ishita_mr_conversational",
}


def _deepgram_keyterms(
    db: Session,
    session: LearningSession,
    language: str,
    settings,
) -> list[str]:
    """Chapter key points as Nova-3 keyterms.

    English only: the terms are Latin-script and keyterm prompting is meant for
    English on this path. Hinglish also uses en-IN, so it shares the terms.
    """
    if not settings.deepgram_keyterm or language not in {"en", "hinglish"}:
        return []
    if "nova-3" not in settings.deepgram_stt_model:
        return []
    chapter = db.get(Chapter, session.chapter_id)
    points = [
        point
        for question in db.scalars(
            select(Question).where(Question.chapter_id == session.chapter_id)
        )
        for point in (question.key_points or [])
    ]
    return build_keyterms(
        chapter.title if chapter else None,
        points,
        settings.deepgram_keyterm_extra,
    )


def _origin_allowed(origin: str | None, settings) -> bool:
    """Reject a browser page that is not configured to use this API.

    Pipecat's transport is constructed with an empty allowed-origins list,
    which disables its own check. Browsers always send Origin on a WebSocket
    handshake, so checking it here closes cross-site socket use while leaving
    script clients (no Origin) and the friendly close message intact.
    """
    if not origin:
        return True
    if origin in settings.cors_origins:
        return True
    regex = settings.allowed_origin_regex
    return bool(regex and re.fullmatch(regex, origin))


async def _reject(websocket: WebSocket, message: str, code: int) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "error", "message": message})
    await websocket.close(code=code)


@router.websocket("/ws/pipecat/sessions/{session_id}")
async def pipecat_voice_session(
    websocket: WebSocket,
    session_id: str,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    settings = get_settings()
    user = user_from_ws_token(db, token)
    if not user:
        db.close()
        await _reject(websocket, "Sign in first.", 4401)
        return

    session = db.get(LearningSession, session_id)
    if not session or session.student_id != user.id:
        db.close()
        await _reject(websocket, "Session not found.", 4404)
        return

    origin = websocket.headers.get("origin")
    if not _origin_allowed(origin, settings):
        db.close()
        logger.warning("Rejected voice session %s from origin %s", session_id, origin)
        await _reject(
            websocket,
            "This page is not allowed to open a voice session.",
            4403,
        )
        return

    language = session.language if session.language in STT_LANGUAGES else "en"
    try:
        tts_provider, stt_provider = settings.resolve_voice_providers(language)
    except VoiceConfigError as exc:
        db.close()
        logger.error("Rejected voice session %s: %s", session_id, exc)
        await _reject(websocket, str(exc), 4403)
        return

    if tts_provider != "sarvam" or stt_provider not in {"sarvam", "deepgram"}:
        db.close()
        logger.error(
            "Rejected voice session %s: resolved tts=%s stt=%s",
            session_id,
            tts_provider,
            stt_provider,
        )
        await _reject(websocket, "The selected voice providers are not configured.", 4403)
        return

    logger.info(
        "Voice session %s: language=%s stt=%s tts=%s vad=%s tts_pace=%.2f",
        session_id,
        language,
        stt_provider,
        tts_provider,
        settings.vad_provider,
        settings.sarvam_pace_for(language),
    )

    await websocket.accept()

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

    stt_mode = "codemix" if language == "hinglish" else "transcribe"

    if stt_provider == "deepgram":
        stt_options: dict = {
            "model": settings.deepgram_stt_model,
            "language": DEEPGRAM_LANGUAGES.get(language, Language.EN_IN),
            "interim_results": True,
            "punctuate": True,
            "smart_format": True,
            "endpointing": settings.deepgram_endpointing_ms,
        }
        keyterms = _deepgram_keyterms(db, session, language, settings)
        if keyterms:
            stt_options["keyterm"] = keyterms
            logger.info("Deepgram keyterms for %s: %d", session_id, len(keyterms))
        stt = NonFinalizingDeepgramSTT(
            api_key=settings.deepgram_api_key or "",
            sample_rate=16000,
            filler_words=settings.deepgram_filler_words,
            settings=NonFinalizingDeepgramSTT.Settings(**stt_options),
        )
    else:
        stt = SarvamRealtimeSTTService(
            api_key=settings.sarvam_api_key or "",
            endpointing="vad",
            settings=SarvamRealtimeSTTService.Settings(
                language=STT_LANGUAGES[language],
                stream_type="fast",
                mode=stt_mode,
                silence_duration_ms=settings.sarvam_stt_silence_ms,
                min_speech_duration_ms=250,
            ),
        )

    tts = RecoveringSarvamTTSService(
        api_key=settings.sarvam_api_key or "",
        sample_rate=24000,
        settings=SarvamTTSService.Settings(
            model=settings.sarvam_tts_model,
            voice=TTS_VOICES[language],
            language=TTS_LANGUAGES[language],
            pace=settings.sarvam_pace_for(language),
            min_buffer_size=30,
            max_chunk_length=150,
            enable_preprocessing=True,
        ),
    )

    vad = VADProcessor(vad_analyzer=create_vad(settings))
    recorder = None
    assistant_recorder = None
    mixer = None
    mic_tap = None
    tts_tap = None
    if settings.audio_recording_enabled:
        try:
            recorder = SessionAudioRecorder(
                session_id=session.id,
                storage=get_object_storage(),
                spool_dir=Path(settings.storage_local_dir) / "spool",
                upload_timeout_s=settings.audio_upload_timeout_s,
                track="mic",
                on_complete=save_recorded_audio,
            )
            assistant_recorder = SessionAudioRecorder(
                session_id=session.id,
                storage=get_object_storage(),
                spool_dir=Path(settings.storage_local_dir) / "spool",
                upload_timeout_s=settings.audio_upload_timeout_s,
                track="assistant",
                on_complete=save_recorded_audio,
            )
            mixer = QuestionAudioMixer(
                session_id=session.id,
                storage=get_object_storage(),
                spool_dir=Path(settings.storage_local_dir) / "spool",
                upload_timeout_s=settings.audio_upload_timeout_s,
                on_complete=save_recorded_audio,
            )
            mic_tap = MicMixTap(mixer)
            tts_tap = TTSMixTap(mixer)
        except Exception:
            # Recording is an enhancement. A disk or storage problem must not
            # stop the child from having the lesson.
            logger.exception("Audio recording unavailable for session %s", session.id)
            recorder = None
            assistant_recorder = None
            mixer = None
            mic_tap = None
            tts_tap = None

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
    )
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
    # Local VAD runs on every provider. Deepgram gets NonFinalizingDeepgramSTT
    # so a VAD stop cannot end the utterance early; Sarvam consumes the frames
    # to place its own turn boundaries.
    processors.extend([vad, stt, tutor, tts])
    if tts_tap is not None:
        processors.append(tts_tap)
    if assistant_recorder is not None:
        processors.append(assistant_recorder)
    processors.append(sink)
    pipeline = Pipeline(processors)
    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(enable_metrics=True),
        idle_timeout_secs=600,
        processor_unusable_policy=ProcessorUnusablePolicy.END,
    )
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)

    @transport.event_handler("on_client_connected")
    async def on_client_connected(_transport, _client) -> None:
        await tutor.start_conversation()

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(_transport, _client) -> None:
        await runner.cancel()

    try:
        await runner.run()
    except WebSocketDisconnect:
        pass
    finally:
        await runner.cancel()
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
        # Never close the Session while a worker thread may still be committing.
        await tutor.close_db()
