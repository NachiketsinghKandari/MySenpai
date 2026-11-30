from __future__ import annotations

import asyncio
import json

import httpx

from app.config import Settings
from app.services.decisions import OPENCODE_URL, OPENROUTER_URL, DecisionGate


def _settings(**overrides) -> Settings:
    values = {
        "decision_mode": "shadow",
        "decision_provider": "opencode",
        "decision_api_key": "test-key",
        "decision_model": "jev-1.13-free",
        "decision_timeout_s": 0.5,
    }
    values.update(overrides)
    return Settings(**values)


def _gate(handler, **overrides) -> DecisionGate:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return DecisionGate(_settings(**overrides), client=client)


def _decide(gate: DecisionGate, **overrides):
    async def run():
        try:
            return await gate.decide(
                question="What are luminous objects?",
                expected_ideas=["objects that give out light", "candles, bulbs, sun"],
                said="um luminous objects are objects that give out light",
                silent_ms=2400,
                attempts=1,
                **overrides,
            )
        finally:
            await gate.close()

    return asyncio.run(run())


def _answers(complete: float, stuck: float, mode: str, confidence: float) -> dict:
    return {
        "answers": {
            "complete": {"type": "noul", "noul": complete},
            "stuck": {"type": "noul", "noul": stuck},
            "mode": {"type": "choice", "choice": mode, "confidence": confidence},
        },
        "usage": {"cost": 0.00002},
    }


def test_complete_answer_grades_on_the_opencode_endpoint():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=_answers(0.93, 0.11, "done", 0.53))

    decision = _decide(_gate(handler))

    assert decision.action == "grade"
    assert decision.complete == 0.93
    assert decision.mode == "done"
    assert seen["url"] == OPENCODE_URL
    assert seen["auth"] == "Bearer test-key"
    assert seen["body"]["model"] == "jev-1.13-free"
    assert set(seen["body"]["questions"]) == {"complete", "stuck", "mode"}
    assert seen["body"]["state"]["silent_ms"] == 2400


def test_stuck_mode_with_confidence_nudges():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_answers(0.16, 0.64, "stuck", 0.92))

    assert _decide(_gate(handler)).action == "nudge"


def test_off_topic_nudges():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_answers(0.24, 0.75, "off_topic", 0.92))

    assert _decide(_gate(handler)).action == "nudge"


def test_repeating_child_gets_a_nudge():
    """Repeating scores 0.98 confidence; waiting is what leaves them looping."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_answers(0.05, 0.89, "repeating", 0.98))

    assert _decide(_gate(handler)).action == "nudge"


def test_state_carries_grade_timing_and_repeats():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["state"] = json.loads(request.content)["state"]
        return httpx.Response(200, json=_answers(0.80, 0.10, "done", 0.7))

    _decide(
        _gate(handler),
        grade="3",
        elapsed_ms=12000,
        segment_count=3,
        pauses_ms=[900, 1800],
        repeat_count=3,
    )

    state = seen["state"]
    assert state["grade"] == "3"
    assert state["elapsed_ms"] == 12000
    assert state["segment_count"] == 3
    assert state["pauses_ms"] == [900, 1800]
    assert state["repeat_count"] == 3


def test_unsure_mode_waits():
    """A mid-answer pause scored 0.47 confidence: do not interrupt."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_answers(0.52, 0.45, "stuck", 0.47))

    assert _decide(_gate(handler)).action == "wait"


def test_timeout_waits_instead_of_speaking():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    assert _decide(_gate(handler)).action == "wait"


def test_malformed_body_waits():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    assert _decide(_gate(handler)).action == "wait"


def test_rejected_key_latches_the_gate_off():
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(401, json={"error": "bad key"})

    gate = _gate(handler)
    first = _decide(gate)
    second = _decide(gate)

    assert first.action == "wait"
    assert second.action == "wait"
    assert len(calls) == 1
    assert gate.enabled is False


def test_openrouter_namespaces_the_model():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=_answers(0.95, 0.05, "done", 0.7))

    decision = _decide(
        _gate(
            handler,
            decision_provider="openrouter",
            decision_model="jev-1.14",
        )
    )

    assert decision.action == "grade"
    assert seen["url"] == OPENROUTER_URL
    assert seen["body"]["model"] == "typesafe/jev-1.14"


def test_disabled_gate_makes_no_request():
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json=_answers(0.95, 0.05, "done", 0.7))

    decision = _decide(_gate(handler, decision_provider="none"))

    assert decision.action == "wait"
    assert calls == []


def test_normal_mode_makes_no_request_even_with_a_provider():
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json=_answers(0.95, 0.05, "done", 0.7))

    decision = _decide(_gate(handler, decision_mode="normal"))

    assert decision.action == "wait"
    assert calls == []
