from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import init_db
from .routers import auth, catalog, pipecat_ws, sessions, ws
from .schemas import VoiceConfig
from .seed import seed_demo_data
from .services.audio_maintenance import maintain_audio_store

settings = get_settings()

logging.basicConfig(level=logging.WARNING)
logging.getLogger("app").setLevel(
    getattr(logging, (settings.log_level or "INFO").upper(), logging.INFO)
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    errors = settings.voice_config_errors()
    if errors:
        for error in errors:
            logger.error("Voice configuration: %s", error)
        # Fail fast. A forced provider without a key must never degrade to
        # browser voice without the operator noticing.
        raise RuntimeError("Invalid voice configuration: " + " | ".join(errors))

    routing = settings.voice_routing()
    logger.info(
        "Voice routing: tts=%s stt=%s vad=%s",
        routing["tts"],
        routing["stt"],
        routing["vad"],
    )

    if settings.deepgram_turn_silence_s < 1.0:
        logger.warning(
            "DEEPGRAM_TURN_SILENCE_S=%.1fs is very short; a child pausing to "
            "think will have the turn split.",
            settings.deepgram_turn_silence_s,
        )

    init_db()
    if settings.seed_demo:
        seed_demo_data()
    await maintain_audio_store()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(sessions.router)
app.include_router(ws.router)
app.include_router(pipecat_ws.router)


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "service": settings.app_name,
        "voice": settings.voice_routing(),
    }


@app.get("/api/config", response_model=VoiceConfig)
def config() -> VoiceConfig:
    routing = settings.voice_routing()
    return VoiceConfig(
        voice_provider=routing["tts"],
        stt_provider=routing["stt"].get("en", "browser"),
        sarvam_ready=settings.sarvam_ready,
        sarvam_stt_ready=settings.sarvam_stt_ready,
        deepgram_ready=settings.deepgram_ready,
        tts_provider=routing["tts"],
        stt_by_language=routing["stt"],
        routing=routing,
        errors=settings.voice_config_errors(),
    )
