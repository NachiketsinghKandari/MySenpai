"""Jev (System One) decisions for the live tutor.

Jev does not generate text. It answers typed questions about the recitation
state and returns probabilities, so the tutor branches on a number instead of
parsing an LLM reply. Two providers speak the same shape:

* OpenCode Console — ``POST /inference/systemone/v1/systemone``
* OpenRouter — ``POST /api/alpha/decisions``

Neither is a ``/chat/completions`` endpoint.

The rule this service exists to enforce: the decision model says *whether* to
speak, never *what* to say, and never whether the answer is correct. The
recitation ledger and the deterministic grader stay authoritative.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..config import Settings, get_settings

logger = logging.getLogger(__name__)

OPENCODE_URL = "https://opencode.ai/inference/systemone/v1/systemone"
OPENROUTER_URL = "https://openrouter.ai/api/alpha/decisions"

MODES = ("thinking", "reciting", "done", "stuck", "off_topic", "repeating")

# Kept in one place so the prompt and the parser cannot drift. `stuck` is asked
# as well as `mode` because the two disagree on borderline turns; the mapping
# uses `mode` (confidence is the useful signal) and logs the rest for tuning.
QUESTIONS: dict[str, dict[str, Any]] = {
    "complete": {
        "type": "noul",
        # Phrased for a teacher's judgement, not a model-answer match. A good
        # grade-3 answer ("the plant makes its own food using sunlight") scores
        # ~0.77 here; the stricter "complete enough to grade" scored ~0.59 and
        # would have made Tara wait through a correct answer.
        "instructions": "Would a teacher accept this as an answer for this grade?",
    },
    "stuck": {
        "type": "noul",
        "instructions": "Is the child stuck or off track, rather than thinking?",
    },
    "mode": {
        "type": "choice",
        "instructions": "What is the child doing?",
        "criteria": {
            "thinking": "Paused mid-answer but likely to continue.",
            "reciting": "Still producing a fluent answer.",
            "done": "Has finished the answer.",
            "stuck": "Silent and has not produced the next idea.",
            "off_topic": "Talking about something else.",
            "repeating": "Repeating the tutor's words instead of answering.",
        },
    },
}


@dataclass(frozen=True)
class Decision:
    """What the tutor should do, and why. `action` is the only field acted on."""

    action: str  # wait | nudge | grade
    complete: float = 0.0
    stuck: float = 0.0
    mode: str | None = None
    confidence: float = 0.0
    latency_ms: int = 0
    cost: float | None = None
    # True when the call failed and "wait" is not a judgement but a lack of
    # one. Decision mode falls back to the deterministic line in that case.
    degraded: bool = False


def _wait(latency_ms: int, *, degraded: bool = False) -> Decision:
    return Decision("wait", latency_ms=latency_ms, degraded=degraded)


def _noul(answer: object) -> float:
    if not isinstance(answer, dict):
        return 0.0
    try:
        return min(1.0, max(0.0, float(answer.get("noul", 0.0))))
    except (TypeError, ValueError):
        return 0.0


class DecisionGate:
    """One gate per voice session.

    An httpx client is created lazily and reused, so a decision costs one round
    trip after the first. `decide` never raises: every failure becomes "wait".
    """

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self._owns_client = client is None
        self._disabled = False
        mode = (self.settings.decision_mode or "normal").strip().lower()
        if mode not in {"normal", "shadow", "decision"}:
            logger.warning(
                "Unknown DECISION_MODE=%r; using normal.", self.settings.decision_mode
            )
            mode = "normal"
        self.mode = mode
        if self.settings.decision_provider not in {"none", "opencode", "openrouter"}:
            logger.warning(
                "Unknown DECISION_PROVIDER=%r; decisions are off.",
                self.settings.decision_provider,
            )
            self._disabled = True

    @property
    def enabled(self) -> bool:
        return (
            self.mode != "normal"
            and not self._disabled
            and self.settings.decision_ready
        )

    @property
    def interval_s(self) -> float:
        return max(0.1, self.settings.decision_interval_ms / 1000)

    @property
    def _url(self) -> str:
        if self.settings.decision_base_url:
            return self.settings.decision_base_url
        if self.settings.decision_provider == "openrouter":
            return OPENROUTER_URL
        return OPENCODE_URL

    @property
    def _model(self) -> str:
        model = (self.settings.decision_model or "jev-1.14").strip()
        # OpenRouter namespaces decision models (`typesafe/jev-1.14`); OpenCode
        # does not (`jev-1.14`).
        if self.settings.decision_provider == "openrouter" and "/" not in model:
            return f"typesafe/{model}"
        return model

    async def _post(self, payload: dict[str, Any]) -> httpx.Response:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.settings.decision_timeout_s)
        return await self._client.post(
            self._url,
            json=payload,
            headers={"Authorization": f"Bearer {self.settings.decision_key}"},
        )

    async def decide(
        self,
        *,
        question: str,
        expected_ideas: list[str],
        said: str,
        silent_ms: int,
        attempts: int,
        last_tutor_line: str = "",
        already_nudged: str = "",
        language: str = "en",
        grade: str | None = None,
        elapsed_ms: int | None = None,
        segment_count: int = 0,
        pauses_ms: list[int] | None = None,
        repeat_count: int = 1,
    ) -> Decision:
        if not self.enabled:
            return _wait(0)

        state = {
            "language": language,
            "question": question,
            "expected_ideas": [idea for idea in expected_ideas if idea][:6],
            "said": (said or "")[-2000:],
            "silent_ms": int(max(0, silent_ms)),
            "attempts": int(attempts),
            "last_tutor_line": (last_tutor_line or "")[-200:],
            "already_nudged": (already_nudged or "")[-200:],
        }
        if grade:
            state["grade"] = str(grade)
        if elapsed_ms is not None:
            state["elapsed_ms"] = int(max(0, elapsed_ms))
        if segment_count:
            state["segment_count"] = int(segment_count)
        if pauses_ms:
            state["pauses_ms"] = [int(max(0, pause)) for pause in pauses_ms][-5:]
        if repeat_count > 1:
            state["repeat_count"] = int(repeat_count)
        started = time.monotonic()
        try:
            response = await self._post({"model": self._model, "state": state, "questions": QUESTIONS})
        except httpx.TimeoutException:
            return _wait(int((time.monotonic() - started) * 1000), degraded=True)
        except httpx.HTTPError as exc:
            logger.warning("Decision call failed: %s", exc.__class__.__name__)
            return _wait(int((time.monotonic() - started) * 1000), degraded=True)
        latency_ms = int((time.monotonic() - started) * 1000)

        if response.status_code in (401, 403):
            # Bad key or no balance. One log line, then stay quiet for this
            # session instead of retrying on every partial.
            self._disabled = True
            logger.warning(
                "Decision provider rejected the key (HTTP %s); decisions off for this session.",
                response.status_code,
            )
            return _wait(latency_ms, degraded=True)
        if response.status_code >= 400:
            logger.warning(
                "Decision provider returned %s: %s",
                response.status_code,
                response.text[:160].replace("\n", " "),
            )
            return _wait(latency_ms, degraded=True)
        try:
            data = response.json()
        except ValueError:
            logger.warning("Decision provider returned a non-JSON body.")
            return _wait(latency_ms, degraded=True)
        return self._read(data, latency_ms)

    def _read(self, data: dict[str, Any], latency_ms: int) -> Decision:
        answers = data.get("answers") or {}
        complete = _noul(answers.get("complete"))
        stuck = _noul(answers.get("stuck"))
        mode_answer = answers.get("mode") if isinstance(answers.get("mode"), dict) else {}
        mode = mode_answer.get("choice")
        if mode not in MODES:
            mode = None
        try:
            confidence = float(mode_answer.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0

        if complete >= self.settings.decision_complete_threshold:
            action = "grade"
        elif (
            mode in {"stuck", "off_topic", "repeating"}
            and confidence >= self.settings.decision_mode_confidence
        ):
            # `repeating` scores 0.98 confidence; waiting on it is what leaves a
            # child saying the same phrase four times.
            action = "nudge"
        else:
            action = "wait"

        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        cost = usage.get("cost")
        return Decision(
            action=action,
            complete=complete,
            stuck=stuck,
            mode=mode,
            confidence=confidence,
            latency_ms=latency_ms,
            cost=float(cost) if isinstance(cost, (int, float)) else None,
        )

    async def close(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None


__all__ = ["Decision", "DecisionGate", "OPENCODE_URL", "OPENROUTER_URL"]
