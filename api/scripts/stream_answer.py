"""Speak an answer into the voice socket, at talking pace.

Typed transcripts skip VAD, endpointing and the STT provider. This streams real
PCM at real time, so it exercises the parts that only fail when a human talks:
turn boundaries, the confirmation window, echo, and coaching.

    python scripts/stream_answer.py --text "plants use sunlight and water to make food"
    python scripts/stream_answer.py --text "..." --wpm 55 --pause-at 2.0 --pause-ms 1200
    python scripts/stream_answer.py --text "..." --wpm 100 --barge-text "wait stop"

On macOS the answer is synthesized with `say` at the requested words per minute,
so --wpm is the actual speaking speed. Elsewhere pass --audio answer.wav
(mono, 16-bit, 16 kHz).

Defaults target a local API. Against a deployed one:

    MYSENPAI_API=https://your-api.example.com python scripts/stream_answer.py --text "..."
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import httpx
import websockets

SAMPLE_RATE = 16000
CHUNK_MS = 20
EMAIL = os.environ.get("MYSENPAI_EMAIL", "aryan@mysenpai.app")
PASSWORD = os.environ.get("MYSENPAI_PASSWORD", "mysenpai123")
DEFAULT_CHAPTER = "chp-nutrition"


def synthesize(text: str, wpm: int) -> Path:
    """Render `text` to a 16 kHz mono WAV with the system voice."""
    if not shutil.which("say") or not shutil.which("afconvert"):
        raise SystemExit("No `say`/`afconvert`; pass --audio answer.wav instead.")
    aiff = Path(tempfile.mkstemp(suffix=".aiff")[1])
    wav = Path(tempfile.mkstemp(suffix=".wav")[1])
    subprocess.run(
        ["say", "-r", str(wpm), "-o", str(aiff), text],
        check=True,
    )
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)],
        check=True,
    )
    aiff.unlink(missing_ok=True)
    return wav


def pcm_chunks(path: Path) -> list[bytes]:
    with wave.open(str(path), "rb") as handle:
        if handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise SystemExit("need mono 16-bit PCM")
        if handle.getframerate() != SAMPLE_RATE:
            raise SystemExit(f"need {SAMPLE_RATE} Hz, got {handle.getframerate()}")
        frames = handle.readframes(handle.getnframes())
    step = SAMPLE_RATE * CHUNK_MS // 1000 * 2
    return [frames[i : i + step] for i in range(0, len(frames), step)]


class Timeline:
    def __init__(self) -> None:
        self.started = time.monotonic()
        self.events: list[dict] = []

    def add(self, event: dict) -> None:
        at = time.monotonic() - self.started
        self.events.append({**event, "_at": at})
        kind = event.get("type", "?")
        if kind in {
            "speech.start",
            "speech.end",
            "transcript.partial",
            "transcript.final",
            "assistant",
            "assistant.start",
            "assistant.end",
            "assistant.stop",
            "readback.result",
        }:
            body = event.get("text") or event.get("heard") or ""
            print(f"  t={at:5.2f}s <- {kind}: {body[:90]}", flush=True)

    def of(self, kind: str) -> list[dict]:
        return [event for event in self.events if event.get("type") == kind]


async def wait_for(timeline: Timeline, kind: str, timeout: float) -> dict | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for event in timeline.of(kind):
            return event
        await asyncio.sleep(0.05)
    return None


async def stream(
    socket,
    chunks: list[bytes],
    timeline: Timeline,
    pause_at: float | None = None,
    pause_ms: int = 0,
    tail_ms: int = 0,
) -> float:
    started = time.monotonic()
    paused = False
    for chunk in chunks:
        elapsed = time.monotonic() - started
        if pause_at is not None and not paused and elapsed >= pause_at:
            paused = True
            print(f"  t={elapsed:5.2f}s  [pause {pause_ms} ms]", flush=True)
            await asyncio.sleep(pause_ms / 1000)
        await socket.send(
            json.dumps({"type": "audio", "data": base64.b64encode(chunk).decode("ascii")})
        )
        await asyncio.sleep(CHUNK_MS / 1000)
    # A real microphone keeps streaming silence after the answer. Without this
    # the provider's endpointing has no trailing audio to close the utterance.
    silence = b"\x00\x00" * (SAMPLE_RATE * CHUNK_MS // 1000)
    for _ in range(max(0, tail_ms) // CHUNK_MS):
        await socket.send(
            json.dumps({"type": "audio", "data": base64.b64encode(silence).decode("ascii")})
        )
        await asyncio.sleep(CHUNK_MS / 1000)
    return time.monotonic() - started


def speakable(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / handle.getframerate()


async def settle(timeline: Timeline, quiet: float = 1.2, timeout: float = 20.0) -> None:
    """Wait until Tara has stopped queueing new speech parts.

    One line is sent as several TTS segments (start/end pairs), so waiting for
    the first end can start the answer while she is still mid-question.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        starts = timeline.of("assistant.start")
        ends = timeline.of("assistant.end")
        if starts and ends:
            last = max(starts[-1]["_at"], ends[-1]["_at"])
            if time.monotonic() - timeline.started - last >= quiet:
                return
        await asyncio.sleep(0.1)


