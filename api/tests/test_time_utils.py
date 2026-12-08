from datetime import datetime, timezone

from app.tutor.session.transcripts import label_for, render_text
from app.time_utils import to_local


def test_utc_storage_renders_as_ist():
    moment = datetime(2026, 11, 29, 22, 2, 49, 520685, tzinfo=timezone.utc)
    local = to_local(moment)
    assert local is not None
    assert local.isoformat().startswith("2026-11-30T03:32:49")
    assert local.utcoffset().total_seconds() == 5.5 * 3600


def test_transcript_label_and_text_use_ist_and_show_pauses():
    payload = {
        "student": {"name": "Aryan", "class_level": "Class 7"},
        "chapter": {"title": "Light"},
        "language": "en",
        "timezone": "Asia/Kolkata",
        "started_at": "2026-11-30T03:32:49+05:30",
        "completed_at": "2026-11-30T03:59:20+05:30",
        "xp_earned": 10,
        "turns": [
            {
                "at": "2026-11-30T03:32:50+05:30",
                "speaker": "assistant",
                "text": "Hi Aryan. I am Tara. What are luminous objects?",
            },
            {
                "at": "2026-11-30T03:34:20+05:30",
                "speaker": "student",
                "text": "Um, luminous objects are objects that give out light.",
                "pause_before_ms": 1500,
            },
        ],
    }
    assert label_for(payload) == "Class 7 · Aryan · 2026-11-30 · Light"
    text = render_text(payload)
    assert "Started (IST): 2026-11-30T03:32:49+05:30" in text
    assert "Tara: Hi Aryan" in text
    assert "03:34:20 IST · pause 1.5s" in text
    assert "Um, luminous objects" in text
