# [Step 18] Trusted write dispatcher with action-scope policy enforcement

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#21](https://github.com/HabibX34/RobloxAI/issues/21) |
| Roadmap step | 18 |
| GitHub state | Open |
| Implementation status | In progress |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:34 +0300 |
| Last updated | 2026-11-02 00:04:00 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 33 |

## Current status

The trusted write boundary is in progress. Existing disposable labs support reviewed operations in tightly restricted targets. The v2 implementation has reached a connection-only Studio peer with offline Windows acceptance. The peer's supervised native Studio gate and the general write dispatcher remain open.

## Implementation and milestone history

The dispatcher starts from a registered preview and revalidates the action, policy, human review and exact target before proceeding. The first implementation exercised compare-and-swap (CAS) in memory. The lab path then added editor-side source preconditions, private backups, transaction records and a separate readback. The scope progressed from one fixed sandbox fixture to two explicitly allowlisted ModuleScripts in a disposable project. Exact action review, typed confirmation and cooperating process locks govern these lab operations.

| Milestone | Delivered capability and evidence |
| --- | --- |
| Stage 1 | Trusted eligibility gate and in-memory CAS. The simulator checked expected hashes and preserved the paired Studio source. Windows reported 1,412 passes and 2 skips. |
| 18.1 | Native fixed-fixture CAS lab with Apply and Restore, exact ModuleScript checks and a callback that rechecks source. The recorded Windows run had 1,470 passes and 2 skips. |
| 18.2 | Separate authenticated fixed-sandbox loopback transport on port 8766, one queued request and distinct human confirmation in Studio. The later recorded Windows baseline had 1,593 passes and 2 skips. |
| 18.3 | Backup, journal, delivery and independent read channel integrated for fixed-sandbox transactions. Recorded Apply and Restore reached verified readback. Windows reported 1,703 passes and 3 skips. |
| 18.4 | Bound plan/action review, policy and source evidence to the sandbox transaction. Exact preview revalidation handles pre-prepare expiry. Windows reported 1,803 passes and 5 skips. |
| 18.5A–B | Added exact-scope preflight, source-free evidence, OS locking and transaction-lifetime lock ownership. Two-console contention and controlled Apply/Restore were accepted. B recorded 1,908 passes and 8 skips. |
| 18.5C1–C2 | Scoped v1 lab on port 8767 with two allowed ModuleScripts, bounded UTF-8 source and reviewed hash. C2 wired registered policy and approval evidence. Its accepted Windows run had 2,097 passes and 11 skips. |
| 18.5D | Registered-action adapter into the scoped lab, with single-use binding, exact confirmation, backup and lock. Windows reported 2,174 passes and 11 skips plus disposable Apply and Restore. |
| 18.5E1–E2 | Identity-boundary assessment, evidence audit, failure classification and fresh read-only recovery checks. E2 reported 2,398 passes and 11 skips. |
| 18.5F1–F2 | Isolated process termination and a supervised interruption before queueing. F2 reported 2,591 passes and 11 skips. A fresh baseline read supported separate journal reconciliation. |
| 18.5G1–G2 | Added queued-interruption assessment and supervised recovery. G2 reported 2,833 passes and 11 skips. Delivery remained uncertain until the recovery process classified the available evidence. |
| 18.5H1 | Modeled process epochs, stale pending requests and replay. Windows reported 2,977 passes and 11 skips. |
| 18.5H2–H2.2 | Lua watchdog, two-second lease, original 150-second deadline and source-free timing evidence. H2.2 reported 3,162 passes and 17 skips. The documented stop-to-probe-failure correlation was 2,020 ms. |
| 18.5I1–I2 | Modeled callback lifecycle and generation-bound envelopes with exact transaction, request, target and digest fields. |
| 18.5I3A–I3C | Added a strict wire draft, disabled idle-only shadow, synthetic role continuity and in-process binding. |
| 18.5I3D–I3F | Captured host-held read snapshots, correlated them with shadow sessions and exercised lifecycle faults. I3F reported 3,784 passes and 17 skips. |
| 18.5I3G | Added deterministic symbolic coverage. Windows reported 70 focused passes and 3,854 full-suite passes with 17 skips. The canonical matrix covers 71 schedules and the length-three matrix covers 4,096. |
| Combined I | Accepted the offline workstream with matching source inventory and report digest. The actual-class synthetic harness exercised 61 faults and 15 baselines. Windows reported 3,962 passes and 18 skips. |
| Live v2 design | Specified protocol, trust, failure handling and acceptance gates, with executable offline design checks. Windows reported 4,084 passes and 18 skips. |
| Command-free v2 prototype | Added separate loopback pairing, polling, probes and disconnect, plus a diagnostic SQLite intent journal. Windows reported 4,149 passes and 19 skips. |
| Host-owned binding | Bound the optional v2 session to a private host read snapshot and separate durable correlation records. Windows reported 4,194 passes and 19 skips, with a synthetic continuity and restart check. |
| Connection-only Studio peer | Added a disabled-by-default Lua peer and explicitly armed lab. It uses the existing Bridge for host-held read session continuity and exchanges idle messages. Windows offline acceptance reported 58 focused passes with one skip and 4,246 full-suite passes with 20 skips. Native peer validation remains open. |

The counts are historical developer-reported Windows checkpoints for different source baselines. The latest connection-peer acceptance appears in the peer document's final section. The older Step 18.5 index still describes that offline gate as pending.

## Transaction and recovery details

A lab transaction binds the exact target, current source digest, replacement digest, approval and policy fingerprint. It saves the baseline privately, takes the cooperating target lock and records intent before delivery. The editor checks target and source in its callback. A correlated plugin result followed by a separate fresh read is needed to classify verified completion. Loss of a response, disconnect or ambiguous delivery requires durable uncertainty and explicit reconciliation. A later baseline read can support an observation of the current source. Delivery history needs its own evidence.

The connection-only peer and v2 session prototype have idle-only capability. Host binding checks continuity before and after operations. Sequential checks leave a race if the host or Bridge changes immediately after the last check. A read-session match is a local continuity observation. Production identity and mutation-time guarantees require their own design decision.

## Remaining work and acceptance

1. Complete the supervised disposable-place connection-only test. Record real plugin load and idle sequencing, disconnect and unload handling, timeout, same-journal restart refusal and the exact tested plugin digest.
2. Settle the trust model for the intended Studio process and place. Define the identity evidence available to the host, and the production scopes that evidence can support.
3. Specify the actual mutation-time authority check. Preserve `unknown` and quarantine wherever the editor callback can race process loss after the last probe.
4. Implement separately reviewed versioned command and result delivery. Bind each command to the exact action, policy, current target, expected and proposed digests, peer generation, original deadline and unique transaction/request. Reject replay and stale review at delivery and at the editor boundary.
5. Integrate durable pre-delivery intent, private backups, cooperating target locks, outcome readback and recovery into the approved scope. Test conflicts, expiry, lost acknowledgements and restart. A future conditional rollback needs fresh authorization and a compare-and-swap precondition of its own.
6. Demonstrate the complete bounded writer and recovery path on Windows Studio within its declared trust model. General write acceptance depends on those observations and the parent issue criteria.

## Source code and evidence

- [server/app/services/trusted_write_dispatcher.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/trusted_write_dispatcher.py)
- [server/app/services/trusted_scoped_dispatch_adapter.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/trusted_scoped_dispatch_adapter.py)
- [server/app/services/scoped_transaction_audit.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/scoped_transaction_audit.py)
- [server/app/tools/scoped_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/scoped_cas_transport.py)
- [server/app/services/scoped_v2_fault_coverage_report.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/scoped_v2_fault_coverage_report.py)
- [server/app/tools/v2_session_prototype.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/v2_session_prototype.py)
- [server/app/services/v2_host_binding.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/v2_host_binding.py)
- [server/app/services/v2_connection_lab.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/v2_connection_lab.py)
- [studio_plugin/RobloxAI_V2_Connection_Peer_Disabled.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/RobloxAI_V2_Connection_Peer_Disabled.lua)
- [docs/step18_5/VALIDATION_HISTORY.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/VALIDATION_HISTORY.md)
- [docs/step18_5/I_WINDOWS_ACCEPTANCE.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/I_WINDOWS_ACCEPTANCE.md)
- [docs/step18_5/V2_DESIGN_WINDOWS_ACCEPTANCE.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/V2_DESIGN_WINDOWS_ACCEPTANCE.md)
- [docs/step18_5/V2_PROTOTYPE_WINDOWS_ACCEPTANCE.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/V2_PROTOTYPE_WINDOWS_ACCEPTANCE.md)
- [docs/step18_5/V2_HOST_BINDING_WINDOWS_ACCEPTANCE.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/V2_HOST_BINDING_WINDOWS_ACCEPTANCE.md)
- [docs/step18_5/V2_CONNECTION_PEER.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/V2_CONNECTION_PEER.md)
- [docs/step18_5/v2_live_design/ACCEPTANCE_PLAN.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/v2_live_design/ACCEPTANCE_PLAN.md)
- [docs/step18_5/v2_live_design/TRUST_MODEL_AND_DECISIONS.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/v2_live_design/TRUST_MODEL_AND_DECISIONS.md)

## Related issues

