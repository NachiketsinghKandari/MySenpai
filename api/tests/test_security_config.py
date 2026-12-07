from app.config import INSECURE_JWT_SECRET, Settings


def make(**overrides) -> Settings:
    values = {
        "web_origin": "http://localhost:5173",
        "allowed_origins": "http://localhost:5173,http://127.0.0.1:5173",
        "app_env": "dev",
        "jwt_secret": INSECURE_JWT_SECRET,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_local_development_may_keep_the_example_secret():
    assert make().security_config_errors() == []


def test_public_origin_with_the_example_secret_is_refused():
    settings = make(web_origin="https://mysenpai.example.com")
    errors = settings.security_config_errors()
    assert len(errors) == 1
    assert "committed to the repository" in errors[0]


def test_public_via_allowed_origins_is_enough_to_refuse():
    settings = make(
        allowed_origins="https://mysenpai-tutor.vercel.app",
    )
    assert settings.security_config_errors()


def test_a_lan_origin_is_not_local_even_in_dev():
    # The old test set app_env="production", which marks the deployment
    # exposed on its own. It never exercised the LAN-origin branch.
    settings = make(app_env="dev", web_origin="http://192.168.1.20:5173")
    assert settings.security_config_errors()


def test_a_strong_secret_is_accepted_on_a_public_origin():
    settings = make(
        web_origin="https://mysenpai.example.com",
        jwt_secret="p7Fk2mQ9vLx4sT8bN1cR6wY3hJ0dG5aZ",
    )
    assert settings.security_config_errors() == []


def test_a_short_secret_is_refused_on_a_public_origin():
    settings = make(
        web_origin="https://mysenpai.example.com",
        jwt_secret="too-short",
    )
    errors = settings.security_config_errors()
    assert len(errors) == 1
    assert "shorter than" in errors[0]


def test_demo_seed_defaults_off(monkeypatch):
    monkeypatch.delenv("SEED_DEMO", raising=False)
    assert Settings(_env_file=None).seed_demo is False


def test_demo_seed_is_allowed_in_dev_and_test():
    assert make(app_env="dev", seed_demo=True).seed_config_errors() == []
    assert make(app_env="test", seed_demo=True).seed_config_errors() == []


def test_demo_seed_is_refused_outside_dev_and_test():
    errors = make(app_env="production", seed_demo=True).seed_config_errors()
    assert len(errors) == 1
    assert "published" in errors[0]
    assert make(app_env="production", seed_demo=False).seed_config_errors() == []


def test_websocket_origin_must_match_the_configured_pages():
    from app.routers.pipecat_ws import _origin_allowed

    settings = make(
        allowed_origins="https://mysenpai-tutor.vercel.app",
        allowed_origin_regex=r"^https://mysenpai-[a-z0-9-]+\.vercel\.app$",
    )
    assert _origin_allowed("https://mysenpai-tutor.vercel.app", settings)
    assert _origin_allowed("https://mysenpai-git-main.vercel.app", settings)
    assert not _origin_allowed("https://evil.example.com", settings)
    # Scripts and smoke tests do not send an Origin; auth still gates them.
    assert _origin_allowed(None, settings)
