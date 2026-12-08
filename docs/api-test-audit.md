# API test-suite audit — 5 Dec 2026

> Historical record — a 217-test audit of a 31-file suite. The suite is now ~61 files / ~499 test functions. Do not treat per-test verdicts here as current; the two still-live items are lifted to the top of this file.

## Still live

1. **Rejoin is settled.** `POST /api/classes/join` returns 200 with `already_member=True` (`api/app/routers/classrooms.py:139`), not the 409 the plan predicted. The active-enrollment branch returns `classroom=_my_class(db, classroom), already_member=True`; the route at `api/app/routers/classrooms.py:89` sets no `status_code`, so the response is FastAPI's default 200.
2. **The `/ws/pipecat` happy path is still untested end-to-end.** The `ready` → `question` → `assistant` path has no test; auth and origin refusals are covered in `api/tests/test_live_tutor_ws_contract.py`.

Scope: `api/tests/` — **217 test functions / 220 collected cases across 31 files** (the
3-case difference is three parametrised tests). The suite passes: `220 passed` in ~30 s.

The question was whether the tests themselves create regressions by encoding wrong
behaviour. Short answer:

- **No test asserts a clearly wrong security or product rule.** The access-control
  tests are the strongest part of the suite.
- **The real problem is false confidence.** Several tests have names that promise more
  than their assertions deliver. They would stay green through a real regression.
- **A second problem is over-specification.** Many tests freeze exact copy, file names,
  seed values, or private symbols. They make good changes expensive.
- **A few tests freeze debatable product policies** (zero credit in a trap turn,
  “complete” before the independent retell, ungrammatical fallback copy). These need a
  product decision, not a code change.

The most important structural gap: the **production voice path (`/ws/pipecat` +
`TutorProcessor`)** is not exercised end-to-end. The only socket test uses the legacy
browser socket (`/ws/sessions`), and the `TutorProcessor` tests build the object with
`object.__new__` and hand-set fields. That is why the chlorophyll false-trap bug was
not caught.

## Implementation status — `test/behavior-contract`

This audit is now backed by a test-only branch. Product code is the `main` version;
the tests describe the target behaviour and are allowed to fail.

- `286 passed, 7 failed` on the branch (the original suite was `220 passed`).
- All 7 failures point at two product issues, not test bugs:
  1. **Trap matcher false positives** — a correct answer containing the trap's
     keywords is corrected (chlorophyll; negated chlorophyll; model answer; live
     `TutorProcessor` handler; browser WebSocket).
  2. **Short correct answers are sent back for a retell** — the exact Marathi model
     answer is 5 words, below `FLUENT_ANSWER_WORDS = 8`, so `evaluate_answer` returns
     `stage="retell"` instead of closing.
- New files: `test_conversation_contract.py`, `test_live_tutor_ws_contract.py`,
  `test_settings_contract.py`, `test_authorization_contract.py`.
- Rewritten weak tests: schema migration (real legacy schema), R2 primary selection,
  VAD default, WebSocket auth, teacher missing-audio, classroom membership, LAN origin.
- `conftest.py` is hermetic: `.env` production keys/LLM/VAD no longer leak, rate limits
  are pinned, and open sessions do not cross test boundaries.

---

## 1. Verdict summary

| Verdict | Count (approx.) | Meaning |
|---|---:|---|
| KEEP | ~175 | Guards a real behaviour with a meaningful assertion. |
| WEAK | ~18 | Passes for the wrong reason / asserts too little. |
| BRITTLE | ~16 | Locks copy, seed values, storage keys, private symbols, or class names. |
| DUPLICATE | ~5 | Materially repeats another test. |
| POLICY | ~4 | Locks a debatable product rule; confirm intent. |
| WRONG | 0 | No test asserts an unsafe or clearly incorrect rule. |

Counts are approximate because some tests fall into two categories (e.g. a good
behaviour tested with an exact string). The per-file tables are authoritative.

### Tests per area

| Area | Files | Tests |
|---|---|---:|
| Auth, classrooms, teacher scope | 7 | 43 |
| Dialogue, coaching, coverage, readback | 6 | 86 |
| Voice, audio, API, Pipecat JSON | 7 | 42 |
| Prose chapters (Hindi/Marathi) | 2 | 9 |
| Config, storage, DB, text, time | 9 | 37 |
| **Total** | **31** | **217** |

40% of the suite is dialogue/coaching, but almost all of it is unit-level. The
end-to-end voice journey has one weak test.

---

## 2. Fix-first list (ordered by regression risk)

