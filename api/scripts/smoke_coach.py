"""End-to-end check of the stall ladder over the pipecat voice socket.

Typed transcripts take the same server path as recognised speech, so this
proves the coaching ladder, its persistence and the advance rules without a
microphone. Run with the API on http://127.0.0.1:8010:

    .venv\\Scripts\\python.exe scripts\\smoke_coach.py
"""

from __future__ import annotations

import asyncio
import json
import sys

import httpx
import websockets

BASE = "http://127.0.0.1:8010"
WS = "ws://127.0.0.1:8010"

TRANSCRIPT = "transcript"
ASSISTANT = "assistant"


async def next_event(socket, kind: str, timeout: float = 30.0) -> dict:
    """Return the next JSON event of `kind`, skipping everything else."""
    while True:
        try:
            raw = await asyncio.wait_for(socket.recv(), timeout=timeout)
        except asyncio.TimeoutError:
            raise SystemExit(f"timed out waiting for a {kind} event")
        event = json.loads(raw)
        if event.get("type") == kind:
            return event


async def say(socket, text: str) -> dict:
    await socket.send(json.dumps({"type": TRANSCRIPT, "text": text, "final": True, "source": "typed"}))
    event = await next_event(socket, ASSISTANT)
    print(f"  you: {text}\n  senpai: {event['text']}\n")
    return event


def check(label: str, condition: bool, text: str) -> None:
    mark = "ok  " if condition else "FAIL"
    print(f"{mark} {label}: {text[:120]}")
    if not condition:
        raise SystemExit(f"coaching check failed: {label}")


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as client:
        login = await client.post(
            "/api/auth/login",
            json={"email": "aryan@mysenpai.app", "password": "mysenpai123"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        sessions = (await client.get("/api/sessions", headers=headers)).json()
        for session in sessions:
            if session["status"] == "active":
                await client.post(f"/api/sessions/{session['session_id']}/end", headers=headers)

        created = await client.post(
            "/api/sessions",
            headers=headers,
            json={"chapter_id": "chp-nutrition", "language": "en"},
        )
        created.raise_for_status()
        session_id = created.json()["session_id"]
        print("session", session_id)

    async with websockets.connect(
        f"{WS}/ws/pipecat/sessions/{session_id}?token={token}",
        max_size=16 * 1024 * 1024,
    ) as socket:
        ready = await next_event(socket, "ready")
        print("ready", ready.get("stt_provider"), ready.get("voice_provider"))
        intro = await next_event(socket, ASSISTANT)
        check("intro names the question", "photosynthesis" in intro["text"].lower(), intro["text"])

        # 1. The child says nothing at all. The server nudges after ~6 s.
        silence = await next_event(socket, ASSISTANT, timeout=20)
        check(
            "silence starts the ladder",
            "one part" in silence["text"].lower() or "still missing" in silence["text"].lower(),
            silence["text"],
        )

        # 2. A partial answer names the missing point.
        partial = await say(socket, "Plants make their own food using sunlight.")
        check("partial answer names the gap", "still missing" in partial["text"].lower(), partial["text"])
        check("partial answer asks a cue", partial["text"].rstrip().endswith("?"), partial["text"])

        # 3. The same sentence again escalates instead of looping.
        again = await say(socket, "Plants make their own food using sunlight.")
        check(
            "repeat escalates instead of looping",
            again["text"] != partial["text"] and again["text"].lower().startswith("the next part is"),
            again["text"],
        )

        # 4. A third stall models the answer and asks for the echo.
        model = await say(socket, "I don't know.")
        check("third stall models the answer", "whole answer" in model["text"].lower(), model["text"])

        # 5. An incomplete echo advances with the gaps recorded.
        await socket.send(
            json.dumps(
                {
                    "type": TRANSCRIPT,
                    "text": "Plants use sunlight.",
                    "final": True,
                    "source": "typed",
                }
            )
        )
        advance = await next_event(socket, ASSISTANT)
        check("echo with a gap moves on", advance["text"].lower().startswith("let's move on"), advance["text"])
        following = await next_event(socket, ASSISTANT)
        check("the next question follows", "chlorophyll" in following["text"].lower(), following["text"])

        # 6. On a fresh question, asking for help gives the next part immediately.
        helped = await say(socket, "I don't know.")
        check(
            "explicit help skips to the next part",
            helped["text"].lower().startswith("the next part is"),
            helped["text"],
        )

        await socket.send(json.dumps({"type": "end"}))
        summary = await next_event(socket, "summary", timeout=20)
        print("\nsummary:", summary["summary"]["headline"])
        print("next step:", summary["summary"]["next_step"])


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        raise
