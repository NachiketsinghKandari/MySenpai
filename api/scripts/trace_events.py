"""Print every event the voice socket sends, with timing, for ~25 seconds.

No audio is streamed, so the tutor is silent and the idle ladder runs. That is
enough to see how many TTS contexts one spoken line produces.

    .venv\\Scripts\\python.exe scripts\\trace_events.py
"""

from __future__ import annotations

import asyncio
import json
import os
import time

import httpx
import websockets

BASE = os.environ.get("MYSENPAI_API", "http://127.0.0.1:8010")
WS = BASE.replace("http://", "ws://").replace("https://", "wss://")


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as client:
        token = (
            await client.post(
                "/api/auth/login",
                json={"email": "aryan@mysenpai.app", "password": "mysenpai123"},
            )
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        sessions = (await client.get("/api/sessions", headers=headers)).json()
        for session in sessions:
            if session["status"] == "active":
                await client.post(f"/api/sessions/{session['session_id']}/end", headers=headers)
        created = (
            await client.post(
                "/api/sessions",
                headers=headers,
                json={"chapter_id": "chp-nutrition", "language": "en"},
            )
        ).json()
        session_id = created["session_id"]

    started = time.monotonic()
    counts: dict[str, int] = {}

    def mark(kind: str, extra: str = "") -> None:
        counts[kind] = counts.get(kind, 0) + 1
        print(f"{(time.monotonic() - started) * 1000:7.0f}ms  {kind:<22} {extra}")

    async with websockets.connect(
        f"{WS}/ws/pipecat/sessions/{session_id}?token={token}",
        max_size=16 * 1024 * 1024,
    ) as socket:
        try:
            while time.monotonic() - started < 45:
                raw = await asyncio.wait_for(socket.recv(), timeout=20)
                event = json.loads(raw)
                kind = event.get("type", "?")
                if kind == "assistant.audio":
                    counts["assistant.audio"] = counts.get("assistant.audio", 0) + 1
                    continue
                if kind == "assistant":
                    mark(kind, repr(event.get("text", ""))[:110])
                elif kind == "question":
                    mark(kind, event["question"]["prompt"][:60])
                else:
                    mark(kind)
        except asyncio.TimeoutError:
            print("(no events for 8s)")
        finally:
            await socket.send(json.dumps({"type": "end"}))

    print("\ncounts:", counts)


if __name__ == "__main__":
    asyncio.run(main())