| # | Test | Problem | Recommended change |
|---|---|---|---|
| 1 | `test_api.py:97` `test_websocket_typed_recitation` | Only asserts event *types*; a false trap, a hint, or an extra spoken line still passes. | Assert the exact post-answer event sequence and the assistant text; forbid `trap` for a correct answer. |
| 2 | `test_readback.py:559` `test_pause_nudge_reads_the_whole_turn` | Name promises the nudge/whole-turn behaviour; it only covers “all points already heard → stay silent”. The nudge→final race has no test. | Add a test that starts a nudge, then delivers the final, and asserts exactly one spoken line (or a deliberate, ordered two-line response). |
| 3 | `test_schema_migrations.py:16` | Calls `init_db()` on a DB whose tables were just created by `Base.metadata.create_all`, so the ALTER/backfill branches never run. | Build a genuinely old schema, run `init_db()`, assert columns **and** backfilled values; run twice. |
| 4 | `test_api.py:145` `test_websocket_rejects_missing_token` | Never opens a WebSocket. It posts `/api/sessions` with an invalid bearer token. | Rename to `test_session_create_rejects_invalid_token`; add a real WS auth test. |
| 5 | `test_object_storage.py:62` `test_r2_is_selected_when_configured` | Asserts `backend == "auto"` and an endpoint string, not that R2 is the primary. | Assert `isinstance(storage, AutoObjectStorage)` and `isinstance(storage.primary, R2ObjectStorage)`. |
| 6 | `test_voice_activity.py:9` `test_silero_is_default` | Passes because the local `.env` sets `VAD_PROVIDER=silero`, not because of the code default. Also asserts a class-name string. | Construct `Settings(_env_file=None)` and assert `isinstance(analyzer, SileroVADAnalyzer)` plus wired params. |
| 7 | `conftest.py` (env) | `.env` leaks into tests: `APP_ENV=production`, `LLM_*`, `SARVAM_API_KEY`, `DEEPGRAM_API_KEY`, `VAD_PROVIDER=silero`. Proven with a Settings dump. | Set `APP_ENV=test`, local origins, `LLM_*` empty, `SEMANTIC_GRADER_ENABLED=false`, and rate limits in `conftest.py`; use `_env_file=None` in unit tests. |
| 8 | `test_teacher.py:83` `test_missing_and_unrecorded_media_are_404` | Both 404s use `ses-missing`, so the audio case fails on the missing session, not missing audio. | Use a real finished session for the audio 404, or delete the second half (`test_audio_requires_a_valid_token` already covers it). |
| 9 | `test_classrooms.py:218` `test_a_teacher_adds_a_student_by_email` | After adding, it only asserts `GET /api/classes/mine` returns 200 — true even with no enrollment. | Assert the classroom id is in the student’s `mine` list. |
| 10 | `test_grading.py:41` `test_trap_wins_over_keywords` | Locks **zero credit** for the correct part of a trap turn: “Plants get food from soil **and use sunlight**” → `landed == []`. | Decide: should the correct point be credited while the misconception is corrected? If yes, change the code to merge newly covered labels. |
| 11 | `test_grading.py:181` `test_summary_counts_covered_question_even_before_retell` | Locks “complete” even when the independent retell never happened. | Confirm the product meaning of `completed_questions`; if completion requires a retell, this test is the regression guard against fixing it. |
| 12 | `test_coaching.py:809` and `:844` | Freeze ungrammatical fallback copy: `"You have do not produce light. What about no light of their own?"`. | Assert “term appears once, cue does not leak, line under the word cap” instead of the exact sentence. |
| 13 | `test_security_config.py:33` `test_production_with_a_lan_origin_is_still_refused` | Passes because `APP_ENV=production` alone marks the deployment exposed; the LAN-origin branch is never exercised. | Use `app_env="dev"` + `web_origin="http://192.168.1.20:5173"` and assert an error. |
| 14 | `test_hardening.py:22` / `:33` | Hard-code 30/10 attempts but the limits are not pinned in `conftest.py`; a developer `.env` changes the test. | Pin `REGISTER_RATE_LIMIT`, `JOIN_RATE_LIMIT`, `RATE_LIMIT_WINDOW_SECONDS` in `conftest.py`, or derive the loop bound from `get_settings()`. |
| 15 | `test_teacher_scope.py:239` / `:249` | Assert internal DB columns (`session.classroom_id`, `assignment_id`). | Assert the same rule through the teacher API (`recent_sessions`). |
| 16 | `test_voice_tts.py:31` | Strict subset of `:22`; no new failure mode. | Delete, or make it test independently configured models. |

---

## 3. Per-file breakdown

### `test_api.py` — 9 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_health` | `/api/health` → `{"ok": true}` | KEEP |
| `test_login_rejects_bad_password` | Bad password → 401 | KEEP |
| `test_home_and_chapter` | Seeded home/focus/chapter shape; expected answers and recall chunks stay server-side | KEEP (seed-coupled) |
| `test_material_limits_are_exposed_to_the_upload_ui` | `max_pages == 10` | KEEP |
| `test_chapter_study_exposes_answers_but_detail_does_not` | `/study` carries answers; `/chapters/{id}` hides internals. Last two assertions duplicate #3 | KEEP (partial duplicate) |
| `test_create_and_end_session` | Create → active → end → completed, 6 questions | KEEP |
| `test_session_language_comes_from_chapter` | Requested `hi` is ignored; chapter `en` wins | KEEP |
| `test_websocket_typed_recitation` | Legacy socket sends `transcript.final`, `progress`, `assistant`; checks types only | **WEAK** |
| `test_websocket_rejects_missing_token` | Actually tests HTTP session creation with an invalid token | **WEAK / misnamed** |

### `test_audio_api.py` — 6 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_session_audio_is_listed_and_streamed` | Audio metadata + WAV `RIFF` bytes | KEEP |
| `test_session_audio_requires_authentication` | Anonymous → 401/403 | KEEP |
| `test_session_audio_is_visible_to_the_class_teacher` | Owning teacher can stream | KEEP |
| `test_a_question_mix_wins_over_the_single_track_recordings` | Mix priority, question order, continuous tracks last | KEEP |
| `test_audio_keys_name_the_question_and_track` | Exact storage key suffixes | **BRITTLE** (the `-assistant.wav` suffix is load-bearing; `q03-` is not) |
| `test_audio_accepts_the_access_token_in_the_query_for_audio_elements` | `?token=` works for `<audio>` | KEEP |

