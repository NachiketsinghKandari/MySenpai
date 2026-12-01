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

        # 1. Silence gets the cue for the first missing point, not a recap or
        # the answer word.
        silence = await next_event(socket, ASSISTANT, timeout=20)
        check(
            "silence asks the cue",
            silence["text"].rstrip().endswith("?")
            and "still missing" not in silence["text"].lower()
            and "one part" not in silence["text"].lower(),
            silence["text"],
        )

        # 2. A partial answer asks the next cue without naming its answer.
        partial = await say(socket, "Plants make their own food using sunlight.")
        check(
            "partial asks the next cue",
            partial["text"].rstrip().endswith("?")
            and "carbon dioxide" not in partial["text"].lower(),
            partial["text"],
        )

        # 3. "I don't know" models the whole answer and opens the read-along.
        await socket.send(
            json.dumps(
                {
                    "type": TRANSCRIPT,
                    "text": "I don't know.",
                    "final": True,
                    "source": "typed",
                }
            )
        )
        reveal = None
        model = None
        while reveal is None or model is None:
            event = json.loads(await asyncio.wait_for(socket.recv(), timeout=30))
            if event.get("type") == "answer.reveal":
                reveal = event
            elif event.get("type") == ASSISTANT:
                model = event
        print(f"  you: I don't know.\n  senpai: {model['text']}\n")
        check(
            "explicit help models the whole answer",
            "photosynthesis is the process" in model["text"].lower(),
            model["text"],
        )
        check(
            "explicit help opens a say readback",
            reveal.get("mode") == "say",
            str(reveal.get("mode")),
        )

        # 4. Reading it back closes the question and moves on.
        await socket.send(json.dumps({"type": "readback", "text": model["text"]}))
        following = await next_event(socket, ASSISTANT, timeout=20)
        check(
            "the next question follows the readback",
            "chlorophyll" in following["text"].lower(),
            following["text"],
        )

        # 5. The same help works on the fresh question.
        helped = await say(socket, "I don't know.")
        check(
            "explicit help models the next answer too",
            "chlorophyll is the green pigment" in helped["text"].lower(),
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