- [#20 Step 17 Write previews, source hashes, backups, and rollback design](../closed_issues/Step_17_issue-020_write-previews-source-hashes-backups-and-rollback-design.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)
- [#28 Step 27 Security, fault injection, concurrency, and recovery hardening](Step_27_issue-028_security-fault-injection-concurrency-and-recovery-hardening.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: IN PROGRESS — simulation-only stage ready; real write transport pending

### Goal
Connect authorized, capability-limited operations to trusted Studio mutation APIs. Require exact target state, allowed operation, valid policy decision, dependency completion and human review when settings require it; never treat model-generated text as permission.

### Implementation boundaries
- Depends on: Steps 12, 17.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
The same command has differing approval UX under `require_approval = true/false`, but core safety checks always run. No arbitrary filesystem/HTTP/code execution. Partial failure is reported and recoverable.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 18.1]` or a corresponding dotted number without renumbering existing issues.
## Step 18 stage 1 — trusted write policy gate + in-memory CAS (v0.1.0), prepared October 30, 2026

**Status: IN PROGRESS / NOT a real Studio write implementation.** Do not close Step 18 until a separate Studio-side conditional mutation protocol is implemented, tested and reviewed. No source files were pushed by assistant.

### Six files, all new, ZIP distributed for local validation
- `server/app/services/trusted_write_dispatcher.py`: trusted registries' current plan/action/preview fingerprints, project and operation allowlists, exact per-action human review status, Step 15 inspect prerequisites, fresh hash-validated Step 17 source receipts, private backup-first sequencing, run budget/cancellation, one-shot transaction records and strict **in-memory-only** compare-and-swap simulator. **No real Studio write method or privileged plugin call exists.**
- `server/tests/test_trusted_write_dispatcher.py`: **53 tests**, including require_approval true/false UX, trusted prior scopes and explicit human action review, vetoed/pending/stale reviews, disabled ops, project allowlist, source conflict, backup mandatory, no retry after uncertain result, cancellation, fingerprint mutation and no code execution.
- `server/tests/test_trusted_write_dispatcher_http.py`: **6 actual localhost HTTP tests** with a simulated read-only Studio peer, including fresh paired source receipts, bad hashes, conflicts and proof no write packets are enqueued.
- `server/try_trusted_write_gate.py`: interactive paired **read-only** CLI. Default: `status | preview | gate | verify | progress | exit`. Only when started with `--simulate --backup-dir PRIVATE_OFF_GIT_DIR` is `simulate` enabled; then only an IN-MEMORY source is modified, and Studio source is read again to verify unchanged. Demo `--approval` and `--demo-reviewed-scope` flags affect only a synthetic simulation policy, not `settings.toml` or real write permission.
- `README_STEP_18.txt` and `PROTOCOL_STEP_18.md`: usage, security invariants, limitations and requirements for next real-write protocol.

### Tests completed in available reconstructed component environment
- New unit/security cases: **53 passed**.
- Real localhost fake plugin HTTP cases: **6 passed**.
- **1,190 reconstructed regression tests passed** total. The reconstruction did not contain all the user's local CLI/runtime modules (excluded an old CLI planner fixture that imports unavailable sibling `test_chat_service`); no claim of complete-project regression here.
- Previous developer-verified full Windows suite after Step 17: **1,353 passed, 2 skipped** (symlink creation unavailable). Expected after adding 59 tests: **1,412 passed, 2 skipped**, pending user verification.
- Demonstration CLI startup/status/progress/shutdown smoke-tested. No real Studio live read was performed from this environment.

### Required acceptance for this stage
1. Extract ZIP to project ROOT; preserve canonical `studio_plugin/` and do not reinstall plugin.
2. `py -m pytest -v tests/test_trusted_write_dispatcher.py` (53), `py -m pytest -v tests/test_trusted_write_dispatcher_http.py` (6), and `py -m pytest -v` (expected 1412 passed, 2 skipped).
3. Pair existing plugin with `py .\\try_trusted_write_gate.py --project "Neon Arena" --target "ServerScriptService/CheckpointTest"`, run `preview`, `gate`, `verify`. Confirm default write gate blocked and real Studio unchanged.
4. Optional simulation: create a private BACKUP folder outside Git and start with `--simulate --approval false --backup-dir PRIVATE_DIR`, pair, then `preview`, `gate`, `verify`, `simulate`, `progress`. Expect `simulated_succeeded` IN MEMORY and `Studio baseline still matches: True`.
5. The real write transport and Studio-only conditional source hash check remain outstanding; use a separately tracked Step 18.1 if needed, WITHOUT renumbering the roadmap.

### Remaining actual Step 18 acceptance
Implement and verify plugin-side `ScriptEditorService:UpdateSourceAsync` compare-and-swap callback, per-write capability negotiation, exact instance/target identity, backup durability, replay/timeout uncertainty, post-write validation and guarded recovery. Studio must NEVER apply on stale source; Luau callback may be reinvoked, must compare current editor source each time and return nil on conflict. Until that passes, the existing plugin is read-only and no real Studio write claim is valid.

## Stage 1 FINAL local verification — October 30, 2026
- Developer reported GitHub up to date after installing stage-1 package.
- `test_trusted_write_dispatcher.py`: **53 passed in 0.48s**.
- `test_trusted_write_dispatcher_http.py`: **6 passed in 1.98s**.
- Complete Windows regression: **1,412 passed, 2 skipped in 13.68s**. Both skips are existing Windows symlink-creation tests, not new failures.
- Real paired Studio demo default: preview valid, gate **blocked** (`Operation is not enabled in trusted configuration`), fresh source still matches, 0 real replacements, Studio write disabled.
- Real paired Studio + **in-memory-only** `--simulate --approval false`: gate `eligible` but `Can execute in Studio: False`; simulation `simulated_succeeded`, private off-Git backup ID recorded, locally simulated proposed SHA-256 matched, Studio source verified unchanged; 1 simulated transaction and **0 real Studio replacements**.
- This verifies **Stage 1 only**. **Step 18 remains OPEN** until the actual Studio-side conditional mutation mechanism is implemented and explicitly tested.
- Private pairing tokens are ephemeral; rotate when beginning another test session.

## Step 18.1 — isolated Roblox Studio native CAS lab prepared (v0.1, October 30, 2026)

**Stage 1 is locally verified; Stage 2 package ready, REAL STUDIO LAB TEST PENDING. Step 18 remains OPEN.**

### Six NEW files; no replacements
- `studio_plugin/RobloxAI_CAS_Lab.lua` — separate, optional *local Studio plugin* with **manual** Apply/Restore on **only** `ServerStorage/RobloxAI_CAS_Sandbox` of exact class `ModuleScript`. Target must be manually created by user in a DISPOSABLE test place with exact original fixture `-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }` (no trailing newline). Uses two fixed version strings, known-vector self-tested SHA-256, edit-mode and unique-target checks, typed human confirmation, per-action in-flight lock, and editor-aware `ScriptEditorService:UpdateSourceAsync` callback that recomputes the CURRENT source hash and returns **nil on mismatch**, including callback retries. Read-after-write classification and manual hash-guarded Restore are included; uncertain results are NEVER auto-retried.
- `server/app/tools/studio_cas_lab_contract.py` — offline fixture hashes, no network or write ability.
- `server/tests/test_studio_cas_lab.py` — **58 new Python tests**, verifying fixed byte-identical Lua/Python fixtures, source size/UTF8 validation, conflict cancellations, no automatic retry, and static Luau safety indicators.
- `server/try_studio_cas_lab.py` — inert Python CLI displaying exact fixture, SHA-256 and instructions; does NOT contact Studio.
- `README_STEP_18_1.txt`, `PROTOCOL_STEP_18_1.md` — detailed installation, live manual test and limitations.

### Evidence
- **58/58 new tests passed**.
- **1,248 reconstructed component tests passed** with an existing missing `test_chat_service`-dependent `test_cli_planner.py` file excluded at collection (no full-project claim).
- Previous developer Windows baseline: **1,412 passed, 2 skipped**. Expected after unpacking: **1,470 passed, 2 skipped**.
- ZIP archive integrity and exact content verification passed; no source files pushed by assistant.

### Required user-local test
1. Unzip into repository ROOT, run new test suite and full suite.
2. Open DISPOSABLE Roblox Studio place and manually create `ServerStorage/RobloxAI_CAS_Sandbox` ModuleScript with exact source (and no trailing newline):
   `-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }`
3. Install `studio_plugin/RobloxAI_CAS_Lab.lua` as a **separate local Studio plugin** using Save as Local Plugin; leave installed `RobloxAI_Bridge.lua` read-only plugin unchanged.
4. In the CAS Lab widget, inspect (original digest `5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362`), type `APPLY SANDBOX`, click Apply; verify proposed digest `3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418`, then type `RESTORE SANDBOX`, click Restore and verify baseline digest restored.
5. If source is nonmatching or modified concurrently, plugin should REFUSE update with no auto-retry.
6. Remove lab plugin/sandbox after testing. Never install in production.

**Boundaries:** This test intentionally *can* mutate only a fixed disposable sandbox when manually commanded, but DOES NOT add a production Python-to-Studio write transport, trusted action capability negotiation, general-script backups or durable mutation journal. Therefore completion of Step 18 still requires a subsequent authorized transport & recovery stage with real Studio integration.

## Step 18.1 Windows test result + CAS Lab high-contrast UI hotfix — October 30, 2026
- Developer reports GitHub up to date. **58 CAS lab tests passed** (0.16s); complete Windows project suite **1,470 passed, 2 skipped** (13.93s).
- Developer installed the separate local CAS Lab and supplied a screenshot. The plugin **correctly inspected** the fixed `ServerStorage/RobloxAI_CAS_Sandbox` ModuleScript: `ORIGINAL fixture; eligible for explicit apply` and the known original SHA-256 are visible faintly.
- **Live Apply/Restore NOT yet tested.** Screen shows status/instruction TextLabels almost invisible due to Roblox Studio dark-theme contrast. This is a GUI presentation bug, not evidence of CAS failure.
- A replacement `studio_plugin/RobloxAI_CAS_Lab.lua` **v0.1.1 high-contrast UI hotfix** was locally packaged and tested. Adds explicit dark background, high-contrast labels, text input and buttons, color-coded read-only status. **NO changes** to SHA-256, fixed target, confirmation, edit-mode checks, `UpdateSourceAsync`, recovery or plugin/network permissions.
- Original **58 Step 18.1 tests pass** against the patched Lua, including static safety guards. File comparison confirms CAS business logic remains byte-for-byte unchanged. Archive integrity verified.
- Developer must update/reinstall **only** the CAS Lab local Studio plugin from the new repository Lua file, since installed local plugins do not automatically track repository files. The existing RobloxAI read-only bridge must remain unchanged.
- Next verification: confirm UI readable, Apply `APPLY SANDBOX` in disposable test place (expected value 2), inspect, Restore `RESTORE SANDBOX` (expected value 1), and inspect. Do not claim completion until actual Apply and Restore are verified.
- Step 18 remains OPEN. No source files pushed automatically.

## Step 18.2 — Authenticated Disposable Studio CAS Transport v0.1 prepared (October 30, 2026)

**STATUS: NEW LAB CODE PREPARED; FULL WINDOWS TESTS AND ACTUAL ROBLOX STUDIO EXECUTION PENDING. STEP 18 STILL OPEN.** No source code was pushed by the assistant.

### Existing user baseline
- User reports GitHub up to date and **1,470 tests passed, 2 skipped in 14.14s**, after UI hotfix to the existing read-only `studio_plugin/RobloxAI_Bridge.lua`.
- User says the CAS Lab UI fix worked, but exact Apply/Restore results were not provided. Do not substitute UI success for documented CAS acceptance.

### Seven NEW files, zero replacements
- `studio_plugin/RobloxAI_CAS_Transport_Lab.lua`: separate optional high-contrast local Studio plugin, only edits fixed `ServerStorage/RobloxAI_CAS_Sandbox` ModuleScript (disposable place) with exact two known source strings. Human confirmation in Studio is required for each operation. `ScriptEditorService:UpdateSourceAsync` callback verifies current source hash and exact object identity on every invocation, returns `nil` on conflict, no retries.
- `server/app/tools/studio_sandbox_cas_transport.py`: standalone loopback HTTP server bound to `127.0.0.1:8766` (**not** the working read-only Bridge on 8765). Ephemeral token pairing, one-time randomly generated session credential, strict per-session sequences, fixed one-shot request, bounded JSON, exact /pair /poll /result routes (NO HTTP write/queue/exec endpoint), conservative unknown outcomes and no automatic retries.
- `server/try_studio_sandbox_cas_transport.py`: local PowerShell CLI: `--operation apply|restore`, `status | queue | result | cancel | exit`. Queue requires an exact locally typed phrase before delivering request to Studio. Studio separately requires the SAME typed phrase and click.
- `server/tests/test_studio_sandbox_cas_transport.py`: **92** unit/security/static-Luau tests.
- `server/tests/test_studio_sandbox_cas_transport_http.py`: **28** actual localhost HTTP fake-plugin integration tests (auth/replay/races/conflict/results).
- `PROTOCOL_STEP_18_2.md` and `README_STEP_18_2.txt`: setup, accepted fixed fixtures, separate plugin installation, dual-human approval, risk limits and recovery caveats.

### Verified in reconstructed environment
- **120 new tests passed** (92 unit/static + 28 real-loopback integration).
- **1,532 reconstructed component regression tests passed**, excluding older CLI/core paths unavailable here. NOT a claim of full-project result.
- ZIP integrity and seven-file contents verified.
- Last user Windows baseline **1,470 passed, 2 skipped**; expected after addition **1,590 passed, 2 skipped** if nothing else changes.

### Required live acceptance
1. Extract ZIP into repo ROOT. Run both new suites, then entire local pytest suite; expected 1590 passed and 2 skipped.
2. In a disposable Studio test place, manually add `ServerStorage/RobloxAI_CAS_Sandbox` ModuleScript with exact original source (no trailing newline): `-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }`.
3. Install the new `studio_plugin/RobloxAI_CAS_Transport_Lab.lua` as **a third separate local Studio plugin**; DO NOT replace or modify existing read-only Bridge.
4. `py .\\try_studio_sandbox_cas_transport.py --operation apply` creates fresh secret at localhost 8766. Pair new lab; in Python `queue`, type `APPLY SANDBOX`; in Studio type `APPLY SANDBOX` and click **Approve pending**. After `result` expect `finished / succeeded / applied` and confirm `value = 2` inside disposable script.
5. `exit`, restart/reload Studio plugin (one request per plugin lifetime), run new server with `--operation restore`, pair with a NEW secret, confirm `RESTORE SANDBOX` in both places; verify source returns `value = 1`.
6. Optional negative case: unrecognized/stale source must return conflict, never overwrite it. Timeout or missing result remains UNKNOWN; never auto-retry.
7. Source files may be pushed after passing local tests. Step 18 remains OPEN because the **real policy-bound, general script write dispatcher, durable transaction journal, backups and controlled rollback are still NOT implemented**.

### Security posture
- Python cannot enqueue a write through HTTP, and no model or existing action-draft/StudioBridge object can call this isolated lab transport.
- Fixed two source strings only; no network-supplied Lua source, paths, props, or arbitrary code.
- Dual human consent plus plugin side CAS is a TEST LAB boundary, not full production policy authorization or independent Studio attestation.
- Never test in production places or on important scripts; do not share pairing tokens.

### Step 18.2 FINAL package verification correction (same day)
- Final static/transport tests: **95 unit/security tests + 28 localhost fake-plugin HTTP tests = 123 passing**.
- Final reconstructed regression: **1,535 tests passed** (excludes older unavailable CLI/runtime files).
- Latest user complete baseline was **1,470 passed, 2 skipped**; final expected Windows total is **1,593 passed, 2 skipped**.
- Before packaging, added guards for oversized/invalid UTF-8 callback inputs, a 150-second local confirmation deadline ahead of the 180-second server-delivery deadline, and warning-only treatment of unknown server acknowledgements.
- CLI launch/status/clean shutdown smoke-tested; ZIP integrity verified (seven new files, zero replacements).
- **No real Roblox Studio execution of Step 18.2 was possible in this environment**; do not close Step 18. No code pushes by assistant.

## Step 18.2 developer's local execution checkpoint — October 30, 2026

- GitHub reported up to date; `test_studio_sandbox_cas_transport.py` **95 passed (0.19s)**, HTTP tests **28 passed (14.25s)**; complete Windows regression **1,593 passed, 2 skipped (28.26s)**.
- Real paired **Apply** via localhost 8766 successfully completed: `finished / succeeded / applied`, observed proposed fixture digest `3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418`. This is authenticated plugin-reported, not independent Studio attestation.
- Real paired **Restore** request: `queue` succeeded, `status` stayed **delivered**, `result` had no plugin-reported outcome. Same-session duplicate queue and cancellation after delivery correctly blocked.
- Transcript shows `RESTORE SANDBOX` typed at **`sandbox-cas>` Python console**, rather than in the **Studio plugin's confirmation TextBox with Approve pending click**. This likely explains the lack of result; no evidence that Studio executed Restore. The server session was exited, and outcome is **UNKNOWN** until developer manually inspects current ModuleScript source.
- **Do not blindly retry**: developer must first inspect `ServerStorage/RobloxAI_CAS_Sandbox` in disposable Studio test place. If source is fixed `value = 1`, restoration already occurred; if fixed `value = 2`, a fresh one-shot Restore session MAY be performed with freshly paired/reloaded plugin and both human confirmations. For unrecognized source, stop and investigate; never bypass the CAS guard.
- Stage 18.2 acceptance still pending definitive **Restore completion + observed original hash**. Normal Bridge remains read-only; no production write dispatcher.

## Step 18.2 FINAL live Restore verification — October 30, 2026

- Developer closed and reopened the disposable Roblox Studio test place, then started a **fresh one-shot `--operation restore`** localhost CAS session with the separate plugin on port 8766.
- New plugin session **paired successfully**: `Plugin paired: True`.
- One Restore action queued and delivered, followed by the definitive authenticated plugin-reported result: **`Operation: restore | transaction state: finished`**, **`Plugin-reported outcome: succeeded | code: restored`**.
- Result digest: **`5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362`**, matching the fixed original `value = 1` sandbox fixture.
- Earlier Apply was likewise reported **`finished / succeeded / applied`** with hash `3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418`.
- The local test baseline is **95 unit + 28 HTTP tests passed; full regression 1,593 passed, 2 skipped**. GitHub previously reported up to date.
- **Step 18.2 isolated authenticated sandbox CAS transport acceptance is satisfied.** Trust scope remains *plugin-reported*, **not independently attested Studio identity**. No proof of a general write capability, a production transaction journal, or conditional automatic recovery is claimed.
- **Step 18 issue intentionally stays OPEN**. Next work: policy-authorized production write preparation / durable journal and recovery, with default-deny write capability, exact source identity, backups, review and replay/timeout controls. Do not connect the LLM or arbitrary target paths to the experimental CAS transport without that implementation and live validation.

## Step 18.3 — Journaled Sandbox Transactions v0.1 prepared (October 30, 2026)

**STATUS: PACKAGE COMPLETE, AWAITING USER WINDOWS AND LIVE STUDIO VERIFICATION. STEP 18 REMAINS OPEN.** No source files were pushed to GitHub.

### Scope, security and new files
ZIP: `RobloxAI_Journaled_Sandbox_Transactions_v0.1.zip` (8 NEW files, no replacements).
- `server/app/services/sandbox_transaction_journal.py`: strict, append-only SHA-256-linked transaction events on disk outside Git, no source/token persisted, fail-closed invalid/torn/gapped records and illegal transitions, one-shot crash-uncertain classification.
- `server/app/services/sandbox_write_session.py`: exact fixed `ServerStorage/RobloxAI_CAS_Sandbox` read-only receipt; source hash/class verification; Step 17 off-Git `BackupVault` save/reload BEFORE queue; fresh read before queue; durable `queue_intent`; Step 18.2 one-shot local CAS transport; authenticated plugin report PLUS separate Step 14 readback before `verified`; read-only recovery, no auto retry/rollback.
- `server/try_sandbox_write_transaction.py`: human-only CLI with TWO separately paired existing Studio plugins: read-only Bridge at `127.0.0.1:8765`, fixed sandbox CAS Transport Lab at `127.0.0.1:8766`; `prepare | queue | result | history`, separate `--recover` mode. Requires exact PowerShell and Studio confirmations.
- Tests `test_sandbox_transaction_journal.py` (**45**), `test_sandbox_write_session.py` (**40**), `test_sandbox_write_session_http.py` (**7 actual loopback fake-plugin tests**).
- `README_STEP_18_3.txt`, `PROTOCOL_STEP_18_3.md`: installation, dual-plugin pairing, explicit off-Git directories, transaction states, read-only recovery and limitations.
- **Both existing Studio Lua plugins, prior action/policy modules and settings.toml are UNCHANGED.** Not a production general script writer and no model-controlled action path.

### Verified here
- All **92 new tests passed**.
- **1,627 reconstructed component tests passed**, excluding three earlier CLI/runtime test files whose provider modules were not mounted in this environment. This is NOT a full Windows project suite.
- Previous developer-verified Windows baseline after Step 18.2: **1,593 passed, 2 skipped**.
- Expected updated complete Windows total: **1,685 passed, 2 skipped**, assuming no unrelated changes.
- CLI `--help` and Python import smoke checks passed; ZIP archive integrity and exact eight-file content verified.
- **No actual Roblox Studio Step 18.3 transaction was run here.**

### Required developer-local acceptance
1. Extract ZIP at **REPOSITORY ROOT**, run the three new suites, then `py -m pytest -v`.
2. Create TWO existing directories outside Git: `$env:LOCALAPPDATA\RobloxAI\backups` and `$env:LOCALAPPDATA\RobloxAI\journals`. Backups are PLAINTEXT source, never push.
3. Keep both existing Studio plugins installed separately, and use a **DISPOSABLE PLACE** containing the exact fixed original fixture `ServerStorage/RobloxAI_CAS_Sandbox`.
4. Run `py .\try_sandbox_write_transaction.py --operation apply --backup-dir "$env:LOCALAPPDATA\RobloxAI\backups" --journal-dir "$env:LOCALAPPDATA\RobloxAI\journals"`. Pair the read-only Bridge (8765/token #1) AND separate CAS Transport Lab (8766/token #2); issue `status`, `prepare`, `queue`, type `APPLY SANDBOX` locally, type it again inside Studio plugin and click Approve, then `result` and `history`. Expected **verified** ONLY after independent correlated read-only source readback.
5. Stop session, reload CAS Transport Lab, run a second fresh session with `--operation restore` and same vault/journal dirs, repeat typed `RESTORE SANDBOX` in both places. Expected second `verified` record and original fixed hash restored.
6. Optional unknown-outcome recovery: stop old session, wait **190 sec** after last delivery/queue-intent, pass `--recover UUID --acknowledge-old-session-stopped`, pair only read-only Bridge, enter `recover`. It records `observed_desired/expected/other` but never sends a CAS action. No auto retries.
7. Never use in production. Remaining Step 18 work: full trusted policy authorization for generic target paths/sources, process-wide lock, secure durable transaction journal and Studio conditional writer boundary, recovery UX. Keep issue OPEN.

### Trust qualification
`verified` is based on TWO authenticated, plugin-reported outcomes; **Studio identity is not independently attested**. Source SHA-256 is a consistency check, not a durable source-version lock or a signed audit. Journal source metadata can be tampered by a malicious local process and backups are not encrypted. Fixed sandbox + dual human consent only.

## Step 18.3 Windows test results + journaled Apply verified — October 30, 2026

- Developer reports **GitHub up to date**.
- `test_sandbox_transaction_journal.py`: **44 passed, 1 skipped** in 1.11s. Skipped test is `test_folder_symlink_rejected_when_supported` because symlink creation is unavailable on Windows.
- `test_sandbox_write_session.py`: **40 passed** in 2.14s.
- `test_sandbox_write_session_http.py`: **7 passed** in 5.70s.
- **Full local regression: 1,684 passed, 3 skipped** in 36.84s. The two earlier skipped backup-vault symlink tests account for the remaining skips. No failures.
- Actual disposable place used, BOTH separate plugins paired: read-only Bridge `8765` and CAS Transport Lab `8766`.
- Journaled `apply`: `prepare` stored private backup ID `8d29a85a-6a2a-4d3b-9a5f-e16cea95cf77` and durable transaction ID `511d2d93-c596-4014-8b6e-4d9c694e7e10`.
- Expected original digest: `5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362`; proposed digest: `3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418`.
- `result` returned **`Durable transaction status: verified`**, separate authenticated read-only Bridge reported expected new hash. Journal history: `prepared → queue_intent → queued → delivered → plugin_succeeded → verified`.
- Trust remains plugin-reported and **not independent Studio attestation**.
- **Journaled Restore is still pending**. Stop old session/reload CAS Transport Lab before a new `--operation restore` session; confirm exact current fixed `value = 2` fixture first. Use same off-Git backup/journal dirs, prepare/queue, both human confirmations, result/history; expect original hash and another `verified`.
- Step 18.3 `apply` acceptance satisfied but Step 18.3 overall is not yet closed without Restore; Step 18 remains OPEN for broader production policy-bound writing.

## Step 18.3 CAS session reuse + offline journal audit hotfix v0.1.1 — October 30, 2026

**STATUS: Prepared and locally tested, awaiting user's Windows suite and live Studio re-pair. Step 18 remains OPEN.** No source was pushed by assistant.

### User-reported failure
- Last user Windows suite: **1,684 passed, 3 skipped**. Journaled Apply successfully reached `verified` (full six-event chain), but a fresh `--operation restore` session paired both plugins and then `prepare` failed with `JournalError unresolved_prior_write_must_be_inspected`.
- User also reports the CAS Transport Lab required closing/reopening the Studio place to work on later sessions.
- Root cause 1: `studio_plugin/RobloxAI_CAS_Transport_Lab.lua` set `everReceived` for the entire plugin lifetime and never reset it after a valid finished server acknowledgement, so a new Python CAS server could pair but its command was rejected.
- Root cause 2: `SandboxWriteSession.prepare()` correctly refuses new transactions when ANY prior transaction UUID is unresolved, but existing CLI offered no easy way to list the exact stale UUID. Earlier verified Apply does not itself explain/clear a separate unresolved UUID.

### New ZIP contents
`RobloxAI_Step18_3_CAS_Session_Repair_v0.1.1.zip` — TWO replaced files, one new test file, two docs:
1. Replacement `studio_plugin/RobloxAI_CAS_Transport_Lab.lua`: permits new fresh pairing (without reopening place) only if the previous received command had an authenticated `/result` response with terminal `result==finished`. Reset latch only AFTER successful NEW pairing; disconnect alone DOES NOT clear an unacknowledged/pending command. Exact fixture, SHA, object checks, editor CAS, dual human confirmation and one-shot per session unchanged.
2. Replacement `server/try_sandbox_write_transaction.py`: offline `--audit` lists unresolved UUIDs/operation/states from validated journal without HTTP listeners or source/secret; explicit guidance on `--recover UUID --acknowledge-old-session-stopped` after old session stops and at least 190-second safety period. Does not bypass or remove journal checks.
3. New `server/tests/test_sandbox_session_repair.py`: **19 tests** on Luau state-safety contract and offline journal audit/recovery hints.
4. `README_STEP_18_3_SESSION_REPAIR.txt` and `PROTOCOL_STEP_18_3_SESSION_REPAIR.md`.

### Validation
- New tests **19/19 passed**.
- Previous journal+session+transport unit suites with new tests: **199 passed**.
- Localhost HTTP suites: **7 + 28 = 35 passed**, run individually.
- Broader reconstructed non-HTTP subset: **1,611 passed**; with separately green 35 HTTP cases, **1,646 reconstructed cases passed** (NOT a single full-suite verification).
- Expected user Windows total: **1,703 passed, 3 skipped** (adds 19; baseline 1684/3), assuming no unrelated changes.
- ZIP integrity verified; no actual Roblox Studio was available for re-pair.

### Required user verification
1. Extract zip at repository root, update/reinstall the separate **CAS Transport Lab LOCAL PLUGIN** from replaced source; normal read-only Bridge stays unchanged.
2. Run new test and full Windows suite.
3. Offline `py .\try_sandbox_write_transaction.py --audit --backup-dir "$env:LOCALAPPDATA\RobloxAI\backups" --journal-dir "$env:LOCALAPPDATA\RobloxAI\journals"` to find unresolved UUIDs. This diagnostic does not pair or modify Studio.
4. For EACH unresolved UUID, stop old server, ensure old pending Studio confirmation expired (>=190 seconds after last delivery), then run existing `--recover UUID --acknowledge-old-session-stopped` with same directories, pair read-only Bridge, enter `recover`, `history`, `exit`. Read-only; NO auto retry, silent bypass, or rollback.
5. Re-audit to ensure zero unresolved. Inspect exact fixture's current source before trying Restore.
6. Without closing Studio place, click **Disconnect** in the **updated** CAS Transport Lab, start a fresh new server and pair with a NEW token, run journaled Restore with both human confirmations. Expect original fixed digest and `verified` journal after independent read-only Bridge readback.
7. Keep Step 18 issue open until general policy-bound writes and recovery safely verified.


### Step 18.3 LIVE ACCEPTANCE COMPLETE (2026-10-30)
User verified Windows regression: 1,703 passed, 3 skipped. Journaled Apply succeeded with separate read-only Bridge hash verification. Stale Restore transaction d2da0920-0868-46b7-bcef-79b129a3f61a was reconciled read-only as observed_expected (source was still value=2); offline audit then found 2 transactions, 0 unresolved. Fresh journaled Restore transaction 59b27b23-9d3e-499b-8c92-aa36654a627c completed: prepared, queue_intent, queued, delivered, plugin_succeeded, verified. Read-only Bridge returned original SHA256 5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362 (value=1). Two-plugin attestation remains plugin-reported, not independent Studio identity. Step 18.3 accepted; Step 18 remains OPEN pending production policy-scoped write implementation.

## Step 18.4 — Policy-bound sandbox transactions v0.1 PREPARED (October 30, 2026)
**Status: package produced and locally tested; developer Windows and live Roblox Studio verification PENDING. Step 18 stays OPEN. No source pushed.**

- ZIP: `RobloxAI_Policy_Bound_Sandbox_Transactions_v0.1.zip`, SHA-256 `31e31f14ec8f865459af145933c27236247c30b0ec5ad57b542c812364791128`. Exactly **8 NEW files, no replacements**: `server/app/services/policy_bound_sandbox.py`, `server/app/services/sandbox_policy_receipts.py`, `server/try_policy_bound_sandbox.py`, tests `test_policy_bound_sandbox.py`, `test_sandbox_policy_receipts.py`, `test_policy_bound_sandbox_cli.py`, `README_STEP_18_4.txt`, `PROTOCOL_STEP_18_4.md`.
- Integrates existing real Step 18 `TrustedWriteDispatcher.preflight()` and action/plan registry with existing Step 18.3 fixed sandbox journal/backup transport; **mandatory trusted plan AND exact action consent**, even if unattended writes configured. Rechecks policy and fresh read before preparation AND queue; rejects any target/class/source other than `ServerStorage/RobloxAI_CAS_Sandbox` ModuleScript and the two known fixture strings. Exactly one queued request, and explicit human confirmation in both CLI and Studio CAS Lab.
- Durable source-free policy evidence receipts in a THIRD existing off-Git directory, e.g. `$env:LOCALAPPDATA\RobloxAI\policy_receipts`; receipt binds transaction UUID, backup UUID, preview, project, source hashes and fingerprints. Exclusive creation + fsync; corrupted/missing receipt blocks queue. SHA-256 checksum only, not a signature/Studio identity proof.
- New CLI is default **POLICY BLOCKED**; opt-in `--enable-sandbox-policy` only affects this ephemeral fixed-lab process and **does not change settings.toml**. Review flow: `preview → plan_review → approve_plan → action_review → authorize_action → gate → prepare → queue → result → history`. Every review needs human-entered request-specific confirmation.
- Lab has **no dynamic target/source flags, model-accessible API or general HTTP mutation endpoint**; the normal read-only Bridge and CAS Studio plugin are unchanged. Existing Step18.3 read-only audit/recovery remains required for unknown outcomes. Cross-process durable lock and general production writer NOT implemented; never test in production.
- Tests: **91 NEW passed**; reconstructed non-HTTP regression **1,639 passed**; existing two real localhost fake-plugin HTTP suites **35 passed separately**. The reconstructed environment is incomplete and is NOT the user's complete Windows suite.
- Last confirmed developer baseline: **1,703 passed, 3 skipped**. Expected complete Windows count with these 91 new tests: **1,794 total cases**, likely `1,792 passed, 5 skipped` on Windows where the 2 new symlink tests skip. No actual Step18.4 live Studio mutation was performed here.
- Acceptance: user extracts into repo root, creates private policy receipts directory, runs all new tests then whole suite, proves default-deny, then explicit lab opt-in with both studio plugin pairings, fully reviews plan/action and verifies journaled Apply and Restore via separate read-only source reads. Keep Step18 OPEN.


### Step 18.4 Python 3.15 pytest collection hotfix v0.1.1 (2026-10-30)
Developer reported `ModuleNotFoundError: No module named 'test_sandbox_write_session'` when running Step 18.4 `test_policy_bound_sandbox.py` alone. Other suites returned 30 passed/2 skipped (policy receipts) and 13 passed (CLI). Fix package `RobloxAI_Step18_4_Pytest_Import_Hotfix_v0.1.1.zip` replaces ONLY `server/tests/test_policy_bound_sandbox.py`, removing fragile cross-test `from test_sandbox_write_session import receipt` in favor of the equivalent local validated `InspectionReceipt` helper. No runtime/plugin/policy behavior changed. Reconstructed targeted Step 18.4: 91 passed; combined Step18.3/18.4 selected regression: 195 passed. Windows verification pending. Use `py -m pytest -q` as developer requested for all future test commands. Step 18 remains OPEN.

## Step 18.4 manual-review preview expiration hotfix v0.1.2 — 2026-10-30

**User report:** Windows suite passed: policy controller **46 passed**, receipt store **30 passed / 2 skipped**, CLI **13 passed**, complete **1,792 passed / 5 skipped**. Default-deny CLI confirmed `LAB POLICY: BLOCKED` without `--enable-sandbox-policy`. With lab opt-in, both Studio plugins paired and both plan/action confirmations succeeded, but `gate` and `prepare` rejected with `PreviewExpiredError`, and `queue` rejected `prepare_and_backup_first`. **NO write was queued in this failed session.**

**Root cause:** Step 18.4 creates a Step 17 preview before two human reviews, but ChangePreviewService defaults to a 120-second TTL; the reviews exceeded it. The expiry is correct fail-closed behavior, not an approval bypass.

**Prepared hotfix** `RobloxAI_Step18_4_Review_Expiry_Hotfix_v0.1.2.zip`, SHA256 `1e12b9461612c0b478c1aefc82cd7e017492f60f6a5e94428abcd4f78847dd17`:
- Replace `server/try_policy_bound_sandbox.py`: LAB-ONLY preview TTL now 900 seconds (15 minutes); global/default Step17 TTL remains 120 seconds. Explains expiry and requires a NEW CLI session and full fresh reviews (never silently renews approval). General writes unchanged/disabled.
- Replace `server/app/services/policy_bound_sandbox.py`: independent <=60-second age bound on authenticated source receipts before BOTH prepare and queue; reject reuse of the exact read request ID across these stages. Mandatory fresh reads, policy/fingerprints, private backups, journal and Studio-side atomic CAS unchanged.
- Replace `server/tests/test_policy_bound_sandbox.py` (includes prior Windows Python 3.15 test-import hotfix) and `server/tests/test_policy_bound_sandbox_cli.py`: FIVE new regression cases: 3-min review allowed; >15-min preview rejected; stale 61-second receipt rejected; repeated read ID blocked+journaled; CLI-only TTL defaults remain scoped.
- New `README_STEP_18_4_PREVIEW_EXPIRY_HOTFIX.txt` documents exact reinstall, `py -m pytest -q` commands and no Studio plugin changes.
- Verified: **96 Step 18.4 tests passed**, **85 Step 18.3 journal/session tests passed**, **153 session-repair/write-dispatcher/Step17 preview tests passed**, **35 localhost HTTP integration tests passed** in separate suites. One combined reconstructed run stalled, so no claim of complete suite. ZIP integrity checked, 5 paths.
- Expected Windows full suite **1,797 passed, 5 skipped**, pending user's verification; policy-bound live Apply and Restore remain PENDING. Keep Step 18 OPEN; no code pushed automatically.


### Step 18.4 v0.1.2: PreviewExpiredError during human reviews (2026-10-30)
Developer Windows: 46 policy controller passed; 30 policy-receipt passed + 2 skipped; 13 CLI passed; full suite 1,792 passed + 5 skipped. Default-deny check passed. Live opted-in Apply paired both plugins and approved exact plan/action, but gate/prepare raised PreviewExpiredError BEFORE any backup/queue (preview's existing 120-second TTL elapsed during human reviews). No write was queued. Prepared Python-only ZIP RobloxAI_Step18_4_Preview_Expiry_Hotfix_v0.1.2.zip (SHA256 cf26db8bb1942af6b1c7fc0103b06ad4ca240a43711de557301e413294f7ce9c), replacing controller, CLI and 2 test files. Renews ONLY expired, UNPREPARED previews from a fresh authenticated read after byte-identical reviewed action/source/target/fingerprint checks plus trusted policy re-preflight; rejects changed source/revocation/replay, cannot renew prepared/queued transactions. No TTL extension, no Studio plugin changes. 11 added tests; 102 focused Step18.4 tests and 240 selected component regression tests passed in reconstructed environment. Expected Windows full suite ~1,803 passed + 5 skipped. Live confirmation PENDING, Step18 OPEN. All future test commands use py -m pytest -q.


### Step 18.4 live policy-authorized Apply VERIFIED — 2026-10-30
Developer reports GitHub up to date, Python Windows targeted suites 56 policy-bound controller passed, 30 policy receipts passed +2 skipped, 14 CLI passed, and complete suite **1,803 passed, 5 skipped** (49.70s). Previous default-deny test verified lab policy blocked without --enable-sandbox-policy. Following preview TTL v0.1.2 hotfix, developer paired read-only Bridge and CAS Lab, explicitly reviewed/approved plan and authorized exact action. Trusted gate returned **eligible**, exact sandbox only. Backup ID `dfeda0b7-cef1-4dc1-bad2-b712dd8f2aa7`, journal transaction `952c6f1e-d085-41be-9484-8be1277f97ba`; journal transitioned prepared -> queue_intent -> queued -> delivered -> plugin_succeeded -> **verified**, via separate paired read-only source readback. Applied hash `3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418` (fixed sandbox value=2), independent Studio attestation remains false. **Step 18.4 Apply is verified; policy-authorized Restore pending**. General RobloxAI Studio writes remain disabled, no model-controlled arbitrary writes. Next: fresh `--operation restore --enable-sandbox-policy` human review/consent with CAS Lab re-pair, exact source value=2 preflight, verify original SHA `5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362`. Keep Step 18 OPEN.


### Step 18.4 LIVE APPLY AND RESTORE ACCEPTED (2026-10-30)
The developer completed the second half of Step 18.4 acceptance in a disposable Roblox Studio place with both authenticated plugins paired. Fresh `--operation restore --enable-sandbox-policy` used exactly `ServerStorage/RobloxAI_CAS_Sandbox` with baseline hash `3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418` (fixed value=2) and proposed hash `5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362` (fixed value=1).

Explicit plan review/approval and exact action review/authorization both passed; trusted gate was `eligible`, action `authorized`, sandbox controller eligible, and **all general Studio write permissions remained false**. Backup ID `9dd42266-4299-43b1-ba8e-60659493e4c8`; durable transaction ID `3e992eea-3064-43c0-a4c8-529e3c284274`; exact request ID `ae21ccc2-2338-4404-b211-5543f8c2431d`. Journal reached `prepared → queue_intent → queued → delivered → plugin_succeeded → verified`, separate read-only Bridge reported the expected original hash. Independent Studio attestation remains false.

Earlier policy-authorized Apply also verified; last developer-reported complete Windows suite **1,803 passed, 5 skipped**. **Step 18.4 isolated sandbox policy-bound acceptance COMPLETE.** **Step 18 overall remains OPEN**: production-grade general write boundary, bounded target/source capability, cross-process locking, source identity/transaction rollback/timeout recovery, and real production integration are not yet implemented or validated. No automated source push or production write was performed.

## Step 18.5A exact-scope production write boundary foundation prepared — October 30, 2026

**STATUS: NON-EXECUTING foundation prepared. Awaiting user's Windows tests and cross-process lock smoke. Step 18 remains OPEN. No source was pushed to GitHub.**

Package: `RobloxAI_Step18_5A_Production_Write_Boundary_Foundation_v0.1.zip`; SHA-256 `98efdf6e88e196090042e351f483b35b1ec63784dbc4177945c72e5dbc333f2f`. **12 NEW files, 0 replacements**:
- `server/app/services/write_boundary_scope.py`: exact project/script target, class/size limits, *real* trusted Step18 gate/action review with Step17 preview and fresh Step14 read; produces INERT source-free reviewed evidence.
- `server/app/services/write_target_lock.py`: OS-backed exclusive project/target lock using Windows `msvcrt.locking` or POSIX `flock`, in-process registry, persistent lock inode, reject Git/symlink/hardlink paths and concurrent target lock.
- `server/app/services/write_boundary_audit.py`: one immutable source-free preflight record per preview, `O_EXCL`, `fsync`, strict JSON/hash validation, refusal to replay/overwrite.
- `server/app/services/write_boundary_preflight.py`: holds target lock across fresh authenticated read, gate/evidence compilation and audit storage; releases lock after inert preflight. This is intentionally NOT an atomic transaction lock for a real writer.
- `server/app/services/write_boundary_recovery.py`: read-only assessment of Step17 `RollbackDraft` with a fresh read; result `candidate_only` or `source_conflict`, NEVER executes rollback.
- `server/try_write_boundary_lock.py`: offline, fixed-sandbox two-terminal lock smoke. Does not connect to Studio or any model.
- Four tests `test_write_boundary_scope.py`, `test_write_target_lock.py`, `test_write_boundary_audit.py`, `test_write_boundary_recovery.py`.
- `README_STEP_18_5A.txt`, `PROTOCOL_STEP_18_5A.md`.

**Validated locally:** 82/82 new tests pass; selected Step18.4 policy/new boundary regression **178 tests pass** in reconstructed environment. Full reconstructed suite incomplete (older backend/chat modules absent), not claimed passed. User's last complete Windows baseline was **1,803 passed, 5 skipped**. With 82 additional tests, expect **1,885 total cases (passed+skipped)** if unchanged; 3 new symlink tests may skip on Windows. User should run `py -m pytest -q`.

**Windows smoke:** `New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\RobloxAI\write_locks"`; first PowerShell runs `py .\try_write_boundary_lock.py --lock-dir "$env:LOCALAPPDATA\RobloxAI\write_locks" --hold-seconds 15`, second simultaneously runs same CLI without `--hold-seconds` and must receive `LOCK DENIED: target_lock_busy` until first releases. Never delete persistent .lock files.