### `test_classrooms.py` — 9 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_a_teacher_creates_a_class_with_a_code_and_link` | Code, join path, token length; student cannot create | KEEP |
| `test_a_student_joins_by_code_and_sees_the_class` | Join, idempotent rejoin, class list | KEEP (but rejoin 200 contradicts plan’s 409 — doc drift) |
| `test_a_student_joins_by_link_token` | Token join | KEEP |
| `test_unknown_expired_and_revoked_invites_are_rejected` | Unknown/blank/expired/revoked → 4xx | KEEP |
| `test_a_teacher_cannot_join_a_class` | Teacher role blocked | KEEP |
| `test_removed_students_leave_and_can_rejoin` | Soft-remove, list empty, rejoin, one active row | KEEP |
| `test_one_teacher_cannot_touch_another_teachers_class` | Rotate/invite/detail → 404 | KEEP (write endpoints untested) |
| `test_a_teacher_adds_a_student_by_email` | Add by email; duplicate 409, unknown 404 | **WEAK** (membership not asserted) |
| `test_assignments_are_limited_to_owned_or_library_chapters` | Owned chapter works; other teacher 404 | KEEP (library branch untested) |

### `test_coaching.py` — 43 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_a_cued_nudge_asks_the_question_without_naming_the_answer` | Cue line asks the cue, does not name the term | KEEP (exact copy) |
| `test_nothing_landed_uses_the_cue_form_without_a_you_have_clause` | First rung has no “You have” clause | KEEP (exact copy) |
| `test_ladder_is_one_rung_per_stalled_turn_then_the_model` | Steps 1→2→3, model does not ask a question | KEEP |
| `test_explicit_help_goes_straight_to_the_model_and_readback` | Help → model + echo | KEEP |
| `test_capped_ladder_stays_and_repeats_instead_of_moving_on` | Step 3 does not advance | KEEP |
| `test_explicit_help_during_echo_opens_the_full_readback` | Help during echo still models | KEEP |
| `test_a_two_word_fragment_does_not_start_the_ladder` | “blue sky” is a fragment, not a stall | KEEP (policy: two-word answer not progressed) |
| `test_a_landed_point_resets_the_ladder` | New point resets rung | KEEP |
| `test_repetition_catches_a_stuttered_word` | “the the” / “plants plants” | KEEP |
| `test_repetition_catches_a_word_three_times_in_one_turn` | 3× content word | KEEP |
| `test_repetition_catches_the_same_sentence_twice` | Whole-sentence repeat | KEEP |
| `test_a_repeat_gets_one_line_then_the_next_rung` | Repeat line then next rung | KEEP |
| `test_echo_that_covers_the_answer_completes_the_question` | Full echo completes | KEEP |
| `test_echo_with_a_gap_advances_and_records_what_is_missing` | Partial echo advances with missing points | KEEP |
| `test_retell_has_to_contain_the_points_on_its_own` | Retell without points is rejected | KEEP |
| `test_second_stalled_retell_closes_the_question` | Two stalled retells close | KEEP |
| `test_explicit_help_at_retell_models_the_answer_and_opens_readback` | Help at retell models | KEEP |
| `test_explicit_help_wins_over_a_trap_and_still_models` | “I don’t know, maybe food from soil” models instead of correcting | KEEP |
| `test_followup_help_closes_in_language_without_readback` | Follow-up help closes in-language | KEEP |
| `test_silence_offers_the_same_ladder` | Silence uses the same rungs | KEEP |
| `test_spoken_lines_stay_under_the_word_cap_and_free_of_banned_copy` | Word cap + banned phrases + no full answer | KEEP |
| `test_banned_phrases_cover_the_old_silence_copy` | Banned list catches old filler | KEEP |
| `test_pause_nudge_names_only_the_next_missing_part` | Nudge template shape | **WEAK** (does not test the race) |
| `test_every_seeded_point_has_a_spoken_form_and_a_cue` | Authored data completeness | KEEP |
| `test_signals_are_cheap_and_explicit` | Help/too-short phrase table | KEEP |
| `test_third_person_narration_is_not_mistaken_for_help` | “she forgot” is content, not help | KEEP |
| `test_a_cued_nudge_never_names_the_answer_term_and_asks_its_question` | The chimta/chlorophyll “two asks” rule | KEEP |
| `test_a_repeated_answer_word_is_not_named_before_the_question` | Repeat does not name the answer | KEEP |
| `test_explicit_help_speaks_in_the_chapter_language` | Help is localised | KEEP (exact marker) |
| `test_followup_closes_in_the_chapter_language_without_praise` | No praise, localised close | KEEP |
| `test_followup_intro_stays_in_the_chapter_language` | No English scaffolding in hi/mr | KEEP (regex may be too strict) |
| `test_a_correct_chimta_answer_is_not_a_trap` | Correct Hindi answer is not the toy trap | KEEP |
| `test_a_correct_chlorophyll_answer_is_not_a_trap` | The reported session’s correct answer is not the food trap | KEEP (new) |
| `test_a_negated_chlorophyll_claim_is_not_the_trap` | “chlorophyll is not food” is not the trap | KEEP (new) |
| `test_the_chlorophyll_misconception_still_fires` | The actual wrong claim still corrects | KEEP (new) |
| `test_trap_correction_is_spoken_in_the_chapter_language` | Hindi correction line | KEEP (exact copy) |
| `test_natural_list_uses_the_chapter_language_conjunction` | “and”/“और”/“आणि” | KEEP |
| `test_no_seeded_question_names_the_missing_term_and_asks_its_cue` | One act per line across all authored questions | KEEP (over-constrained) |
| `test_hindi_and_marathi_coaching_lines_are_not_english` | No 3+ Latin letters in hi/mr lines | KEEP (brittle regex) |
| `test_stop_request_is_not_confused_with_content` | “stop growing” is content | KEEP |
| `test_silence_alone_cannot_close_a_question` | 0 attempts holds the question | KEEP |
| `test_uploaded_chapter_without_a_cue_does_not_repeat_the_term` | No repeated term in fallback line | **POLICY** (freezes “You have do not produce light…”) |
| `test_the_hint_is_not_attached_to_a_later_missing_point` | Hint is not appended to point 2 | **POLICY** (same awkward copy) |

