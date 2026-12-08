"""The Origin policy shared by both voice sockets.

The browser and Pipecat transports present the same attack surface: a page on
another site can open a WebSocket with the child's token. Keeping the check in
one module means hardening one socket cannot silently leave the other open.
"""

from __future__ import annotations

import re

from ..settings import Settings


def origin_allowed(origin: str | None, settings: Settings) -> bool:
    """Reject a browser page that is not configured to use this API.

    Browsers always send Origin on a WebSocket handshake. Script clients send
    none; auth still gates those, so an absent Origin is accepted.
    """
    if not origin:
        return True
    if origin in settings.cors_origins:
        return True
    regex = settings.allowed_origin_regex
    return bool(regex and re.fullmatch(regex, origin))
