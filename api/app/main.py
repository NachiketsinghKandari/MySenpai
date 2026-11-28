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
logging.getLogger("app").setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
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
    return {"ok": True, "service": settings.app_name}


@app.get("/api/config", response_model=VoiceConfig)
def config() -> VoiceConfig:
    return VoiceConfig(
        voice_provider=settings.voice_provider,
        stt_provider=settings.stt_provider,
        sarvam_ready=settings.sarvam_ready,
        sarvam_stt_ready=settings.sarvam_stt_ready,
        deepgram_ready=settings.deepgram_ready,
    )
