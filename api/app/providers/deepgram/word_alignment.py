"""Exact word onsets from the speech we just synthesized.

Sarvam returns audio only. The local envelope estimator in ``word_timing`` is
free and close, but it cannot see a phrase boundary it was not told about and
its word starts drift by a few hundred milliseconds.

This module runs Deepgram over the finished WAV once, at compile time, and
maps the recognized words back to the authored text. Recognition is done by
position, not spelling: ``पावसाळी`` and ``पावसाई`` still occupy the same slot,
so the timing is attached to the authored token even when the transcript
disagrees on a character. Deepgram returns onsets only; the span ends are the
next onset, which is what a slice needs.
"""

from __future__ import annotations

import difflib
import logging
import unicodedata
from dataclasses import dataclass
from itertools import pairwise

import httpx

from ...settings import Settings
from ...tutor.language import LANGUAGES
from ...voice.word_marks import (
    ALIGNMENT_VERSION,
    ENVELOPE_VERSION,
    MarksError,
    WordMark,
    WordMarks,
    normalize_text,
)
from ...voice.word_timing import _distribute

logger = logging.getLogger(__name__)

LISTEN_URL = "https://api.deepgram.com/v1/listen"

# English chapters use the Hinglish companion voice (hi-IN), so the audio is
# Indian classroom English rather than a pure en-IN clip. Explicit en-IN
# returned an empty transcript on some short lines; multilingual mode with
# hints recognizes them. Hindi and Marathi are better served explicitly.
_LANGUAGE_CODES = {code: profile.align_code for code, profile in LANGUAGES.items()}
# A bad key would otherwise make a 156-line compiler wait on every request.
# Once the provider rejects authentication, the rest of the run uses the
# envelope fallback immediately.
_AUTH_FAILED = False


@dataclass(frozen=True)
class Alignment:
    spans: list[WordMark]
    method: str  # "single" | "ordinal" | "aligned"
    ratio: float


def _normalise(word: str) -> str:
    """A comparison key, not something a child ever sees."""
    text = unicodedata.normalize("NFKC", word or "").casefold()
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    kept = "".join(ch for ch in text if ch.isalnum())
    return kept or text.strip()


def _length_close(left: str, right: str, *, buffer: float = 0.25) -> bool:
    """Can two spellings plausibly be the same spoken token?

    A dropped word and an inserted word at another position leave the counts
    equal. Comparing token lengths catches that before the positional fast
    path is allowed: "do" (2) and "make" (4) are not the same slot, while
    "पावसाळी" (7) and "पावसाई" (6) still are.
    """
    if left == right:
        return True
    if not left or not right:
        return False
    if abs(len(left) - len(right)) <= 1:
        return True
    shortest, longest = sorted((len(left), len(right)))
    return shortest / longest >= 1.0 - buffer


def words_from_response(payload: dict) -> list[dict]:
    """Pull ``{word,start,end,confidence}`` out of a Deepgram response.

    A missing or malformed ``words`` list is a normal provider failure, not an
    exception: the caller falls back to the envelope estimate.
    """
    try:
        raw = payload["results"]["channels"][0]["alternatives"][0]["words"]
    except (KeyError, IndexError, TypeError):
        return []
    words: list[dict] = []
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        word = str(item.get("word") or "").strip()
        start = item.get("start")
        if not word or start is None:
            continue
        try:
            start_s = float(start)
            end_s = float(item.get("end") if item.get("end") is not None else start_s)
            confidence = float(item.get("confidence") or 0.0)
        except (TypeError, ValueError):
            continue
        words.append(
            {
                "word": word,
                "start": start_s,
                "end": end_s,
                "confidence": confidence,
            }
        )
    return words


def _fill_gaps(
    starts: list[float | None],
    source: list[str],
    duration_s: float,
) -> bool:
    """Interpolate source words the transcript dropped.

    The transcript can omit a light word. Its neighbours still bracket the
    missing run, so the words are distributed inside that window. If there is
    no anchor at all the alignment is unusable.
    """
    index = 0
    while index < len(starts):
        if starts[index] is not None:
            index += 1
            continue
        first = index
        while index < len(starts) and starts[index] is None:
            index += 1
        last = index
        left = starts[first - 1] if first > 0 else None
        right = starts[last] if last < len(starts) else None
        if left is None and right is None:
            return False
        if left is None:
            begin = max(0.0, float(right) - 0.140 * (last - first))
        else:
            begin = float(left)
        if right is None:
            end = min(
                float(duration_s or begin + 0.300 * (last - first)),
                begin + 0.300 * (last - first),
            )
        else:
            end = float(right)
        # Leave a little air around a dropped word instead of placing it on
        # the previous onset. With one word this centres it between the two
        # known neighbours.
        if right is not None and end - begin > 0.120:
            begin += 0.060
            end -= 0.060
        if end <= begin:
            end = begin + 0.120 * max(1, last - first)
        _distribute(
            source,
            list(range(first, last)),
            begin,
            end,
            output=starts,  # type: ignore[arg-type]
            ndigits=None,
        )
    return True


