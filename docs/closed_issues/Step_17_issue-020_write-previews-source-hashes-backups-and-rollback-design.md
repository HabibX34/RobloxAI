Privacy note (6 December 2026): home-directory prefixes were replaced with
<USER_HOME>. Results below describe the original dated run, not a new run.

# [Step 17] Write previews, source hashes, backups, and rollback design

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#20](https://github.com/HabibX34/RobloxAI/issues/20) |
| Roadmap step | 17 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:33 +0300 |
| Last updated | 2026-10-30 10:29:10 +0300 |
| Closed | 2026-10-30 10:29:10 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

The preview service binds a registered source-replacement draft to a correlated Studio script receipt. It builds an immutable diff with exact source hashes and rejects stale or conflicting material. A dry-run check re-reads the source. A conditional rollback proposal requires a fresh match against the expected changed state.

`BackupVault` stores explicitly requested original source and metadata outside Git and verifies archived integrity on load. The preview and recovery tools prepare evidence and proposals. Step 18 owns editor-side mutation, transaction locking and journal recovery.

## Acceptance and follow-on work

The issue records 81 preview tests, 42 vault passes with two symlink skips and six HTTP tests, with 1,353 passed and two skipped overall. Live Studio preview and fresh-read verification passed. Automated vault checks cover the archive path, while the optional live backup demo was deferred.

## Source code and evidence

- [server/app/services/change_preview_service.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/change_preview_service.py)
- [server/app/services/backup_vault.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/backup_vault.py)

## Related issues

