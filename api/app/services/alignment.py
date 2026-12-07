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

from ..config import Settings
from .word_timing import WordSpan, _distribute

logger = logging.getLogger(__name__)

LISTEN_URL = "https://api.deepgram.com/v1/listen"
ALIGNMENT_VERSION = "stt-nova3-v1"
ENVELOPE_VERSION = "envelope-v1"

# English chapters use the Hinglish companion voice (hi-IN), so the audio is
# Indian classroom English rather than a pure en-IN clip. Explicit en-IN
# returned an empty transcript on some short lines; multilingual mode with
# hints recognizes them. Hindi and Marathi are better served explicitly.
_LANGUAGE_CODES = {
    "en": "multi",
    "hi": "hi",
    "mr": "mr",
    "hinglish": "multi",
}
# A bad key would otherwise make a 156-line compiler wait on every request.
# Once the provider rejects authentication, the rest of the run uses the
# envelope fallback immediately.
_AUTH_FAILED = False


@dataclass(frozen=True)
class Alignment:
    spans: list[WordSpan]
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
    starts: list[int | None],
    source: list[str],
    duration_ms: int,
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
            begin = max(0.0, float(right) - 140.0 * (last - first))
        else:
            begin = float(left)
        if right is None:
            end = min(
                float(duration_ms or begin + 300.0 * (last - first)),
                begin + 300.0 * (last - first),
            )
        else:
            end = float(right)
        # Leave a little air around a dropped word instead of placing it on
        # the previous onset. With one word this centres it between the two
        # known neighbours.
        if right is not None and end - begin > 120.0:
            begin += 60.0
            end -= 60.0
        if end <= begin:
            end = begin + 120.0 * max(1, last - first)
        _distribute(
            source,
            list(range(first, last)),
            begin,
            end,
            output=starts,  # type: ignore[arg-type]
        )
    return True


def map_words(
    source: list[str],
    asr: list[dict],
    duration_ms: int,
    *,
    min_ratio: float = 0.75,
) -> Alignment | None:
    """Map recognized words to the authored tokens by order.

    Equal counts with no insert/delete are the ordinal fast path: position is
    the only key, so a misspelt transcript word still takes its authored
    neighbour's timing. Anything else is aligned by sequence; unmatched source
    words are interpolated, ASR insertions are ignored.
    """
    source = [word for word in source if word and word.strip()]
    asr = [word for word in asr if word and word.get("word")]
    if not source or not asr:
        return None

    raw_starts = [float(entry["start"]) for entry in asr]
    if any(later < earlier - 0.25 for earlier, later in pairwise(raw_starts)):
        return None

    source_keys = [_normalise(word) for word in source]
    asr_keys = [_normalise(str(word["word"])) for word in asr]
    matcher = difflib.SequenceMatcher(
        None, source_keys, asr_keys, autojunk=False
    )
    ratio = matcher.ratio()

    # A one-word line is just that word. ASR may split it ("sun light") or
    # spell it differently; the first onset is still the only sensible mark.
    if len(source) == 1:
        start = round(float(asr[0]["start"]) * 1000.0)
        if duration_ms:
            start = min(start, max(0, duration_ms - 40))
        end = int(duration_ms or (start + 400))
        end = max(start + 40, min(end, duration_ms or end))
        return Alignment(
            spans=[WordSpan(0, source[0], max(0, start), end)],
            method="single",
            ratio=ratio,
        )

    opcodes = matcher.get_opcodes()
    ordinal = (
        len(source) == len(asr)
        and all(
            tag in {"equal", "replace"} and (i2 - i1) == (j2 - j1)
            for tag, i1, i2, j1, j2 in opcodes
        )
        and all(
            _length_close(source_keys[index], asr_keys[index])
            for index in range(len(source))
        )
    )
    # When the counts match and there is no insert/delete, position is the
    # only key: a misheard token ("take sin" for "takes in") still occupies
    # the right slot. Short aligned lines also get a little more room for a
    # merged word ("dal roots" -> "dalroots").
    if ordinal:
        threshold = 0.4
    elif len(source) <= 8:
        threshold = min(min_ratio, 0.7)
    else:
        threshold = min_ratio
    if ratio < threshold:
        return None

    starts: list[int | None] = [None] * len(source)
    if ordinal:
        for index, entry in enumerate(asr):
            starts[index] = round(float(entry["start"]) * 1000.0)
    else:
        for tag, i1, i2, j1, j2 in opcodes:
            if tag in {"equal", "replace"} and (i2 - i1) == (j2 - j1):
                for offset in range(i2 - i1):
                    starts[i1 + offset] = round(
                        float(asr[j1 + offset]["start"]) * 1000.0
                    )
            elif tag == "replace" and i1 < i2 and j1 < j2:
                begin = float(asr[j1]["start"]) * 1000.0
                if j2 < len(asr):
                    end = float(asr[j2]["start"]) * 1000.0
                else:
                    end = min(
                        float(duration_ms or begin + 300.0),
                        begin + 300.0 * (i2 - i1),
                    )
                if end <= begin:
                    end = begin + 120.0 * (i2 - i1)
                _distribute(
                    source,
                    list(range(i1, i2)),
                    begin,
                    end,
                    output=starts,  # type: ignore[arg-type]
                )
            # ASR-only words (insert) are deliberately ignored.
        if not _fill_gaps(starts, source, duration_ms):
            return None

    if any(start is None for start in starts):
        return None

    # Deepgram's onsets can be slightly past the file on the last word, and
    # two words can share a start on fast speech. Keep them inside the clip
    # and strictly ordered; the slice code assumes both.
    previous = -40
    for index, value in enumerate(starts):
        start = max(0, round(float(value)))
        if duration_ms:
            start = min(start, max(0, duration_ms - 40))
        start = max(start, previous + 40)
        starts[index] = start
        previous = start

    end_limit = int(duration_ms or (previous + 300))
    spans: list[WordSpan] = []
    for index, word in enumerate(source):
        start = int(starts[index])
        end = int(starts[index + 1]) if index + 1 < len(source) else end_limit
        end = max(start + 40, min(end, end_limit))
        spans.append(WordSpan(index=index, word=word, start_ms=start, end_ms=end))

    if duration_ms and starts[-1] >= duration_ms + 100:
        return None
    if any(span.end_ms - span.start_ms > 2000 for span in spans):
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

    return Alignment(
        spans=spans,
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
        text.split(),
        words_from_response(payload),
        duration_ms,
        min_ratio=settings.tts_alignment_min_ratio,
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