def _marks_from_seconds(
    tokens: list[str],
    starts_s: list[float],
    ends_s: list[float],
    *,
    text: str | None,
    duration_ms: int,
) -> WordMarks | None:
    """Convert provider seconds once, then let the canonical builder decide."""
    try:
        return WordMarks.build(
            tokens,
            [round(value * 1000.0) for value in starts_s],
            text=text if text is not None else " ".join(tokens),
            duration_ms=duration_ms,
            source=ALIGNMENT_VERSION,
            ends_ms=[round(value * 1000.0) for value in ends_s],
        )
    except MarksError:
        logger.info("Alignment marks rejected by the canonical builder")
        return None


def map_words(
    source: list[str],
    asr: list[dict],
    duration_ms: int,
    *,
    min_ratio: float = 0.75,
    text: str | None = None,
) -> Alignment | None:
    """Map recognized words to the authored tokens by order.

    Equal counts with no insert/delete are the ordinal fast path: position is
    the only key, so a misspelt transcript word still takes its authored
    neighbour's timing. Anything else is aligned by sequence; unmatched source
    words are interpolated, ASR insertions are ignored.

    Deepgram works in seconds. Those values stay in seconds until the end,
    where they are converted once and handed to ``WordMarks.build``.
    """
    # Keep every authored token, punctuation included. Filtering one would
    # shift the indices the client underlines.
    tokens = [str(word) for word in source]
    asr = [word for word in asr if word and word.get("word")]
    if not tokens or not asr:
        return None

    duration_s = max(0.0, float(duration_ms or 0)) / 1000.0
    raw_starts = [float(entry["start"]) for entry in asr]
    if any(later < earlier - 0.25 for earlier, later in pairwise(raw_starts)):
        return None

    source_keys = [_normalise(word) for word in tokens]
    asr_keys = [_normalise(str(word["word"])) for word in asr]
    matcher = difflib.SequenceMatcher(
        None, source_keys, asr_keys, autojunk=False
    )
    ratio = matcher.ratio()

    # A one-word line is just that word. ASR may split it ("sun light") or
    # spell it differently; the first onset is still the only sensible mark.
    if len(tokens) == 1:
        start = max(0.0, float(asr[0]["start"]))
        if duration_ms:
            start = min(start, max(0.0, duration_s - 0.040))
            end = duration_s
        else:
            end = start + 0.400
        end = max(start + 0.040, min(end, duration_s or end))
        marks = _marks_from_seconds(
            tokens,
            [start],
            [end],
            text=text,
            duration_ms=duration_ms or round(end * 1000.0),
        )
        if marks is None:
            return None
        return Alignment(spans=list(marks.words), method="single", ratio=ratio)

    opcodes = matcher.get_opcodes()
    ordinal = (
        len(tokens) == len(asr)
        and all(
            tag in {"equal", "replace"} and (i2 - i1) == (j2 - j1)
            for tag, i1, i2, j1, j2 in opcodes
        )
        and all(
            _length_close(source_keys[index], asr_keys[index])
            for index in range(len(tokens))
        )
    )
    # When the counts match and there is no insert/delete, position is the
    # only key: a misheard token ("take sin" for "takes in") still occupies the
    # right slot. Short aligned lines also get a little more room for a
    # merged word ("dal roots" -> "dalroots").
    if ordinal:
        threshold = 0.4
    elif len(tokens) <= 8:
        threshold = min(min_ratio, 0.7)
    else:
        threshold = min_ratio
    if ratio < threshold:
        return None

    starts: list[float | None] = [None] * len(tokens)
    if ordinal:
        for index, entry in enumerate(asr):
            starts[index] = float(entry["start"])
    else:
        for tag, i1, i2, j1, j2 in opcodes:
            if tag in {"equal", "replace"} and (i2 - i1) == (j2 - j1):
                for offset in range(i2 - i1):
                    starts[i1 + offset] = float(asr[j1 + offset]["start"])
            elif tag == "replace" and i1 < i2 and j1 < j2:
                begin = float(asr[j1]["start"])
                if j2 < len(asr):
                    end = float(asr[j2]["start"])
                else:
                    end = min(
                        duration_s or begin + 0.300,
                        begin + 0.300 * (i2 - i1),
                    )
                if end <= begin:
                    end = begin + 0.120 * (i2 - i1)
                _distribute(
                    tokens,
                    list(range(i1, i2)),
                    begin,
                    end,
                    output=starts,  # type: ignore[arg-type]
                    ndigits=None,
                )
            # ASR-only words (insert) are deliberately ignored.
        if not _fill_gaps(starts, tokens, duration_s):
            return None

    if any(start is None for start in starts):
        return None

    # Deepgram's onsets can be slightly past the file on the last word, and
    # two words can share a start on fast speech. Keep them inside the clip
    # and strictly ordered; the slice code assumes both.
    previous = -0.040
    for index, value in enumerate(starts):
        start = max(0.0, float(value))
        if duration_ms:
            start = min(start, max(0.0, duration_s - 0.040))
        start = max(start, previous + 0.040)
        starts[index] = start
        previous = start

    end_limit = duration_s or (previous + 0.300)
    ends: list[float] = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else end_limit
        end = max(start + 0.040, min(float(end), end_limit))
        ends.append(end)

    if duration_ms and starts[-1] >= duration_s + 0.100:
        return None
    if any(end - start > 2.0 for start, end in zip(starts, ends)):
        return None

    confidences = sorted(
        float(entry.get("confidence") or 0.0)
        for entry in asr
        if entry.get("confidence") is not None
    )
    if confidences:
        median = confidences[len(confidences) // 2]
        if median < 0.5:
            return None

    marks = _marks_from_seconds(
        tokens,
        [float(value) for value in starts],
        ends,
        text=text,
        duration_ms=duration_ms or round(end_limit * 1000.0),
    )
    if marks is None:
        return None
    return Alignment(
        spans=list(marks.words),
        method="ordinal" if ordinal else "aligned",
        ratio=ratio,
    )


async def align_wav(
    text: str,
    wav: bytes,
    language: str,
    settings: Settings,
    duration_ms: int,
    *,
    client: httpx.AsyncClient | None = None,
) -> Alignment | None:
    """Recognize one synthesized line and return authored-word spans.

    Every failure path returns ``None``. A missing key, a provider timeout or
    a transcript that does not match the text must leave the compiler free to
    use the local estimate.
    """
    global _AUTH_FAILED

    if (
        _AUTH_FAILED
        or not settings.tts_alignment_enabled
        or not settings.deepgram_api_key
    ):
        return None
    code = _LANGUAGE_CODES.get((language or "en").strip().lower(), "en-IN")
    params: list[tuple[str, str]] = [
        ("model", settings.deepgram_stt_model),
        ("language", code),
        ("smart_format", "true"),
    ]
    if code == "multi":
        params.extend(
            [("language_hint", "en"), ("language_hint", "hi"), ("language_hint", "mr")]
        )
    headers = {
        "Authorization": f"Token {settings.deepgram_api_key}",
        "Content-Type": "audio/wav",
    }
    try:
        if client is not None:
            response = await client.post(
                LISTEN_URL, params=params, headers=headers, content=wav
            )
        else:
            async with httpx.AsyncClient(timeout=20.0) as http:
                response = await http.post(
                    LISTEN_URL, params=params, headers=headers, content=wav
                )
    except Exception as exc:  # noqa: BLE001 - alignment is best-effort
        logger.warning("Alignment request failed for %r: %s", text[:60], exc)
        return None
    if response.status_code in {401, 402, 403}:
        _AUTH_FAILED = True
        logger.warning(
            "Alignment authentication failed (%s); using envelope marks for the rest of this run.",
            response.status_code,
        )
        return None
    if response.status_code >= 400:
        logger.warning(
            "Alignment failed for %r (%s): %s",
            text[:60],
            response.status_code,
            response.text[:300],
        )
        return None
    try:
        payload = response.json()
    except ValueError:
        logger.warning("Alignment returned non-JSON for %r", text[:60])
        return None
    alignment = map_words(
        normalize_text(text).split(),
        words_from_response(payload),
        duration_ms,
        min_ratio=settings.tts_alignment_min_ratio,
        text=text,
    )
    if alignment is None:
        logger.info("Alignment rejected %r; keeping the envelope marks.", text[:60])
    else:
        logger.debug(
            "Aligned %r (%s, ratio %.2f)",
            text[:60],
            alignment.method,
            alignment.ratio,
        )
    return alignment


__all__ = [
    "ALIGNMENT_VERSION",
    "ENVELOPE_VERSION",
    "Alignment",
    "align_wav",
    "map_words",
    "words_from_response",
]