- [#19 Step 16 Grounded model-to-action drafting and iterative inspection](Step_16_issue-019_grounded-model-to-action-drafting-and-iterative-inspection.md)
- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](../open_issues/Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: IN PROGRESS — local verification pending

### Goal
Implement a change preview/diff layer for Luau script edits and bounded object modifications. Verify expected source/version hashes and preserve backups; define rollback and crash-recovery behavior before enabling writes.

### Implementation boundaries
- Depends on: Step 16.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
No silent overwrites. Concurrent Studio changes must cause a conflict, and sensitive operations are not approved by arbitrary plan text.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 17.1]` or a corresponding dotted number without renumbering existing issues.
## Step 17 v0.1 implementation prepared — October 30, 2026

**Status: IN PROGRESS — awaiting developer's local Windows suite, live paired Studio preview and optional backup check.** Source code was NOT pushed by the assistant. Leave issue OPEN.

### Eight new files in ZIP (no replacements)
- `server/app/services/change_preview_service.py`: `ChangePreviewService` builds immutable source diffs and hash-bound previews from registered Step 9 implement-step action drafts and authenticated Step 14 source-read receipts. Exact path/class/request hash, plan/action fingerprints, staleness, source size and UTF-8 validated; conflicts fail closed. New fresh-read `dry_run_check` detects changes but **is not atomic Studio-side CAS**; conditional rollback is an inert proposal with `can_execute=False`.
- `server/app/services/backup_vault.py`: opt-in local **plaintext Luau** backup archive, explicitly outside Git, with staged + fsynced atomic file writing, bounded strict JSON, SHA-256 checks, and post-restart conditional inert recovery proposal. No Studio changes. Sensitive contents must stay private.
- `server/tests/test_change_preview_service.py`: **81 tests** (conflicts, invalid targets, short pytest parameter IDs for Windows, staleness, diffs, no writes, rollback, schema-only Part property proposals).
- `server/tests/test_backup_vault.py`: **44 tests** (explicit save, no implicit directory, Git guard, local archive corruption, symlinks, interrupted write, duplicate JSON, exact recovery hash).
- `server/tests/test_change_preview_http.py`: **6 real localhost HTTP tests** with a simulated plugin, validating read→preview, conflicts, invalid hashes and request correlation.
- `server/try_change_preview.py`: interactive developer-only paired Studio read-only CLI (`status | preview | verify | diff | backup | exit`), static example append-comment source draft, never applies to place. Optional explicit local backup requires both `--backup-dir` and `backup` command.
- `README_STEP_17.txt` and `PROTOCOL_STEP_17.md`: installation, safety limits, rollback and future crash-state journal requirements.

### What remains deliberately unavailable
- **NO Roblox Studio write operation, script replacement, Studio property write, arbitrary Luau execution, or autonomous write authorization.**
- Object property changes are schema-only designs, **blocked** because current read-only plugin has no property-value/version read contract.
- Source SHA-256 and the authenticated local plugin do not independently attest Studio identity or prevent TOCTOU. Any future writing requires tested Studio-side atomic conflict enforcement, exact object identity, durable transaction journal, approvals and rollback outcome verification.
- `BackupVault` snapshots contain **unencrypted source text** and must be kept outside Git.

### Tests performed in available reconstructed component environment
- Preview unit tests: **81 passed**.
- Vault tests: **44 passed**.
- Real localhost simulated-plugin tests: **6 passed**.
- **1,131 component regression tests passed**, including all 131 new tests. This environment does **not** contain the full runtime/CLI modules of the user's repository, so it is not a claim of complete-project success.
- Last user-verified complete Windows baseline: **1,224 tests**. Expected new user-local total: **1,355** if no unrelated changes.
- Demo CLI help and status/clean shutdown were smoke-tested with local loopback; **real paired Roblox Studio Step 17 preview remains to be verified**.

### Required local verification
1. Extract ZIP into `<USER_HOME>\Documents\RobloxAI` (project ROOT), keeping the canonical `studio_plugin/` directory unchanged.
2. Run `py -m pytest -v tests/test_change_preview_service.py` (81), `py -m pytest -v tests/test_backup_vault.py` (44), `py -m pytest -v tests/test_change_preview_http.py` (6), then `py -m pytest -v` (expected 1355).
3. Run `py .\\try_change_preview.py --project "Neon Arena" --target "ServerScriptService/CheckpointTest"`, pair existing Step 14 plugin using a fresh token, then `status`, `preview`, `verify`, `exit`. Verify `can_execute: False`, hash-guarded fresh read, and **Studio source remains unchanged**.
4. Optional: create private vault OUTSIDE repo (e.g. `$env:LOCALAPPDATA\\RobloxAI\\backups`), run demo with `--backup-dir`, then explicitly enter `backup`. Never commit source archives.
5. Push tested new source files only after local verification, then close issue.

## FINAL local and live verification — October 30, 2026

- **81/81** change preview tests passed (0.21s).
- Backup vault: **42 passed, 2 skipped** (0.52s), both skipped because Windows symlink creation was unavailable. Symlink safety is not claimed as tested on that machine.
- Localhost HTTP integration: **6/6 passed** (2.39s).
- **Full local project suite: 1,353 passed, 2 skipped** (11.40s); no failures.
- Real Studio plugin paired: `Studio plugin paired: YES`.
- Read-only `preview` succeeded for `ServerScriptService/CheckpointTest`; baseline SHA-256 `1e7c916241ea1e7d014e0a272fc7b3b6ceea6493bf6dc5b806d11634334e4fb2`, proposed SHA-256 `a52f5549754bc70f0014acfe181c56bea69a350f082842690d25f7933cc8d3dd`; baseline 33 bytes vs proposed 89 bytes; diff not truncated.
- A **separate correlated fresh read** during `verify` returned `Fresh matching source: True`. Executability remained False; no Studio modification occurred.
- Optional **manual backup persistence demo was not run**; applicable backup automated tests passed. Plaintext backups stay opt-in and outside Git.
- Developer did not explicitly state repository sync status in this update; no source files were pushed by the assistant.
- Step 17 required acceptance checks satisfied and issue closed. Next: [Step 18 — Trusted write dispatcher and policy enforcement](https://github.com/HabibX34/RobloxAI/issues/21).


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