**Explicitly NOT implemented/authorized:** no general Studio mutation, no production write endpoint, no source supplied to a plugin, no model write capability, no backup-to-CAS-to-readback integrated lock, no independent Studio place identity, no automatic rollback. Existing read-only Bridge/experimental CAS Lab and Step18.4 policy-bound sandbox unchanged. Stage 18.5B must wire durable, human-reviewed, default-deny end-to-end write transaction under a lifetime-held OS lock and Studio-side CAS before any general mutation acceptance.

## Step 18.5A WINDOWS AND CROSS-PROCESS ACCEPTANCE VERIFIED — October 30, 2026

Developer reports repository up to date (no assistant code push). Windows targeted test results:
- `tests/test_write_boundary_scope.py`: **43 passed**
- `tests/test_write_target_lock.py`: **13 passed, 2 skipped**
- `tests/test_write_boundary_audit.py`: **12 passed, 1 skipped**
- `tests/test_write_boundary_recovery.py`: **11 passed**
- **Full project:** `py -m pytest -q`: **1,882 passed, 8 skipped in 51.32s**; total 1,890 collected, no failures. Three new tests skip on Windows due to environment/platform support. This corrects prior arithmetic estimate: baseline 1,803+5 skipped, plus 82 new = 1,890 cases (not 1,885).

