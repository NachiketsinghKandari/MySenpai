from __future__ import annotations

from collections.abc import Callable

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADAnalyzer, VADParams

from ..settings import Settings


class TenVadAnalyzer(VADAnalyzer):
    """Pipecat adapter for TEN VAD.

    TEN VAD is fast and 16 kHz-only. Its licence is Apache-2.0 with additional
    Agora conditions, so it is opt-in rather than the default.
    """

    def __init__(self, *, params: VADParams | None = None) -> None:
        super().__init__(sample_rate=16000, params=params)
        try:
            from ten_vad import TenVad
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "TEN VAD is not installed. Run `pip install ten-vad` and set VAD_PROVIDER=ten."
            ) from exc
        self._vad = TenVad(hop_size=160, threshold=0.5)

    def num_frames_required(self) -> int:
        return 160

    def voice_confidence(self, buffer: bytes) -> float:
        import numpy as np

        samples = np.frombuffer(buffer, dtype=np.int16)
        if samples.size != self.num_frames_required():
            return 0.0
        probability, _ = self._vad.process(samples)
        return max(0.0, min(1.0, float(probability)))


class FireRedVadAnalyzer(VADAnalyzer):
    """Pipecat adapter for FireRedVAD's streaming model.

    FireRedVAD is Apache-2.0 but requires torch and a downloaded model
    directory. It is opt-in so the base install stays small.
    """

    def __init__(
        self,
        *,
        model_dir: str,
        params: VADParams | None = None,
    ) -> None:
        super().__init__(sample_rate=16000, params=params)
        try:
            from fireredvad import FireRedStreamVad, FireRedStreamVadConfig
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "FireRedVAD is not installed. Run `pip install fireredvad torch` "
                "and set FIRERED_VAD_MODEL_DIR."
            ) from exc
        if not model_dir:
            raise RuntimeError("FIRERED_VAD_MODEL_DIR is required for VAD_PROVIDER=firered.")
        self._vad = FireRedStreamVad.from_pretrained(
            model_dir,
            FireRedStreamVadConfig(use_gpu=False),
        )

    def num_frames_required(self) -> int:
        return 400  # 25 ms at 16 kHz

    def voice_confidence(self, buffer: bytes) -> float:
        import numpy as np

        samples = np.frombuffer(buffer, dtype=np.int16)
        if samples.size != self.num_frames_required():
            return 0.0
        result = self._vad.detect_frame(samples)
        return float(result.smoothed_prob)


def create_vad(settings: Settings) -> VADAnalyzer:
    """Build the configured VAD analyzer.

    Silero is the default because it is MIT, mature, and already used by
    Pipecat. TEN and FireRed are opt-in alternatives with their own trade-offs.
    """

    provider = (settings.vad_provider or "silero").strip().lower()
    params = VADParams(
        confidence=settings.vad_confidence,
        start_secs=settings.vad_start_secs,
        stop_secs=settings.vad_stop_secs,
        min_volume=settings.vad_min_volume,
    )

    factories: dict[str, Callable[[], VADAnalyzer]] = {
        "silero": lambda: SileroVADAnalyzer(params=params),
        "ten": lambda: TenVadAnalyzer(params=params),
    }

    if provider == "firered":
        if not settings.firered_vad_model_dir:
            raise RuntimeError("FIRERED_VAD_MODEL_DIR is required for VAD_PROVIDER=firered.")
        return FireRedVadAnalyzer(
            model_dir=settings.firered_vad_model_dir,
            params=params,
        )

    factory = factories.get(provider)
    if not factory:
        raise RuntimeError(
            f"Unknown VAD_PROVIDER={provider!r}. Use silero, ten, or firered."
        )
    return factory()


__all__ = ["create_vad", "TenVadAnalyzer", "FireRedVadAnalyzer"]
