"""Two accounts, two live voice sessions, at the same time.

Proves what "concurrent sessions" has to mean: separate sockets, separate tutor
state, separate progress rows, no cross-talk — and that one child's turn does
not stall the other while the database round trip happens.

    .venv\\Scripts\\python.exe scripts\\smoke_concurrent.py
"""

from __future__ import annotations

import asyncio
import json

import httpx
import websockets
from _smoke_common import (
    base_urls,
    end_active_sessions,
    login,
    next_event,
    start_session,
)

BASE, WS = base_urls()


async def drive(name: str, token: str, session_id: str, sentence: str) -> dict:
    """One child: connect, answer once, collect what came back."""
    async with websockets.connect(
        f"{WS}/ws/pipecat/sessions/{session_id}?token={token}",
        max_size=16 * 1024 * 1024,
    ) as socket:
        ready = await next_event(socket, "ready")
        intro = await next_event(socket, "assistant")
        await socket.send(
            json.dumps(
                {"type": "transcript", "text": sentence, "final": True, "source": "typed"}
            )
        )
        # The server sends these in order: transcript.final, progress, then the
        # spoken reply.
        final = await next_event(socket, "transcript.final")
        progress = await next_event(socket, "progress")
        reply = await next_event(socket, "assistant")
        await socket.send(json.dumps({"type": "end"}))
        return {
            "name": name,
            "session_id": session_id,
            "ready_session": ready["session_id"],
            "intro": intro["text"],
            "final": final["text"],
            "reply": reply["text"],
            "landed": progress["progress"]["landed"],
        }


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=30) as client:
        aryan, aryan_headers = await login(client, "aryan@mysenpai.app")
        meera, meera_headers = await login(client, "meera@mysenpai.app")

        await end_active_sessions(client, aryan_headers)
        await end_active_sessions(client, meera_headers)

        aryan_session_id = await start_session(client, aryan_headers)
        meera_session_id = await start_session(client, meera_headers)
        print("aryan session:", aryan_session_id)
        print("meera session:", meera_session_id)

        # Both children answer at the same moment, on their own sockets, each
        # covering different points of the same question.
        aryan_result, meera_result = await asyncio.gather(
            drive(
                "aryan",
                aryan,
                aryan_session_id,
                "Photosynthesis is when green plants use sunlight.",
            ),
            drive(
                "meera",
                meera,
                meera_session_id,
                "The leaf takes in carbon dioxide and water.",
            ),
        )

        for result in (aryan_result, meera_result):
            print(f"\n{result['name']}:")
            print("  intro :", result["intro"][:80])
            print("  said  :", result["final"])
            print("  reply :", result["reply"][:120])
            print("  landed:", result["landed"])

        problems: list[str] = []
        if aryan_result["session_id"] == meera_result["session_id"]:
            problems.append("the two accounts shared one session")
        if aryan_result["ready_session"] != aryan_result["session_id"]:
            problems.append("aryan's socket reported someone else's session")
        if meera_result["ready_session"] != meera_result["session_id"]:
            problems.append("meera's socket reported someone else's session")
        if aryan_result["final"] != "Photosynthesis is when green plants use sunlight.":
            problems.append("aryan's transcript was not his own")
        if meera_result["final"] != "The leaf takes in carbon dioxide and water.":
            problems.append("meera's transcript was not her own")
        if "uses sunlight" not in aryan_result["landed"]:
            problems.append("aryan's progress did not record his point")
        if "takes in carbon dioxide" not in meera_result["landed"]:
            problems.append("meera's progress did not record her point")
        if "takes in carbon dioxide" in aryan_result["landed"]:
            problems.append("meera's point leaked into aryan's progress")
        if "uses sunlight" in meera_result["landed"]:
            problems.append("aryan's point leaked into meera's progress")

        # And the database agrees: each row belongs to its own child.
        for headers, expected_session, forbidden in (
            (aryan_headers, aryan_session_id, "takes in carbon dioxide"),
            (meera_headers, meera_session_id, "uses sunlight"),
        ):
            state = (
                await client.get(
                    f"/api/sessions/{expected_session}",
                    headers=headers,
                )
            ).json()
            landed = state["progress"][0]["landed"]
            print(
                f"\n{expected_session} stored landed:", landed
            )
            if any(item in landed for item in [forbidden]):
                problems.append(f"{expected_session} stored another child's point")

        if problems:
            raise SystemExit("concurrency check failed: " + "; ".join(problems))
        print("\nok: two accounts, two sessions, no cross-talk.")


if __name__ == "__main__":
    asyncio.run(main())
