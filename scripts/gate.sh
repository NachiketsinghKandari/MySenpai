#!/usr/bin/env bash
# The local half of CI: the checks that must be green before a push.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ -n "${PYTHON:-}" ]; then
  PY="$PYTHON"
elif [ -x "$ROOT/api/.venv/bin/python" ]; then
  PY="$ROOT/api/.venv/bin/python"
else
  PY="python3"
fi

# Per-test timeout when pytest-timeout is available. The suite-level timeout
# below still catches a hung test in an offline checkout where it is not.
PYTEST_ARGS=(-q)
if "$PY" -c "import pytest_timeout" >/dev/null 2>&1; then
  PYTEST_ARGS+=(--timeout=60)
fi

TIMEOUT_CMD=""
if command -v gtimeout >/dev/null 2>&1; then
  TIMEOUT_CMD="gtimeout 900"
elif command -v timeout >/dev/null 2>&1; then
  TIMEOUT_CMD="timeout 900"
fi

echo "==> backend lint (pyflakes)"
(cd "$ROOT/api" && "$PY" -m ruff check --select E9,F .)

echo "==> backend tests"
if [ -n "$TIMEOUT_CMD" ]; then
  (cd "$ROOT/api" && $TIMEOUT_CMD "$PY" -m pytest "${PYTEST_ARGS[@]}")
else
  (cd "$ROOT/api" && "$PY" -m pytest "${PYTEST_ARGS[@]}")
fi

echo "==> frontend dependencies"
(cd "$ROOT/app" && npm ci)

echo "==> frontend build"
(cd "$ROOT/app" && npm run build)

echo "==> frontend tests"
(cd "$ROOT/app" && npm test)
