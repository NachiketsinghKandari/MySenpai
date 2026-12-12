# PRD 002 — Harden the stored-speech cache

**Status:** ready for implementation  
**Branch:** `feat/voice-cost-pipeline`  
**Date:** 2026-12-07  
**Related audit:** `docs/research/local/pipecat-tts-cache-audit.md`

## 1. Problem

The stored-speech stack is the right architecture — a persistent L2 asset
compiler plus a session-level L1 — but four reliability defects sit outside the
current tests:

| # | Defect | Evidence | Impact |
|---|---|---|---|
| B1 | `ensure_asset` can pay twice under concurrency | `tts_assets.py:257-353`: load → synthesize → insert | Two callers both call Sarvam before one loses the unique-key race. The DB prevents duplicate rows, not duplicate spend. |
| B2 | A ready row with a missing object is never repaired | `tts_assets.py:214-218` returns `None` on a missing object; `ensure_asset:270-272` returns any existing row without checking storage | A deleted/failed object stays a permanent miss; prewarm never recompiles it. |
| B3 | Old `ASSET_VERSION` rows/objects are never pruned | `object_storage.py:153,225,290` has `delete`; nothing calls it for TTS assets | Storage grows without bound across voice, pace, and asset-version changes. |
| B4 | The L1 cache is count-based | `cached_tts.py:43,94-108`: 64 clips | The 64-item bound ignores bytes. Repeated long answers displace short prompts one-for-one while retained PCM grows without bound (64 × 150 s ≈ 461 MB per session). A single insertion evicts at most one entry. |

The Pipecat 1.18.0 cache is **not** a fix for any of these. It is an
eval-harness cache for the simulated user's voice, it rejects
`WebsocketService` (our live Sarvam service), and it has no word marks,
prefetch, eviction, or persistence. Keep our stack; fix its edges.

## 2. Goals

1. **Single-flight** `ensure_asset` per cache key in one process, with a
   recheck inside the lock.
2. **Self-healing** assets: a row whose object is missing is recompiled.
3. **Prunable** assets: a dry-run/apply job deletes rows and objects whose
   identity is stale.
4. **Byte-bounded** L1 cache: evict by PCM bytes and item count, and never
   cache a single clip larger than the budget.
5. Add tests that actually fail if any of the four protections is removed.

## 3. Non-goals

- No Pipecat cache adoption.
- No cross-process distributed lock. The DB unique key still prevents duplicate
  rows; duplicate spend across processes is acknowledged and logged, not solved.
- No content-orphan pruning (lines removed from the question bank). That is a
  separate content-lifecycle job.
- No UI change and no word-mark schema change.

## 4. Design

### 4.1 Single-flight `ensure_asset`

Add a per-process lock registry:

```python
_locks: dict[str, asyncio.Lock] = {}
_locks_guard = asyncio.Lock()

async def _lock_for(key: str) -> asyncio.Lock:
    async with _locks_guard:
        return _locks.setdefault(key, asyncio.Lock())
```

`ensure_asset` flow:

1. Normalize text, compute `key`, resolve storage.
2. Load the row. If it exists **and** its object exists, return it.
3. Acquire the per-key lock.
4. Re-load the row. If it exists and its object exists, return it.
5. Synthesize, align, write the object.
6. If a row already existed (the missing-object case), update it in place.
   Otherwise insert; keep the `IntegrityError` fallback as a second guard.
7. Release the lock and remove it from the registry in `finally` when no waiter
   remains.

The common same-process race now pays once. Two separate API workers can still
both synthesize before the unique insert; that is documented and outside this
PRD.

### 4.2 Object-presence repair

Add `exists(key) -> bool` to `ObjectStorage`:

- **S3/R2:** `head_object`; a 404/`NoSuchKey` is `False`, other errors propagate.
- **Local:** `Path.is_file()`.
- **Noop:** `False`.
- **Auto:** `primary.exists(key) or fallback.exists(key)`.

`ensure_asset` uses it before returning an existing row. If the row exists but
the object does not, log `tts_asset_repaired`, synthesize, put the object, and
update the row (`object_key`, `sample_rate`, `duration_ms`, `byte_size`,
`words`, `marks_source`, `marks_schema`, `status`).

`prewarm_chapter` also checks object presence when deciding whether a line is
missing, so the nightly job repairs the row instead of skipping it.

`lookup_clip` keeps its current behaviour: a missing object is a cache miss.
It must not synthesize on a read path.

### 4.3 Prune stale assets

Add `prune_assets(settings, storage=None, *, dry_run=True) -> dict`:

- Load all `TTSAsset` rows.
- For each row, recompute `cache_key(row.text, row.language, settings)`.
- If it differs from `row.cache_key`, the row is stale (old `ASSET_VERSION`,
  voice, model, pace, or sample rate).
- Dry-run returns counts and bytes; apply deletes the object and the row.
- Return `{"rows", "stale", "deleted", "objects", "bytes", "dry_run"}`.
- Content orphans (a line no longer in the bank but still on the current key)
  are out of scope; note them in the output as `orphans` if easy, but do not
  delete them in this PRD.

CLI:

```bash
cd api
python -m app.prewarm_audio --prune --dry-run   # report only
python -m app.prewarm_audio --prune             # delete stale rows/objects
```