**OS-backed cross-process locking passed in real Windows two-console test:**
- Window A held lock using `try_write_boundary_lock.py --hold-seconds 15`.
- Concurrent window B correctly reported `LOCK DENIED: target_lock_busy`.
- Following A's `LOCK RELEASED`, B acquired and released the same target lock successfully.
- Persistent .lock file retained. This validates cooperating processes, not uncooperative external Studio editors.

**Step 18.5A safety foundation accepted** as a NON-EXECUTING milestone. Exact-scope evidence, durable preflight audit, read-only rollback candidate and exclusive cross-process lock are validated. **Step 18 overall remains OPEN**; no general Studio write capability or long-lived transaction lock and no independent Studio identity attestation yet. Next: Step 18.5B, hold OS lock over entire backup/queue/CAS/readback + durable uncertainty handling, with default-deny policy and only disposable test place initially.

## Step 18.5B TRANSACTION-LIFETIME LOCK SANDBOX PACKAGE PREPARED — 2026-10-30

**PREPARED, awaiting developer Windows tests and live disposable Roblox Studio Apply/Restore + second-console contention. Step 18 remains OPEN. No repository code was pushed.**

ZIP: `RobloxAI_Step18_5B_Transaction_Lifetime_Lock_v0.1.zip`; verified SHA-256 `5824f87e0468ee42029b675489572077637af37687075d8b1fccb0a18c7c39a1`; **6 new files, 0 existing files replaced**:
- `server/app/services/locked_sandbox_transaction.py` wraps existing human-reviewed `PolicyBoundSandboxSession` and `StudioTargetLock`. Acquires exact project/target kernel lock BEFORE private backup and durable journal creation; scans all prior journal states UNDER LOCK; retains lock across source recheck, one-shot CAS delivery and fresh readback. Only releases on durable `verified`/`blocked`, or upon conservatively finalizing unfinished transaction as `unknown` before orderly shutdown. After crash/free kernel lock, prior journal nonfinal/unknown blocks future preparation. Extra quarantine for `plugin_failed` and `observed_other`. No retries/rollback.
- `server/try_locked_policy_sandbox.py` is a separate human-only CLI with required `--lock-dir`; exact fixed sandbox target and no arbitrary source/model/general write arguments, default policy deny, two human plan/action reviews, separate Studio CAS Lab approval. Rejects missing/symlink/Git lock root BEFORE localhost listeners.
- `server/tests/test_locked_sandbox_transaction.py` (15 tests), `server/tests/test_locked_policy_sandbox_cli.py` (11 tests).
- `README_STEP_18_5B.txt`, `PROTOCOL_STEP_18_5B.md`.

