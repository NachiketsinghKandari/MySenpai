#!/usr/bin/env python3
"""One command that proves the app actually works.

The submission rule is "it must start and show its main screen without any
secret keys". This script is the check for that sentence: it starts nothing
itself, it only verifies a running instance, and it says PASS or FAIL for each
thing a person would click through.

    python3 scripts/smoke.py                      # http://127.0.0.1:8010
    python3 scripts/smoke.py --base http://localhost:5173   # through nginx
    python3 scripts/smoke.py --base https://demo.example.com

HTTP uses only the standard library, so it runs on a bare Python 3.10+. The
last step opens a WebSocket and needs the `websockets` package (a normal
dependency of the API). Without it that step is reported as SKIP, not FAIL.

Exit code 0 means everything that could run passed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

STUDENT = ("aryan@mysenpai.app", "mysenpai123")
TEACHER = ("meera@mysenpai.app", "mysenpai123")
# Deliberately generic: the point is that the tutor answers, not that this
# answer is correct on the chapter being tested.
ANSWER = "I think it is a process that helps the plant and it is important for life."


class Check:
    def __init__(self) -> None:
        self.results: list[tuple[str, str, str]] = []

    def record(self, name: str, ok: bool, detail: str = "") -> bool:
        self.results.append(("PASS" if ok else "FAIL", name, detail))
        mark = "PASS" if ok else "FAIL"
        line = f"  [{mark}] {name}"
        if detail:
            line += f" — {detail}"
        print(line)
        return ok

    def skip(self, name: str, detail: str = "") -> None:
        self.results.append(("SKIP", name, detail))
        line = f"  [SKIP] {name}"
        if detail:
            line += f" — {detail}"
        print(line)

    def failed(self) -> bool:
        return any(status == "FAIL" for status, _, _ in self.results)


def request(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict | None = None,
    timeout: float = 30.0,
) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload: object = json.loads(raw)
        except json.JSONDecodeError:
            payload = raw[:300]
        return exc.code, payload
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Could not reach {url}\n  {exc.reason}\n"
            "Is the app running? Try:  docker compose up --build"
        ) from exc


def websocket_url(base: str, path: str, token: str) -> str:
    parsed = urllib.parse.urlsplit(base)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    netloc = parsed.netloc or parsed.path
    return f"{scheme}://{netloc}{path}?token={urllib.parse.quote(token)}"


class MissingDependency(Exception):
    """The optional package for one check is not installed."""


async def tutor_reply(base: str, session_id: str, stt_provider: str, token: str) -> tuple[bool, str]:
    """Open the voice socket, answer by text, and wait for the tutor to reply."""
    try:
        import websockets  # type: ignore
    except ImportError as exc:
        raise MissingDependency(
            "pip install websockets to test the tutor loop (everything else still runs)"
        ) from exc

    path = (
        f"/ws/sessions/{session_id}"
        if stt_provider == "browser"
        else f"/ws/pipecat/sessions/{session_id}"
    )
    url = websocket_url(base, path, token)

    async with websockets.connect(url, open_timeout=30, max_size=None) as socket:
        # The live socket holds the first question until the browser can play
        # audio. The smoke test has no microphone; say it is ready explicitly.
        await socket.send(json.dumps({"type": "ready"}))
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 40
        seen: set[str] = set()
        asked = False
        # Wait for the question before answering: the tutor grades the turn
        # against the question it is currently on. The greeting and the
        # question are separate lines, so waiting for the first assistant
        # message would answer before the tutor is ready.
        while loop.time() < deadline and not asked:
            try:
                raw = await asyncio.wait_for(socket.recv(), 15)
            except asyncio.TimeoutError:
                break
            message = json.loads(raw) if isinstance(raw, str) else {}
            text = (message.get("text") or "").strip()
            if message.get("type") == "assistant" and text:
                seen.add(text)
                if "?" in text:
                    asked = True
        if not asked:
            return False, "the tutor never asked a question"
        # ask_current() speaks the question before the socket starts reading
        # input; a short beat keeps the answer out of that same window.
        await asyncio.sleep(0.5)
        await socket.send(
            json.dumps({"type": "transcript", "text": ANSWER, "final": True, "source": "typed"})
        )
        while loop.time() < deadline:
            try:
                raw = await asyncio.wait_for(socket.recv(), 25)
            except asyncio.TimeoutError:
                break
            message = json.loads(raw) if isinstance(raw, str) else {}
            text = (message.get("text") or "").strip()
            if message.get("type") == "assistant" and text and text not in seen:
                await socket.send(json.dumps({"type": "end"}))
                return True, text[:80]
            if message.get("type") == "error":
                return False, str(message.get("message") or "socket error")[:120]
    return False, "no tutor reply within 25s"


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a running MySenpai instance.")
    parser.add_argument(
        "--base",
        default="http://127.0.0.1:8010",
        help="Where the app is served. Use the web port to test the proxy too.",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="Leave the session the test created open.",
    )
    args = parser.parse_args()
    base = args.base.rstrip("/")
    check = Check()

    print(f"MySenpai smoke test — {base}\n")

    status, health = request("GET", f"{base}/api/health")
    check.record("API health", status == 200, f"HTTP {status}")

    status, student = request(
        "POST", f"{base}/api/auth/login", body={"email": STUDENT[0], "password": STUDENT[1]}
    )
    student_token = (student or {}).get("access_token") if isinstance(student, dict) else None
    if not check.record("Student login", status == 200 and bool(student_token), f"HTTP {status}"):
        print("\nDemo data is missing. Delete the database and restart to reseed it.")
        return 1

    status, home = request("GET", f"{base}/api/home", token=student_token)
    chapters = home.get("chapters", []) if isinstance(home, dict) else []
    check.record(
        "Student home lists chapters",
        status == 200 and len(chapters) > 0,
        f"{len(chapters)} chapter(s)",
    )
    if not chapters:
        return 1
    # /api/home nests the chapter: {"chapter": {...}, "subject": {...}}.
    first = chapters[0] or {}
    chapter = first.get("chapter") or first
    chapter_id = chapter.get("id")
    if not chapter_id:
        check.record("Chapter id readable", False, f"unexpected home shape: {list(first)[:6]}")
        return 1

    status, teacher = request(
        "POST", f"{base}/api/auth/login", body={"email": TEACHER[0], "password": TEACHER[1]}
    )
    teacher_token = (teacher or {}).get("access_token") if isinstance(teacher, dict) else None
    if check.record("Teacher login", status == 200 and bool(teacher_token), f"HTTP {status}"):
        status, overview = request("GET", f"{base}/api/teacher/overview", token=teacher_token)
        check.record("Teacher class view loads", status == 200, f"HTTP {status}")

    status, created = request(
        "POST",
        f"{base}/api/sessions",
        token=student_token,
        body={"chapter_id": chapter_id},
    )
    if not check.record(
        "Session starts", status == 200, f"HTTP {status} · {chapter.get('title', chapter_id)}"
    ):
        return 1
    assert isinstance(created, dict)
    session_id = created.get("session_id", "")
    voice = created.get("voice_provider", "?")
    stt = created.get("stt_provider", "?")
    keyless = voice == "browser" or stt == "browser"
    print(f"         voice={voice} stt={stt}")

    try:
        replied, detail = asyncio.run(tutor_reply(base, session_id, stt, student_token))
    except MissingDependency as exc:
        replied, detail = False, str(exc)
        check.skip("Tutor replies to a typed answer", detail)
    except Exception as exc:  # noqa: BLE001 - the smoke test reports, never raises
        replied, detail = False, f"{type(exc).__name__}: {exc}"
        check.record("Tutor replies to a typed answer", replied, detail)
    else:
        check.record("Tutor replies to a typed answer", replied, detail)

    if not args.keep:
        request("POST", f"{base}/api/sessions/{session_id}/end", token=student_token)
        print(f"         ended {session_id}")

    passed = sum(1 for status, _, _ in check.results if status == "PASS")
    total = sum(1 for status, _, _ in check.results if status != "SKIP")
    print()
    if check.failed():
        print(f"Result: FAIL ({passed}/{total} passed)")
        return 1
    mode = "keyless — browser voice and template coaching" if keyless else "full voice — provider keys are set"
    print(f"Result: PASS ({passed}/{total} passed) — {mode}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
