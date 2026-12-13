"""The app-language preference changes copy, never Home content."""

from __future__ import annotations

from app.tutor.language.preference import PRIMARY_LANGUAGES

VISIBLE_CHAPTERS = {
    "chp-nutrition",
    "chp-nutrition-demo",
    "chp-hindi-eidgah",
    "chp-marathi-bhitra-kutra",
}


def _set(client, headers, language: str) -> None:
    response = client.patch(
        "/api/auth/me",
        json={"primary_language": language},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["primary_language"] == language


def _home(client, headers) -> dict:
    response = client.get("/api/home", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _chapter_ids(client, headers) -> list[str]:
    return [item["chapter"]["id"] for item in _home(client, headers)["chapters"]]


def test_the_preference_does_not_filter_home_chapters(client, headers):
    baseline = _chapter_ids(client, headers)
    assert set(baseline) == VISIBLE_CHAPTERS
    assert _home(client, headers)["focus"]["chapter"]["id"] == "chp-nutrition-demo"

    for primary in PRIMARY_LANGUAGES:
        _set(client, headers, primary)
        assert _chapter_ids(client, headers) == baseline
        assert _home(client, headers)["focus"]["chapter"]["id"] == "chp-nutrition-demo"


def test_the_preference_persists_through_profile_patch(client, headers):
    _set(client, headers, "hinglish")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    assert me.json()["primary_language"] == "hinglish"


def test_the_preference_does_not_change_chapter_or_session_language(client, headers):
    _set(client, headers, "hi")
    chapter = client.get("/api/chapters/chp-nutrition", headers=headers)
    assert chapter.status_code == 200, chapter.text
    assert chapter.json()["chapter"]["language"] == "en"

    created = client.post(
        "/api/sessions",
        json={"chapter_id": "chp-nutrition"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    assert created.json()["language"] == "en"
