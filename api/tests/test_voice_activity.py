from __future__ import annotations

import pytest

from app.settings import Settings
from app.voice.voice_activity import create_vad


def test_silero_is_default():
    from pipecat.audio.vad.silero import SileroVADAnalyzer

    # Do not let the developer's api/.env pin VAD_PROVIDER and make this pass
    # for the wrong reason.
    analyzer = create_vad(Settings(_env_file=None))
    assert isinstance(analyzer, SileroVADAnalyzer)


def test_unknown_provider_fails_clearly():
    with pytest.raises(RuntimeError, match="Unknown VAD_PROVIDER"):
        create_vad(Settings(vad_provider="does-not-exist"))


def test_firered_requires_model_dir():
    with pytest.raises(RuntimeError, match="FIRERED_VAD_MODEL_DIR"):
        create_vad(Settings(vad_provider="firered", firered_vad_model_dir=None))