**Local verification:** all **26 new tests passed**, existing Step18.5A files tested separately (43 scope, 15 OS lock, 13 audit, 11 recovery passed), Step18.4 controller/receipts/CLI (50,32,14 passed separately), journal/session/repair tests (passed in separate combined run, 118 tests), and real loopback fake-plugin HTTP integration (7+28 tests passed separately). One all-in-one reconstructed test attempt stalled and was stopped; NO full reconstructed suite success claimed. Last developer Windows baseline **1,882 passed, 8 skipped**; expected with 26 new tests **1,908 passed, 8 skipped** if unchanged. All tests are run with `py -m pytest -q`.

**Acceptance:** extract ZIP repo root and create existing off-Git `$env:LOCALAPPDATA\RobloxAI\write_locks` directory; run tests. In disposable place, execute `try_locked_policy_sandbox.py --operation apply --backup-dir ... --journal-dir ... --policy-dir ... --lock-dir ... --enable-sandbox-policy`; pair two existing plugins; fully review plan and action, then `prepare`. Verify `TARGET LOCK HELD: True`; run second PowerShell `try_write_boundary_lock.py --lock-dir same` and confirm `LOCK DENIED: target_lock_busy`. Queue once, confirm in Studio, read `result` `verified` and `TARGET LOCK HELD: False`; second console should then acquire. Repeat in fresh `--operation restore` process and verify original fixture hash. On uncertainty, do NOT retry; old Step18.3 `--audit` / read-only `--recover` after session shutdown and safety interval. Tests and live verification pending.

**Important scope limitation:** this still uses the fixed-source disposable CAS Lab, not production write transport. Only cooperating processes sharing exact private lock directory are mutually excluded; an unmodified legacy laboratory CLI does not participate in the new lock. Studio identity not independently attested; unrelated editors/plugins are outside the kernel lock. General RobloxAI Studio writes and model-controlled mutation remain DISABLED. No conditional rollback.


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

### Comment 1 by HabibX34

Posted 2026-10-30 22:01:25 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6531182671)

<!-- BEGIN ARCHIVED COMMENT 1 -->

Step 18.5B live acceptance completed (2026-10-30). Full Windows suite: 1,908 passed, 8 skipped. Confirmed lock contention while sandbox Apply held target lock; confirmed lock re-acquisition after release. User completed human-authorized locked Restore: durable status verified, readback SHA-256 5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362, target lock held false. General Studio writes remain disabled. Step 18.5B complete; Step 18 remains open.

<!-- END ARCHIVED COMMENT 1 -->

### Comment 2 by HabibX34

Posted 2026-10-30 22:22:58 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6531633753)

<!-- BEGIN ARCHIVED COMMENT 2 -->

Step 18.5C Phase 1 scoped transport lab PREPARED (2026-10-30; NOT live Studio verified). Additive ZIP RobloxAI_Step18_5C1_Scoped_CAS_Transport_Lab_v0.1.zip, SHA-256 781b6230380857699630f11cc98f212de837c629f1d091662e9b719598e7a639, 13 new files and zero replacements. Separate RobloxAI_Scoped_CAS_Lab.lua on 127.0.0.1:8767, protocol robloxai-scoped-cas-lab-v1, explicitly human-operated with exact allowlist ServerStorage/RobloxAI_Scoped_Test_A and B (ModuleScripts in disposable place), UTF8 required test header, max 4,096 source bytes, one-shot authenticated queue/report, full Studio source review + typed proposed-SHA confirmation, per-callback Studio-side CAS identity/source/hash checks. Python CLI requires opt-in, local reviewed source file outside Git, fresh independent read-only Bridge (8765), off-Git BackupVault, source-free append-only scoped journal, OS lock through CAS/readback, unknown quarantine and read-only recovery; no automatic retries/rollback. Tests: 96 new tests passed; adjacent Step18.5A/B selected tests 204 passed; adjacent Step18.3/4 selected tests 142 passed in reconstructed environment; real local server start/exit smoke passed; ZIP integrity confirmed. Prior user Windows baseline 1,908 passed/8 skipped; expected new total 2,004 collected, likely 2,003 passed/9 skipped on Windows where one new symlink test is skipped. No actual Roblox Studio Phase 1 Apply/Restore performed; user verification pending. This phase is NOT production TrustedWriteDispatcher plan/action authorization; no model or general Studio writes enabled. Step 18 issue remains OPEN. No source files pushed by assistant.

<!-- END ARCHIVED COMMENT 2 -->

### Comment 3 by HabibX34

Posted 2026-10-30 23:33:08 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6532888765)

<!-- BEGIN ARCHIVED COMMENT 3 -->

Step 18.5C1 live Target A Restore confirmed: scoped transaction returned verified, source hash ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62 (original fixture), lock held false. Journal showed prepared, queue_intent, queued, delivered, plugin_succeeded, verified. Earlier Target A Apply verified; full Windows tests 2,003 passed, 9 skipped. Phase 1 Target A accepted; Target B and production policy integration remain pending. Step 18 stays open.

<!-- END ARCHIVED COMMENT 3 -->

### Comment 4 by HabibX34

Posted 2026-10-30 23:45:58 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6533112297)

<!-- BEGIN ARCHIVED COMMENT 4 -->

Step 18.5C Phase 1 TARGET B LIVE ACCEPTANCE VERIFIED. User reported two human-reviewed scoped transactions in a disposable Studio place. Apply for ServerStorage/RobloxAI_Scoped_Test_B: expected baseline ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62 and proposed 2932929d349156445f4284bd045c795f131d73a63d97eb3bf35cca61cec175b7. Transaction 0e514222-3ecf-47c9-9c96-196bf7045e53 finished verified with source readback matching proposed and OS lock released. Restore: expected hash 2932929d349156445f4284bd045c795f131d73a63d97eb3bf35cca61cec175b7; proposed original ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62. Transaction b2b1aa5d-374c-44c6-89f5-a9651be677f7 finished verified with separate readback matching original, OS lock released. Both journal histories: prepared, queue_intent, queued, delivered, plugin_succeeded, verified. Initial false pairing state in Restore became true before mutation. Combined with previous Target A Apply/Restore and Windows 2,003 passed/9 skipped, Phase 1 lab acceptance complete. Step 18 issue remains OPEN; production policy-bound dynamic-source integration is next. General/model Studio writes remain disabled; Studio identity not independently attested.

<!-- END ARCHIVED COMMENT 4 -->

### Comment 5 by HabibX34

Posted 2026-10-30 23:58:12 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6533318196)

<!-- BEGIN ARCHIVED COMMENT 5 -->

Step 18.5C Phase 2 policy-bound scoped CAS laboratory v0.1 PREPARED (2026-10-30). ZIP RobloxAI_Step18_5C2_Policy_Bound_Scoped_CAS_v0.1.zip, SHA256 4d4cf3ffb966e1f9b2ab19f3a22662f346fde5c8246a267d535cee8dd2bc3181, eight NEW files and no replacements. New controller binds real trusted Step 18 plan approval and exact ActionAuthorizationService approval, currently eligible TrustedWriteDispatcher.preflight, exact source/target and Step17 preview (renew only after identical fresh read), to Step18.5C1 scoped journal/BackupVault/OS-lock/CAS/write-readback. Separate source-free off-Git durable policy receipt ties transaction, backup, preview, target, source hashes and review/policy fingerprints; reread and revoke-before-queue checks. Only ServerStorage/RobloxAI_Scoped_Test_A and B in disposable place; default-deny local CLI, explicit lab-only flag; no model/production general writes and no Studio plugin changes. New tests 96 passed in reconstructed environment; adjacent existing policy/locks suites 210 passed separately; scoped Phase1 suites 96 passed; localhost integration suites 28+7 passed separately. Earlier combined reconstructed regression timed out; no full project regression claimed. User's last Windows baseline 2003 passed, 9 skipped; expected with new tests ~2098 passed, 10 skipped if one new symlink case skips. LIVE Phase2 Studio Apply/Restore and Windows suite PENDING. Step18 issue remains OPEN. No source push by assistant.

<!-- END ARCHIVED COMMENT 5 -->

### Comment 6 by HabibX34

Posted 2026-10-31 14:32:00 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6542816283)

<!-- BEGIN ARCHIVED COMMENT 6 -->

Step 18.5C2 user verification checkpoint: Windows targeted tests 58 passed, 21 passed/1 skipped, 15 passed/1 skipped; full suite 2096 passed, 11 skipped, one failure on legacy HTTP no-write-route test '/execute' with Windows ConnectionAbortedError 10053 (socket interruption, NOT a failing authorization assertion). Same unchanged server code passes targeted seven unknown-route cases and complete 28-case HTTP suite in isolated local Linux reproduction. Default-deny scoped policy CLI verified. Live human-approved Target A Apply to value=3 reached journal verified with readback hash 26a35bf98806f21c9d07f588b065529a2ae32eaf82b1dda8f861a3f97e944564, OS lock released, general/model writes disabled. Restore session reached plan_review but approval phrase was mistakenly entered as a CLI command instead of after 'approve_plan'; no Restore prepared or queued. User advised to enter 'approve_plan' and then original phrase; phase2 Restore remains pending. Step 18 issue OPEN.

<!-- END ARCHIVED COMMENT 6 -->

### Comment 7 by HabibX34

Posted 2026-10-31 15:10:24 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6543184783)

<!-- BEGIN ARCHIVED COMMENT 7 -->

Step 18.5C Phase 2 LIVE ACCEPTANCE COMPLETE (2026-10-31). Developer verified human-reviewed, policy-authorized scoped Apply and Restore for disposable ServerStorage/RobloxAI_Scoped_Test_A. Earlier Apply to value=3 reached verified, proposed hash 26a35bf98806f21c9d07f588b065529a2ae32eaf82b1dda8f861a3f97e944564. Fresh Restore followed explicit plan approval, exact action authorization and eligible trusted gate, prepared off-Git backup, journal + policy receipt, held OS lock through authenticated CAS and independent read-only plugin readback. Restore journal transaction 91f28733-f8ec-4ec1-b843-2700de83a477 completed prepared -> queue_intent -> queued -> delivered -> plugin_succeeded -> verified, original source readback hash ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62; target lock released. Previously intermittent Windows HTTP connection-aborted failure did not recur: legacy HTTP tests 28 passed, complete Windows regression 2,097 passed, 11 skipped (64.42s), no failures. Phase 2 scoped policy-bound laboratory accepted. Still no independent Studio identity attestation; production/model-controlled general writes remain DISABLED. Keep Step 18 issue OPEN pending secure production execution boundary and broader controlled rollout. No source push.

<!-- END ARCHIVED COMMENT 7 -->

### Comment 8 by HabibX34

Posted 2026-10-31 15:30:43 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6543383212)

<!-- BEGIN ARCHIVED COMMENT 8 -->

Step 18.5D trusted scoped dispatch ADAPTER v0.1 PREPARED, pending Windows and live Studio validation (2026-10-31). Additive ZIP RobloxAI_Step18_5D_Trusted_Scoped_Dispatch_Adapter_v0.1.zip, SHA-256 c38bbd2df05000f270dbb7e686e71038540d327a1b064ea73c8d5013a463e8d7, SIX NEW files, zero replacements. TrustedScopedDispatchAdapter binds exact registered Step17 preview to existing ActionService batch/action, current Step18 preflight and explicitly authorized ActionAuthorizationService request, fixed disposable project and two allowlisted ModuleScript targets, source hashes and expiry. Separate DISPATCH console confirmation; adapter delegates transaction to existing C2 policy-bound scoped session for private backup, durable journal, off-Git receipt, target lock, authenticated one-shot Studio plugin CAS and fresh readback. New CLI try_trusted_scoped_dispatch.py requires --enable-disposable-trusted-dispatch and does not expose new HTTP or model write methods. Prior simulation-only TrustedWriteDispatcher and Studio plugins unchanged. Verified locally in reconstructed repo: 77 new tests; 226 combined adapter+policy+simulator; 82 scoped lab transport/session/journal; 14 scoped CLI/lock; 28 localhost HTTP; 170 write boundary/lock/action authorization, run separately (combined transport group timed out without reported failure). Prior user Windows baseline 2097 passed, 11 skipped; expected +77 new tests approx 2174 passed, 11 skipped. Full Windows suite and LIVE Step18.5D Apply/Restore not yet verified. General/model Studio writes remain disabled and independent Studio place identity is not attested. Keep Step18 OPEN; no code pushed.

<!-- END ARCHIVED COMMENT 8 -->

### Comment 9 by HabibX34

Posted 2026-10-31 18:20:01 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6545305669)

<!-- BEGIN ARCHIVED COMMENT 9 -->

Step 18.5D TRUSTED SCOPED DISPATCH ADAPTER — LIVE ACCEPTANCE VERIFIED (2026-10-31). Developer confirms GitHub checkout up to date; full Windows regression: **2,174 passed, 11 skipped, zero failures (69.50s)**. Developer reports both live disposable-place **Apply and Restore passed** using the new registered-action scoped dispatcher path. This accepts the Step 18.5D lab milestone based on developer-reported results, without asserting independent Studio identity attestation. The adapter remains restricted to explicit disposable targets and human-reviewed operations; **general/production/model-controlled Studio writes remain disabled**. Keep Step 18 issue OPEN for subsequent production-boundary security work (Studio/place identity binding, fail-closed crash/timeout recovery, scoped capability enforcement, and broader rollout verification). No files pushed by assistant.

