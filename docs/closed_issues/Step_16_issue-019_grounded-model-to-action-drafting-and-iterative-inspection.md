# [Step 16] Grounded model-to-action drafting and iterative inspection

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#19](https://github.com/HabibX34/RobloxAI/issues/19) |
| Roadmap step | 16 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:31 +0300 |
| Last updated | 2026-10-30 09:50:56 +0300 |
| Closed | 2026-10-30 09:50:55 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

The grounded drafting service builds a bounded model prompt from successful, current inspection receipts. It uses observed paths and classes to constrain proposed reads. It validates returned action JSON against the exact proposal and step, then registers a draft for the independent read executor. Invalid, stale, cross-project and out-of-scope drafts fail before dispatch.

## Acceptance and follow-on work

The issue records 88 service tests, six HTTP tests and 1,224 full-suite tests. The paired model and Studio demo completed the expected inspection workflow. A later Step 20 model-planned resume encountered `grounded_draft_refused` at S2. Its tracking issue links the Step 16 demo as a diagnostic for the newer workflow. That resume acceptance is tracked under Step 20.

## Source code and evidence

- [server/app/services/grounded_action_service.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/grounded_action_service.py)
- [server/try_grounded_action_drafting.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/try_grounded_action_drafting.py)
- [docs/STEP20_MODEL_PLANNED_RESUME.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP20_MODEL_PLANNED_RESUME.md)

## Related issues

