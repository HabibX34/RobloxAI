# [Step 15] Read-only executor and step prerequisite verification

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#18](https://github.com/HabibX34/RobloxAI/issues/18) |
| Roadmap step | 15 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:29 +0300 |
| Last updated | 2026-10-30 08:02:33 +0300 |
| Closed | 2026-10-30 08:02:33 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`TrustedReadOnlyExecutor` evaluates registered read drafts, current review and policy, prerequisites and budget before dispatching through the inspector. It records the correlated result for each action. An inspection step completes when its registered actions have matching successful receipts. Changes to the action manifest invalidate dependent completion. Cancellation and expired work stop advancement.

## Acceptance and follow-on work

The issue records 54 unit tests and six HTTP integration tests, with 1,130 full-suite passes. The live demo completed S1 from hierarchy inspection and the dependent S2 from a verified script read. Steps 19 and 20 now build multi-step runs and persisted checkpoint evidence on this executor.

## Source code and evidence

- [server/app/services/read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/read_only_executor.py)
- [server/try_read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/try_read_only_executor.py)

## Related issues

- [#17 Step 14 Live read-only hierarchy and script inspection](Step_14_issue-017_live-read-only-hierarchy-and-script-inspection.md)
- [#19 Step 16 Grounded model-to-action drafting and iterative inspection](Step_16_issue-019_grounded-model-to-action-drafting-and-iterative-inspection.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](../open_issues/Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](../open_issues/Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Create a restricted executor for read-only commands with dependency checks, results, failures, cancellation and verified completion states. Prevent untrusted model text from calling arbitrary tools.

### Implementation boundaries
- Depends on: Step 14.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
No write operations, no bypass of the authorization policy. Completed steps require verified results, not model assertions.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 15.1]` or a corresponding dotted number without renumbering existing issues.
## Step 15 v0.1 implementation prepared — October 30, 2026

**Status: IN PROGRESS / waiting for developer's local tests and live Roblox Studio verification.** Source code has NOT been pushed by the assistant.

### Six new files delivered in local ZIP
- `server/app/services/read_only_executor.py`: trusted, bounded read-only executor; binds real Orchestrator, ActionService, Step 12 autonomy policy and run budget, and Step 14 StudioInspector; only `studio.inspect_hierarchy` and `studio.read_script` may dispatch.
- `server/tests/test_read_only_executor.py`: 54 unit tests including plan/action fingerprints, policy allowlists, human review rejections, cancellation before/during reads, failed transport, target/receipt mismatch, exact-action replay, multiple actions and dependencies.
- `server/tests/test_read_only_executor_http.py`: 6 actual localhost HTTP tests with a **fake plugin**, testing successful reads, source SHA256, errors, invalid hashes, unpaired bridge and prerequisite refusal.
- `server/try_read_only_executor.py`: paired Studio demo with static 2-step plan: S1 inspect hierarchy, S2 read script if S1 is complete; no LLM or writes.
- `README_STEP_15.txt` and `PROTOCOL_STEP_15.md`.

### Behavior and hard boundaries
- Allowed routine reads proceed unattended under both `require_approval=true` and `false`; current human `rejected`, `pending`, `stale` or `expired` review blocks.
- An **INSPECT** step can be marked complete only if *all registered read actions* have strict correlated successful results. New/discarded action drafts invalidate earlier completion and its dependents. Model-generated assertions cannot mark steps complete.
- Explicitly rejects Studio writes and arbitrary Luau/shell execution under either setting. Source is not printed in the demo; in-memory receipts are plugin-reported, not independent Studio attestation.
- The `studio_plugin/` folder remains canonical; **no existing Python or Luau files replaced**.

### Test evidence so far
- **54** Step 15 unit tests passed.
- **6** Step 15 real-loopback HTTP tests passed.
- **1,070** tests passed in available reconstructed component snapshot (includes 60 Step 15 tests), but this omits some older suites requiring files not mounted in that environment.
- Last *developer-verified complete Windows suite* is **1,070** tests after Step 14. **Expected developer-local complete total: 1,130**.
- Standalone demo startup/status/progress/shutdown exercised in test context; **real Studio demo pending**.

### Required user-local verification before closing
1. Unzip to repository ROOT; do not replace installed Step 14 Studio plugin.
2. Run `py -m pytest -v tests/test_read_only_executor.py`, `py -m pytest -v tests/test_read_only_executor_http.py`, then `py -m pytest -v`.
3. Start `py .\\try_read_only_executor.py --project "Neon Arena"`, pair using a freshly generated **private** token and the existing Studio plugin.
4. `inspect ServerScriptService 2` should succeed and complete S1; `read ServerScriptService/CheckpointTest` should return script hash evidence and complete S2; `progress` must display True for both.
5. Verify no Studio modifications, Luau execution, file writes, or SQLite changes. Then push and close Step 15.

## Step 15 final local and live verification — October 30, 2026

- **54** read-only executor unit tests passed (0.26s).
- **6** read-only executor HTTP integration tests passed (1.13s).
- Full project regression: **1,130 tests passed in 9.19s**.
- Developer reports GitHub source is up to date.
- Real Roblox Studio plugin paired (`status: YES`), executor inspected `ServerScriptService` and observed `CheckpointTest`, then read `ServerScriptService/CheckpointTest` with locally validated source hash.
- Dependency S1 initially incomplete, S1 became complete after successful hierarchy inspection, then S2 completed only after successful correlated script read; final `progress` displayed **S1 True, S2 True**.
- Plugin-reported observations are not independent attestation of Roblox Studio identity. No Studio modifications, Luau execution or persistent writes occurred.
- Acceptance criteria met; close Step 15. Next: [Step 16 — grounded model-to-action drafting](https://github.com/HabibX34/RobloxAI/issues/19).


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
