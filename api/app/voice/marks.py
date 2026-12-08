"""The one canonical shape for word marks.

Every stored clip and every reveal payload carries the same envelope::

    {
      "schema": 2,
      "unit": "ms",
      "epoch": "clip",
      "end": "exclusive",
      "duration_ms": 4310,
      "text_sha256": "9f2c...",
      "token_count": 3,
      "words": [
        {"index": 0, "text": "What", "start_ms": 120, "end_ms": 318}
      ],
    }

``duration_ms`` is the PCM duration of the clip, recomputed from the samples,
never a trusted database column. ``text_sha256`` is the hash of the normalized
authored text, and the tokens are exactly ``normalize_text(text).split()``:
punctuation-only tokens stay, because dropping one would shift every later
index.

Legacy rows stored ``[{"i": 0, "w": "What", "s": 120, "e": 318}]``. The
upgrade is total and idempotent. A legacy ``i`` that disagrees with its
position is corruption, not something to guess around, so it raises
``MarksError``.

Only safe repairs happen here: clamp into the clip, extend a zero-length span,
and nudge equal starts apart by a 1 ms minimum. No word is ever dropped or
reordered.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = 2
UNIT = "ms"
EPOCH = "clip"
END_BOUNDARY = "exclusive"
# These identify how a clip's marks were produced. They describe the marks
# envelope, not the vendor that produced it, so they live with the schema.
ALIGNMENT_VERSION = "stt-nova3-v1"
ENVELOPE_VERSION = "envelope-v1"
MAX_START_OVERSHOOT_MS = 20
MAX_REPAIR_SHIFT_MS = 200
ZERO_LENGTH_REPAIR_MS = 60


class MarksError(ValueError):
    """A stored or produced mark list cannot be made canonical."""


def normalize_text(text: str) -> str:
    """The text whose tokens the envelope describes."""
    return re.sub(r"\s+", " ", (text or "").strip())


def text_sha256(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class WordMark:
    index: int
    text: str
    start_ms: int
    end_ms: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "text": self.text,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
        }


@dataclass(frozen=True)
class WordMarks:
    duration_ms: int
    text_sha256: str
    words: tuple[WordMark, ...]
    source: str
    schema: int = SCHEMA_VERSION

    @property
    def token_count(self) -> int:
        return len(self.words)

    def word(self, index: int) -> WordMark | None:
        if 0 <= index < len(self.words):
            return self.words[index]
        return None

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "unit": UNIT,
            "epoch": EPOCH,
            "end": END_BOUNDARY,
            "duration_ms": self.duration_ms,
            "text_sha256": self.text_sha256,
            "token_count": self.token_count,
            "words": [word.as_dict() for word in self.words],
        }

    @classmethod
    def from_storage(
        cls,
        raw: Any,
        *,
        text: str,
        duration_ms: int,
        source: str,
    ) -> WordMarks:
        """Read a v2 envelope or a legacy list and return canonical marks."""
        return normalise_marks(
            source or "unknown",
            raw,
            text=text,
            duration_ms=duration_ms,
        )

    @classmethod
    def build(
        cls,
        tokens: Sequence[str],
        starts_ms: Sequence[int],
        *,
        text: str,
        duration_ms: int,
        source: str,
        ends_ms: Sequence[int] | None = None,
    ) -> WordMarks:
        """The single constructor every producer uses."""
        token_list = [str(token) for token in tokens]
        expected = normalize_text(text).split()
        if token_list != expected:
            raise MarksError(
                f"{source}: token list disagrees with text "
                f"({len(token_list)} tokens, expected {len(expected)})"
            )
        return _assemble(
            source or "unknown",
            token_list,
            starts_ms,
            ends_ms,
            text=text,
            duration_ms=duration_ms,
        )


def _coerce_ms(value: Any, *, field: str, producer: str) -> int:
    if value is None:
        raise MarksError(f"{producer}: missing {field}")
    if isinstance(value, bool):
        raise MarksError(f"{producer}: {field} is not a number")
    try:
        return round(float(value))
    except (TypeError, ValueError) as exc:
        raise MarksError(f"{producer}: {field} is not a number") from exc


def _assemble(
    producer: str,
    tokens: Sequence[str],
    starts_ms: Sequence[int],
    ends_ms: Sequence[int] | None,
    *,
    text: str,
    duration_ms: int,
) -> WordMarks:
    token_list = tuple(str(token) for token in tokens)
    duration = max(0, _coerce_ms(duration_ms, field="duration_ms", producer=producer))
    digest = text_sha256(text)
    if not token_list:
        return WordMarks(
            duration_ms=duration,
            text_sha256=digest,
            words=(),
            source=producer,
        )
    if duration <= 0:
        raise MarksError(f"{producer}: a non-empty clip needs a positive duration")
    if len(starts_ms) != len(token_list):
        raise MarksError(
            f"{producer}: {len(token_list)} tokens but {len(starts_ms)} starts"
        )
    if ends_ms is not None and len(ends_ms) != len(token_list):
        raise MarksError(
            f"{producer}: {len(token_list)} tokens but {len(ends_ms)} ends"
        )

    raw_starts = [
        _coerce_ms(value, field=f"start_ms[{index}]", producer=producer)
        for index, value in enumerate(starts_ms)
    ]
    raw_ends = (
        [
            _coerce_ms(value, field=f"end_ms[{index}]", producer=producer)
            for index, value in enumerate(ends_ms)
        ]
        if ends_ms is not None
        else None
    )

    # A decreasing raw start is corruption. Equal starts are rounding, and a
    # 1 ms nudge is safe as long as the cumulative shift stays small.
    for index in range(1, len(raw_starts)):
        if raw_starts[index] < raw_starts[index - 1]:
            raise MarksError(
                f"{producer}: non-monotonic start at word {index} "
                f"({raw_starts[index]} < {raw_starts[index - 1]})"
            )

    starts: list[int] = []
    previous = -1
    shifted_total = 0
    for index, raw_start in enumerate(raw_starts):
        if raw_start > duration + MAX_START_OVERSHOOT_MS:
            raise MarksError(
                f"{producer}: start of word {index} ({raw_start}) is past the clip "
                f"({duration} ms)"
            )
        value = min(max(0, raw_start), duration - 1)
        if index and value <= previous:
            needed = previous + 1 - value
            shifted_total += needed
            if shifted_total > MAX_REPAIR_SHIFT_MS:
                raise MarksError(
                    f"{producer}: could not separate word starts by 1 ms "
                    f"within {MAX_REPAIR_SHIFT_MS} ms"
                )
            value += needed
        if value > duration - 1:
            raise MarksError(
                f"{producer}: no room for word {index} inside the clip"
            )
        starts.append(value)
        previous = value

    words: list[WordMark] = []
    for index, token in enumerate(token_list):
        start = starts[index]
        next_start = starts[index + 1] if index + 1 < len(starts) else duration
        end = (
            raw_ends[index]
            if raw_ends is not None
            else next_start
        )
        end = min(end, duration)
        if end <= start:
            end = min(next_start, start + ZERO_LENGTH_REPAIR_MS)
        end = min(end, next_start)
        if end <= start:
            end = min(next_start, start + 1)
        if end <= start or end > duration:
            raise MarksError(
                f"{producer}: word {index} has no valid span inside the clip"
            )
        words.append(
            WordMark(
                index=index,
                text=token,
                start_ms=start,
                end_ms=end,
            )
        )

    return WordMarks(
        duration_ms=duration,
        text_sha256=digest,
        words=tuple(words),
        source=producer,
    )


def _load_raw(raw: Any) -> Any:
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise MarksError("word marks are not valid JSON") from exc
    return raw


def _from_legacy(
    producer: str,
    raw: Sequence[Any],
    *,
    text: str,
    duration_ms: int,
) -> WordMarks:
    tokens = normalize_text(text).split()
    if len(raw) != len(tokens):
        raise MarksError(
            f"{producer}: {len(tokens)} tokens but {len(raw)} legacy marks"
        )
    starts: list[int] = []
    ends: list[int] = []
    for index, item in enumerate(raw):
        if not isinstance(item, Mapping):
            raise MarksError(f"{producer}: legacy mark {index} is not an object")
        if item.get("i") != index:
            raise MarksError(
                f"{producer}: legacy index {item.get('i')!r} at position {index}"
            )
        word = item.get("w")
        if not isinstance(word, str) or word != tokens[index]:
            raise MarksError(
                f"{producer}: legacy word {index} {word!r} disagrees with "
                f"{tokens[index]!r}"
            )
        if item.get("s") is None:
            raise MarksError(f"{producer}: legacy word {index} has no start")
        if item.get("e") is None:
            raise MarksError(f"{producer}: legacy word {index} has no end")
        starts.append(_coerce_ms(item["s"], field=f"s[{index}]", producer=producer))
        ends.append(_coerce_ms(item["e"], field=f"e[{index}]", producer=producer))
    return _assemble(
        producer,
        tokens,
        starts,
        ends,
        text=text,
        duration_ms=duration_ms,
    )


def _from_envelope(
    producer: str,
    raw: Mapping[str, Any],
    *,
    text: str,
    duration_ms: int,
) -> WordMarks:
    if raw.get("schema") != SCHEMA_VERSION:
        raise MarksError(f"{producer}: unsupported marks schema {raw.get('schema')!r}")
    if raw.get("unit") != UNIT:
        raise MarksError(f"{producer}: unknown mark units {raw.get('unit')!r}")
    if raw.get("epoch") != EPOCH or raw.get("end") != END_BOUNDARY:
        raise MarksError(f"{producer}: unsupported mark epoch/boundary")

    tokens = normalize_text(text).split()
    words_raw = raw.get("words")
    if not isinstance(words_raw, Sequence) or isinstance(words_raw, (str, bytes)):
        raise MarksError(f"{producer}: envelope has no word list")
    if len(words_raw) != len(tokens) or raw.get("token_count") != len(tokens):
        raise MarksError(
            f"{producer}: {len(tokens)} tokens but envelope holds "
            f"{len(words_raw)} words / {raw.get('token_count')!r} count"
        )

    starts: list[int] = []
    ends: list[int] = []
    for index, item in enumerate(words_raw):
        if not isinstance(item, Mapping):
            raise MarksError(f"{producer}: mark {index} is not an object")
        if item.get("index") != index:
            raise MarksError(
                f"{producer}: envelope index {item.get('index')!r} at "
                f"position {index}"
            )
        word = item.get("text")
        if not isinstance(word, str) or word != tokens[index]:
            raise MarksError(
                f"{producer}: envelope word {index} {word!r} disagrees with "
                f"{tokens[index]!r}"
            )
        if item.get("start_ms") is None:
            raise MarksError(f"{producer}: envelope word {index} has no start")
        if item.get("end_ms") is None:
            raise MarksError(f"{producer}: envelope word {index} has no end")
        starts.append(
            _coerce_ms(
                item["start_ms"], field=f"start_ms[{index}]", producer=producer
            )
        )
        ends.append(
            _coerce_ms(item["end_ms"], field=f"end_ms[{index}]", producer=producer)
        )
    return _assemble(
        producer,
        tokens,
        starts,
        ends,
        text=text,
        duration_ms=duration_ms,
    )


def normalise_marks(
    producer: str,
    raw: Any,
    *,
    text: str,
    duration_ms: int,
) -> WordMarks:
    """Validate and canonicalise a stored or produced mark list.

    ``producer`` is only a label for diagnostics and the returned ``source``;
    no provider name belongs in the envelope itself. ``duration_ms`` is the
    authoritative PCM duration supplied by the caller.
    """
    raw = _load_raw(raw)
    if isinstance(raw, Mapping):
        return _from_envelope(producer, raw, text=text, duration_ms=duration_ms)
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        return _from_legacy(producer, raw, text=text, duration_ms=duration_ms)
    raise MarksError(f"{producer}: missing or unsupported word marks")


__all__ = [
    "END_BOUNDARY",
    "EPOCH",
    "SCHEMA_VERSION",
    "UNIT",
    "MarksError",
    "WordMark",
    "WordMarks",
    "normalise_marks",
    "normalize_text",
    "text_sha256",
]