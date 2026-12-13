"""Text shaping shared by the live tutor and the offline audio compiler.

`pause_parts` decides where one spoken line becomes two clips. The live tutor
pushes one `TTSSpeakFrame` per part; the compiler has to split the same way or
every question would miss the cache.
"""

from __future__ import annotations

import re

_PAUSE_BREAK = re.compile(r"^(.{1,72}?[.!?।])\s+(.+)$")


def live_tts_chunks(text: str, *, max_chars: int = 150, min_chars: int = 30) -> list[str]:
    """Split one spoken line for the Sarvam WebSocket without a tiny tail.

    The socket config buffers text below ``min_chars`` and synthesizes in
    chunks up to ``max_chars``; a long line can therefore end in a remainder
    shorter than the buffer minimum, which depends entirely on the server
    flushing it at context end. Split at word boundaries instead, and when
    the last piece would be shorter than ``min_chars``, shift whole words
    back from the previous piece until it is not. A line that is a single
    short piece is returned unchanged: the flush already covers it.
    """
    words = (text or "").split()
    if not words:
        return []
    pieces: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + 1 + len(word) > max_chars:
            pieces.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        pieces.append(current)
    while len(pieces) > 1 and len(pieces[-1]) < min_chars:
        previous = pieces[-2].split()
        if len(previous) <= 1 or len(" ".join(previous[1:])) < 1:
            pieces[-2:] = [" ".join(previous + pieces[-1].split())]
            break
        pieces[-1] = f"{previous[-1]} {pieces[-1]}"
        pieces[-2] = " ".join(previous[:-1])
        if len(pieces[-2]) < min_chars:
            pieces[-2:] = [" ".join(pieces[-2].split() + pieces[-1].split())]
            break
    return pieces


def pause_parts(text: str) -> list[str]:
    """Split one spoken line at a single natural beat.

    Sarvam gives a short breath at a full stop but runs a lead-in straight into
    the question ("You have nitrogen. What about..."). Sending the two halves as
    separate speech frames and waiting between them makes that beat audible
    without turning every sentence into a dramatic pause. A long first sentence
    is left alone; only a short lead-in earns the extra silence.
    """
    text = (text or "").strip()
    match = _PAUSE_BREAK.match(text)
    if not match:
        return [text]
    head, tail = match.group(1).strip(), match.group(2).strip()
    if not tail or len(head.split()) > 9:
        return [text]
    return [head, tail]