- [#18 Step 15 Read-only executor and step prerequisite verification](Step_15_issue-018_read-only-executor-and-step-prerequisite-verification.md)
- [#20 Step 17 Write previews, source hashes, backups, and rollback design](Step_17_issue-020_write-previews-source-hashes-backups-and-rollback-design.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](../open_issues/Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](../open_issues/Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Translate planner steps into strict draft actions; feed trusted observations into subsequent reasoning while protecting the system prompt from untrusted Studio content. Compare drafts against actual hierarchy/scripts and replan when assumptions fail.

### Implementation boundaries
- Depends on: Step 15.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
Models may suggest actions but cannot dispatch them. Evidence binds target paths/versions to action drafts; tests cover prompt injection and wrong-target action drafts.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 16.1]` or a corresponding dotted number without renumbering existing issues.
## Step 16 v0.1 implementation prepared — October 30, 2026

**Status: IN PROGRESS — developer-local verification pending.** No source code has been pushed by the assistant. The GitHub issue must remain OPEN until real local tests and Studio/Ollama demo results are confirmed.

### Six new files in the ZIP (no existing files replaced)
- `server/app/services/grounded_action_service.py`: obtains **actual successful Step 15 read receipts**, validates plan/project/action fingerprints, time-to-live and current human review/policy, constructs bounded prompt observations **without Luau source**, parses strict ActionService JSON, then checks every model-proposed path against observed objects or known service roots.
- `server/tests/test_grounded_action_service.py`: **88** unit/security/grounding tests, including prompt injection, invented paths, wrong classes, disallowed Studio writes, cross-project isolation, stale/discarded receipts, failed reads, generated-plan/step spoofing, policy settings and observation changes during generation.
- `server/tests/test_grounded_action_http.py`: **6** real localhost HTTP tests with a **fake plugin**, exercising observed hierarchy → draft read → independent trusted executor dispatch → verified receipt → dependent inspect-step completion.
- `server/try_grounded_action_drafting.py`: interactive real Studio / local Ollama demo, or `--simulate-model` with real Studio reads but deterministic fake model suggestions. Commands: `status | inspect | evidence | draft | run | progress | exit`.
- `PROTOCOL_STEP_16.md` and `README_STEP_16.txt`: installation, evidence provenance, strict JSON schema, test, security and demonstration docs.

### Security boundaries
- Model text **never calls Studio**, grants permissions, alters `settings.toml`, sets step completion, or triggers arbitrary Luau. Proposed batches have `can_execute=False`.
- The only operations Step 16 proposes are `studio.inspect_hierarchy` and `studio.read_script`; reads must refer to already observed correct-type targets, or known service roots for bounded exploration.
- Raw returned script source is **not included in the model prompt by default**. Only path, class, truncation and locally validated source hash metadata can be included. Plugin-reported data is not independent Roblox Studio attestation.
- Actual action dispatch remains exclusively Step 15's trusted read-only executor, rechecking its independent safety gates. No Studio edits or write permissions are enabled.
- Existing `studio_plugin/RobloxAI_Bridge.lua` stays unchanged; no plugin reinstall is necessary.

### Verification performed here
- Step 16 unit tests: **88 passed**.
- Step 16 real-loopback integration tests: **6 passed**.
- Full available reconstructed component regression: **1,164 tests passed** (includes 94 new tests). This reconstruction omits some project-local runtime/CLI suites, so it is **not** a claim about the user's complete test suite.
- Last developer-verified full Windows suite: **1,130**. Expected full Windows total after unzipping: **1,224**, assuming no unrelated changes.

### Required developer-local acceptance
1. Extract ZIP into repository ROOT (`RobloxAI/`), preserving paths.
2. `py -m pytest -v tests/test_grounded_action_service.py` → 88; `py -m pytest -v tests/test_grounded_action_http.py` → 6; `py -m pytest -v` → expected 1,224.
3. Start `py .\\try_grounded_action_drafting.py --project "Neon Arena"` (Ollama) or add `--simulate-model` (deterministic fake model), pair existing local Studio plugin with a **fresh secret that is never shared in issue text**.
4. `inspect` reports real hierarchy; `evidence` reports grounded paths/hash only; `draft` returns an inert, validated next read for a real observed path; `run` succeeds only via Step 15; `progress` shows S1 and S2 true if both reads succeeded.
5. No Studio changes or database/file writes occur. Push source only after local verification; close issue then.

**Canonical folder is `studio_plugin/`**, not `roblox_plugin/` or `studio-plugin/`.

## Step 16 Windows pytest-parameter hotfix v0.1.1 — October 30, 2026

Developer's Python 3.15 / pytest 9.1.1 Windows results:
- `test_grounded_action_http.py`: **6 passed**.
- `test_grounded_action_service.py`: **87 passed, 2 errors** (setup and teardown of the **same test case**).
- Root cause: one parameter of `test_bad_model_output_never_records_draft` is `"x"*91000`. Without an explicit short case ID, pytest incorporates this huge value into `PYTEST_CURRENT_TEST`, which exceeds Windows' **32,767-character** environment variable limit *before the test body runs*. This is a test ID/Windows OS limitation, not a model validation failure.
- Hotfix v0.1.1 changes **only `server/tests/test_grounded_action_service.py`**, wrapping the same 91,000-character input as `pytest.param("x"*91000, id="oversized-model-response-91000-chars")`. The security coverage is unchanged.
- **94 new Step 16 tests passed** in reconstructed environment; **1,000 component regression tests passed** after aligning an outdated local Stage 14 fixture with already-adopted canonical `studio_plugin/` path (no user repository source/Studio/plugin changes).
- **Expected full local total remains 1,224 tests**, pending user validation.
- Remains OPEN. No source was pushed to GitHub by the assistant.

## FINAL verification — October 30, 2026

- **88** Step 16 grounded action service tests passed (0.24 s).
- **6** Step 16 HTTP integration tests passed (0.44 s).
- **Full local project regression: 1,224 tests passed** (8.45 s).
- Developer reports GitHub is up to date with Windows pytest 9.1.1 hotfix.
- Real Roblox Studio authenticated plugin paired (`Studio plugin paired: YES`).
- `inspect` succeeded with **two real plugin-reported nodes**: `ServerScriptService` and `ServerScriptService/CheckpointTest`.
- `evidence` produced one bounded trusted receipt, observed two nodes, and **did not include script source** in the LLM prompt.
- First Ollama attempt reported transient `GroundedGenerationError / OllamaProviderError`; **retry succeeded with configured `gpt-oss:20b`**, proposing valid `studio.read_script ServerScriptService/CheckpointTest`.
- Proposal was inert (`Can execute from model text alone: False`); Step 15 trusted executor performed the actual read and validated the source digest locally.
- `progress` confirmed **S1 inspected True / S2 grounded read complete True**.
- No Studio modifications, Luau execution, SQLite, or persistent writes occurred. Observations remain plugin-reported, not independent Roblox Studio process attestation.
- Step 16 acceptance criteria satisfied; close issue. Next: [Step 17 — Write previews, source hashes, backups and rollback design](https://github.com/HabibX34/RobloxAI/issues/20).


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
