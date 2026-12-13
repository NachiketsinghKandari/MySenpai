"""Shared plumbing for the manual smoke scripts.

Each script owns its scenario; only the connection set-up lives here so the
base URL, the login and the session handshake cannot drift apart.
"""

from __future__ import annotations

import asyncio
import json
import os

import httpx

DEFAULT_BASE = "http://127.0.0.1:8010"
DEFAULT_EMAIL = "aryan@mysenpai.app"
DEFAULT_PASSWORD = "mysenpai123"
DEFAULT_CHAPTER = "chp-nutrition"


def base_urls(base: str | None = None) -> tuple[str, str]:
    """The HTTP and WebSocket roots, honouring MYSENPAI_API."""
    http = (base or os.environ.get("MYSENPAI_API", DEFAULT_BASE)).rstrip("/")
    return http, http.replace("https://", "wss://").replace("http://", "ws://")


async def login(
    client: httpx.AsyncClient,
    email: str = DEFAULT_EMAIL,
    password: str = DEFAULT_PASSWORD,
) -> tuple[str, dict[str, str]]:
    """Sign in and return the access token plus its bearer headers."""
    response = await client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    response.raise_for_status()
    token = response.json()["access_token"]
    return token, {"Authorization": f"Bearer {token}"}


async def end_active_sessions(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    """Close whatever a previous run left open for this account."""
    sessions = (await client.get("/api/sessions", headers=headers)).json()
    for session in sessions:
        if session["status"] == "active":
            await client.post(
                f"/api/sessions/{session['session_id']}/end", headers=headers
            )


async def start_session(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    *,
    chapter_id: str = DEFAULT_CHAPTER,
    language: str = "en",
) -> str:
    response = await client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": chapter_id, "language": language},
    )
    response.raise_for_status()
    return response.json()["session_id"]


async def next_event(socket, kind: str, timeout: float = 30.0) -> dict:
    """Return the next JSON event of `kind`, skipping everything else."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while True:
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise SystemExit(f"timed out waiting for a {kind} event")
        try:
            raw = await asyncio.wait_for(socket.recv(), timeout=remaining)
        except TimeoutError:
            raise SystemExit(f"timed out waiting for a {kind} event") from None
        event = json.loads(raw)
        if event.get("type") == kind:
            return event
