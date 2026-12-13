"""Stream a WAV file into the pipecat socket, as a microphone would.

This is the only check that exercises the real path: Silero VAD -> Deepgram /
Sarvam STT -> the tutor. Typed transcripts skip the first two.

    .venv\\Scripts\\python.exe scripts\\smoke_audio.py C:\\path\\answer.wav
"""

from __future__ import annotations

import asyncio
import base64
import json
import sys
import wave
from pathlib import Path

import httpx
import websockets
from _smoke_common import base_urls, end_active_sessions, login, start_session

BASE, WS = base_urls()
CHUNK_MS = 20
SAMPLE_RATE = 16000


def pcm_chunks(path: Path) -> list[bytes]:
    with wave.open(str(path), "rb") as handle:
        if handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise SystemExit("need mono 16-bit PCM")
        if handle.getframerate() != SAMPLE_RATE:
            raise SystemExit(f"need {SAMPLE_RATE} Hz, got {handle.getframerate()}")
        frames = handle.readframes(handle.getnframes())
    step = SAMPLE_RATE * CHUNK_MS // 1000 * 2
    return [frames[index : index + step] for index in range(0, len(frames), step)]


async def main(path: Path) -> None:
    chunks = pcm_chunks(path)
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as client:
        token, headers = await login(client)
        await end_active_sessions(client, headers)
        session_id = await start_session(client, headers)

    async with websockets.connect(
        f"{WS}/ws/pipecat/sessions/{session_id}?token={token}",
        max_size=16 * 1024 * 1024,
    ) as socket:
        events: list[dict] = []

        async def pump() -> None:
            while True:
                try:
                    raw = await socket.recv()
                except websockets.ConnectionClosed:
                    return
                event = json.loads(raw)
                events.append(event)
                label = event.get("type")
                if label in {"assistant", "transcript.final", "transcript.partial", "speech.start", "speech.end"}:
                    body = event.get("text") or ""
                    heard = event.get("heard")
                    suffix = f"  heard={heard}" if heard else ""
                    print(f"<- {label}: {body[:120]}{suffix}")

        reader = asyncio.create_task(pump())

        # Let Senpai greet and ask before the microphone opens.
        for _ in range(80):
            if any(event.get("type") == "question" and event.get("index") == 0 for event in events):
                break
            await asyncio.sleep(0.1)
        await asyncio.sleep(1.5)

        started = asyncio.get_running_loop().time()
        for chunk in chunks:
            await socket.send(
                json.dumps({"type": "audio", "data": base64.b64encode(chunk).decode("ascii")})
            )
            await asyncio.sleep(CHUNK_MS / 1000)
        spoken = asyncio.get_running_loop().time() - started

        # VAD stop + confirmation + grading + coaching.
        await asyncio.sleep(12)
        reader.cancel()

    finals = [event for event in events if event.get("type") == "transcript.final"]
    ends = [event for event in events if event.get("type") == "speech.end"]
    assistant = [event for event in events if event.get("type") == "assistant"]
    print(f"\nstreamed {spoken:.1f}s -> speech.end x{len(ends)}, transcript.final x{len(finals)}")
    for event in finals:
        print("transcript:", event["text"])
    print("last spoken line:", assistant[-1]["text"] if assistant else "(none)")

    if not ends:
        raise SystemExit("VAD never reported speech")
    if not finals:
        raise SystemExit("no final transcript")
    if len([event for event in finals if event.get("source") in {"deepgram", "sarvam"}]) == 0:
        raise SystemExit("transcript did not come from the configured STT provider")
    if not any(event.get("heard") for event in events if event.get("type") == "transcript.partial"):
        raise SystemExit("no partial transcript carried live point coverage")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: smoke_audio.py <wav>")
    asyncio.run(main(Path(sys.argv[1])))
