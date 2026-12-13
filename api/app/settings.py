import json
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from .tutor.language import LANGUAGES

# The routable languages are the language registry's keys. Adding a language is
# one profile module plus one entry in `tutor/language/registry.py`; every
# provider map and the voice catalog derive from it.
VOICE_LANGUAGES = tuple(LANGUAGES)
STT_CHOICES = ("auto", "deepgram", "sarvam", "browser")
TTS_CHOICES = ("auto", "sarvam", "browser")

# The value committed to the repo. Anyone can read it, so a deployment that
# keeps it lets a stranger mint a token for any seeded account.
INSECURE_JWT_SECRET = "dev-only-change-me-please-use-a-64-char-secret"
MIN_PRODUCTION_SECRET_LENGTH = 32


class VoiceConfigError(RuntimeError):
    """Raised when a forced voice provider cannot be honoured.

    The app never silently downgrades a forced provider: a missing key is a
    configuration error the operator must see.
    """


def _clean(value: str | None) -> str:
    return (value or "").strip().lower()


def is_local_env(app_env: str | None) -> bool:
    """True in the development environments (dev, test, local, or unset)."""
    return _clean(app_env) in {"", "dev", "test", "local"}


def _is_local_origin(origin: str) -> bool:
    host = (origin or "").strip().lower()
    if not host:
        return True
    for prefix in ("http://", "https://", "ws://", "wss://"):
        if host.startswith(prefix):
            host = host[len(prefix) :]
            break
    host = host.split("/", 1)[0]
    host = host.rsplit("@", 1)[-1].split(":", 1)[0]
    return host in {"localhost", "127.0.0.1", "0.0.0.0", "[::1]", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MySenpai API"
    # The deploy script stamps the commit here so API and browser logs can be
    # matched to the running release.
    app_version: str = "dev"
    tutor_name: str = "Tara"
    # Every human-facing timestamp is rendered in this zone. The database keeps
    # UTC; only labels, transcripts and API payloads are converted.
    app_timezone: str = "Asia/Kolkata"
    app_env: str = "dev"
    web_origin: str = "http://localhost:5173"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Optional regex for origins that change per deployment: Vercel gives every
    # preview a fresh *.vercel.app host, so an exact list cannot cover them.
    # Example: ^https://mysenpai-[a-z0-9-]+\.vercel\.app$
    allowed_origin_regex: str | None = None

    database_url: str = "sqlite:///./data/mysenpai.db"
    turso_database_url: str | None = None
    turso_auth_token: str | None = None

    jwt_secret: str = "dev-only-change-me-please-use-a-64-char-secret"
    jwt_expires_minutes: int = 60 * 24 * 7

    # Open signup, login and short class codes are the brute-force surfaces.
    # The limiter is in-process (no Redis) and per container; that is enough
    # for the single-container deployment this project targets. Login is
    # keyed by email + IP so one account cannot be sprayed and a shared
    # classroom IP does not lock out every other account.
    register_rate_limit: int = 30
    login_rate_limit: int = 10
    join_rate_limit: int = 10
    rate_limit_window_seconds: int = 600

    voice_provider: str = "auto"
    stt_provider: str = "auto"
    tts_provider: str | None = None
    tts_provider_en: str | None = None
    tts_provider_hi: str | None = None
    tts_provider_hinglish: str | None = None
    tts_provider_mr: str | None = None
    stt_provider_en: str | None = None
    stt_provider_hi: str | None = None
    stt_provider_hinglish: str | None = None
    stt_provider_mr: str | None = None
    vad_provider: str = "silero"
    vad_confidence: float = 0.65
    vad_start_secs: float = 0.2
    vad_stop_secs: float = 0.3
    vad_min_speech_ms: int = 250
    vad_min_volume: float = 0.3
    firered_vad_model_dir: str | None = None
    deepgram_api_key: str | None = None
    deepgram_stt_model: str = "nova-3-general"
    # Flux TTS is the reading page's fallback when Sarvam is not configured.
    # Priya is Deepgram's Indian English female voice, so the fallback still
    # sounds like a teacher instead of the browser's speechSynthesis.
    deepgram_tts_model: str = "flux-priya-en"
    deepgram_tts_speed: float = 1.2
    # Devanagari voices are harder to follow at the English classroom pace.
    # Keep Hindi/Marathi at natural speed; English keeps its faster pace.
    deepgram_tts_speed_indic: float = 1.0
    # Endpointing is the real turn boundary on the English path. Deepgram sets
    # speech_final when it fires. A real Class 7 turn measured on 2026-11-30
    # paused for at most 1.35 s mid-answer, so 2.0 s ends the turn at the last
    # thought rather than several seconds after it. The tutor only accepts a
    # speech_final once the local VAD agrees the child has stopped, so a final
    # that lands mid-answer is accumulated instead of graded.
    deepgram_endpointing_ms: int = 2000
    # Keep "um", "uh", "er" in the transcript. Without this Deepgram removes
    # them, so the saved answer no longer matches what the child actually said.
    deepgram_filler_words: bool = True
    # Nova-3 keyterm prompting: the session boosts the chapter's own key points
    # so "luminous", "translucent" and "photosynthesis" are heard first time.
    deepgram_keyterm: bool = True
    # Extra comma-separated terms on top of the chapter's key points.
    deepgram_keyterm_extra: str = ""
    # One deadline per turn, measured from the actual speech end, never
    # restarted by a late segment (restarting it added 4.1 s to every answer).
    # 2.0 s is the same pause for every provider and every language.
    deepgram_turn_silence_s: float = 2.0
    # The deadline can fire before Deepgram's own final. On a live Marathi
    # turn the first final arrived about 0.7 s after the VAD marked the end,
    # so 0.5 s was still short. Hold the no-final decision long enough for the
    # provider to speak; a resumed child still cancels it.
    stt_final_grace_s: float = 1.0
    # Once a provider final has arrived, only its own short tail segment is
    # outstanding. A second full grace here would add a needless second to
    # every turn, so settle a quarter second and grade the accumulated text.
    stt_final_settle_s: float = 0.25
    # Silence after Senpai stops speaking before the next coaching rung is
    # offered. 0 disables the server-side nudge.
    coach_idle_s: float = 6.0

    sarvam_api_key: str | None = None
    sarvam_stt_model: str = "saaras:v4"
    sarvam_stt_language: str = "auto"
    sarvam_stt_mode: str = "transcribe"
    # Sarvam's own end-of-turn timer. 2.0 s is the one pause number for every
    # provider and every language.
    sarvam_stt_silence_ms: int = 2000
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_tts_speaker: str = "aparna_en_edtech"
    sarvam_tts_language: str = "en-IN"
    sarvam_tts_pace: float = 1.2
    # Hindi and Marathi are easier to follow at natural speed. English keeps
    # the 1.2x classroom pace that was tuned for it.
    sarvam_tts_pace_indic: float = 1.0

    # Cached tutor speech. The daily compiler fills the asset table; a missed
    # line still synthesizes live, so turning this off is a safe rollback.
    tts_cache_enabled: bool = True
    # Build-time word alignment. The compiler sends each generated WAV through
    # Deepgram once and stores the word onsets, so replaying a word is a byte
    # range of the one clip. A failed or low-confidence pass keeps the local
    # PCM estimate, so the compiler never depends on this being available.
    tts_alignment_enabled: bool = True
    tts_alignment_min_ratio: float = 0.75
    tts_alignment_concurrency: int = 8
    # Speech-gated STT. Audio reaches the provider only while the child is
    # speaking plus a tail long enough for endpointing, instead of for the whole
    # session. The stage is local Silero VAD, so barge-in still works.
    stt_gate_enabled: bool = True
    stt_preroll_ms: int = 800
    # Must cover endpointing (2000 ms) plus the local grace (500 ms) plus one
    # provider round trip. At 2400 ms the gate stopped feeding silence 0.2 s
    # after the app's own decision, so Deepgram never got to endpoint a turn.
    stt_tail_ms: int = 3200

    # Rupee rates for the session cost ledger. Defaults are pay-as-you-go
    # rates checked in December 2026; override them when a contract changes.
    tts_inr_per_1k_chars: float = 2.0
    stt_inr_per_minute_sarvam: float = 0.49
    stt_inr_per_minute_deepgram: float = 0.68
    llm_inr_per_call: float = 0.05

    log_level: str = "INFO"

    llm_provider: str = "none"
    openrouter_api_key: str | None = None
    openrouter_model: str = "google/gemini-2.5-flash"
    opencode_api_key: str | None = None
    opencode_base_url: str | None = None

    # OpenAI-compatible LLM used by the live coach and the question/answer
    # extractor. Isoquant and BlazeInfer both expose /chat/completions.
    # `llm_headers` is a JSON object for provider-specific headers, e.g.
    # {"Isoquant-ZDR": "required"}. Stored as a string because env values are
    # strings and pydantic would try to parse a dict from the environment.
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "deepseek-v4.1-flash-1017-fast"
    llm_vision_model: str | None = None
    llm_headers: str | None = None
    # LLM calls must answer inside one pause. "none" disables the reasoning
    # pass, which otherwise burns the token budget before content.
    llm_reasoning_effort: str = "none"
    # Default budget for one structured reply when the caller passes none.
    llm_timeout_s: float = 3.0

    # A pause nudge names the next missing point. It must not fire before the
    # child has said enough for the pause to be a stall rather than a breath.
    pause_nudge_min_words: int = 3
    pause_nudge_cooldown_s: float = 4.0
    # The turn deadline already waits for the pause. Speak the nudge as soon
    # as it decides the child is stalled; a second wait made the tutor feel
    # unresponsive. A child who resumes still cancels the nudge.
    pause_nudge_delay_s: float = 0.0
    # Continuation window sizes, in counted content tokens: how many tokens
    # of overlap to echo, how many new content tokens to speak by default,
    # and the most new content tokens a window may reach when extending past
    # dangling glue. Env-overridable as CONTINUATION_OVERLAP_TOKENS,
    # CONTINUATION_NEW_TOKENS and CONTINUATION_MAX_NEW_TOKENS.
    continuation_overlap_tokens: int = 2
    continuation_new_tokens: int = 2
    continuation_max_new_tokens: int = 4

    # Slot correction: one required word dropped inside an otherwise exact
    # recitation is corrected in place during the pause, before grading.
    slot_correction_enabled: bool = True
    slot_correction_shadow: bool = False
    slot_correction_delay_s: float = 0.35
    slot_correction_max_budget_used: int = 1

    # Optional semantic coverage used by experiments. The recitation grader
    # does not credit a point through the model: the chunk must be exact or an
    # authored accepted variant. Kept so the comparison/pause experiments can
    # still be run without a code change.
    semantic_grader_enabled: bool = True
    semantic_grader_timeout_s: float = 1.2
    # Per-language prompt fragments and subject overlays. Off restores today's
    # four prompt strings byte-for-byte. Env: LLM_PROMPT_FRAGMENTS_ENABLED.
    llm_prompt_fragments_enabled: bool = True
    # Edit-by-instruction suggestions for teacher question corrections. Off
    # returns 503 from the suggest endpoint only; applying a suggestion that
    # was already made stays available. Env: EDIT_BY_INSTRUCTION_ENABLED and
    # EDIT_BY_INSTRUCTION_TIMEOUT_S.
    edit_by_instruction_enabled: bool = True
    edit_by_instruction_timeout_s: float = 30.0
    # Derived-field enrichment (prompt variants and chunk accepts) at import
    # and from the backfill CLI. Off skips every enrichment call; the stored
    # canonical content is never changed by enrichment either way.
    # Env: ENRICHMENT_ENABLED and ENRICHMENT_TIMEOUT_S.
    enrichment_enabled: bool = True
    enrichment_timeout_s: float = 30.0

    # How long after Senpai stops speaking the mic is treated as echoing it.
    echo_guard_ms: int = 1500

    # Object storage. R2 is the system of record for session audio, notes and
    # future uploads. "auto" uses R2 when credentials are present and falls
    # back to local disk for development.
    # How many photographed pages one chapter may include. Vision calls dominate
    # ingestion cost, so this is the env knob. The API caps it at 60.
    chapter_max_pages: int = 60

    object_storage: str = "auto"  # auto | r2 | local | off
    storage_local_dir: str = "./data/storage"
    # Generated speech is read on every turn. Keep a bounded local copy so a
    # warm process reads from disk instead of paying an R2 round trip.
    storage_cache_max_mb: int = 512
    audio_recording_enabled: bool = True
    audio_retention_days: int = 30
    audio_upload_timeout_s: float = 20.0

    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_bucket: str = "mysenpai-audio"
    r2_endpoint: str | None = None
    r2_public_base_url: str | None = None

    # Demo accounts share a password printed in the README. Seeding is a
    # local/test convenience, never a production default.
    seed_demo: bool = False

    @property
    def r2_endpoint_url(self) -> str | None:
        if self.r2_endpoint:
            return self.r2_endpoint.rstrip("/")
        if self.r2_account_id:
            return f"https://{self.r2_account_id}.r2.cloudflarestorage.com"
        return None

    @property
    def r2_configured(self) -> bool:
        return bool(
            self.r2_endpoint_url
            and self.r2_access_key_id
            and self.r2_secret_access_key
            and self.r2_bucket
        )

    @property
    def llm_ready(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)

    @property
    def is_local(self) -> bool:
        """True in the development environments (dev, test, local, or unset)."""
        return is_local_env(self.app_env)

    @property
    def llm_headers_dict(self) -> dict[str, str]:
        if not self.llm_headers:
            return {}
        try:
            parsed = json.loads(self.llm_headers)
        except ValueError:
            return {}
        if not isinstance(parsed, dict):
            return {}
        return {str(key): str(value) for key, value in parsed.items()}

    @property
    def vision_model(self) -> str:
        return self.llm_vision_model or self.llm_model

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def sarvam_ready(self) -> bool:
        """True when Sarvam can be used at all (key present)."""
        return bool(self.sarvam_api_key)

    @property
    def sarvam_stt_ready(self) -> bool:
        return bool(self.sarvam_api_key)

    @property
    def deepgram_ready(self) -> bool:
        return bool(self.deepgram_api_key)

    @property
    def tts_choice(self) -> str:
        """The configured TTS choice, with TTS_PROVIDER winning over the alias."""
        explicit = _clean(self.tts_provider)
        if explicit and explicit != "auto":
            return explicit
        return _clean(self.voice_provider) or "auto"

    @property
    def stt_choice(self) -> str:
        return _clean(self.stt_provider) or "auto"

    def _stt_override(self, language: str) -> str | None:
        return _clean(getattr(self, f"stt_provider_{language}", None)) or None

    def _tts_override(self, language: str) -> str | None:
        return _clean(getattr(self, f"tts_provider_{language}", None)) or None

    def _require_key(
        self,
        provider: str,
        source: str,
        *,
        allowed: tuple[str, ...] = STT_CHOICES,
    ) -> str:
        if provider not in allowed:
            options = ", ".join(allowed)
            raise VoiceConfigError(
                f"Unknown {source}={provider!r}. Use one of: {options}."
            )
        if provider == "browser":
            return "browser"
        if provider == "sarvam":
            if not self.sarvam_api_key:
                raise VoiceConfigError(
                    f"{source}=sarvam but SARVAM_API_KEY is empty. "
                    "Set the key or choose another provider."
                )
            return "sarvam"
        if provider == "deepgram":
            if not self.deepgram_api_key:
                raise VoiceConfigError(
                    f"{source}=deepgram but DEEPGRAM_API_KEY is empty. "
                    "Set the key or choose another provider."
                )
            return "deepgram"
        raise VoiceConfigError(
            f"Unknown {source}={provider!r}. Use auto, deepgram, sarvam, or browser."
        )

    def resolve_tts_provider(self, language: str = "en") -> str:
        """Resolve the TTS provider for a session language.

        Precedence: a per-language override, then TTS_PROVIDER, then auto.
        "auto" keeps the original routing: Sarvam when a key is present, else
        the browser. A forced provider is honoured or raises.
        """
        lang = (language or "en").strip().lower()
        if lang not in VOICE_LANGUAGES:
            lang = "en"

        override = self._tts_override(lang)
        if override and override != "auto":
            return self._require_key(
                override,
                f"TTS_PROVIDER_{lang.upper()}",
                allowed=TTS_CHOICES,
            )

        choice = self.tts_choice
        if choice != "auto":
            return self._require_key(choice, "TTS_PROVIDER", allowed=TTS_CHOICES)

        return "sarvam" if self.sarvam_api_key else "browser"

    def resolve_stt_provider(self, language: str) -> str:
        """Resolve the STT provider for a session language.

        Precedence: a per-language override, then STT_PROVIDER, then auto.
        "auto" keeps the original routing: English to Deepgram, Indic to Sarvam.
        A forced provider is honoured for every language or raises.
        """
        lang = (language or "en").strip().lower()
        if lang not in VOICE_LANGUAGES:
            lang = "en"

        override = self._stt_override(lang)
        if override and override != "auto":
            return self._require_key(
                override,
                f"STT_PROVIDER_{lang.upper()}",
                allowed=STT_CHOICES,
            )

        choice = self.stt_choice
        if choice != "auto":
            return self._require_key(choice, "STT_PROVIDER", allowed=STT_CHOICES)

        if lang == "en":
            if self.deepgram_api_key:
                return "deepgram"
            if self.sarvam_api_key:
                return "sarvam"
            return "browser"
        if self.sarvam_api_key:
            return "sarvam"
        if self.deepgram_api_key:
            return "deepgram"
        return "browser"

    def resolve_voice_providers(self, language: str) -> tuple[str, str]:
        """Return (tts_provider, stt_provider) for a session language."""
        return self.resolve_tts_provider(language), self.resolve_stt_provider(language)

    def voice_config_errors(self) -> list[str]:
        """Every provider problem the operator needs to fix, deduplicated."""
        errors: list[str] = []
        for language in VOICE_LANGUAGES:
            try:
                self.resolve_tts_provider(language)
            except VoiceConfigError as exc:
                message = str(exc)
                if message not in errors:
                    errors.append(message)
        for language in VOICE_LANGUAGES:
            try:
                self.resolve_stt_provider(language)
            except VoiceConfigError as exc:
                message = str(exc)
                if message not in errors:
                    errors.append(message)
        return errors

    def seed_config_errors(self) -> list[str]:
        """Demo accounts share a password published in the repository.

        They are useful for the local demo and tests, but seeding a public
        deployment hands a stranger a teacher login. Refuse to boot outside
        the development environments rather than silently creating them.
        """
        if not self.seed_demo:
            return []
        if self.is_local:
            return []
        return [
            (
                "SEED_DEMO creates accounts with a password published in the "
                "repository. Set APP_ENV=dev or test for a demo, or turn "
                "SEED_DEMO off outside development."
            )
        ]

    def security_config_errors(self) -> list[str]:
        """Problems that make a deployment unsafe to expose.

        The committed JWT secret is public, so anyone who reads the repo can
        mint a token for any account. A deployment is considered exposed when
        it is not dev or when it advertises an origin that is not localhost.
        """
        secret = (self.jwt_secret or "").strip()
        if (
            secret
            and secret != INSECURE_JWT_SECRET
            and len(secret) >= MIN_PRODUCTION_SECRET_LENGTH
        ):
            return []
        origins = [
            item.strip()
            for item in f"{self.web_origin},{self.allowed_origins}".split(",")
            if item.strip()
        ]
        exposed = not self.is_local or any(
            not _is_local_origin(item) for item in origins
        )
        if not exposed:
            return []
        if secret == INSECURE_JWT_SECRET:
            return [
                (
                    "JWT_SECRET is still the value committed to the repository. "
                    "Set a random secret of at least 32 characters before exposing "
                    "this server; otherwise anyone can forge a sign-in token."
                )
            ]
        return [
            (
                "JWT_SECRET is shorter than "
                f"{MIN_PRODUCTION_SECRET_LENGTH} characters. Use a random value."
            )
        ]

    def voice_routing(self) -> dict:
        """A serialisable snapshot of what will be used, for health and logs."""

        def safe(resolver, *args) -> str:
            try:
                return resolver(*args)
            except VoiceConfigError:
                return "unconfigured"

        return {
            "tts": safe(self.resolve_tts_provider),
            "tts_by_language": {
                language: safe(self.resolve_tts_provider, language)
                for language in VOICE_LANGUAGES
            },
            "stt": {
                language: safe(self.resolve_stt_provider, language)
                for language in VOICE_LANGUAGES
            },
            "choice": {"tts": self.tts_choice, "stt": self.stt_choice},
            "vad": _clean(self.vad_provider) or "silero",
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
