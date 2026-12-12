"""Split a transcript into extraction-sized chunks.

Split out of ingestion so the chunking rules can be tested and tuned apart
from the extraction calls that consume them.
"""

from __future__ import annotations

import re

# Aim for roughly a page or two of Hindi per call. Vision dominates the bill,
# but a truncated extraction loses a whole chapter's answers.
EXTRACT_CHUNK_CHARS = 12_000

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


def split_source(text: str, *, limit: int | None = None) -> list[str]:
    """Split a transcript into extraction calls without cutting a page block.

    Pages are grouped up to `limit` characters. A single page larger than the
    limit is split on blank-line paragraphs (or whitespace as a last resort).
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
    return chunks


__all__ = [
    "EXTRACT_CHUNK_CHARS",
    "split_source",
]
