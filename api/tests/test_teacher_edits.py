"""Edit-by-instruction: propose writes nothing; apply is gated and audited."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.content.edit_instruction import content_snapshot, snapshot_fingerprint
from app.database import SessionLocal
from app.database_models import Chapter, Question, QuestionEdit
from factories import settings as make_settings

BASE_PROMPT = "What is a control in an experiment?"
BASE_ANSWER = "A control does not change. It stays the same throughout the experiment."
BASE_POINTS = ["does not change", "stays the same"]
SEEDED_TRAPS = [{"wrong_claim": "A control changes every time.", "correction": "It stays the same."}]


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _chunks() -> list[dict]:
    return [
        {
            "label": "does not change",
            "accepts": ["does not change", "never changes"],
            "spoken": "does not change",
        },
        {
            "label": "stays the same",
            "accepts": ["stays the same"],
            "spoken": "stays the same",
        },
    ]


def _compare_chunks() -> list[dict]:
    return [
        {
            "label": "Control: stays the same",
            "accepts": ["stays the same"],
            "spoken": "stays the same",
            "group": "Control",
            "side": "left",
            "pair": 1,
        },
        {
            "label": "Variable: changes",
            "accepts": ["changes"],
            "spoken": "changes",
            "group": "Variable",
            "side": "right",
            "pair": 1,
        },
    ]


@pytest.fixture
def make_chapter():
    created: list[str] = []
    counter = {"n": 0}

    def _make(
        *,
        teacher_id: str | None = "usr-meera",
        visibility: str = "class",
        language: str = "en",
        prompt: str = BASE_PROMPT,
        answer: str = BASE_ANSWER,
        key_points: list[str] | None = None,
        chunks: list[dict] | None = None,
        kind: str = "recall",
        traps: list | None = None,
        follow_up: str | None = None,
    ) -> tuple[str, str]:
        counter["n"] += 1
        chapter_id = f"chp-instr-test-{counter['n']}"
        question_id = f"q-instr-test-{counter['n']}"
        with SessionLocal() as db:
            db.add(
                Chapter(
                    id=chapter_id,
                    subject_id="sub-science-7",
                    class_level="Class 7",
                    title="An instruction-edit chapter",
                    summary="",
                    language=language,
                    published=True,
                    teacher_id=teacher_id,
                    visibility=visibility,
                    sort_order=96,
                )
            )
            db.add(
                Question(
                    id=question_id,
                    chapter_id=chapter_id,
                    number=1,
                    kind=kind,
                    prompt=prompt,
                    expected_answer=answer,
                    recall_chunks=chunks if chunks is not None else _chunks(),
                    key_points=key_points if key_points is not None else list(BASE_POINTS),
                    traps=traps if traps is not None else [],
                    follow_up=follow_up,
                )
            )
            db.commit()
        created.append(chapter_id)
        return chapter_id, question_id

    yield _make

    with SessionLocal() as db:
        for chapter_id in created:
            chapter = db.get(Chapter, chapter_id)
            if chapter:
                db.delete(chapter)
        db.commit()


def _row(question_id: str) -> dict:
    with SessionLocal() as db:
        question = db.get(Question, question_id)
        assert question is not None
        return {
            "prompt": question.prompt,
            "expected_answer": question.expected_answer,
            "recall_chunks": question.recall_chunks,
            "key_points": question.key_points,
            "kind": question.kind,
            "traps": question.traps,
            "follow_up": question.follow_up,
            "required_words": question.required_words,
            "origin": question.origin,
            "content_version": question.content_version,
        }


def _edits(question_id: str) -> list[QuestionEdit]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(QuestionEdit).where(QuestionEdit.question_id == question_id)
            ).all()
        )


def _install_fake(monkeypatch, reply):
    calls: list[dict] = []

    async def fake_chat_json(system, user, **kwargs):
        calls.append({"system": system, "user": user, "kwargs": kwargs})
        return reply() if callable(reply) else reply

    monkeypatch.setattr("app.content.edit_instruction.chat_json", fake_chat_json)
    return calls


def _ready_settings(monkeypatch, **overrides):
    if "llm_base_url" not in overrides:
        overrides["llm_base_url"] = "https://llm.test/v1"
    if "llm_api_key" not in overrides:
        overrides["llm_api_key"] = "llm-test-key"
    settings = make_settings(**overrides)
    assert settings.llm_ready
    monkeypatch.setattr("app.routers.teacher_edits.get_settings", lambda: settings)
    return settings


def _propose_url(chapter_id: str, question_id: str) -> str:
    return (
        f"/api/teacher/chapters/{chapter_id}/questions/{question_id}"
        "/edit-by-instruction"
    )


def _apply_url(chapter_id: str, question_id: str) -> str:
    return f"/api/teacher/chapters/{chapter_id}/questions/{question_id}/apply"


def _propose(client, headers, chapter_id, question_id, instruction="Make it shorter."):
    return client.post(
        _propose_url(chapter_id, question_id),
        headers=headers,
        json={"instruction": instruction},
    )


def _apply_payload(out: dict, **overrides) -> dict:
    payload = {
        "proposal": out["proposal"],
        "instruction": "Make it shorter.",
        "input_kind": "text",
        "answer_override": False,
        "base_fingerprint": out["base_fingerprint"],
    }
    payload.update(overrides)
    return payload


# --- Propose ---------------------------------------------------------------


def test_propose_a_deletion_is_supported_and_writes_nothing(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(monkeypatch, {"answer": "A control does not change."})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")
    before = _row(question_id)

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["override_required"] is False
    assert body["unsupported_sentences"] == []
    assert body["would_clear_traps"] is False
    assert len(body["base_fingerprint"]) == 64
    int(body["base_fingerprint"], 16)
    assert body["proposal"]["answer"] == "A control does not change."
    assert body["proposal"]["prompt"] == BASE_PROMPT
    assert body["proposal"]["key_points"] == BASE_POINTS
    assert _row(question_id) == before
    assert _edits(question_id) == []


def test_propose_strips_grader_fields_from_the_reply(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(
        monkeypatch,
        {
            "answer": "A control does not change.",
            "traps": [{"wrong_claim": "smuggled"}],
            "recall_chunks": [{"label": "smuggled"}],
            "kind": "compare",
            "required_words": ["smuggled"],
        },
    )
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 200, response.text
    proposal = response.json()["proposal"]
    assert proposal["answer"] == "A control does not change."
    assert set(proposal) == {"prompt", "answer", "key_points", "comparison"}


def test_propose_a_reorder_of_saved_sentences_is_supported(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(
        monkeypatch,
        {
            "answer": (
                "It stays the same throughout the experiment. "
                "A control does not change."
            )
        },
    )
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    body = _propose(client, headers, chapter_id, question_id).json()

    assert body["override_required"] is False
    assert body["unsupported_sentences"] == []


def test_propose_new_wording_needs_an_override(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(
        monkeypatch,
        {
            "answer": (
                "A control does not change. "
                "It is the most important part of the experiment."
            )
        },
    )
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    body = _propose(client, headers, chapter_id, question_id).json()

    assert body["override_required"] is True
    assert body["unsupported_sentences"] == [
        "It is the most important part of the experiment."
    ]


def test_propose_a_paraphrased_sentence_is_unsupported(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(monkeypatch, {"answer": "A control never changes at all."})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    body = _propose(client, headers, chapter_id, question_id).json()

    assert body["override_required"] is True
    assert body["unsupported_sentences"] == ["A control never changes at all."]


def test_propose_a_new_hindi_sentence_is_unsupported(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter(
        language="hi",
        prompt="नियंत्रक क्या होता है?",
        answer="नियंत्रक प्रयोग में नहीं बदलता।",
        key_points=["नहीं बदलता"],
        chunks=[
            {
                "label": "नहीं बदलता",
                "accepts": ["नहीं बदलता"],
                "spoken": "नहीं बदलता",
            }
        ],
    )
    _install_fake(
        monkeypatch,
        {"answer": "नियंत्रक प्रयोग में नहीं बदलता। यह बहुत महत्वपूर्ण है।"},
    )
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    body = _propose(client, headers, chapter_id, question_id).json()

    assert body["override_required"] is True
    assert body["unsupported_sentences"] == ["यह बहुत महत्वपूर्ण है।"]


def test_propose_rejects_a_blank_instruction(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(monkeypatch, {"answer": "A control does not change."})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")
    before = _row(question_id)

    response = _propose(client, headers, chapter_id, question_id, "   ")

    assert response.status_code == 400
    assert response.json()["detail"] == "Write what to change."
    assert _row(question_id) == before
    assert _edits(question_id) == []


def test_propose_forbids_students_and_non_owners(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    library_chapter, library_question = make_chapter(visibility="library")
    _install_fake(monkeypatch, {"answer": "A control does not change."})
    _ready_settings(monkeypatch)

    student = _login(client, "aryan@mysenpai.app")
    assert (
        _propose(client, student, chapter_id, question_id).status_code == 403
    )

    lata = _login(client, "lata@mysenpai.app")
    response = _propose(client, lata, library_chapter, library_question)
    assert response.status_code == 403
    assert _edits(library_question) == []


def test_propose_wrong_chapter_is_not_found(
    client: TestClient, monkeypatch, make_chapter
):
    _, question_id = make_chapter()
    _install_fake(monkeypatch, {"answer": "A control does not change."})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, "chp-nutrition", question_id)

    assert response.status_code == 404
    assert response.json()["detail"] == "Question not found."


def test_propose_without_a_model_reply_is_a_502(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(monkeypatch, None)
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")
    before = _row(question_id)

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 502
    assert _row(question_id) == before
    assert _edits(question_id) == []


def test_propose_with_a_wrong_typed_field_is_a_502(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(monkeypatch, {"answer": 123})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 502
    assert _edits(question_id) == []


def test_propose_with_duplicate_key_points_is_a_502(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    _install_fake(monkeypatch, {"key_points": ["does not change", "Does Not Change"]})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 502


def test_propose_when_the_feature_is_off_is_a_503(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    calls = _install_fake(monkeypatch, {"answer": "A control does not change."})
    _ready_settings(monkeypatch, edit_by_instruction_enabled=False)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 503
    assert calls == []


def test_propose_when_the_model_is_not_ready_is_a_503(
    client: TestClient, make_chapter
):
    chapter_id, question_id = make_chapter()
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Suggest an edit is not available right now. "
        "Type the change yourself instead."
    )


def test_propose_call_shape_and_language_line(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter()
    calls = _install_fake(monkeypatch, {"answer": "A control does not change."})
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id, "Drop the tail.")

    assert response.status_code == 200, response.text
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    assert kwargs["max_tokens"] == 3000
    assert kwargs["temperature"] == 0.0
    assert kwargs["timeout_s"] == 30.0
    assert "Language: English" in calls[0]["user"]
    assert "Drop the tail." in calls[0]["user"]
    assert BASE_PROMPT in calls[0]["user"]
    assert "Return ONLY the fields that change" in calls[0]["system"]


def test_propose_language_line_uses_the_code_when_fragments_are_off(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter(
        language="hi",
        prompt="नियंत्रक क्या होता है?",
        answer="नियंत्रक प्रयोग में नहीं बदलता।",
        key_points=["नहीं बदलता"],
        chunks=[
            {
                "label": "नहीं बदलता",
                "accepts": ["नहीं बदलता"],
                "spoken": "नहीं बदलता",
            }
        ],
    )
    calls = _install_fake(monkeypatch, {"answer": "नियंत्रक प्रयोग में नहीं बदलता।"})
    _ready_settings(monkeypatch, llm_prompt_fragments_enabled=False)
    headers = _login(client, "meera@mysenpai.app")

    response = _propose(client, headers, chapter_id, question_id)

    assert response.status_code == 200, response.text
    assert "Language: hi\n" in calls[0]["user"]


def test_propose_flags_trap_clearing_only_when_content_changes(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id = make_chapter(traps=list(SEEDED_TRAPS))
    _install_fake(
        monkeypatch,
        lambda: {"key_points": ["does not change", "throughout the experiment"]},
    )
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")

    body = _propose(client, headers, chapter_id, question_id).json()

    assert body["would_clear_traps"] is False


# --- Apply -----------------------------------------------------------------


def _proposed_out(client, monkeypatch, make_chapter, reply, **chapter_kwargs):
    chapter_id, question_id = make_chapter(**chapter_kwargs)
    _install_fake(monkeypatch, reply)
    _ready_settings(monkeypatch)
    headers = _login(client, "meera@mysenpai.app")
    response = _propose(client, headers, chapter_id, question_id)
    assert response.status_code == 200, response.text
    return chapter_id, question_id, headers, response.json()


def test_apply_writes_through_the_funnel_and_audits_once(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out),
    )

    assert response.status_code == 200, response.text
    assert response.json()["answer"] == "A control does not change."
    row = _row(question_id)
    assert row["expected_answer"] == "A control does not change."
    # The authored accept on the surviving point is preserved by the funnel.
    chunk = next(c for c in row["recall_chunks"] if c["label"] == "does not change")
    assert "never changes" in chunk["accepts"]

    edits = _edits(question_id)
    assert len(edits) == 1
    audit = edits[0]
    assert audit.teacher_id == "usr-meera"
    assert audit.instruction == "Make it shorter."
    assert audit.input_kind == "text"
    assert audit.override is False
    assert audit.override_claimed is False
    assert audit.before["answer"] == BASE_ANSWER
    assert audit.before["prompt"] == BASE_PROMPT
    assert audit.before["key_points"] == BASE_POINTS
    assert audit.before["kind"] == "recall"
    assert audit.after["answer"] == "A control does not change."
    assert audit.after["key_points"] == BASE_POINTS


def test_apply_a_dictated_instruction_is_audited_as_dictated(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out, input_kind="dictated"),
    )

    assert response.status_code == 200, response.text
    edits = _edits(question_id)
    assert len(edits) == 1
    assert edits[0].input_kind == "dictated"


def test_apply_an_answer_change_clears_traps(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
        traps=list(SEEDED_TRAPS),
    )
    assert out["would_clear_traps"] is True

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out),
    )

    assert response.status_code == 200, response.text
    assert _row(question_id)["traps"] == []


def test_apply_a_key_points_only_change_keeps_traps(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"key_points": ["does not change", "throughout the experiment"]},
        traps=list(SEEDED_TRAPS),
    )

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out),
    )

    assert response.status_code == 200, response.text
    assert _row(question_id)["traps"] == SEEDED_TRAPS


def test_apply_new_wording_without_an_override_is_a_409(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {
            "answer": (
                "A control does not change. "
                "It is the most important part of the experiment."
            )
        },
    )
    before = _row(question_id)

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out, answer_override=False),
    )

    assert response.status_code == 409
    assert _row(question_id) == before
    assert _edits(question_id) == []


def test_apply_new_wording_with_an_override_audits_both_flags(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {
            "answer": (
                "A control does not change. "
                "It is the most important part of the experiment."
            )
        },
    )

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out, answer_override=True),
    )

    assert response.status_code == 200, response.text
    edits = _edits(question_id)
    assert len(edits) == 1
    assert edits[0].override is True
    assert edits[0].override_claimed is True


def test_apply_supported_wording_with_a_claim_audits_the_claim_only(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out, answer_override=True),
    )

    assert response.status_code == 200, response.text
    edits = _edits(question_id)
    assert len(edits) == 1
    assert edits[0].override is False
    assert edits[0].override_claimed is True


def test_apply_a_stale_base_is_a_409_without_an_audit_row(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )
    # Someone else corrects the question after the suggestion was made.
    with SessionLocal() as db:
        db.get(Question, question_id).prompt = "What is a control?"
        db.commit()

    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out),
    )

    assert response.status_code == 409
    assert _edits(question_id) == []
    assert _row(question_id)["expected_answer"] == BASE_ANSWER


def test_apply_with_zero_key_points_is_a_400_without_an_audit_row(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )
    payload = _apply_payload(out)
    payload["proposal"] = {**payload["proposal"], "key_points": []}

    response = client.post(
        _apply_url(chapter_id, question_id), headers=headers, json=payload
    )

    assert response.status_code == 400
    assert _edits(question_id) == []


def test_apply_with_a_repeated_key_point_is_a_400(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )
    payload = _apply_payload(out)
    payload["proposal"] = {
        **payload["proposal"],
        "key_points": ["does not change", "Does Not Change"],
    }

    response = client.post(
        _apply_url(chapter_id, question_id), headers=headers, json=payload
    )

    assert response.status_code == 400
    assert _edits(question_id) == []


def test_apply_a_one_sided_comparison_is_a_400(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )
    payload = _apply_payload(out)
    payload["proposal"] = {
        **payload["proposal"],
        "comparison": {
            "left": {"label": "Control", "points": ["stays the same"]},
            "right": {"label": "", "points": []},
        },
    }

    response = client.post(
        _apply_url(chapter_id, question_id), headers=headers, json=payload
    )

    assert response.status_code == 400
    assert _edits(question_id) == []


def test_apply_ignores_smuggled_traps_in_the_proposal(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"key_points": ["does not change", "throughout the experiment"]},
        traps=list(SEEDED_TRAPS),
    )
    payload = _apply_payload(out)
    payload["proposal"] = {
        **payload["proposal"],
        "traps": [{"wrong_claim": "smuggled"}],
    }

    response = client.post(
        _apply_url(chapter_id, question_id), headers=headers, json=payload
    )

    assert response.status_code == 200, response.text
    # Prompt and answer are unchanged, so the funnel keeps the saved traps.
    assert _row(question_id)["traps"] == SEEDED_TRAPS


def test_apply_forbids_non_owners_and_wrong_chapters(
    client: TestClient, monkeypatch, make_chapter
):
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {"answer": "A control does not change."},
    )

    wrong_chapter = client.post(
        _apply_url("chp-nutrition", question_id),
        headers=headers,
        json=_apply_payload(out),
    )
    assert wrong_chapter.status_code == 404

    library_chapter, library_question = make_chapter(visibility="library")
    with SessionLocal() as db:
        question = db.get(Question, library_question)
        payload = _apply_payload(out)
        payload["base_fingerprint"] = snapshot_fingerprint(content_snapshot(question))
    lata = _login(client, "lata@mysenpai.app")
    forbidden = client.post(
        _apply_url(library_chapter, library_question),
        headers=lata,
        json=payload,
    )
    assert forbidden.status_code == 403
    assert _edits(library_question) == []
    assert _edits(question_id) == []


def test_apply_a_comparison_round_trips_with_an_audit_row(
    client: TestClient, monkeypatch, make_chapter
):
    new_comparison = {
        "left": {"label": "Control", "points": ["stays exactly the same"]},
        "right": {"label": "Variable", "points": ["changes"]},
    }
    chapter_id, question_id, headers, out = _proposed_out(
        client,
        monkeypatch,
        make_chapter,
        {
            "answer": "Control: stays exactly the same. Variable: changes.",
            "comparison": new_comparison,
        },
        prompt="Distinguish between a control and a variable.",
        answer="Control: stays the same. Variable: changes.",
        key_points=["stays the same", "changes"],
        chunks=_compare_chunks(),
        kind="compare",
    )

    # The new left point is wording the saved answer did not have.
    assert out["override_required"] is True
    response = client.post(
        _apply_url(chapter_id, question_id),
        headers=headers,
        json=_apply_payload(out, answer_override=True),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "compare"
    # Explicit caller wording replaces the matched chunk's spoken point
    # (the label still follows the matched chunk); accepts merge as before.
    assert body["comparison"]["left"]["points"] == ["stays exactly the same"]
    assert body["comparison"]["right"] == new_comparison["right"]

    row = _row(question_id)
    assert row["kind"] == "compare"
    assert row["required_words"] is None
    left_chunk = next(c for c in row["recall_chunks"] if c.get("side") == "left")
    assert "stays exactly the same" in left_chunk["accepts"]

    edits = _edits(question_id)
    assert len(edits) == 1
    assert edits[0].before["kind"] == "compare"
    assert edits[0].before["comparison"]["left"]["points"] == ["stays the same"]
    assert edits[0].after["comparison"] == body["comparison"]
    assert edits[0].after["kind"] == "compare"