`--prune` ignores `--chapter` and compiles nothing. It still calls `init_db()`
and prints the summary JSON. Document it in `README.md`.

### 4.4 Byte-bounded L1 cache

Replace the single `CACHE_SIZE = 64` with:

```python
CACHE_MAX_BYTES = 64 * 1024 * 1024
CACHE_MAX_ITEMS = 128
```

Add `TTSClip.byte_size` = `len(self.pcm) * 2` (16-bit mono).

`_clip_for`:

- On a hit, `move_to_end` and return.
- On a miss, fetch the clip.
- If `clip.byte_size > CACHE_MAX_BYTES`, do not cache it; return it directly.
  This prevents one long answer from consuming the budget or being retained
  when it cannot fit. The count cap was never the whole bug; the missing byte
  bound was.
- Insert, add to `_cache_bytes`.
- Evict oldest while `_cache_bytes > CACHE_MAX_BYTES` **or**
  `len(_cache) > CACHE_MAX_ITEMS`; subtract evicted bytes.
- Log evictions at debug with `bytes`, `items`, `evicted_key`.

Keep the existing `OrderedDict`; no new dependency.

### 4.5 Continuations slice the answer clip

A continuation ("Is the process in which green plants.") is not a new cache
line. The answer clip is already in L1 with word marks, so the line is a byte
slice of that clip: `marks[start].start_ms` to `marks[end-1].end_ms`, played through
`CachedSpeechMixin.play_clip` and counted as a cache hit. It is used only when
the clip is present, its marks are `stt-nova3-v1` (the aligned pass), and the
span addresses the clip exactly; otherwise the same text is synthesized live.
The compiled set therefore stays static: prompts, hints, model answers, points,
verdicts and compiled follow-ups. A continuation is a dynamic view of a static
answer, not a dynamic line.

### 4.6 Observability

Add structured log lines (no new metrics backend):

- `tts_asset_repaired` with `cache_key`, `object_key`
- `tts_asset_pruned` with `cache_key`, `bytes`
- `tts_cache_evicted` with `items`, `bytes`, `evicted`

## 5. Acceptance criteria

- Two concurrent `ensure_asset` calls for the same line produce **one** TTS
  call in one process and return the same row.
- A row with a missing object is recompiled on the next `ensure_asset` or
  `prewarm_chapter`; the row is updated, not duplicated.
- `python -m app.prewarm_audio --prune --dry-run` deletes nothing; `--prune` deletes
  stale rows and their objects; a second run is a no-op.
- The L1 cache never exceeds `CACHE_MAX_BYTES` or `CACHE_MAX_ITEMS`, and a clip
  larger than the budget is returned but not stored.
- `lookup_clip` still never synthesizes.
- Full API suite and Vite build green; no change to the normal cached path.

## 6. Test plan

`api/tests/test_tts_assets.py`:

- `test_concurrent_ensure_asset_synthesizes_once` — `asyncio.gather` with a
  counting, sleeping fake TTS; assert one call, one row.
- `test_concurrent_ensure_asset_waiter_gets_first_result`
- `test_missing_object_is_recompiled` — fake storage `exists=False`, then
  `put_file`; assert a second TTS call and an updated row.
- `test_existing_row_with_object_is_not_recompiled`
- `test_prewarm_repairs_missing_object`

New `api/tests/test_prune_assets.py`:

- `test_prune_dry_run_does_not_delete`
- `test_prune_removes_stale_version_and_object`
- `test_prune_keeps_current_row`
- `test_prune_is_idempotent`
- `test_prune_reports_bytes`

`api/tests/test_cached_tts.py`:

- `test_cache_respects_byte_budget` — one long clip plus many short ones.
- `test_oversize_clip_is_not_cached`
- `test_item_cap_still_applies`
- `test_lru_order_survives_byte_eviction`

New `api/tests/test_storage_exists.py`:

- local `exists` true/false
- noop `exists` false
- auto storage checks primary and fallback
- S3 404 maps to false (mock client)

## 7. Why the suite missed it

The existing tests call `ensure_asset` once, use a storage fake that always
returns bytes, never run two coroutines against the same key, and assert the
LRU by item count rather than memory. There is no prune command to test. The
full analysis is in `docs/research/local/test-gap-analysis.md`.

A mutation check should prove the tests bite: remove the lock, remove the
`exists` check, remove the byte eviction, or remove the prune delete, and at
least one test must fail.

## 8. Risks and rollout

- **Risk:** per-key locks can leak if a task is cancelled. Use `finally` and a
  waiter count, and test cancellation.
- **Risk:** `exists` on S3 adds a HEAD per cached lookup. Only call it in
  `ensure_asset` (compile/repair path), not `lookup_clip` (read path).
- **Risk:** pruning deletes objects. Default to `--dry-run` in the docs; the
  apply flag is explicit. The stale-key test is conservative: it only deletes
  rows whose current identity hash differs.
- **Risk:** a 64 MB L1 budget may be too high for small containers. Make the
  constants module-level and easy to lower; do not add a settings surface in
  this PRD.
- **Rollout:** one commit, no migration. Run `prewarm --prune --dry-run` in
  staging before the first apply.
