"""Small end-to-end smoke test for the recitation WebSocket.

Run while the API is on http://127.0.0.1:8010:
    .venv\\Scripts\\python.exe scripts\\smoke_voice.py
"""

from __future__ import annotations

import asyncio
import json

import httpx
import websockets

BASE = "http://127.0.0.1:8010"
WS = "ws://127.0.0.1:8010"


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE) as client:
        login = await client.post(
            "/api/auth/login",
            json={"email": "aryan@mysenpai.app", "password": "mysenpai123"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        created = await client.post(
            "/api/sessions",
            headers={"Authorization": f"Bearer {token}"},
            json={"chapter_id": "chp-nutrition", "language": "en"},
        )
        created.raise_for_status()
        session_id = created.json()["session_id"]
        print("session", session_id)

        async with websockets.connect(
            f"{WS}/ws/pipecat/sessions/{session_id}?token={token}",
            max_size=8 * 1024 * 1024,
        ) as socket:
            await send_when_ready(socket)
            await send_when_ready(socket, {"type": "transcript", "text": "Photosynthesis is when plants make food using sunlight, carbon dioxide and water and release oxygen.", "final": True})
            await send_when_ready(socket, {"type": "transcript", "text": "Plants make food using sunlight carbon dioxide and water and release oxygen.", "final": True})
            await send_when_ready(socket, {"type": "transcript", "text": "It releases oxygen.", "final": True})
            await socket.send(json.dumps({"type": "end"}))
            for _ in range(12):
                try:
                    raw = await asyncio.wait_for(socket.recv(), timeout=2)
                except (asyncio.TimeoutError, websockets.ConnectionClosed):
                    break
                event = json.loads(raw)
                print(event.get("type"), event.get("text") or event.get("summary") or "")


async def send_when_ready(socket, message: dict | None = None) -> None:
    if message is None:
        # Wait for the first ready/assistant/question burst.
        for _ in range(4):
            raw = await asyncio.wait_for(socket.recv(), timeout=5)
            event = json.loads(raw)
            print("<-", event.get("type"), event.get("text", "")[:120])
        return
    await socket.send(json.dumps(message))
    for _ in range(5):
        try:
            raw = await asyncio.wait_for(socket.recv(), timeout=5)
        except asyncio.TimeoutError:
            return
        event = json.loads(raw)
        print("<-", event.get("type"), (event.get("text") or "")[:160])
        if event.get("type") == "assistant":
            return


if __name__ == "__main__":
    asyncio.run(main())
