#!/usr/bin/env bash
# Deploy the API from origin/main on the VPS.
#
# The deploy-api GitHub workflow reaches this script through a forced SSH
# command, and it is safe to run by hand:
#
#   ./scripts/deploy-api.sh
#
# Only tracked files move to origin/main. Untracked files such as api/.env and
# docker-compose.override.yml stay where they are.
set -euo pipefail

REPO_DIR="${MYSENPAI_REPO_DIR:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}"
cd "$REPO_DIR"

# One deploy at a time. A second trigger waits for the first instead of two
# builds racing over the same image tag. The lock lives in .git so it is
# neither tracked nor visible as a stray file.
exec 9>"$REPO_DIR/.git/mysenpai-deploy.lock"
flock 9

echo "==> syncing $REPO_DIR to origin/main"
git fetch --prune -q origin main
git checkout -q -f -B main origin/main
COMMIT="$(git rev-parse --short HEAD)"
export APP_VERSION="$COMMIT"

echo "==> building mysenpai-api at $COMMIT"
docker compose build api

echo "==> recreating the api container"
docker compose up -d --no-deps api

echo "==> waiting for the api healthcheck"
for attempt in $(seq 1 60); do
  status="$(docker inspect \
    --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
    mysenpai-api-1 2>/dev/null || echo missing)"
  if [ "$status" = "healthy" ]; then
    curl -fsS http://127.0.0.1:8010/api/health >/dev/null
    echo "==> deployed $COMMIT"
    exit 0
  fi
  if [ "$attempt" = 60 ]; then
    echo "api did not become healthy (last status: $status)" >&2
    docker compose logs --tail=60 api >&2
    exit 1
  fi
  sleep 2
done
