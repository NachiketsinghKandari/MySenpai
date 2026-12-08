"""Compatibility alias for `app.voice.cached`.

See `app.services.tts_assets` for why this is a module alias, not a re-export.
"""

import sys

from app.voice import cached as _cached

sys.modules[__name__] = _cached
