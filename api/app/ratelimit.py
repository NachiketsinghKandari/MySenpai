"""A small in-process rate limiter for the two brute-force surfaces.

Signup is open and class codes are short, so both need a ceiling. There is no
Redis in this stack and no background worker; a module-level sliding window is
honest for a single container. It resets on restart and is per worker, which is
fine for the deployment the README documents.

Buckets are keyed differently on purpose:

* **register** is per client IP, because there is no account yet. The ceiling is
  generous: a whole class may sign up through one school NAT.
* **join** is per account, because the caller is signed in. Keying by IP would
  punish exactly that classroom; keying by student still stops code guessing.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status

from .config import get_settings

_attempts: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_lock = Lock()


def reset_rate_limits() -> None:
    """Clear every window. Tests call this between cases."""
    with _lock:
        _attempts.clear()


def _client_key(request: Request) -> str:
    # The API sits behind nginx in compose, so the first forwarded hop is the
    # real client. Exposing the API directly only lets a caller weaken their
    # own limit.
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def check_rate_limit(bucket: str, key: str, limit: int) -> None:
    settings = get_settings()
    window = settings.rate_limit_window_seconds
    if limit <= 0:
        # A zero limit disables the bucket, which is useful for local load
        # testing. It is not a sensible production value.
        return

    now = time.monotonic()
    composite = (bucket, key)
    with _lock:
        attempts = _attempts[composite]
        while attempts and now - attempts[0] > window:
            attempts.popleft()
        if len(attempts) >= limit:
            retry_after = int(window - (now - attempts[0])) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Wait a moment and try again.",
                headers={"Retry-After": str(max(1, retry_after))},
            )
        attempts.append(now)


def rate_limit(bucket: str, limit: int):
    """A dependency that limits by client IP."""

    def dependency(request: Request) -> None:
        check_rate_limit(bucket, _client_key(request), limit)

    return dependency