<!-- END ARCHIVED COMMENT 9 -->

### Comment 10 by HabibX34

Posted 2026-10-31 18:38:30 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6545509091)

<!-- BEGIN ARCHIVED COMMENT 10 -->

Step 18.5E Phase 1 — Production Write Boundary & Recovery Audit v0.1 PREPARED (2026-10-31), NOT yet validated on developer Windows. ZIP RobloxAI_Step18_5E1_Production_Boundary_Audit_v0.1.zip; SHA256 3ece6a982aa0a396d35baf968bfcfd2ee6269777580612ea8a791af77ad94c44; 8 new files, zero replacements. New `studio_identity_boundary.py` permanently treats plugin place/universe/session IDs as untrusted claims and blocks production writes, including agreement of two plugins. New `scoped_transaction_audit.py` read-only cross-checks source-free journal, original-source BackupVault record, and exact durable policy receipt; classifies unfinished/crashed/timeout/quarantined states, evaluates 190s prior-session expiry, and exposes an inert rollback candidate assessment requiring explicit human phrase; no mutation/queue/reconcile/rollback APIs. New offline `try_production_boundary_audit.py` rejects --production-write, requires distinct off-Git dirs, acquires both cooperating exact-target OS locks before scanning journal, never connects to Studio; includes identity/default-deny/audit/recovery/rollback-candidate flags. 3 new test files: 100 focused tests passed in isolated local Linux run, Python compileall and ZIP integrity verified. Last developer Windows baseline 2174 passed,11 skipped; expected new ~2274 passed,11 skipped if unchanged, Windows verification PENDING. Existing Studio plugins and 18.5D writer UNCHANGED. Phase1 cannot establish independent Roblox platform attestation, production authorization, or live rollback; Step18 issue remains OPEN. No source code pushed by assistant.

<!-- END ARCHIVED COMMENT 10 -->

### Comment 11 by HabibX34

Posted 2026-10-31 18:57:22 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6545724137)

<!-- BEGIN ARCHIVED COMMENT 11 -->

STEP 18.5E PHASE 1 — DEVELOPER WINDOWS ACCEPTANCE VERIFIED (2026-10-31). Developer reports new test groups 31 passed (0.07s), 56 passed (0.12s), 13 passed (1.69s), and full Windows regression **2,274 passed, 11 skipped, 0 failures (68.80s)**. Offline identity gate correctly reported `blocked | no_independent_studio_platform_attestation`, independently_attested False, production writes False, even with matching plugin-reported IDs. Offline audit on existing private dirs acquired 2 exact-target kernel locks, inspected 8 journaled transactions. All 8 journal final states `verified`; 4 classified `consistent_plugin_reported` with `reconciled_read_only` / `candidate_assessment_only` and 4 older scoped Phase 1 records `missing_policy_evidence` with rollback blocked. This historical audit does NOT establish current Studio source or independent identity, does NOT authorize rollback and did not mutate Roblox Studio. Default-deny CLI --production-write correctly reported `PRODUCTION WRITES: BLOCKED. Step 18.5E1 has no writer or production capability.` **Step 18.5E1 accepted as read-only production-boundary hardening milestone**. Keep Step 18 issue OPEN pending stronger Studio identity binding, live failure/recovery test plan and true production-bound authorization. No additional source changes pushed by assistant.

<!-- END ARCHIVED COMMENT 11 -->

### Comment 12 by HabibX34

Posted 2026-10-31 20:17:50 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6546637582)

<!-- BEGIN ARCHIVED COMMENT 12 -->

Step 18.5E Phase 2 — Crash/Recovery Hardening v0.1 PREPARED (2026-10-31), Windows/live acceptance PENDING. Additive eight-file ZIP RobloxAI_Step18_5E2_Crash_Recovery_Hardening_v0.1.zip, SHA256 4e57e75a67224b09f9f7e2ac7e3952b865e5e41d268e35c0a862ce870d352277; NO existing files replaced. New scoped_failure_matrix.py categorizes deterministic simulated interruptions at prepare/queue_intent/queued/delivered/plugin_failed/plugin_succeeded/readback and Studio disconnect, only using E1 source-free evidence audit and previous 190s confirmation-window logic; no journal mutation or retry. New scoped_recovery_readback.py requires actual held StudioTargetLock, explicit old-session shutdown, fresh correlated authenticated read-only StudioInspector receipt validated by existing Step17 validator, protects request-ID replay and reaudits evidence before returning observed_expected / observed_desired / observed_other. Historic policy-bound verified rollback review requires fresh read and explicit ASSESS phrase; result is candidate_only or blocked, NEVER permission. New try_scoped_recovery_readback.py is default-deny, starts ONLY read-only Bridge (not CAS), no mutation/reconciliation, production-write flags refused. Three new test files: 124 Phase2 tests passed in isolated local environment. Step14/17/18.5A dependencies missing from local repo mount were represented by compatible stubs for the readback test; full Windows integrated tests still pending. E1 prior 100 tests separately passed. Combined E1+E2 suite timed out; no aggregate pass claimed. Last developer Windows full baseline: 2274 passed, 11 skipped, expected with 124 added about 2398 passed, 11 skipped if unchanged. Suggested live non-mutating check of an historical policy-bound Apply now restored: fresh source read should BLOCK rollback candidate; no production write or actual process kill/Studio crash is performed by the package. No production/model writes or new HTTP mutation routes; no independent Studio attestation. Step18 issue stays OPEN. No repository source push.

<!-- END ARCHIVED COMMENT 12 -->

### Comment 13 by HabibX34

Posted 2026-10-31 20:38:55 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6546869434)

<!-- BEGIN ARCHIVED COMMENT 13 -->

Step 18.5E2 Windows acceptance checkpoint (2026-10-31): developer reports failure-matrix suite 52 passed; CLI suite 18 passed, default-deny flags behaved correctly; live READ-ONLY rollback assessment on historical Target A Apply correctly reported blocked source_has_diverged_or_reported_hash_conflict with final source hash ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62, two plugins NOT independently attested, journal unmodified, production writes False. Readback pytest suite did NOT collect on Windows: test_scoped_recovery_readback.py used bare import `from test_scoped_failure_matrix import ...`, resulting ModuleNotFoundError because test sibling not importable at top level. Test-only v0.1.1 hotfix packaged as RobloxAI_Step18_5E2_Windows_Test_Import_Hotfix_v0.1.1.zip (SHA256 58d9becdca636a6cc463df455b480ff7eddd3b90467a375470315f72e1204ee6): one test file replacement, inlines existing synthetic fixture and helper, retains all 19 named tests and both-target parameterization, syntax/static verification passed; no runtime code or plugin changes. Windows readback suite and full project regression PENDING hotfix retest; previous Windows baseline 2274 passed, 11 skipped. Step18 still OPEN; general/model/production writes DISABLED. No source pushed.

<!-- END ARCHIVED COMMENT 13 -->

### Comment 14 by HabibX34

Posted 2026-10-31 20:41:31 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6546898622)

<!-- BEGIN ARCHIVED COMMENT 14 -->

STEP 18.5E PHASE 2 — WINDOWS ACCEPTANCE VERIFIED (2026-10-31). Developer confirms GitHub up to date and Windows test-only import hotfix v0.1.1 resolved prior collection error. Focused `tests/test_scoped_recovery_readback.py`: **54 passed in 0.91s**. Full project `py -m pytest -q`: **2,398 passed, 11 skipped, zero failures in 72.96s**. Earlier Phase 2 checks: failure-matrix 52 passed, CLI 18 passed; default-deny production/write flags verified. Live READ-ONLY rollback assessment previously returned blocked source_has_diverged_or_reported_hash_conflict against restored Target A; no Studio mutation, journal modification, or production write. Step 18.5E2 read-only crash/recovery assessment milestone ACCEPTED. No claim of real process-kill/Studio-crash injection or independently attested Studio identity. General/model/production Studio writes, automatic rollback and retry remain DISABLED. Keep Step 18 issue OPEN pending stronger platform identity validation, crash-injection acceptance, and production rollout policy. No source push performed by assistant.

<!-- END ARCHIVED COMMENT 14 -->

### Comment 15 by HabibX34

Posted 2026-10-31 20:52:52 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6547035740)

<!-- BEGIN ARCHIVED COMMENT 15 -->

Step 18.5F Phase 1 — Isolated Cross-Process Crash Drill & Studio Session Claim Continuity v0.1 PREPARED (2026-10-31). Additive ZIP RobloxAI_Step18_5F1_Isolated_Process_Crash_and_Session_Continuity_v0.1.zip, SHA256 640d1979cc6bd3aacb43ab84ba324cffbc66f1afcd64a120ac76f7eb0223bf71; 7 new files, NO existing files replaced or GitHub source push. New `scoped_crash_drill.py` creates private UUID subdirs ONLY under exactly `RobloxAI_Step18_5F_Drill`, requires opt-in and exact A/B lab targets, uses real existing ScopedLabJournal/StudioTargetLock APIs; child writes a legal synthetic journal prefix under kernel lock, parent verifies competing lock denied, forcibly kills that SYNTHETIC child process, verifies OS lock reacquired while same-target journal reentry remains denied. Synthetic backup UUID intentionally has no actual vault record and MUST NOT be treated as recoverable Studio transaction; never touches historical journal/backups, never connects to Studio. States: prepared, queue_intent, queued, delivered, plugin_succeeded, plugin_failed, unknown. New `studio_session_continuity.py` provides nonce/role/expiry/replay contract for future plugin changes; current plugins do not implement it; even perfect matching self-reported place IDs remain status blocked, NO independent platform attestation. New 3 test files: 79 locally passing (37+32+10), isolated local journal/lock contract doubles used because full checkout unavailable; Windows REAL integration suite PENDING. Prior baseline Windows: 2398 passed, 11 skipped; predicted with new 79 ~2477 passed, 11 skipped if unchanged. Production/model/general Studio writes and automatic retries/rollback remain DISABLED; no actual live Studio process crash yet. Step18 remains OPEN pending Windows acceptance, independent identity solution, real disposable live interruption analysis.

<!-- END ARCHIVED COMMENT 15 -->

### Comment 16 by HabibX34

Posted 2026-10-31 21:34:59 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6547512045)

<!-- BEGIN ARCHIVED COMMENT 16 -->

Step 18.5F Phase 1 — DEVELOPER WINDOWS ACCEPTANCE VERIFIED (2026-10-31). Developer confirms GitHub checkout up to date and individual suites: `tests/test_studio_session_continuity.py` 37 passed in 0.08s; `tests/test_scoped_crash_drill.py` 31 passed in 4.68s; `tests/test_scoped_crash_drill_cli.py` 11 passed in 1.44s. Full Windows regression **2,477 passed, 11 skipped, 0 failed, 79.09s**. CLI default-deny invocation correctly printed `CRASH DRILL: BLOCKED (explicit isolated opt-in required; no files or servers touched)`. Explicit isolated `--scenario delivered` with Target A reported `ISOLATED CRASH VERIFIED: ServerStorage/RobloxAI_Scoped_Test_A | delivered`, `KERNEL LOCK REACQUIRED: True`, `DURABLE REENTRY DENIED: True`, `STUDIO CONNECTED: False | JOURNAL RECONCILED: False | PRODUCTION WRITES: False`. This demonstrates simulated journal transition followed by real child-process termination and OS lock release while durable uncertain transaction blocks replay in the isolated disposable drill. It does NOT demonstrate actual Studio source mutation or Studio process crash, nor independent place/session attestation. **Step 18.5F1 accepted as an isolated local crash drill and session continuity contract milestone**. Keep Step18 issue OPEN; general/model/production Studio writes, automatic retry and rollback remain DISABLED. No source code pushed.

<!-- END ARCHIVED COMMENT 16 -->

### Comment 17 by HabibX34

Posted 2026-10-31 21:43:24 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6547602758)

<!-- BEGIN ARCHIVED COMMENT 17 -->

Step 18.5F PHASE 2 — SUPERVISED LIVE INTERRUPTION AUDIT v0.1 PREPARED (2026-10-31); Windows and live acceptance PENDING. ZIP: RobloxAI_Step18_5F2_Supervised_Live_Interruption_Audit_v0.1.zip; SHA256 7ed1246ff7f6a8f78e0f5fbb06d6d689fd6f10e493ebfbf558e0ec4034a1e065. Six NEW files, no replacements: server/app/services/live_interruption_guard.py, server/try_live_interruption_audit.py, server/tests/test_live_interruption_guard.py, server/tests/test_live_interruption_cli.py, README_STEP_18_5F2.txt, PROTOCOL_STEP_18_5F2.md. The new guard audits a preexisting interrupted real Step18.5D scoped CAS transaction only after human acknowledges old process stopped and the real same-target StudioTargetLock is reacquired; requires matching source-free journal, exact original BackupVault record and Step18.5C2 policy receipt, verifies journal assert_clear denies reentry, checks confirmation grace, and optionally performs ONE correlated read via existing Step18.5E2 read-only Bridge under held lock. All results explicitly plugin-reported/not independently Studio attested. No mutation, queue, retry, conditional rollback, journal reconciliation, automatic process termination or production writer introduced. Recommended live drill is manual human termination of the single verified trusted CLI PID AFTER approved prepare but BEFORE queue, then offline --audit, optional opt-in --observe; separately and manually use prior legacy read-only try_scoped_cas_lab.py --recover only if expected source observed and safe, to settle quarantine. 114 new focused tests PASSED in reconstructed isolated local environment using substitute modules for missing full repository components; no complete Windows regression or live interruption test yet. Last Windows baseline 2477 passed, 11 skipped, new expected ~2591 passed/11 skipped if unchanged. This is NOT independent Studio identity proof, Studio process-crash testing or authorization of production writes. All general/model/production writes remain DISABLED. Step18 issue OPEN. No GitHub source files pushed.

