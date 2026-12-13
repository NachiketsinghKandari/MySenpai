"""Print every event the voice socket sends, with timing, for ~25 seconds.

No audio is streamed, so the tutor is silent and the idle ladder runs. That is
enough to see how many TTS contexts one spoken line produces.

    .venv\\Scripts\\python.exe scripts\\trace_events.py
"""

from __future__ import annotations

import asyncio
import json
import time

import httpx
import websockets
from _smoke_common import base_urls, end_active_sessions, login, start_session

BASE, WS = base_urls()


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as client:
        token, headers = await login(client)
        await end_active_sessions(client, headers)
        session_id = await start_session(client, headers)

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
