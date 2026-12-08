# MySenpai API: FastAPI + Pipecat voice pipeline.
# Build from the repository root:  docker compose build api
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# ca-certificates for HTTPS providers and Turso, libgomp1 for onnxruntime
# (Silero VAD), curl for the container healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations

# turso is an optional extra, but the app uses it whenever TURSO_DATABASE_URL is
# set, so the container ships the dialect by default.
RUN pip install ".[turso]"

COPY scripts ./scripts

RUN mkdir -p /app/data

EXPOSE 8010

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8010/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010"]
