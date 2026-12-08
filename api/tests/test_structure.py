"""Guard the package boundaries so the flat services tree does not return."""

from __future__ import annotations

from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def test_the_flat_services_package_is_gone():
    assert not (APP / "services").exists()


def test_the_live_router_does_not_construct_providers_directly():
    source = (APP / "routers" / "live_tutor_ws.py").read_text(encoding="utf-8")
    assert "SarvamRealtimeSTTService(" not in source
    assert "NonFinalizingDeepgramSTT(" not in source
    assert "build_live_stt(" in source
    assert "build_live_tts(" in source


def test_the_readback_route_does_not_import_vendor_adapters():
    source = (APP / "routers" / "voice_readback.py").read_text(encoding="utf-8")
    assert "providers.sarvam" not in source
    assert "providers.deepgram" not in source
    assert "build_readback_tts(" in source


def test_language_registry_drives_the_routable_set():
    from app.settings import VOICE_LANGUAGES
    from app.tutor.language import LANGUAGES

    assert tuple(LANGUAGES) == VOICE_LANGUAGES


def test_provider_and_tutor_packages_are_where_the_map_says():
    expected = [
        APP / "tutor" / "engine" / "tutor_processor.py",
        APP / "tutor" / "pedagogy" / "grading.py",
        APP / "tutor" / "language" / "registry.py",
        APP / "providers" / "registry.py",
        APP / "voice" / "speech_assets.py",
        APP / "voice" / "cached_speech.py",
        APP / "core" / "session_cost.py",
        APP / "platform" / "object_storage.py",
    ]
    assert all(path.exists() for path in expected)
