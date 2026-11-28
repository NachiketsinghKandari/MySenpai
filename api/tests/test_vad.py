from __future__ import annotations

import pytest

from app.config import Settings
from app.services.vad import create_vad


def test_silero_is_default():
    analyzer = create_vad(Settings())
    assert type(analyzer).__name__ == "SileroVADAnalyzer"


def test_unknown_provider_fails_clearly():
    with pytest.raises(RuntimeError, match="Unknown VAD_PROVIDER"):
        create_vad(Settings(vad_provider="does-not-exist"))


def test_firered_requires_model_dir():
    with pytest.raises(RuntimeError, match="FIRERED_VAD_MODEL_DIR"):
        create_vad(Settings(vad_provider="firered", firered_vad_model_dir=None))
