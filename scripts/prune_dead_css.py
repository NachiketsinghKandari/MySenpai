#!/usr/bin/env python3
"""Remove class rules that no live page can render.

The live frontend is the graph reachable from ``app/src/App.tsx``. A class is
kept when its name appears in a TypeScript, TSX, or HTML file, or when it is
one of the small set built by a template literal (``avatar-${tone}`` and
friends). Anything else is dead after a page or component is deleted.

Only whole rules are removed. A rule that mixes live and dead selectors is
left untouched, which keeps this conservative: partial-selector editing needs a
real CSS parser and the remaining cost is tiny.

Usage:
    python3 scripts/prune_dead_css.py            # dry run, prints counts
    python3 scripts/prune_dead_css.py --write    # rewrite app/src/styles.css
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "app" / "src" / "styles.css"

# Classes assembled from a variable. Keep the concrete values a page can
# produce, even though the literal class name never appears in the source.
DYNAMIC_CLASSES = {
    "avatar-amber",
    "avatar-coral",
    "avatar-sage",
    "avatar-teal",
    "is-assistant",
    "is-correct",
    "is-missing",
    "is-near",
    "is-student",
    "is-system",
    "is-wrong",
    "tara-large",
    "tara-medium",
    "tara-small",
    "toast-error",
    "toast-info",
    "toast-success",
}

CLASS_RE = re.compile(r"\.([a-zA-Z_][\w-]*)")


def source_blob() -> str:
    files = [
        *sorted((ROOT / "app" / "src").rglob("*.tsx")),
        *sorted((ROOT / "app" / "src").rglob("*.ts")),
        *sorted((ROOT / "app" / "public").rglob("*.html")),
    ]
    index = ROOT / "app" / "index.html"
    if index.exists():
        files.append(index)
    return "\n".join(path.read_text() for path in files)


def _skip_string(text: str, index: int) -> int:
    quote = text[index]
    index += 1
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == quote:
            return index + 1
        index += 1
    return index


def _skip_comment(text: str, index: int) -> int:
    end = text.find("*/", index + 2)
    return len(text) if end < 0 else end + 2


def _skip_ws_comments(text: str, index: int, end: int) -> int:
    while index < end:
        if text[index].isspace():
            index += 1
        elif text.startswith("/*", index):
            index = _skip_comment(text, index)
        else:
            break
    return index


def _matching_brace(text: str, start: int, end: int) -> int:
    depth = 0
    index = start
    while index < end:
        if text.startswith("/*", index):
            index = _skip_comment(text, index)
            continue
        if text[index] in {'"', "'"}:
            index = _skip_string(text, index)
            continue
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return end


def _split_selectors(selector: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    index = 0
    while index < len(selector):
        if selector.startswith("/*", index):
            end = _skip_comment(selector, index)
            current.append(selector[index:end])
            index = end
            continue
        if selector[index] in {'"', "'"}:
            end = _skip_string(selector, index)
            current.append(selector[index:end])
            index = end
            continue
        char = selector[index]
        if char in "([":
            depth += 1
        elif char in ")]":
            depth = max(0, depth - 1)
        elif char == "," and depth == 0:
            parts.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


def _classes(selector: str) -> list[str]:
    return CLASS_RE.findall(selector)


class Pruner:
    def __init__(self, text: str, blob: str) -> None:
        self.text = text
        # Token membership, not substring: "roster-table" must not match
        # inside "studio-roster-table". Class names arrive as whole tokens
        # in className strings, so a word-boundary set is the right test.
        self.tokens = set(re.findall(r"[A-Za-z_][\w-]*", blob))
        self.edits: list[tuple[int, int, str]] = []
        self.removed: list[str] = []

    def _dead(self, selector: str) -> bool:
        names = _classes(selector)
        if not names:
            return False
        return not all(
            name in self.tokens or name in DYNAMIC_CLASSES for name in names
        )

    def walk(self, start: int, end: int) -> tuple[bool, list[tuple[int, int, str]]]:
        local: list[tuple[int, int, str]] = []
        has_live = False
        index = start
        previous_end = start
        while index < end:
            if self.text.startswith("/*", index):
                index = _skip_comment(self.text, index)
                continue
            if self.text[index] in {'"', "'"}:
                index = _skip_string(self.text, index)
                continue
            if self.text[index] != "{":
                index += 1
                continue
            close = _matching_brace(self.text, index, end)
            selector_start = _skip_ws_comments(self.text, previous_end, index)
            prelude = self.text[selector_start:index].strip()
            if prelude.startswith("@"):
                head = prelude.split(None, 1)[0].lower()
                if head in {"@keyframes", "@-webkit-keyframes", "@font-face", "@page"}:
                    has_live = True
                else:
                    child_live, child_edits = self.walk(index + 1, close)
                    if child_live:
                        local.extend(child_edits)
                        has_live = True
                    else:
                        local.append((selector_start, close + 1, ""))
                        self.removed.append(prelude.replace("\n", " ")[:100])
            else:
                selectors = _split_selectors(prelude)
                keep = [selector for selector in selectors if not self._dead(selector)]
                if keep:
                    has_live = True
                else:
                    local.append((selector_start, close + 1, ""))
                    self.removed.append(prelude.replace("\n", " ")[:100])
            index = close + 1
            previous_end = index
        return has_live, local


def main() -> int:
    text = CSS.read_text()
    pruner = Pruner(text, source_blob())
    _, edits = pruner.walk(0, len(text))
    pruner.edits = edits
    removed_lines = sum(text[start:end].count("\n") for start, end, _ in edits)
    print(
        f"{len(edits)} dead rules, {removed_lines} lines removed "
        f"from {text.count(chr(10)) + 1}"
    )
    if "--write" not in sys.argv:
        for name in pruner.removed[:40]:
            print(f"  {name}")
        return 0
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    # Removing an indented rule can leave its leading spaces behind. Strip
    # trailing whitespace first, then collapse the blank runs.
    text = "\n".join(line.rstrip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"
    CSS.write_text(text)
    print("wrote app/src/styles.css")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
