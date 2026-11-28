from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MySenpai API"
    app_env: str = "dev"
    web_origin: str = "http://localhost:5173"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = "sqlite:///./data/mysenpai.db"
    turso_database_url: str | None = None
    turso_auth_token: str | None = None

    jwt_secret: str = "dev-only-change-me-please-use-a-64-char-secret"
    jwt_expires_minutes: int = 60 * 24 * 7

    voice_provider: str = "browser"
    stt_provider: str = "browser"
    vad_provider: str = "silero"
    vad_confidence: float = 0.65
    vad_start_secs: float = 0.2
    vad_stop_secs: float = 0.3
    vad_min_volume: float = 0.3
    firered_vad_model_dir: str | None = None
    deepgram_api_key: str | None = None
    deepgram_stt_model: str = "nova-3-general"
    deepgram_stt_language: str = "en-IN"
    deepgram_turn_silence_s: float = 2.0
    deepgram_flux_model: str = "flux-general-multi"
    deepgram_flux_eot_threshold: float = 0.7
    deepgram_flux_eager_eot_threshold: float | None = 0.5
    deepgram_flux_eot_timeout_ms: int = 5000
    deepgram_flux_vad_force_turn_endpoint: bool = False

    # Semantic turn detection. "smart_turn" runs Smart Turn v3.2 locally on the
    # VAD boundary; "off" leaves endpointing to the STT provider. Deepgram Flux
    # owns the turn unless deepgram_flux_vad_force_turn_endpoint is true.
    turn_detector: str = "smart_turn"
    smart_turn_cpu_count: int = 1
    smart_turn_stop_secs: float = 8.0
    turn_stop_timeout_secs: float = 10.0
    turn_stall_cue_secs: float = 3.0
    turn_max_cues: int = 2

    sarvam_api_key: str | None = None
    sarvam_stt_model: str = "saaras:v4"
    sarvam_stt_language: str = "auto"
    sarvam_stt_mode: str = "transcribe"
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_tts_speaker: str = "aparna_en_edtech"
    sarvam_tts_language: str = "en-IN"
    sarvam_tts_pace: float = 0.9

    llm_provider: str = "none"
    openrouter_api_key: str | None = None
    openrouter_model: str = "google/gemini-2.5-flash"
    opencode_api_key: str | None = None
    opencode_base_url: str | None = None

    seed_demo: bool = True

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def sarvam_ready(self) -> bool:
        return bool(self.sarvam_api_key and self.voice_provider == "sarvam")

    @property
    def sarvam_stt_ready(self) -> bool:
        return bool(self.sarvam_api_key and self.stt_provider == "sarvam")

    @property
    def deepgram_ready(self) -> bool:
        return bool(self.deepgram_api_key and self.stt_provider == "deepgram")

    def resolve_voice_providers(self, language: str) -> tuple[str, str]:
        """Return (tts_provider, stt_provider) for a session language.

        Deepgram is used for English STT; Sarvam handles Indic languages and
        remains the TTS provider for every language in this build.
        """
        tts_provider = "sarvam" if self.sarvam_ready else "browser"

        if (
            self.stt_provider == "deepgram"
            and self.deepgram_ready
            and language == "en"
        ):
            stt_provider = "deepgram"
        elif self.sarvam_api_key and self.stt_provider in {"sarvam", "deepgram"}:
            stt_provider = "sarvam"
        else:
            stt_provider = "browser"

        return tts_provider, stt_provider


@lru_cache
def get_settings() -> Settings:
    return Settings()
