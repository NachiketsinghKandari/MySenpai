from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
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

from ..config import VoiceConfigError, get_settings
from ..db import SessionLocal
from ..deps import user_from_ws_token
from ..models import LearningSession
from ..services.audio_maintenance import save_recorded_audio
from ..services.deepgram_stt import NonFinalizingDeepgramSTT
from ..services.object_storage import get_object_storage
from ..services.pipecat_json import MySenpaiFrameSerializer
from ..services.pipecat_tutor import TutorProcessor, WebSocketTTSSink
from ..services.session_recorder import SessionAudioRecorder
from ..services.vad import create_vad

router = APIRouter(tags=["voice"])

logger = logging.getLogger(__name__)

STT_LANGUAGES = {
    "en": Language.EN_IN,
    "hi": Language.HI_IN,
    "hinglish": Language.HI_IN,
    "mr": Language.MR_IN,
}

# Deepgram needs an explicit language per session. Hinglish stays on en-IN:
# the grader expects Roman-script tokens, and hi-IN would return Devanagari.
DEEPGRAM_LANGUAGES = {
    "en": Language.EN_IN,
    "hi": Language.HI_IN,
    "hinglish": Language.EN_IN,
    "mr": Language.MR_IN,
}

TTS_LANGUAGES = {
    "en": "en-IN",
    "hi": "hi-IN",
    "hinglish": "hi-IN",
    "mr": "mr-IN",
}

TTS_VOICES = {
    "en": "aparna_en_edtech",
    "hi": "ishita_hi_edtech",
    "hinglish": "ishita_enhi_companion",
    "mr": "ishita_mr_conversational",
}


async def _reject(websocket: WebSocket, message: str, code: int) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "error", "message": message})
    await websocket.close(code=code)


@router.websocket("/ws/pipecat/sessions/{session_id}")
async def pipecat_voice_session(
    websocket: WebSocket,
    session_id: str,
    token: str | None = Query(default=None),
) -> None:
    settings = get_settings()
    db = SessionLocal()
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
        "Voice session %s: language=%s stt=%s tts=%s vad=%s",
        session_id,
        language,
        stt_provider,
        tts_provider,
        settings.vad_provider,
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
        stt = NonFinalizingDeepgramSTT(
            api_key=settings.deepgram_api_key or "",
            sample_rate=16000,
            settings=NonFinalizingDeepgramSTT.Settings(
                model=settings.deepgram_stt_model,
                language=DEEPGRAM_LANGUAGES.get(language, Language.EN_IN),
                interim_results=True,
                punctuate=True,
                smart_format=True,
                endpointing=settings.deepgram_endpointing_ms,
                utterance_end_ms=settings.deepgram_utterance_end_ms,
            ),
        )
    else:
        stt = SarvamRealtimeSTTService(
            api_key=settings.sarvam_api_key or "",
            endpointing="vad",
            settings=SarvamRealtimeSTTService.Settings(
                language=STT_LANGUAGES[language],
                stream_type="fast",
                mode=stt_mode,
                silence_duration_ms=1500,
                min_speech_duration_ms=250,
            ),
        )

    tts = SarvamTTSService(
        api_key=settings.sarvam_api_key or "",
        sample_rate=24000,
        settings=SarvamTTSService.Settings(
            model=settings.sarvam_tts_model,
            voice=TTS_VOICES[language],
            language=TTS_LANGUAGES[language],
            pace=settings.sarvam_tts_pace,
            min_buffer_size=30,
            max_chunk_length=150,
            enable_preprocessing=True,
        ),
    )

    vad = VADProcessor(vad_analyzer=create_vad(settings))
    tutor = TutorProcessor(
        db=db,
        user=user,
        session=session,
        send_json=send_json,
        voice_provider=tts_provider,
        stt_provider=stt_provider,
        turn_silence_s=settings.deepgram_turn_silence_s,
        idle_coach_s=settings.coach_idle_s,
    )
    sink = WebSocketTTSSink(
        send_json,
        on_speaking_started=tutor.on_assistant_started,
        on_speaking_finished=tutor.on_assistant_finished,
        on_speaking_interrupted=tutor.on_assistant_interrupted,
    )
    recorder = SessionAudioRecorder(
        session_id=session.id,
        storage=get_object_storage(),
        spool_dir=Path(settings.storage_local_dir) / "spool",
        upload_timeout_s=settings.audio_upload_timeout_s,
        on_complete=save_recorded_audio,
    )

    processors = [transport.input(), recorder, vad]
    # Local VAD runs on every provider. Deepgram gets NonFinalizingDeepgramSTT
    # so a VAD stop cannot end the utterance early; Sarvam consumes the frames
    # to place its own turn boundaries.
    processors.extend([stt, tutor, tts, sink])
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
        # Upload the mic recording while the handler is still alive; a failed
        # upload is moved to pending/ and retried at the next startup.
        await recorder.finalize()
        # Never close the Session while a worker thread may still be committing.
        await tutor.close_db()