<!-- END ARCHIVED COMMENT 17 -->

### Comment 18 by HabibX34

Posted 2026-10-31 22:34:25 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548159486)

<!-- BEGIN ARCHIVED COMMENT 18 -->

Step 18.5F2 WINDOWS ACCEPTANCE CHECKPOINT (2026-10-31). Developer reports new guard tests **91 passed (0.67s)**; CLI tests **23 passed (1.78s)**; full Windows regression **2,591 passed, 11 skipped, 0 failures (81.45s)**. Guide printed safe prepared-before-queue instructions. Actual trusted dispatcher Target A prepared tx `ca560ceb-ddbf-4f76-904c-8fe7b630f808` after explicit local confirmation, `TARGET LOCK HELD: True`; source was NOT queued (no Studio mutation evidenced). Windows process query showed BOTH `py.exe` launcher PID 37976 AND `python.exe` child PID 33056 running same dispatcher. Subsequent read-only audit blocked with `LIVE INCIDENT: BLOCKED TargetLockError`. Likely cause is Python child still holding exact target lock if only launcher was stopped; this is not yet conclusively established because CLI hides the specific lock error and developer has not provided final post-termination process status. Action: verify exact CLI worker PID and terminate ONLY that verified worker if still running, never kill unrelated processes, don't delete persistent .lock file, do not requeue/restart, rerun source-free audit only when OS lock is free; if still failing, inspect precise TargetLockError diagnostic. Preserve durable quarantine; defer separate read-only reconciliation until exact source observed. Stage 18.5F2 WINDOWS TESTS PASSED but LIVE INTERRUPTION AUDIT NOT YET ACCEPTED. General/model/production Studio writes remain DISABLED. Step18 issue OPEN.

<!-- END ARCHIVED COMMENT 18 -->

### Comment 19 by HabibX34

Posted 2026-10-31 22:38:51 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548205557)

<!-- BEGIN ARCHIVED COMMENT 19 -->

Step 18.5F2 LIVE INTERRUPTION AUDIT SUCCESS (2026-10-31), fresh Studio readback/reconciliation STILL PENDING. Developer confirmed Windows tests 91 + 23 focused and full regression 2,591 passed/11 skipped (previous report). Transaction `ca560ceb-ddbf-4f76-904c-8fe7b630f808` reached `prepared` under held lock with policy receipt, before any queue. Windows showed py.exe launcher PID 37976 with python.exe worker PID 33056. After terminating the verified *worker* process (without indiscriminately killing other processes), `try_live_interruption_audit.py --audit --target A ... --acknowledge-old-session-stopped --enable-disposable-interruption-audit` succeeded: `DURABLE STATE: prepared | EVIDENCE: consistent_plugin_reported`, `INCIDENT: read_only_ready | fresh_authenticated_source_read_required`, `WAIT SECONDS: 0`, `KERNEL LOCK HELD: True | JOURNAL REENTRY DENIED: True`, evidence fingerprint `eddbe81d2eb9267b3fcf27b0324f8bfa7489f6f46a28e04d2cd5d1b3edbe2cc9`, `JOURNAL MODIFIED: False | INDEPENDENTLY ATTESTED: False | PRODUCTION WRITES: False`. Previous `TargetLockError` likely reflected still-running python worker; exact underlying error not printed. This verifies live prepared-stage process interruption and durable quarantine, NOT readback/reconciliation or Studio crash. Next: fresh single read-only Studio observation with only Bridge, expect observed_expected (baseline SHA ffe3b078...), and then separate human-reviewed `try_scoped_cas_lab.py --recover` read-only journal finalization ONLY if exact expected source is observed. Do NOT requeue or delete lock file. General/model/production writes remain DISABLED. Keep Step18 OPEN.

<!-- END ARCHIVED COMMENT 19 -->

### Comment 20 by HabibX34

Posted 2026-10-31 22:46:33 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548284399)

<!-- BEGIN ARCHIVED COMMENT 20 -->

**Step 18.5F Phase 2 — Windows + supervised real prepare-stage interruption and read-only recovery ACCEPTED (2026-10-31).** Previous developer Windows acceptance: focused suites 91 + 23 passed; full suite **2,591 passed, 11 skipped, 0 failures (81.45s)**. Real disposable Target A tx `ca560ceb-ddbf-4f76-904c-8fe7b630f808` was human-authorized, backed up, policy-receipted and left in `prepared` state before `queue`; exact Python worker terminated manually. Source-free live audit under reacquired kernel lock verified `DURABLE STATE: prepared | EVIDENCE: consistent_plugin_reported`, `INCIDENT: read_only_ready`, `JOURNAL REENTRY DENIED: True`, `JOURNAL MODIFIED: False`. Developer then performed explicit read-only Studio Bridge observation: `OBSERVATION: observed_expected`, original SHA-256 `ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62`, `JOURNAL MODIFIED: False | REQUEUE: False | PRODUCTION WRITES: False`. Separate existing `try_scoped_cas_lab.py --recover` manually reconciled the interrupted journal and printed `Read-only observation: observed_expected`, identical SHA-256, `NO source modified; no CAS queue sent.` Intended journal transition is `prepared -> unknown -> observed_expected`; latest journal state is supported by recovery output, not independently reread in this update. Developer should exit the remaining `scoped-cas>` CLI and optionally inspect journal read-only after shutdown. Step 18.5F2 acceptance PASSED for human-interrupted, unqueued PREPARED transaction only; does NOT test actual Studio-process crash, queued/delivered acknowledgement-loss interruption, or independent Roblox platform attestation. General/model/production writes, automatic rollback and replay remain DISABLED. Step 18 overarching issue remains OPEN. No repository source changes pushed.

<!-- END ARCHIVED COMMENT 20 -->

### Comment 21 by HabibX34

Posted 2026-10-31 22:47:51 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548298757)

<!-- BEGIN ARCHIVED COMMENT 21 -->

**Step 18.5F Phase 2 — FINAL OFFLINE JOURNAL ACCEPTANCE VERIFIED (2026-10-31).** Following verified human-supervised prepared-before-queue Python worker interruption, read-only Studio observation (`observed_expected`, baseline SHA-256 `ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62`), and separate manual read-only reconciliation, developer ran existing `try_scoped_cas_lab.py --audit`. Report: **9 transactions inspected, 0 unresolved**. Eight historical transactions are `verified`. Interrupted Target A tx `ca560ceb-ddbf-4f76-904c-8fe7b630f808` is now durably `observed_expected` (confirmed by a separate offline journal read). No requeue, rollback or Studio source modification was performed as part of recovery. Step18.5F2 acceptance COMPLETE for interrupted PREPARED (not queued) lab transaction; queued/delivered request uncertainty, actual Studio crash and independent Roblox place identity attestation remain pending. General/model/production writes remain DISABLED. Keep Step18 overall OPEN; next proposed Step18.5G concerns queued interruption/acknowledgment loss in disposable place with strict safety gates. No source files pushed.

<!-- END ARCHIVED COMMENT 21 -->

### Comment 22 by HabibX34

Posted 2026-10-31 22:55:58 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548386460)

<!-- BEGIN ARCHIVED COMMENT 22 -->

**Step 18.5G Phase 1 — Queued Acknowledgement-Loss Read-Only Audit v0.1 PREPARED (2026-10-31), Windows acceptance PENDING.** Additive six-file ZIP `RobloxAI_Step18_5G1_Queued_Ack_Loss_Audit_v0.1.zip`, SHA-256 `29eb17d46078bd988f4a7350d2222a5a0139912649c7f2101ff4d5399a951104`, size 17,899 bytes. New files ONLY: `server/app/services/queued_interruption_guard.py`, `server/try_queued_interruption_audit.py`, `server/tests/test_queued_interruption_guard.py`, `server/tests/test_queued_interruption_cli.py`, README and PROTOCOL. No existing files overwritten, no repo source pushed. Builds on prior E1 scoped durable evidence audit, E2 fresh readback and F2 live interruption guard: insists on actual same-target held StudioTargetLock, authorized matching backup + policy receipt, unresolved queued trace with durable reentry quarantine, canonical consistent transport request ID, 190s confirmation minimum, explicit user acknowledgement that writer is stopped AND prior scoped CAS plugin is disabled (operator claim, not independent validation). Classifies queue_intent, queued, delivered, plugin_succeeded, plugin_failed and unknown without inferring actual script execution from transport ACKs. Optional NEW read-only Bridge (separate opt-in) permits single fresh correlated source observation only after incident status read_only_ready; source match never proves causation; observed_other preserves quarantine. CLI has no Studio CAS transport, no queue/retry/write/rollback/reconcile and cannot automatically kill processes. **Author's isolated local focused results: 114 guard tests passed + 19 CLI tests passed = 133 new cases; 224 combined with prior F2 guard tests passed**. Harness substitutes for unavailable core repo modules NOT distributed. Previous developer Windows acceptance: 2,591 passed, 11 skipped; predicted ~2,724 passed, 11 skipped if unchanged, developer must verify. **No actual queued live interruption performed**; do not conduct until Windows checks pass, then separately supervised disposable-place-only exercise with old scoped CAS plugin disabled before any audit/readback. 190 seconds alone cannot prove pending Studio UI invalidated. No general/model/production Studio writes, no independent Studio attestation, no automatic rollback. Step 18 remains OPEN.

<!-- END ARCHIVED COMMENT 22 -->

### Comment 23 by HabibX34

Posted 2026-10-31 23:20:03 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548646064)

<!-- BEGIN ARCHIVED COMMENT 23 -->

**Step 18.5G Phase 1 — DEVELOPER WINDOWS ACCEPTANCE VERIFIED (2026-10-31).** Developer confirms GitHub up to date. Focused queued incident guard: **114 passed in 1.37s**; CLI default-deny tests: **19 passed in 1.22s**; full Windows suite: **2,724 passed, 11 skipped, zero failed in 81.97s**. `try_queued_interruption_audit.py --guide` printed safe runbook, confirming queued-once/nonapproval procedure, manually verified Python worker shutdown (distinct py.exe launcher and python.exe), disabling old SCOPED CAS plugin before readback, no lock-file deletion or retry, 190s minimum confirmation grace, manual-only final journal reconciliation, plugin-reported Studio identity. Explicit --production-write, --requeue, --reconcile each reported `QUEUED INCIDENT: BLOCKED. No write, retry, requeue or reconciliation capability.` **18.5G1 complete as Windows-tested read-only queued-interruption assessment milestone**; no actual queued live transaction interruption has yet occurred. Recommended next milestone 18.5G2: supervised disposable queued acknowledgment-loss drill, preserving exact two allowlisted ModuleScript targets, human-review only, no Studio Approve/WRITE, no automatic requeue, no production/model writes, independently attested Studio identity still unavailable. Keep Step 18 OPEN. No GitHub source files pushed.

<!-- END ARCHIVED COMMENT 23 -->

### Comment 24 by HabibX34

Posted 2026-10-31 23:29:03 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548739389)

<!-- BEGIN ARCHIVED COMMENT 24 -->

**STEP 18.5G PHASE 2 — SUPERVISED QUEUED LIVE DRILL v0.1 PREPARED (2026-10-31), WINDOWS AND LIVE ACCEPTANCE PENDING.** Six NEW additive files, ZERO replacements: `server/app/services/queued_live_supervision.py`, `server/try_supervised_queued_drill.py`, `server/tests/test_queued_live_supervision.py`, `server/tests/test_supervised_queued_drill_cli.py`, `README_STEP_18_5G2.txt`, `PROTOCOL_STEP_18_5G2.md`. ZIP `RobloxAI_Step18_5G2_Supervised_Queued_Live_Drill_v0.1.zip`, SHA256 `f3c52b82d1fea321a1d130c6e759f10ad8f93c1bc3d94cc4577c2e216212001b`, size 18045 bytes. New **read-only** `QueuedLiveSupervisor.preflight` requires the concrete preexisting ScopedLabJournal + exact held StudioTargetLock, verifies full journal audit/reentry denial and a stable snapshot; returns only `manual_setup_only` vs blocked quarantine with all mutation/retry/reconciliation permissions False. Pure post-observation interpreter classifies genuine-shaped G1 evidence (type is not independent attestation), flags contradictory plugin success + baseline; never authorizes action. New default-deny CLI provides a complete human-led queued-stage runbook and an offline preflight, with NO Studio server, CAS writer, journal append, kill-process or automatic recovery path. `G1` read-only incident audit remains the post-crash observation tool; `Step18.5D` remains only existing human-approved lab source queue. Focused **109 new tests passed** and **242 passed combined with 133 G1 tests** in a local isolated environment with contract-compatible stand-ins; full Windows repository integration NOT RUN by assistant. Developer baseline G1: **2724 passed, 11 skipped**; projected +109 => ~2833 passed, 11 skipped (user to verify). Proposed supervised live scenario, ONLY after Windows regression and zero-unresolved preflight: use exact disposable target A, one human-reviewed queue, record UUID/request ID, NEVER click Studio Approve pending or type WRITE, manually verify and stop precise Python worker (distinct from py.exe launcher), DISABLE OLD SCOPED CAS plugin and invalidate all old pending approval UI, then G1 offline audit with explicit two shutdown assertions, honor 190s minimum (does NOT attest plugin shutdown), optional one-shot read-only Bridge inspection; only if source `observed_expected` consider separate, human-reviewed `try_scoped_cas_lab.py --recover` with another fresh read; never auto requeue/restore. No live queued interruption has yet been conducted by this package. Production/model/general writes and independent Studio attestation remain DISABLED; Step18 issue OPEN. No repository source push.

<!-- END ARCHIVED COMMENT 24 -->

### Comment 25 by HabibX34

Posted 2026-10-31 23:45:49 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548912673)

<!-- BEGIN ARCHIVED COMMENT 25 -->

