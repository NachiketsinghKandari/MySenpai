"""Word timings for a synthesized clip.

Sarvam's TTS returns audio only, so the timing has to be recovered from the
audio itself. This is the server-side twin of `app/src/lib/wordTiming.ts`:
find the voiced runs with an RMS gate, treat each pause as a phrase boundary,
and distribute the words inside a run by syllable weight. The same algorithm on
both sides keeps the read-along highlight and the cached clip agreeing.

The output is intentionally coarse. It is good to a few tens of milliseconds on
clean TTS, which is enough to replay one word from a cached clip without
synthesizing it again.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .word_marks import WordMarks

FRAME_MS = 20.0
MIN_CLIP_MS = 400.0
MIN_SPAN_MS = 240.0
MIN_REGION_MS = 60.0
MERGE_GAP_MS = 70.0
ENVELOPE_VERSION = "envelope-v1"


def speech_weight(word: str) -> float:
    clean = "".join(ch for ch in (word or "").lower() if ch.isalnum())
    if not clean:
        return 0.6
    latin = len(re.findall(r"[aeiouy]+", clean))
    devanagari = len(re.findall(r"[\u0900-\u097f]", clean))
    syllables = max(1, latin or -(-devanagari // 2) or -(-len(clean) // 3))
    return min(9, syllables) + 0.7


def pause_weight(word: str) -> float:
    if re.search(r"[.!?]$", word or ""):
        return 2.4
    if re.search(r"[,;:]$", word or ""):
        return 1.2
    return 0.0


def _distribute(
    words: list[str],
    indices: list[int],
    start_ms: float,
    end_ms: float,
    *,
    include_pause: bool = False,
    output: list[int] | list[float] | None = None,
    ndigits: int | None = 0,
) -> list[int] | list[float]:
    span = max(1.0, end_ms - start_ms)
    weights = [
        speech_weight(words[index]) + (pause_weight(words[index]) if include_pause else 0.0)
        for index in indices
    ]
    total = sum(weights) or 1.0
    elapsed = 0.0
    if output is None:
        output = [0] * len(words)
    for position, index in enumerate(indices):
        value = start_ms + (elapsed / total) * span
        output[index] = value if ndigits is None else round(value, ndigits)
        elapsed += weights[position]
    return output


def estimate_word_starts(words: list[str], duration_ms: float) -> list[int]:
    """Even, syllable-weighted starts with no audio. The last resort."""
    if not words:
        return []
    total = max(MIN_SPAN_MS, float(duration_ms or 0))
    return _distribute(words, list(range(len(words))), 0.0, total)


def word_starts_from_pcm(
    samples: Sequence[int],
    sample_rate: int,
    words: list[str],
) -> list[int] | None:
    """Recover word starts from 16-bit mono PCM.

    Returns ``None`` when the clip is too short or too quiet to segment, which
    tells the caller to fall back to :func:`estimate_word_starts`.
    """
    if not words or not samples or sample_rate <= 0:
        return None
    total_ms = (len(samples) / sample_rate) * 1000.0
    if total_ms < MIN_CLIP_MS:
        return None

    frame_samples = max(1, round((sample_rate * FRAME_MS) / 1000.0))
    rms: list[float] = []
    for offset in range(0, len(samples), frame_samples):
        chunk = samples[offset : offset + frame_samples]
        if not chunk:
            break
        energy = 0.0
        for value in chunk:
            normalized = value / 32768.0
            energy += normalized * normalized
        rms.append((energy / len(chunk)) ** 0.5)
    if len(rms) < 4:
        return None

    ordered = sorted(rms)
    floor = ordered[int(len(ordered) * 0.1)]
    peak = ordered[int(len(ordered) * 0.95)]
    if peak < 0.004:
        return None
    threshold = max(floor * 2.2, min(peak * 0.14, 0.018), 0.0035)

    regions: list[tuple[float, float]] = []
    opened = -1
    for index, value in enumerate(rms):
        voiced = value > threshold
        if voiced and opened < 0:
            opened = index
        elif not voiced and opened >= 0:
            regions.append((opened * FRAME_MS, index * FRAME_MS))
            opened = -1
    if opened >= 0:
        regions.append((opened * FRAME_MS, len(rms) * FRAME_MS))

    merged: list[list[float]] = []
    for start, end in regions:
        if end - start < MIN_REGION_MS:
            continue
        if merged and start - merged[-1][1] < MERGE_GAP_MS:
            merged[-1][1] = end
        else:
            merged.append([start, end])
    if not merged:
        return None

    first_start = merged[0][0]
    last_end = min(total_ms, merged[-1][1] + 40.0)
    if last_end - first_start < MIN_SPAN_MS:
        return None

    everything = list(range(len(words)))
    global_starts = _distribute(words, everything, first_start, last_end)

    anchors: list[tuple[int, float]] = [(0, first_start)]
    for start, _end in merged[1:]:
        best = -1
        best_distance = float("inf")
        for index in range(1, len(words)):
            distance = abs(global_starts[index] - start)
            if distance < best_distance:
                best_distance = distance
                best = index
        if best > anchors[-1][0] and best_distance < 650:
            anchors.append((best, max(start, anchors[-1][1] + 60)))

    starts = [0] * len(words)
    if len(anchors) > 1:
        anchors.append(
            (len(words), max(last_end, anchors[-1][1] + 120))
        )
        for position in range(len(anchors) - 1):
            from_word, from_time = anchors[position]
            to_word, to_time = anchors[position + 1]
            _distribute(
                words,
                list(range(from_word, to_word)),
                from_time,
                to_time,
                output=starts,
            )
    else:
        _distribute(words, everything, first_start, last_end, output=starts)

    previous = -1
    for index, value in enumerate(starts):
        starts[index] = max(value, previous + 40)
        previous = starts[index]
    return starts


def word_spans(
    words: list[str],
    duration_ms: float,
    samples: list[int] | None = None,
    sample_rate: int = 24000,
    *,
    text: str | None = None,
    source: str = ENVELOPE_VERSION,
) -> WordMarks:
    """Turn word starts into the canonical ``[start, end)`` envelope.

    Every authored token is kept, including punctuation-only ones: filtering
    here would shift every later index against the text the child sees.
    """
    tokens = [str(word) for word in words]
    total = int(max(1.0, float(duration_ms or 0)))
    spans_text = text if text is not None else " ".join(tokens)
    if not tokens:
        return WordMarks.build(
            [],
            [],
            text=spans_text,
            duration_ms=total,
            source=source,
        )

    starts = None
    if samples is not None:
        starts = word_starts_from_pcm(samples, sample_rate, tokens)
    if starts is None:
        starts = estimate_word_starts(tokens, total)

    ends = [
        starts[index + 1] if index + 1 < len(starts) else total
        for index in range(len(starts))
    ]
    return WordMarks.build(
        tokens,
        starts,
        text=spans_text,
        duration_ms=total,
        source=source,
        ends_ms=ends,
    )
