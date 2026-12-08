"""External speech providers. One package per vendor.

The registry is imported explicitly (`app.providers.registry`) rather than
eagerly here: provider modules pull in the cached TTS service, which imports the
asset compiler, which imports the alignment provider. Re-exporting the registry
from this `__init__` would close that loop at import time.
"""

from .contracts import SttRequest, TtsRequest

__all__ = ["SttRequest", "TtsRequest"]
