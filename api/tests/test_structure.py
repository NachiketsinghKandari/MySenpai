"""Guard the package boundaries so the flat services tree does not return."""

from __future__ import annotations

from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def test_the_flat_services_package_is_gone():
    assert not (APP / "services").exists()


def test_the_live_router_does_not_construct_providers_directly():
    source = (APP / "routers" / "pipecat_ws.py").read_text(encoding="utf-8")
    assert "SarvamRealtimeSTTService(" not in source
    assert "NonFinalizingDeepgramSTT(" not in source
    assert "build_live_stt(" in source
    assert "build_live_tts(" in source


def test_language_registry_drives_the_routable_set():
    from app.config import VOICE_LANGUAGES
    from app.tutor.language import LANGUAGES

    assert tuple(LANGUAGES) == VOICE_LANGUAGES


def test_provider_and_tutor_packages_are_where_the_map_says():
    expected = [
        APP / "tutor" / "engine" / "processor.py",
        APP / "tutor" / "pedagogy" / "dialogue.py",
        APP / "tutor" / "language" / "registry.py",
        APP / "providers" / "registry.py",
        APP / "voice" / "assets.py",
        APP / "voice" / "cached.py",
        APP / "core" / "cost.py",
        APP / "platform" / "storage.py",
    ]
    assert all(path.exists() for path in expected)
