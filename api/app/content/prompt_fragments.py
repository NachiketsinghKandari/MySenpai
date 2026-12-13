"""Prompt-fragment assembly shared by every system-prompt builder.

The language registry carries one optional fragment per task. A builder appends
the fragment (and any style overlay) after its core prompt, or returns the core
prompt untouched when fragments are disabled. One owner keeps the separators
and the on-by-default fallback identical everywhere.
"""

from __future__ import annotations

from app.settings import get_settings


def fragments_enabled(enabled: bool | None = None) -> bool:
    """Explicit argument wins; else settings; else on (pure callers)."""
    if enabled is not None:
        return bool(enabled)
    try:
        return bool(get_settings().llm_prompt_fragments_enabled)
    except Exception:  # noqa: BLE001 - pure callers may have no settings
        return True


def append_parts(core: str, *parts: str) -> str:
    """Append stripped, non-empty parts after the core prompt."""
    kept = [part.strip() for part in parts if part and part.strip()]
    if not kept:
        return core
    return core.rstrip("\n") + "\n\n" + "\n\n".join(kept) + "\n"