### `test_coverage.py` — 4 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_parse_keeps_only_known_labels_in_question_order` | LLM output filtered to real labels, original order | KEEP |
| `test_check_maps_different_words_onto_the_existing_point` | Prompt contains the answer; mapping works | KEEP |
| `test_check_is_off_without_an_llm` | No LLM → `None` | KEEP |
| `test_check_ignores_a_one_word_answer` | Short answer → no model call | KEEP |

### `test_db_idle_transaction.py` — 4 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_read_step_does_not_touch_the_session` | Read does not commit | KEEP |
| `test_failed_step_rolls_back_the_poisoned_session` | Failure rolls back | KEEP |
| `test_idle_transaction_is_treated_as_a_disconnect` | Idle transaction marker is a disconnect | KEEP |
| `test_close_and_advance_is_one_commit` | Close+advance is atomic | KEEP (hand-built state) |

### `test_deepgram_stt.py` — 9 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_stock_deepgram_finalises_on_vad_stop` | Why the subclass exists | KEEP |
| `test_non_finalizing_deepgram_ignores_vad_stop` | Subclass does not finalise on VAD stop | KEEP |
| `test_non_finalizing_deepgram_still_handles_start_frames` | Start frame still handled | KEEP |
| `test_deepgram_language_is_mapped_per_session_language` | en/hi/mr mapping | KEEP |
| `test_per_session_language_maps_are_explicit_and_correct` | Full mapping table | KEEP |
| `test_keyterms_split_answer_fragments_and_dedupe` | Keyterm extraction | KEEP |
| `test_keyterms_are_capped_and_stripped` | Cap + trim | KEEP |
| `test_keyterms_reject_overlong_terms` | Long terms rejected | KEEP |
| `test_keyterms_and_filler_words_reach_the_connection` | Keyterms/fillers reach the socket | KEEP |

