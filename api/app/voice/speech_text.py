"""Text shaping shared by the live tutor and the offline audio compiler.

`pause_parts` decides where one spoken line becomes two clips. The live tutor
pushes one `TTSSpeakFrame` per part; the compiler has to split the same way or
every question would miss the cache.
"""

from __future__ import annotations

import re

_PAUSE_BREAK = re.compile(r"^(.{1,72}?[.!?।])\s+(.+)$")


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
