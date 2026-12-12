"""Split a transcript into extraction-sized chunks.

Split out of ingestion so the chunking rules can be tested and tuned apart
from the extraction calls that consume them.
"""

from __future__ import annotations

import re

# Aim for roughly a page or two of Hindi per call. Vision dominates the bill,
# but a truncated extraction loses a whole chapter's answers.
EXTRACT_CHUNK_CHARS = 12_000
EXTRACT_OVERLAP_CHARS = 800

# Page markers keep the block they introduce together (see _page_blocks).
_PAGE_MARKER_RE = re.compile(r"(?m)^--- Page .*? ---\s*$")


def _page_blocks(text: str) -> list[str]:
    """Keep each page marker with the block it introduces."""
    matches = list(_PAGE_MARKER_RE.finditer(text))
    if not matches:
        stripped = text.strip()
        return [stripped] if stripped else []
    blocks: list[str] = []
    prefix = text[: matches[0].start()].strip()
    if prefix:
        blocks.append(prefix)
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : end].strip()
        if block:
            blocks.append(block)
    return blocks


def _split_long_text(text: str, limit: int) -> list[str]:
    """Break one oversized paragraph on whitespace, never mid-word if possible."""
    pieces: list[str] = []
    remaining = text.strip()
    while len(remaining) > limit:
        cut = remaining.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        piece = remaining[:cut].strip()
        if piece:
            pieces.append(piece)
        remaining = remaining[cut:].lstrip()
    if remaining:
        pieces.append(remaining)
    return pieces


def _split_oversized_block(block: str, limit: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for paragraph in re.split(r"\n\s*\n", block):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        for piece in _split_long_text(paragraph, limit):
            candidate = f"{current}\n\n{piece}" if current else piece
            if len(candidate) > limit and current:
                chunks.append(current)
                current = piece
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def _overlap_tail(prev: str, overlap: int) -> str:
    """The last `overlap` chars of `prev`, trimmed to a word boundary.

    A leading page marker is dropped so the next chunk does not repeat it.
    """
    if overlap <= 0 or not prev:
        return ""
    start = max(0, len(prev) - overlap)
    tail = prev[start:]
    if start > 0 and not prev[start - 1].isspace() and not tail[0].isspace():
        boundary = next((i for i, char in enumerate(tail) if char.isspace()), None)
        if boundary is None:
            return ""
        tail = tail[boundary + 1:]
    text = tail.strip()
    if not text:
        return ""
    first_line, _, rest = text.partition("\n")
    if _PAGE_MARKER_RE.fullmatch(first_line.strip()):
        text = rest.strip()
    return text


def split_source(
    text: str, *, limit: int | None = None, overlap: int | None = None
) -> list[str]:
    """Split a transcript into extraction calls without cutting a page block.

    Pages are grouped up to `limit` characters (the content budget). A single
    page larger than the limit is split on blank-line paragraphs (or whitespace
    as a last resort). Each later chunk also carries up to `overlap` extra
    characters of context from the end of the previous chunk.
    """
    size = limit or EXTRACT_CHUNK_CHARS
    if size <= 0:
        size = EXTRACT_CHUNK_CHARS
    chunks: list[str] = []
    current = ""
    for block in _page_blocks(text or ""):
        pieces = [block] if len(block) <= size else _split_oversized_block(block, size)
        for piece in pieces:
            if not piece:
                continue
            candidate = f"{current}\n\n{piece}" if current else piece
            if len(candidate) > size and current:
                chunks.append(current)
                current = piece
            else:
                current = candidate
    if current:
        chunks.append(current)
    overlap_chars = EXTRACT_OVERLAP_CHARS if overlap is None else overlap
    if overlap_chars <= 0 or len(chunks) < 2:
        return chunks
    overlapped = [chunks[0]]
    for index, chunk in enumerate(chunks[1:], start=1):
        tail = _overlap_tail(chunks[index - 1], overlap_chars)
        overlapped.append(f"{tail}\n\n{chunk}" if tail else chunk)
    return overlapped


__all__ = [
    "EXTRACT_CHUNK_CHARS",
    "EXTRACT_OVERLAP_CHARS",
    "split_source",
]
