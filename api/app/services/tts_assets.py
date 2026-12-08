"""Compatibility alias for `app.voice.assets`.

A plain re-export cannot keep `monkeypatch.setattr("app.services.tts_assets.X")`
working: the function reads its own module globals. Aliasing the module object
keeps the old path and the new path the same object during the migration.
"""

import sys

from app.voice import assets as _assets

sys.modules[__name__] = _assets