### `test_grading.py` — 11 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_chunk_matching_accepts_hinglish` | Hinglish words map to points | KEEP |
| `test_trap_wins_over_keywords` | Trap turn gets zero credit | **POLICY** (punitive?) |
| `test_partial_gets_next_phrase_not_full_answer` | Partial asks next phrase, not full answer | KEEP |
| `test_full_answer_asks_for_independent_retell_then_follow_up` | Full answer → retell → follow-up | KEEP (exact copy) |
| `test_meaning_matches_when_the_words_differ` | Semantic coverage catches paraphrase | KEEP (exact copy) |
| `test_written_answer_is_accepted_by_recall_without_the_model` | Exact recital advances with model off | KEEP (exact copy) |
| `test_unrelated_answer_is_not_accepted_by_recall` | Unrelated answer not complete | KEEP |
| `test_fluent_full_answer_closes_without_a_retell` | Fluent full answer closes | KEEP (duplicates #4 partially) |
| `test_semantic_hit_must_be_a_question_label` | Semantic cannot invent a label | KEEP |
| `test_silence_gives_hint_without_advancing` | Silence hints, does not advance | KEEP |
| `test_summary_counts_covered_question_even_before_retell` | Summary marks covered as complete before retell | **POLICY** |

### `test_hardening.py` — 3 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_registration_is_rate_limited` | 30 allowed, 31st 429 + Retry-After | KEEP (unpinned limit) |
| `test_joining_is_rate_limited_so_codes_cannot_be_brute_forced` | 10 failures, 11th 429 | KEEP (unpinned limit) |
| `test_responses_carry_no_referrer_and_nosniff` | Security headers | KEEP |

### `test_hindi_chapter.py` — 4 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_hindi_chapter_is_published` | Language, title, 4 questions, Devanagari canonical fields | KEEP (parallel to Marathi) |
| `test_hindi_study_page_carries_the_hindi_answer` | `/study` answer/points in Hindi | KEEP |
| `test_hindi_chapter_appears_on_the_student_home` | Home lists the chapter | KEEP |
| `test_hindi_greeting_is_hindi` | Greeting copy contains “नमस्ते” | KEEP |

### `test_llm_client.py` — 4 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_reasoning_effort_is_settable_from_env` | `LLM_REASONING_EFFORT` reaches payload | KEEP |
| `test_blank_reasoning_effort_leaves_the_provider_default` | Blank omits the field | KEEP |
| `test_models_are_settable_from_env` | Model env binding | **WEAK** (mostly pydantic) |
| `test_vision_falls_back_to_the_text_model` | Empty vision model uses text model | KEEP |

### `test_marathi_chapter.py` — 5 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_marathi_chapter_is_published` | Language, title, 4 questions, Devanagari canonical fields | KEEP (parallel to Hindi) |
| `test_marathi_study_page_carries_the_marathi_answer` | `/study` answer/points in Marathi | KEEP |
| `test_marathi_chapter_appears_on_the_student_home` | Home lists the chapter | KEEP |
| `test_marathi_prompt_and_hint_are_selected_over_english` | `question_text`/`hint_text` pick `mr` | KEEP |
| `test_marathi_greeting_is_marathi` | Greeting copy contains “नमस्कार” | KEEP |

### `test_multiclass.py` — 2 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_a_student_sees_two_teachers_classes_and_both_assignments` | Two teachers, two classes, one student, both assignments | KEEP |
| `test_a_recitation_stays_with_the_teacher_who_owns_the_chapter` | Recitation does not leak across teachers | KEEP |

### `test_object_storage.py` — 6 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_audio_key_is_date_partitioned` | Key date partition | KEEP (weak: date does not cross IST day) |
| `test_object_key_rejects_traversal_and_empty_keys` | `..`/empty rejected | KEEP |
| `test_local_storage_round_trip` | Put/read/delete local | KEEP |
| `test_auto_uses_local_when_r2_is_not_configured` | Auto → local without creds | KEEP |
| `test_r2_is_selected_when_configured` | Auto + creds → `backend == "auto"` | **WEAK** (does not assert R2 primary) |
| `test_r2_presigned_urls_cover_notes` | Real boto3 presign contains `X-Amz-Signature` | **BRITTLE** (tests boto3 format, not app contract) |

### `test_pipecat_json.py` — 7 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_audio_frame_decode` | Audio JSON → frame, rate/length | KEEP |
| `test_odd_length_audio_is_rejected` | Odd int16 bytes rejected | KEEP |
| `test_oversized_audio_chunk_is_rejected` | Oversize rejected | KEEP |
| `test_typed_transcript` | Typed transcript frame | KEEP |
| `test_control_frames` | Control JSON → frame classes | KEEP |
| `test_readback_frame_carries_the_transcript` | Readback text | KEEP |
| `test_unknown_message_is_ignored` | Unknown → `None` | KEEP |

### `test_providers.py` — 13 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_auto_routes_english_to_deepgram_and_indic_to_sarvam` | Auto routing | KEEP |
| `test_forced_sarvam_wins_for_every_language` | Forced Sarvam wins | KEEP |
| `test_forced_deepgram_wins_for_every_language` | Forced Deepgram wins | KEEP |
| `test_per_language_override_beats_the_global_choice` | Per-language wins | KEEP |
| `test_forced_deepgram_without_key_fails_loudly` | No key → error | KEEP |
| `test_forced_sarvam_without_key_fails_loudly` | No key → error | KEEP |
| `test_unknown_stt_provider_is_rejected` | Unknown rejected | KEEP |
| `test_auto_falls_back_to_browser_only_when_no_keys_exist` | Both keys absent → browser | KEEP (only both-absent branch) |
| `test_tts_provider_overrides_the_legacy_alias` | New TTS alias wins | KEEP |
| `test_legacy_voice_provider_still_works` | Legacy alias works | KEEP |
| `test_voice_config_errors_collects_the_broken_variable` | Error names variable | KEEP |
| `test_voice_config_errors_is_empty_for_a_valid_auto_setup` | Valid → no errors | KEEP |
| `test_voice_routing_reports_every_language` | Health/config shape | KEEP |

### `test_question_audio.py` — 2 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_each_question_is_its_own_file_with_both_voices` | Per-question WAV, mic + tutor timeline, silence gap | KEEP (strong) |
| `test_a_short_question_does_not_upload_an_empty_file` | Empty question → no upload | KEEP |

### `test_readback.py` — 18 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_readback_models_the_whole_answer_and_waits` | Start readback: mode, reveal event, echo guard off | KEEP |
| `test_readback_without_a_written_answer_uses_the_key_points` | Fallback target = spoken points | KEEP |
| `test_readback_with_no_target_at_all_falls_back` | No target → no readback | KEEP |
| `test_readback_keeps_every_segment_the_child_says` | Deepgram segments merge | KEEP |
| `test_stop_request_ends_the_session_instead_of_grading` | “Can we stop?” finalises | KEEP |
| `test_a_single_interruption_word_cuts_tara_off_but_her_echo_does_not` | Barge-in/echo rule | KEEP |
| `test_readback_ignores_text_while_senpai_is_speaking` | No self-transcription | KEEP |
| `test_seeded_readback_completes_in_hindi_and_marathi[hi/mr]` | Full readback in both scripts | KEEP |
| `test_partial_readback_advances_without_credit[hi/mr]` | Partial readback does not fake missing points | KEEP |
| `test_explicit_help_on_the_voice_path_opens_readback[hi/mr]` | Handler (not just evaluator) opens readback | KEEP (stubbed grader) |
| `test_partial_readback_keeps_missing_points_after_the_real_close` | Close does not erase missing | KEEP |
| `test_complete_readback_clears_the_missing_points` | Complete clears missing | KEEP |
| `test_readback_fallback_target_credits_a_verbatim_read` | Spoken target != label still credits | KEEP |
| `test_silence_with_no_attempts_does_not_arm_the_echo_flag` | Unattended child does not get forced echo | KEEP |
| `test_apply_student_turn_propagates_explicit_help` | Real grading sets echo flag | KEEP |
| `test_pause_nudge_reads_the_whole_turn` | All points heard → nudge stays silent | **WEAK** (does not test the race) |
| `test_apply_student_turn_escalates_after_a_named_nudge` | Named nudge escalates to model | KEEP |
| `test_speak_stops_the_rest_of_a_line_after_a_barge_in` | Barge-in stops later parts | KEEP (timing-based) |

### `test_schema_migrations.py` — 1 test

| Test | What it does | Verdict |
|---|---|---|
| `test_init_db_is_idempotent_and_adds_scope_columns` | Runs `init_db()` twice on a fresh DB and checks columns | **WEAK** (never exercises ALTER/backfill) |

### `test_security_config.py` — 7 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_local_development_may_keep_the_example_secret` | Dev + local + example secret → allowed | KEEP |
| `test_public_origin_with_the_example_secret_is_refused` | Public origin refuses example secret | KEEP |
| `test_public_via_allowed_origins_is_enough_to_refuse` | Public `allowed_origins` refuses | KEEP |
| `test_production_with_a_lan_origin_is_still_refused` | Production + LAN origin refuses | **DUPLICATE** (production alone triggers it; LAN branch untested) |
| `test_a_strong_secret_is_accepted_on_a_public_origin` | Strong secret allowed | KEEP |
| `test_a_short_secret_is_refused_on_a_public_origin` | Short secret refused | KEEP |
| `test_websocket_origin_must_match_the_configured_pages` | Allowed/regex/evil origin; `None` allowed for scripts | **BRITTLE** (imports private helper) |

### `test_session_recorder.py` — 5 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_recorder_writes_wav_and_uploads` | WAV round-trip + upload; exact `byte_size == 16044` | KEEP (brittle byte literal) |
| `test_failed_upload_is_kept_for_retry` | Failure → pending file | KEEP |
| `test_empty_recording_produces_no_object` | Empty → no object | KEEP |
| `test_back_to_back_tts_clips_are_both_mixed` | Both TTS clips land at exact offsets | KEEP |
| `test_tts_clip_started_before_boundary_stays_in_previous_segment` | Boundary clip stays with previous question | KEEP |

### `test_signup.py` — 7 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_a_student_can_create_an_account_and_is_signed_in` | 201, role/name/class, token works | KEEP |
| `test_a_teacher_can_create_an_account_without_a_code` | 201, teacher overview empty | KEEP |
| `test_the_same_email_cannot_register_twice` | Case-insensitive duplicate → 409 | KEEP |
| `test_a_short_password_is_rejected_with_a_sentence` | 7 chars → 400 + “at least 8” | BRITTLE (exact copy, no 8-char success) |
| `test_a_blank_name_is_rejected` | Whitespace name → 400 + exact copy | BRITTLE |
| `test_an_invalid_email_is_rejected` | Invalid email → 422 | **WEAK** (does not assert no account) |
| `test_a_new_account_can_sign_in_again` | Re-login works | KEEP |

### `test_teacher.py` — 7 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_teacher_overview_is_scoped_to_the_teacher` | Meera sees only cls-7b/Aryan | KEEP (seed-coupled) |
| `test_students_cannot_open_the_teacher_studio` | Student → 403 on both routes | KEEP |
| `test_class_roster_and_assignments` | Roster, join code `SUN-7B-24`, assignment | BRITTLE (exact seed code) |
| `test_teacher_reads_a_students_finished_session` | Session detail, no transcript, 6 progress rows | BRITTLE (exact seed count) |
| `test_missing_and_unrecorded_media_are_404` | Missing session and missing audio → 404 | **WEAK** (both fail on missing session) |
| `test_audio_requires_a_valid_token` | Bad `?token=` → 401; real session missing audio → 404 | KEEP |
| `test_session_audio_prefers_one_mix_per_question` | Teacher audio: one mix per question, total duration | KEEP |

### `test_teacher_scope.py` — 8 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_teacher_reads_her_chapter_and_not_the_other_teachers` | Lata 200 / Meera 404; overview + student detail scoped | KEEP |
| `test_a_teacher_cannot_open_a_student_outside_her_roster` | Meera 404 / Lata 200 | KEEP |
| `test_a_library_recital_is_not_visible_to_any_teacher` | Both teachers 404 | KEEP |
| `test_removing_a_student_hides_her_from_the_roster` | Overview excludes removed student | KEEP (does not check `recent_sessions`) |
| `test_session_rejects_an_assignment_from_another_class` | Wrong assignment → 404 | KEEP |
| `test_a_recitation_is_attributed_to_the_chapter_owners_class` | Internal `classroom_id` | **BRITTLE** |
| `test_a_recitation_from_an_assignment_keeps_that_class` | Internal `assignment_id`/`classroom_id` | **BRITTLE** |
| `test_a_student_without_a_class_sees_no_class_chapters` | Absence-only check | **WEAK** |

### `test_text_utils.py` — 2 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_indic_matras_and_viramas_survive_normalization` | Devanagari marks preserved | KEEP |
| `test_a_partial_marathi_answer_does_not_match_the_full_label` | 75% overlap rule | KEEP |

### `test_time_utils.py` — 2 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_utc_storage_renders_as_ist` | UTC → IST offset | KEEP |
| `test_transcript_label_and_text_use_ist_and_show_pauses` | Label + pause text | **BRITTLE** (input already `+05:30`; no UTC conversion case) |

### `test_transcript_merge.py` — 4 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_keeps_the_final_when_the_partial_is_older` | Older partial does not replace final | KEEP |
| `test_takes_the_partial_when_it_repeats_and_continues` | Extending partial wins | KEEP |
| `test_appends_a_new_segment_the_final_never_carried` | New segment appended | KEEP |
| `test_ignores_empty_inputs` | Empty handling | KEEP |

### `test_turn_taking.py` — 6 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_finished_thought_is_complete` | Complete-thought heuristic | KEEP |
| `test_mid_clause_is_not_complete` | Trailing connector not complete | KEEP |
| `test_short_partial_is_not_complete` | 3-word partial not complete | KEEP (policy) |
| `test_same_turn_handles_punctuation_and_filler` | Same turn with punctuation | KEEP |
| `test_same_turn_keeps_new_information` | New information is a new turn | KEEP |
| `test_same_turn_ignores_empty` | Empty handling | KEEP |

### `test_turso_dialect.py` — 2 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_expired_stream_is_treated_as_disconnect` | 404 stream marker → disconnect | KEEP |
| `test_ordinary_sql_error_is_not_a_disconnect` | Normal SQL error → not disconnect | KEEP |

### `test_voice_activity.py` — 3 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_silero_is_default` | Default analyzer class name | **BRITTLE** (`.env` supplies the value) |
| `test_unknown_provider_fails_clearly` | Unknown provider error | KEEP |
| `test_firered_requires_model_dir` | FireRed without dir error | KEEP |

### `test_voice_tts.py` — 4 tests

| Test | What it does | Verdict |
|---|---|---|
| `test_readback_voice_follows_the_chapter_language` | Voice per language | KEEP |
| `test_readback_voice_does_not_reuse_the_english_override` | hi/mr != en | **DUPLICATE** (subset of above) |
| `test_readback_speed_is_natural_for_hindi_and_marathi` | 1.2 en / 1.0 indic | KEEP |
| `test_live_recitation_pace_is_natural_for_hindi_and_marathi` | Sarvam pace per language | KEEP |

---

## 4. Table-driven opportunities

Parametrising reduces **test functions** (maintenance), not necessarily collected
cases. Removing duplicates/weak tests reduces **cases**. The plan below does both.

| Area | Current | Proposed table | Result |
|---|---|---|---|
| Hindi/Marathi chapter | 9 functions in 2 files | `test_prose_chapter[hi,mr]`, `test_study_page[hi,mr]`, `test_home[hi,mr]`, `test_greeting[hi,mr]` | 4 functions / 8 cases |
| Providers | 13 | `test_routing[auto,forced-sarvam,forced-deepgram,per-language]`, `test_forced_without_key[deepgram,sarvam,unknown]`, `test_auto_partial_keys[deepgram-only,sarvam-only]`, `test_tts_alias[new,legacy]`, `test_config_errors[broken,clean]`, `test_routing_shape` | 6 functions / ~16 cases |
| Signup validation | 3 | `test_registration_rejects[short-password,blank-name,invalid-email]` + “no account created” assertion | 1 function / 3 cases |
| Security config | 7 | `test_secret_and_origin[dev-example,public-example,public-allowed,dev-lan,strong,short]`, `test_websocket_origin` | 2 functions / 7 cases |
| Transcript merge | 4 | `test_merge[final-older,partial-extends,new-segment,empty]` | 1 function / 4 cases |
| Turn taking | 6 | `test_complete[finished,mid-clause,short]`, `test_same_turn[punct,new-info,empty]` | 2 functions / 6 cases |
| Voice TTS | 4 | `test_voice_and_speed[en,hinglish,hi,mr]` | 2 functions / 8 cases |
| Pipecat JSON | 7 | `test_frame_decode[audio,typed,readback,control]`, `test_bad_input[odd,oversized,unknown]` | 2 functions / 7 cases |
| Deepgram STT | 9 | `test_language_map[...]`, `test_keyterms[...]`, `test_vad_behavior[...]` | 4 functions / ~10 cases |
| Object storage | 6 | `test_key[...]`, `test_local`, `test_selection[local,r2]`, `test_presign` | 4 functions / ~8 cases |
| Coaching language variants | ~8 | `test_language_copy[en,hi,mr,hinglish]`, `test_cued_nudge[...]` | 2–3 functions / ~10 cases |
| Trap invariants | 4 question-specific | `test_trap_invariants[question]` over all seeded questions | 1 function / N cases |
| Teacher/audio access | 7+ | `test_session_access[owner,teacher,other,anonymous]`, `test_audio_access[...]` | 2–3 functions / ~10 cases |
| Cross-teacher writes | 3 endpoints in one test | `test_cross_teacher_write[rotate,invite,detail,students,assignments]` | 1 function / 5 cases |

### Concrete deletions / merges

- Delete `test_voice_tts.py:31` — strict subset of `:22`.
- Merge `test_transcript_merge.py` four tests into one parametrised table.
- Merge `test_hindi_chapter.py` + `test_marathi_chapter.py` into one table.
- Merge `test_api.py:44`’s duplicate “detail hides internals” assertions into `:20`.
- Merge `test_teacher.py:83`’s audio half into `test_audio_requires_a_valid_token`.
- Merge `test_security_config.py:33` into a real LAN-origin case.
- Convert the three signup validation tests into one table.
- Convert the eight provider precedence/error tests into two tables.
- Convert the coaching language/trap variants into two tables.
- Delete the exact-copy assertions in `test_coaching.py:809/844` and replace with invariant assertions.

### Estimated result

| Plan | Functions | Collected cases |
|---|---:|---:|
| Today | 217 | 220 |
| Merge/parametrise without deleting | ~150 | ~200 |
| Merge + delete weak/duplicate | ~135 | ~175 |
| Add the missing high-value tests below | ~150 | ~195 |

So the suite can be **smaller in code** while **larger in real coverage**.

---

## 5. What to add (increase scope, not count)

### A. Conversation regression fixtures (highest value)

Create `tests/test_conversation_regressions.py` with a small table of real turns:

| Fixture | Assertion |
|---|---|
| Aryan chlorophyll session (`docs` or inline) | The correct answer produces no `trap`, no “not food” correction. |
| Nudge then final | At most one spoken line for the same pause; a verdict is not spoken on top of a hint. |
| Correct answer containing trap words | No trap event on the live handler. |
| Every seeded question’s `expected_answer` | Completes, no trap. |
| Every trap’s `wrong_claim` | Trap fires. |
| Every correct partial | No trap. |

This is table-driven and would have caught the bug.

### B. End-to-end `/ws/pipecat` test

- Missing/invalid token → close.
- Bad `Origin` → close.
- `ready` → `question` → `assistant` order.
- Typed `transcript` → `transcript.final` → `progress` → `assistant` (assert text, not just type).
- Correct answer → no `trap` event.
- `end` → `summary`.
- Barge-in/stop request.

The current suite only exercises the legacy `/ws/sessions` path.

### C. Access and privacy

- Removed student → teacher session read 404.
- Cross-teacher writes: add/remove student, assignment.
- Cross-student audio 404.
- Expired/foreign-secret JWT → 401.
- Double join → one enrollment row (and decide 200 vs 409).

### D. Infrastructure

- Real legacy-schema migration + backfill.
- `AutoObjectStorage` falls back to local when R2 `put_file` raises.
- `AutoObjectStorage` uses R2 as primary when configured.
- `chat_json` returns `None` on HTTP error/timeout.
- `to_local` handles naive UTC; transcript renders a UTC payload correctly.
- `Settings(_env_file=None)` in every unit test; pin `APP_ENV=test`.

---

## 6. The “wrong test, wrong behaviour” traps to decide on

These are not bugs in the tests; they are product decisions the tests currently
freeze. Confirm before changing either side.

1. **Trap turn credits nothing.** `evaluate_answer` returns `landed` unchanged when a
   trap fires. A child who says “Plants get food from soil **and use sunlight**” gets
   no credit for sunlight. `test_trap_wins_over_keywords` asserts this. If the product
   wants to reward the correct part, the test must change.
2. **Complete before retell.** `build_summary` counts a question complete when all
   points landed, even if the child never said the whole answer. `test_summary_counts…`
   asserts it. If “complete” means “can recite it”, this is inflated progress.
3. **Two-word answers are fragments.** `test_a_two_word_fragment_does_not_start_the_ladder`
   says “blue sky” is not a stall. The same rule applies to a correct short answer.
4. **Ungrammatical fallback copy.** The uploaded-chapter tests freeze “You have do not
   produce light…”. If the copy should be fixed, the tests block it.
5. **Rejoin 200 vs plan 409.** The code and tests implement idempotent 200; the plan
   says 409. Pick one and align docs/tests.
6. **No Latin letters in Hindi/Marathi lines.** The regex forbids “Tara”, “CO2”, or a
   legitimate loanword. It is a useful guard but too blunt as a universal rule.
7. **Exact copy everywhere.** 21 exact string equalities in `test_coaching.py`, 12 in
   `test_readback.py`, 5 in `test_grading.py`. Keep exact assertions only for the few
   lines that are genuinely contractual (greeting, completion, safety); use
   “contains/does not contain/under word cap” for the rest.

---

## 7. Recommended order of work

1. Fix the isolation leak in `conftest.py` (`APP_ENV=test`, local origins, empty LLM
   keys, pinned rate limits, `_env_file=None` in unit tests).
2. Rewrite the three false-confidence tests: schema migration, R2 primary, WS auth.
3. Add the conversation regression fixture table and the real `/ws/pipecat` test.
4. Add the nudge→final race test and the “no trap event for a correct answer” test.
5. Parametrise the duplicate Hindi/Marathi, provider, signup, security, transcript,
   turn-taking, TTS, Pipecat, and storage tests.
6. Delete the confirmed duplicates and weak halves.
7. Decide the product policies in §6; update code+tests together.

The first four items matter more than the count. The suite is not too large because it
has 217 tests; it is too large in low-value duplicates and too small in the one journey
that actually broke.