def words_of(text: str) -> list[str]:
    return [word for word in "".join(c.lower() if c.isalnum() else " " for c in text).split() if word]


async def main(args: argparse.Namespace) -> int:
    base = args.base.rstrip("/")
    ws_base = base.replace("https://", "wss://").replace("http://", "ws://")

    audio_path = Path(args.audio) if args.audio else synthesize(args.text, args.wpm)
    chunks = pcm_chunks(audio_path)
    seconds = speakable(audio_path)
    words = len(args.text.split())
    print(
        f"answer: {words} words, {seconds:.1f}s audio "
        f"({words / max(seconds, 0.1) * 60:.0f} wpm)",
        flush=True,
    )

    async with httpx.AsyncClient(base_url=base, timeout=60) as client:
        login = await client.post(
            "/api/auth/login", json={"email": EMAIL, "password": PASSWORD}
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        sessions = (await client.get("/api/sessions", headers=headers)).json()
        active = next(
            (
                item
                for item in sessions
                if item.get("status") == "active"
                and item.get("chapter_id") == args.chapter
            ),
            None,
        )
        if active:
            session_id = active["session_id"]
            print(f"reusing active session {session_id}", flush=True)
        else:
            created = await client.post(
                "/api/sessions",
                headers=headers,
                json={"chapter_id": args.chapter, "language": args.language},
            )
            created.raise_for_status()
            session_id = created.json()["session_id"]
            print(f"created session {session_id}", flush=True)

    headers_ws = {"Origin": args.origin} if args.origin else {}
    async with websockets.connect(
        f"{ws_base}/ws/pipecat/sessions/{session_id}?token={token}",
        max_size=16 * 1024 * 1024,
        additional_headers=headers_ws,
    ) as socket:
        timeline = Timeline()

        async def pump() -> None:
            while True:
                try:
                    raw = await socket.recv()
                except websockets.ConnectionClosed:
                    return
                timeline.add(json.loads(raw))

        reader = asyncio.create_task(pump())
        question = await wait_for(timeline, "question", 30)
        if question is None:
            reader.cancel()
            raise SystemExit("no question: the tutor never started")
        print(
            f"question: {question.get('index', '?')}/{question.get('total', '?')}",
            flush=True,
        )
        # Let the greeting and the question finish so the answer is not
        # treated as a barge-in against Tara's own voice.
        await settle(timeline)
        await asyncio.sleep(args.lead_in)

        if args.barge_text:
            print("barge-in:", args.barge_text, flush=True)
            # Start while the question is still being spoken; waiting for
            # quiet would test interrupting silence.
            await asyncio.sleep(0.6)
            barge_chunks = pcm_chunks(synthesize(args.barge_text, args.wpm))
            barge_at = time.monotonic()
            await stream(socket, barge_chunks, timeline)
            stop = None
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline and stop is None:
                stop = next(
                    (
                        event
                        for event in timeline.events
                        if event.get("type") in {"speech.start", "assistant.stop"}
                        and event["_at"] > barge_at - timeline.started
                    ),
                    None,
                )
                await asyncio.sleep(0.05)
            if stop is None:
                reader.cancel()
                raise SystemExit("FAIL: a real interruption did not cut Tara off")
            print(
                f"  ok: {stop['type']} after "
                f"{stop['_at'] - (barge_at - timeline.started):.2f}s",
                flush=True,
            )
            await settle(timeline)
            await asyncio.sleep(args.lead_in)
        else:
            # Let the greeting and the question finish so the answer is not
            # treated as a barge-in against Tara's own voice.
            await settle(timeline)
            await asyncio.sleep(args.lead_in)

        print("speaking answer", flush=True)
        spoken_s = await stream(
            socket, chunks, timeline, args.pause_at, args.pause_ms, args.tail_ms
        )
        print(f"sent {spoken_s:.1f}s of audio", flush=True)

        end = await wait_for(timeline, "speech.end", 10)
        final = await wait_for(timeline, "transcript.final", 10)
        reply = None
        if final is not None:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                later = [
                    event
                    for event in timeline.of("assistant")
                    if event["_at"] > final["_at"]
                ]
                if later:
                    reply = later[0]
                    break
                await asyncio.sleep(0.05)
        reader.cancel()

    failures: list[str] = []
    if end is None:
        failures.append("VAD never reported speech.end")
    if final is None:
        failures.append("no final transcript")
    elif final.get("source") not in {"deepgram", "sarvam"}:
        failures.append(f"final came from {final.get('source')}, not the STT provider")
    if reply is None and final is not None:
        failures.append("Tara did not reply after the answer")

    finals = [event for event in timeline.of("transcript.final")]
    duplicates = [
        later
        for earlier in finals
        for later in finals
        if later is not earlier
        and later.get("text") == earlier.get("text")
        and 0 < later["_at"] - earlier["_at"] < 3
    ]
    if duplicates:
        failures.append(f"the same final was graded twice: {duplicates[0].get('text')[:60]}")

    if final is not None and reply is not None:
        ends_before = [event for event in timeline.of("speech.end") if event["_at"] <= final["_at"]]
        last_end = ends_before[-1] if ends_before else end
        print(
            f"\nturn timing: last speech end -> final "
            f"{final['_at'] - last_end['_at']:.2f}s, "
            f"final -> reply {reply['_at'] - final['_at']:.2f}s",
            flush=True,
        )
    print(f"finals: {len(finals)}, replies: {len(timeline.of('assistant'))}", flush=True)
    if final is not None and final.get("text"):
        heard = set(words_of(final["text"]))
        spoke = words_of(args.text)
        matched = sum(1 for word in spoke if word in heard)
        print(f"hearing: {matched}/{len(spoke)} spoken words recognised", flush=True)
    for event in finals:
        print("  heard:", event.get("text", "")[:200], flush=True)

    if args.end:
        async with httpx.AsyncClient(base_url=base, timeout=60) as client:
            await client.post(f"/api/sessions/{session_id}/end", headers=headers)

    if failures:
        for failure in failures:
            print("FAIL:", failure, flush=True)
        return 1
    print("PASS", flush=True)
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", required=True, help="the answer to speak")
    parser.add_argument("--wpm", type=int, default=100, help="speaking speed (40-180)")
    parser.add_argument(
        "--base",
        default=os.environ.get("MYSENPAI_API", "http://127.0.0.1:8010"),
        help="API base URL",
    )
    parser.add_argument("--chapter", default=DEFAULT_CHAPTER)
    parser.add_argument("--language", default="en")
    parser.add_argument("--lead-in", type=float, default=0.8)
    parser.add_argument("--origin", help="send this Origin header (browser-mode check)")
    parser.add_argument("--audio", help="use this WAV instead of synthesizing")
    parser.add_argument("--pause-at", type=float, help="seconds into the answer to pause")
    parser.add_argument("--pause-ms", type=int, default=1200)
    parser.add_argument(
        "--tail-ms", type=int, default=1500, help="silence to stream after the answer"
    )
    parser.add_argument("--barge-text", help="interrupt Tara with this before answering")
    parser.add_argument(
        "--end", action="store_true", help="close the session when the check finishes"
    )
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(parse_args())))