**Step 18.5G Phase 2 Windows checkpoint (2026-10-31): automated acceptance PASS; live queued incident audit blocked by lock contention, not yet accepted.** Developer reports focused `test_queued_live_supervision.py` **93 passed (1.11s)** and `test_supervised_queued_drill_cli.py` **16 passed (1.01s)**; full Windows regression **2,833 passed, 11 skipped, zero failures (84.05s)**. Offline preflight: Target A status `manual_setup_only`, 9 total transactions, 7 settled Target A, 0 unresolved anywhere, no source check / no production write. Human trusted dispatcher then queued exactly one Target A disposable transaction: UUID `936bd88b-fbfd-420d-9c52-615c790ba587`, request ID `daa246e0-95fb-4d91-b5d8-5b864c57520f`, after `prepare` / `TARGET LOCK HELD: True` and `queue` / Studio confirmation phrase provided. Developer listed Windows `py.exe` launcher PID 39064 and actual `python.exe` child PID 10096 for the same trusted dispatcher. Subsequent `try_queued_interruption_audit.py --audit` reports `QUEUED INCIDENT: BLOCKED TargetLockError`; likely writer worker still held exact-target OS lock at the time, but CLI deliberately suppresses underlying error details. Next safe action: do not approve Studio pending WRITE, verify and terminate ONLY the exact matching worker PID if still alive (guard against PID reuse), verify old writer session stopped, disable prior scoped CAS plugin and ensure pending UI cannot execute, leave journal quarantined; then rerun G1 **offline-only** audit under required acknowledgements/opt-in. `queued` is an ambiguous state and actual Studio delivery/execution not yet proven or disproven. Honor 190s minimum grace; do read-only one-shot Studio observation only after status read_only_ready and confirmed disabled old plugin; separate manual reconciliation only if fresh baseline observed and safety assured. Never delete .lock files, replay/requeue, or assume absence of Studio write. Production/model/general writes DISABLED. Step18 issue OPEN; live G2 exercise PENDING. No source files pushed.

<!-- END ARCHIVED COMMENT 25 -->

### Comment 26 by HabibX34

Posted 2026-11-01 17:25:32 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6559252092)

<!-- BEGIN ARCHIVED COMMENT 26 -->

Step 18.5G Phase 2 — final Windows acceptance confirmed. Regression: 2,833 passed and 11 skipped. Supervised queued-dispatch interruption on disposable Target A (transaction 936bd88b-fbfd-420d-9c52-615c790ba587) preserved durable quarantine. A separate read-only Studio observation matched the original source SHA-256 ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62. Human-initiated read-only reconciliation then reported observed_expected, with no source modification and no new CAS queue. Final offline journal audit: 10 transactions total, 8 verified, 2 observed_expected, 0 unresolved. This establishes recovery of this controlled queued-stage interruption, but does not prove the command was never delivered or independently attest Studio identity. Step 18.5G2 is accepted; Step 18 remains open for stronger pending-command invalidation and Studio identity binding. Production and model-controlled Studio writing remain disabled.

<!-- END ARCHIVED COMMENT 26 -->

### Comment 27 by HabibX34

Posted 2026-11-01 17:54:25 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6559580310)

<!-- BEGIN ARCHIVED COMMENT 27 -->

Step 18.5H Phase 1 — Studio Session Epoch and Pending Command Contract v0.1 PREPARED (2026-11-01), Windows acceptance PENDING. ZIP: RobloxAI_Step18_5H1_Studio_Session_Epoch_Contract_v0.1.zip, SHA256 9786d2886450435f6cb871d152bfeaf78c3deeeccf4cb99cb40c81eda5cfa624; six NEW additive files, no replacements: studio_pending_epoch.py, try_studio_pending_epoch.py, two test files, README and PROTOCOL. Offline Python contract binds one scoped plugin-reported session to one random process epoch, claimed place IDs, exact A/B disposable target, source hashes, and one request UUID; refuses expired/disconnected/replaced sessions, mismatches, old epochs/replays. Every assessment returns NO permission to modify Studio source. CLI is demo-only and explicitly rejects production writes, Studio apply, requeue and reconciliation. 127 contract tests + 17 CLI tests = 144 locally passed; compile checks passed. Developer full Windows baseline 2,833 passed / 11 skipped; projected new total about 2,977 passed / 11 skipped if unchanged. CRITICAL LIMITATION: H1 is OFFLINE ONLY; currently installed studio_plugin/RobloxAI_Scoped_CAS_Lab.lua is NOT modified, and its pending approval can outlive the Python process within its old local timeout. Do not claim H1 invalidates live plugin UI. H2 must introduce reviewed upgraded plugin protocol/session check and demonstrate stale approval refusal with real disconnect/restart; simple liveness checks still have time-of-check/time-of-use races. No real Studio connection, HTTP route, source mutation, editor execution, or GitHub source push. All general/model/production writes stay DISABLED; issue #21 remains OPEN.

<!-- END ARCHIVED COMMENT 27 -->

### Comment 28 by HabibX34

Posted 2026-11-01 21:21:43 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6561996356)

<!-- BEGIN ARCHIVED COMMENT 28 -->

Step 18.5H Phase 1 — WINDOWS ACCEPTANCE VERIFIED (2026-11-01). Developer confirms GitHub checkout up to date. Focused offline session-epoch contract suite: 127 passed in 0.22s. CLI tests: 17 passed in 1.86s. Full Windows regression: 2,977 passed, 11 skipped, 0 failures in 87.15s. Offline scenarios disconnect, restart, replay and expired all correctly reported stale pending command refused. Wrong plugin-reported place was rejected. Production-write CLI request denied (`H1 DENIED: no write, plugin approval, requeue or reconciliation capability`). Each offline result correctly reports `PRODUCTION WRITES: False | STUDIO CONNECTED: False | REAL PLUGIN PATCHED: False`. Phase 18.5H1 accepted as OFFLINE CONTRACT milestone only: existing Roblox Studio scoped CAS plugin is not yet upgraded, so live pending UI invalidation across process/session restart remains unverified and not enforced by these tests. Next planned Phase 18.5H2: reviewed scoped CAS protocol/plugin upgrade with fail-closed invalidation and real disposable-place testing, preserving explicit human authorization and exact A/B ModuleScript allowlist. General/model/production Studio writes remain disabled. Keep Step 18 open. No source push performed.

<!-- END ARCHIVED COMMENT 28 -->

### Comment 29 by HabibX34

Posted 2026-11-01 21:33:12 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6562131345)

<!-- BEGIN ARCHIVED COMMENT 29 -->

Step 18.5H Phase 2 — H2 Scoped Studio Plugin Liveness Watchdog CANDIDATE v0.1 PREPARED (2026-11-01). Windows + live Studio acceptance PENDING. Additive ZIP RobloxAI_Step18_5H2_Plugin_Session_Watchdog_Candidate_v0.1.zip, SHA256 f8ec4a4952a5eb91a42e145c842f99cf9cd95e5ba457e40f625e1be94dc90781, 14591 bytes. Six new files, no replacements or source pushes. New generator validates exact reviewed v1 Luau source anchors and original approval handler, then creates distinct opt-in studio_plugin/RobloxAI_Scoped_CAS_Lab_H2.lua without overwriting v1. H2 reuses authenticated monotonically sequenced v1 /poll for periodic pending-command liveness checks and a fresh probe before Studio approval, binds pending command to paired session, clears stale UI on disconnect, and checks <=2s local lease again inside UpdateSourceAsync callback. No new Python writer, HTTP mutation route, automatic queue/rollback/reconcile, or independent Studio identity attestation. Current v1 plugin MUST be disabled/uninstalled before manually enabling H2. Residual time-of-check/time-of-use window exists: server crash immediately after successful probe may not be detected before callback; cannot claim instant atomic revocation. No real Roblox Studio Luau compile or live H2 test performed. Isolated pytest: 65 passed, 1 skipped (full-repo integration source absent in local runtime), Python compileall passed. Previous Windows baseline 2977 passed, 11 skipped; projected about 3043 passed, 11 skipped if integration succeeds. Windows testing and separately supervised disposable-place queued-without-Studio-approval negative exercise required for acceptance. Production/model/general Studio writes DISABLED. Step18 remains OPEN.

<!-- END ARCHIVED COMMENT 29 -->

### Comment 30 by HabibX34

Posted 2026-11-01 22:22:14 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6562700413)

<!-- BEGIN ARCHIVED COMMENT 30 -->

Step 18.5H2 Windows checkpoint — TEST HOTFIX v0.1.1 PREPARED; Windows re-test pending. Developer main H2 tests: 47 passed, 2 failed, 3 skipped, 2 errors; CLI: 13 passed. H2 generator --check and --generate-h2-plugin both succeeded, original V1 unchanged, output candidate generated, Studio disconnected, production writes disabled. Failures traced to Windows test suite, not generated Luau: oversize parametrized pytest name exceeded 32767-character PYTEST_CURRENT_TEST env limit; text fixture wrote CRLF automatically on Windows, causing disk-byte SHA mismatch and CRCRLF in intended CRLF test; test for real repository used wrong parent index and skipped on Windows. Hotfix RobloxAI_Step18_5H2_Windows_Test_Hotfix_v0.1.1.zip SHA256 68d85d1be091585ec53c3aeee721aa1756151c95da8b85db97b618150d9aa82b. Replaces ONLY server/tests/test_scoped_plugin_h2_upgrade.py, adds README, preserves existing H2 plugin and its generator. Corrects fixture to raw UTF8 bytes, SHA comparison against disk bytes, bounded pytest parameter ID, true CRLF fixture check and correct repository root parents[2]. Isolated tests 65 passed, 1 skipped; Python compile OK. Windows focused/full regression and --check still pending, no Studio live test, no source push. H2 remains candidate with residual crash race; old V1 should remain disabled. General/model/production Studio writes disabled, Step 18 open.

<!-- END ARCHIVED COMMENT 30 -->

### Comment 31 by HabibX34

Posted 2026-11-01 22:48:22 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6562994306)

<!-- BEGIN ARCHIVED COMMENT 31 -->

Step 18.5H2 Windows automated candidate acceptance VERIFIED (2026-11-01), live Studio acceptance PENDING. Developer applied test-only Windows hotfix v0.1.1 and reported focused tests/test_scoped_plugin_h2_upgrade.py 51 passed, 2 skipped (Windows symbolic-link tests skip when symlink creation unavailable), CLI tests 13 passed; full Windows regression 3041 passed, 13 skipped, 0 failures in 86.15s. Dry-run --check succeeded and reported original V1 SHA256 b7318dd8a9fe040f1564db56f3ed03f23274568292f2153c8c46751fddcd2c05 and generated H2 SHA256 6344c9dcfe5ce6cb2e58b96bf715f7d166d25747a0c2fe8633f18cd7cc7bb30a, existing H2 file CREATED False, original modified False, Studio connected False, plugin installed False, production writes False. Repository integration test no longer skipped. Automated Windows acceptance is complete, not real Luau compilation or live plugin crash-disconnect verification. Before opt-in supervised Studio negative test: verify prior offline journal 0 unresolved, disable V1, manually inspect/install H2 only in disposable place, never type WRITE/approve, stop only identity-verified actual worker after one queued request, observe H2 stale pending UI clearance, keep scoped CAS plugins disabled for read-only recovery, G1 190-second minimum and fresh source read, separate human reconciliation, 0 unresolved journal. Residual post-liveness-probe to editor callback window remains; no atomic revocation or independent platform identity. Keep Step 18 open, model/general/production writes disabled. No GitHub source push.

<!-- END ARCHIVED COMMENT 31 -->

### Comment 32 by HabibX34

Posted 2026-11-01 22:51:55 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6563034062)

<!-- BEGIN ARCHIVED COMMENT 32 -->

Step 18.5H2 LIVE TEST PREFLIGHT CHECKPOINT (2026-11-01): Developer ran the scoped lab OFFLINE audit with NO Studio connection. 10 durable scoped transactions total: 8 verified, 2 observed_expected, 0 unresolved. This satisfies the journal-clear prerequisite only; it does not inspect current Studio source or attest Studio/plugin identity. H2 plugin installed/loaded status NOT yet confirmed; supervised live stale-approval interruption NOT performed. Next gate: disable/uninstall old V1 plugin and invalidate any old pending UI; manually install the opt-in H2 plugin in an isolated disposable place, confirm Luau loads cleanly and only H2 runs. Do not approve or type WRITE for the negative test. Preserve all production/model/general write disables; Step 18 open.

<!-- END ARCHIVED COMMENT 32 -->

### Comment 33 by HabibX34

Posted 2026-11-02 00:04:00 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6563855198)

<!-- BEGIN ARCHIVED COMMENT 33 -->

Step 18.5H2 live interrupted-queue READ-ONLY EVIDENCE checkpoint (2026-11-01), watchdog acceptance still PENDING. Incident: durable transaction 3044c06d-ece3-4b1d-b5ff-ddbed6533716, target ServerStorage/RobloxAI_Scoped_Test_A, CAS request 932cc140-54d9-4b38-bea3-ceaf5f7241d3. Trusted dispatch was prepared/queued from human-reviewed source (baseline ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62, proposed fe4d0f29fd79a3c9ed0bb3066bcf2018146e7e6c430c6318b56b9b66daf7eacf). User reports dispatcher unexpectedly stopped during read-only Windows CIM process listing; CIM is non-terminating; actual shutdown cause unresolved. G1 offline incident audit: DURABLE queued, AMBIGUITY queued_does_not_prove_undelivered, read_only_ready, WAIT 0, REENTRY QUARANTINED true, lock held true, no modifications. Separate fresh authenticated read-only Bridge observation with H2/CAS disabled: OBSERVATION observed_expected; SOURCE SHA256 ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62; interpretation baseline_observed_does_not_prove_command_undelivered; JOURNAL MODIFIED false, requeue false, production writes false. Source currently matches original; this does NOT establish whether command was delivered or whether H2 watchdog cleared pending UI. Next: human-initiated read-only recovery through existing `try_scoped_cas_lab.py --recover` path, only if old writer stopped and all CAS plugins disabled, then independent offline journal re-audit. Do not restart dispatcher or requeue. Step18/H2 live watchdog remains open, production/model/general writes disabled.

<!-- END ARCHIVED COMMENT 33 -->
