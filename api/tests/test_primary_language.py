"""The student picks one content track; Home follows it."""

from __future__ import annotations


def _set(client, headers, language: str) -> None:
    response = client.patch(
        "/api/auth/me",
        json={"primary_language": language},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["primary_language"] == language


def _chapter_ids(client, headers) -> list[str]:
    body = client.get("/api/home", headers=headers).json()
    return [item["chapter"]["id"] for item in body["chapters"]]


def test_hinglish_authored_chapters_stay_in_the_english_track():
    from app.tutor.language.preference import content_languages_for

    assert content_languages_for("en") == ("en", "hinglish")
    assert content_languages_for("hinglish") == ("en", "hinglish")
    assert content_languages_for("hi") == ("hi",)
    assert content_languages_for("mr") == ("mr",)
    assert content_languages_for(None) == ()


def test_english_and_hinglish_tracks_show_only_english_content(client, headers):
    for primary in ("en", "hinglish"):
        _set(client, headers, primary)
        assert _chapter_ids(client, headers) == ["chp-nutrition"]


def test_hindi_track_shows_only_hindi_content(client, headers):
    _set(client, headers, "hi")
    assert _chapter_ids(client, headers) == ["chp-hindi-eidgah"]


def test_marathi_track_shows_only_marathi_content(client, headers):
    _set(client, headers, "mr")
    assert _chapter_ids(client, headers) == ["chp-marathi-bhitra-kutra"]


def test_unset_track_keeps_every_visible_chapter(client, headers):
    body = client.get("/api/home", headers=headers).json()
    ids = [item["chapter"]["id"] for item in body["chapters"]]
    assert set(ids) == {
        "chp-nutrition",
        "chp-hindi-eidgah",
        "chp-marathi-bhitra-kutra",
    }


def test_focus_card_follows_the_track(client, headers):
    _set(client, headers, "hi")
    body = client.get("/api/home", headers=headers).json()
    assert body["focus"]["chapter"]["id"] == "chp-hindi-eidgah"
    assert body["focus"]["chapter"]["language"] == "hi"


def test_the_track_does_not_change_the_chapter_language(client, headers):
    _set(client, headers, "hi")
    created = client.post(
        "/api/sessions",
        json={"chapter_id": "chp-hindi-eidgah"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    assert created.json()["language"] == "hi"
