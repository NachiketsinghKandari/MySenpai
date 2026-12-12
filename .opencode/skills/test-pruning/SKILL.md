---
name: test-pruning
description: Remove duplicate, tautological, and implementation-detail tests without losing coverage of a critical path. Use when a suite has grown by accretion, when the same behavior is asserted through several entry points, or when a test encodes a bug as expected behavior (for example asserting a truncated string that the product should never say).
---

# Test pruning

Pruning is a coverage-preserving operation, not a line-count exercise. The goal
is fewer tests that each defend one behavior, with the critical paths still
covered at the layer that owns them.

## The four questions before deleting anything

1. **What regression does this test prevent?** If the answer is "none", it is a
   candidate. If the answer is a behavior on the core loop, it is not.
2. **Is the same assertion already made by another test?** Name it. Deletion is
   only safe when the surviving test exercises the same path, not merely a
   similarly named function.
3. **Is this asserting behavior or implementation?** Exact private attributes,
   log strings, source-text absence, and internal token indices are
   implementation. Keep one boundary test per module, not five.
4. **Does the assertion encode a bug?** If the product should never produce the
   asserted output, fix the test to the correct behavior. Never delete it
   silently: that erases the evidence.

## Never delete

- The only transport-level test of an ordering guarantee (for example
  `answer.reveal` before the answer audio).
- The only test of "a question always closes".
- The only test of authentication, ownership, or origin on the voice socket.
- The only test of read-back settlement, idempotent XP, or one-commit advance.
- The only test that every authored point is a substring of the model answer.
- The only test of a language/content sync contract.

When a test is the only coverage of one of these, mark it DO-NOT-REMOVE even if
it is small.

## Procedure

1. Read the test body and the production function it targets. Do not judge a
   test by its name.
2. Record the collected count before editing:
   `python -m pytest -q tests/<file> --collect-only | tail -1`.
3. Delete one function at a time. Remove its now-unused imports.
4. Run the file after each batch:
   `python -m pytest -q tests/<file>`.
5. Run the linter on the file:
   `python -m ruff check --select E9,F tests/<file>`.
6. Re-record the collected count and report deleted / remaining.
7. If a deletion makes a *remaining* test fail, stop. That means the deleted
   test was sharing a fixture or a side effect. Restore it and report.

## Working alongside other edits

If the working tree has in-flight production changes, only claim failures in
the files you edited. Report failures elsewhere; do not fix them, and do not
delete a test to make an unrelated failure disappear.

## Reporting

Per file: functions removed, tests remaining, the reason category for each
removal, and any test you chose to keep because it was the only coverage of a
critical path. State explicitly if a listed removal was skipped and why.

The current task's exact manifest is in `removals-2026-12-12.md` next to this
file. Do not infer extra removals from it; it is exhaustive for this pass.
