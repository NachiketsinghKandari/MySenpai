from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .api_schemas import VoiceConfig
from .database import SessionLocal, engine, init_db
from .observability import (
    REQUEST_ID_HEADER,
    SERVER_TIMING_HEADER,
    install_access_log_redaction,
    install_engine_timing,
    observe_request,
)
from .routers import (
    auth,
    chapter_additions,
    chapter_catalog,
    classrooms,
    client_metrics,
    live_tutor_ws,
    materials,
    review,
    sessions,
    teacher,
    teacher_edits,
    voice_readback,
)
from .seed import seed_demo_data
from .settings import get_settings
from .voice.audio_maintenance import maintain_audio_store

settings = get_settings()

logging.basicConfig(level=logging.WARNING)
logging.getLogger("app").setLevel(
    getattr(logging, (settings.log_level or "INFO").upper(), logging.INFO)
)
install_access_log_redaction()
install_engine_timing(engine)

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

    security_errors = settings.security_config_errors()
    if security_errors:
        for error in security_errors:
            logger.error("Security configuration: %s", error)
        raise RuntimeError("Unsafe security configuration: " + " | ".join(security_errors))

    seed_errors = settings.seed_config_errors()
    if seed_errors:
        for error in seed_errors:
            logger.error("Seed configuration: %s", error)
        raise RuntimeError("Unsafe demo seed configuration: " + " | ".join(seed_errors))

    routing = settings.voice_routing()
    logger.info(
        "Voice routing: tts=%s stt=%s vad=%s",
        routing["tts"],
        routing["stt"],
        routing["vad"],
    )

    if settings.deepgram_turn_silence_s < 1.5:
        logger.warning(
            "DEEPGRAM_TURN_SILENCE_S=%.1fs is very short; a child pausing to "
            "think will have the turn split.",
            settings.deepgram_turn_silence_s,
        )

    if settings.llm_ready:
        # Visible proof that .env took effect. The voice loop's coach is a
        # short structured call, so keep the effort low and the budget small.
        logger.info(
            "LLM: model=%s vision=%s reasoning_effort=%s",
            settings.llm_model,
            settings.vision_model,
            settings.llm_reasoning_effort or "(provider default)",
        )
    else:
        logger.info("LLM: not configured; templates and the deterministic ladder are used.")

    init_db()
    if settings.seed_demo:
        seed_demo_data()
    await maintain_audio_store()
    yield
    engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.allowed_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # The browser reads the request id from an API response to attach it to a
    # client timing sample. Without this, a cross-origin fetch cannot see it.
    expose_headers=[REQUEST_ID_HEADER, SERVER_TIMING_HEADER],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Keep invite tokens out of referrers and stop MIME sniffing.

    A class link carries its token in the path. Without this header, any
    outbound click from the join page would hand that token to a third party.
    """
    response = await call_next(request)
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


@app.middleware("http")
async def request_observability(request: Request, call_next):
    return await observe_request(request, call_next)


app.include_router(auth.router)
app.include_router(chapter_catalog.router)
app.include_router(sessions.router)
app.include_router(teacher.router)
app.include_router(teacher_edits.router)
app.include_router(classrooms.student_router)
app.include_router(classrooms.teacher_router)
app.include_router(materials.router)
app.include_router(chapter_additions.router)
app.include_router(review.router)
app.include_router(voice_readback.router)
app.include_router(live_tutor_ws.router)
app.include_router(client_metrics.router)


@app.get("/api/health")
def health(response: Response) -> dict:
    """A container gate should fail when the database is unreachable.

    Turso can pause or lose its stream while the process still accepts HTTP.
    A health check that only proves the Python process is alive would keep
    routing traffic at a broken database.
    """
    payload = {
        "ok": True,
        "service": settings.app_name,
        "voice": settings.voice_routing(),
        "db": "ok",
    }
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health check could not reach the database")
        response.status_code = 503
        payload["ok"] = False
        payload["db"] = "unavailable"
    return payload


@app.get("/api/config", response_model=VoiceConfig)
def config() -> VoiceConfig:
    routing = settings.voice_routing()
    # Provider errors name environment variables and deployment choices. The
    # startup log already carries them for the operator; an anonymous caller
    # on a public host does not need the deployment's wiring.
    local = settings.is_local
    return VoiceConfig(
        voice_provider=routing["tts"],
        stt_provider=routing["stt"].get("en", "browser"),
        sarvam_ready=settings.sarvam_ready,
        sarvam_stt_ready=settings.sarvam_stt_ready,
        deepgram_ready=settings.deepgram_ready,
        tts_provider=routing["tts"],
        stt_by_language=routing["stt"],
        routing=routing,
        errors=settings.voice_config_errors() if local else [],
    )
