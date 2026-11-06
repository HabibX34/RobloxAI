# [Step 20] Durable jobs, checkpoints, and restart recovery

[Issue archive index](../README.md) · [Current Step 20 resume guide](../STEP20/STEP20_MODEL_PLANNED_RESUME.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#23](https://github.com/HabibX34/RobloxAI/issues/23) |
| Roadmap step | 20 |
| GitHub state | Open |
| Implementation status | In progress |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:38 +0300 |
| Last updated | 2026-11-06 03:01:36 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 23 |

## Current status

Durable read-only jobs support native Windows completion, separate-process readback, restart before the first read and deterministic intermediate resume. Model-planned v0.5 resume passed checkpoint lineage and S1 revalidation in native Windows Studio. S2 draft validation is the current open acceptance item.

## Implemented behavior and schema history

| Stage | Stored state and recovery behavior |
| --- | --- |
| Inspection checkpoint | Saves run identity, outcome, read step manifests and stop evidence in SQLite. The CLI lists runs and opens them by run ID in a separate process. |
| Schema 2, job metadata | Saves model output reservations, open questions and trusted read-policy decisions. Later model calls reserve output before invocation. A read decision must persist before dispatch. |
| Schema 3, durable restart | Adds an intent fingerprint, bounded attempt history and kernel-backed ownership. Restart checks current intent and policy and obtains fresh pairing and reads. Completed work cannot be restarted as a new attempt. |
| Schema 4, discovery resume | Stores a complete hierarchy fingerprint and the predecessor run link. The new attempt re-reads S1. A changed or truncated hierarchy, or a prior S2 decision that could have dispatched, blocks S2. Node ordering can vary if the canonical evidence matches. |
| Schema 5, model-planned resume | Stores the validated plan, plan digest, checkpoint lineage and cumulative model budget reservations. Revalidation precedes later model drafts. The original and resumed runs remain available as separate historical records. |

The store keeps checkpoints separate from conversation and project memory. `--show-job` accepts a job ID and lists attempts. `--show-run` accepts the linked run ID and displays saved step and policy evidence. The same checkpoint database is required across separate PowerShell sessions. Resume uses the same effective job intent and current trusted policy.

## Recorded acceptance and current blocker

- Native v0.3 restart after interruption at the first pairing prompt preserved the interrupted attempt and recorded a second completed attempt. Completed-job restart was refused.
- Native v0.4 completed both reads after S1 interruption. A separate CLI readback verified the refreshed checkpoint's predecessor, two saved steps and two read decisions. Windows reported 112 focused passes with 2 skips and 4,287 full-suite passes with 20 skips.
- At commit `9cf42ea`, v0.5 Windows regression reported 161 focused passes with 2 skips and 4,291 full-suite passes with 20 skips. Synthetic tests exercised fresh hierarchy validation, changed/truncated evidence, corrupt plans, cumulative limits and migrations.
- Native v0.5 attempts first stopped for open questions, then reached the Ollama output cap. A higher-budget attempt encountered HTTP 500 during CUDA warmup. The reported log identified the runner error and exit code `0xc0000409`. The underlying driver or runtime cause remains undetermined.
- With a working fallback model, native resume matched the saved plan digest and predecessor run, revalidated S1 and recorded two cumulative model calls with 8,192 reserved output tokens. S2 stopped at `grounded_draft_refused` before dispatch. The issue calls for isolating the rejected draft with the Step 16 demo and then verifying completion through S2. [Latest issue evidence](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672794901)

## Remaining work and acceptance

1. Complete native v0.5 S2, verify both attempt records and compare the plan digest, checkpoint lineage, budget and final read decisions in separate-process readback.
2. Extend job persistence to general plan versions and dependencies, current target state, outstanding questions and human review provenance. Revalidate policy, permissions, session and expiry when resuming.
3. Integrate Step 18's uncertain write outcomes without replaying non-idempotent operations. A completed step needs durable evidence even if the host exits before finalizing the attempt.
4. Verify schema upgrades and safe downgrades against existing data. Test concurrent ownership, abrupt exit, stale policy and approvals, changed targets and partial writes.
5. Accept general restart and recovery after the required native scenarios and regression. Current read-only milestones establish a narrower recovery scope.

## Source code and evidence

- [server/app/storage/inspection_checkpoint_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/storage/inspection_checkpoint_store.py)
- [server/app/services/inspection_job.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/inspection_job.py)
- [server/app/services/grounded_inspection_run.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/grounded_inspection_run.py)
- [server/try_read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/try_read_only_executor.py)
- [server/try_grounded_inspection_run.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/try_grounded_inspection_run.py)
- [server/tests/test_inspection_checkpoint_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/tests/test_inspection_checkpoint_store.py)
- [server/tests/test_inspection_job.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/tests/test_inspection_job.py)
- [docs/STEP19_INSPECTION_RUN.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP19_INSPECTION_RUN.md)
- [docs/STEP20_MODEL_PLANNED_RESUME.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP20_MODEL_PLANNED_RESUME.md)

## Related issues

- [#19 Step 16 Grounded model-to-action drafting and iterative inspection](../closed_issues/Step_16_issue-019_grounded-model-to-action-drafting-and-iterative-inspection.md)
- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#2 Step 21 Persistent conversation summarization with optional local model](Step_21_issue-002_persistent-conversation-summarization-with-optional-local-model.md)
- [#27 Step 26 Observability, audit trail, cost/resource limits, and privacy](Step_26_issue-027_observability-audit-trail-cost-resource-limits-and-privacy.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status

**In progress. Durable inspection history is verified across Windows CLI processes.** General job persistence and safe restart recovery remain open. Latest verified Windows source baseline is [5207986](https://github.com/HabibX34/RobloxAI/commit/5207986f27ba4e16d477b74990a04524efbd0cb3).

**Native discovery checkpoints verified.** The completed discovery run was listed and reopened from a separate Windows CLI process. Both step records persisted in the existing SQLite schema. The native Ollama-planned run also completed S1 and S2 with checkpoints enabled and returned a run ID. A separate Windows CLI process reopened the completed Ollama-planned run and returned both saved step records.

**Job metadata verified on Windows.** The checkpoint database now persists model output reservations, bounded open questions, and read policy decisions. The v1 to v2 migration preserves prior inspection history. The developer upgraded a copy of the Windows v1 database and listed the preserved history. A live Ollama-planned v2 run completed both steps and returned a run ID. A separate Windows process reopened the completed run with both saved steps, two model reservations, and three policy decisions. See [Windows v2 checkpoint acceptance](https://github.com/HabibX34/RobloxAI/blob/d11ad08b48a3b37a3573d4bfe22fe17a1befcc84/docs/STEP19_INSPECTION_RUN.md#windows-v2-checkpoint-readback-accepted).

**Durable read-only restart verified on Windows.** Schema 3 adds jobs and owned attempts. A restart requires the same intent and current configuration, fresh pairing, and a new inspection run. The native interrupted-job restart completed both reads in a second attempt. See [Windows interrupted-job restart evidence](https://github.com/HabibX34/RobloxAI/blob/f89f1ca832a1591b17fb72e7613f282572dd06b0/docs/STEP19_INSPECTION_RUN.md#windows-interrupted-job-restart-accepted). See the [durable restart guide](https://github.com/HabibX34/RobloxAI/blob/80a028e7c8586b7218d0536565dd1187bb3fe3c9/docs/STEP19_INSPECTION_RUN.md#step-20-durable-read-only-restart).

## Goal

Persist orchestrator job state, completed step evidence, action decision provenance, outstanding questions, and resumable checkpoints separately from conversation text.

## Current progress

- [x] Add optional, dedicated SQLite storage for inspection runs and evidence references.
- [x] Commit each completed inspection step before dispatching the next read. Persist the final outcome, stop reason, and budget counters.
- [x] Inspect historical runs using `--list-runs` and `--show-run`. These commands open history read-only and exit before starting a Studio listener.
- [x] Cover abrupt exit and database write failures in local tests.
- [x] Verify a native Windows Studio run with checkpoints enabled. A separate CLI process found the completed run and returned S1 and S2 in `historical_steps`, with one action per step and two reserved actions total.
- [x] Developer-reported Windows regression passed **108 focused tests with 2 skips** in 5.14 seconds and **4,283 full-suite tests with 20 skips** in 109.23 seconds.

Historical checkpoint records are evidence. Resume requires fresh trusted reads and the current policy.

- [x] Checkpoint completed steps and terminal stop reasons from the grounded inspection controller in #22. Verify readback from a separate CLI process using simulated Ollama and Studio HTTP peers.
- [x] Verify native listing of the blocked model-planned run. Its outcome was recorded before any Studio actions.
- [x] Verify discovery checkpoints in loopback tests. A successful run preserves S1 and S2. Missing or changed modules preserve S1 and a blocked outcome. Clarify UUID assignment for PowerShell history lookup.
- [x] Verify saved discovery checkpoints on Windows with live Studio. A separate process listed the run as completed and returned both historical step records, each with one action and a manifest fingerprint.
- [x] Complete a native Ollama-planned run with checkpoints enabled. The CLI returned a run ID and reported S1 and S2 complete.
- [x] Reopen the native Ollama-planned run with `--show-run`. The completed record contained both S1 and S2, one action and a manifest fingerprint per step, two reserved actions total, and no stop or read failure.
- [x] Persist model budget reservations, bounded unresolved questions, and trusted read policy decision provenance in schema v2. Commit subsequent model reservations before calling the provider and record read policy decisions before Studio dispatch.
- [x] Test v1 readback, transactional upgrade, rollback on migration failure, and downgrade for v2 databases with empty evidence tables. Refuse downgrade when v2 evidence would be lost.
- [x] Upgrade a copy of the developer's Windows database to v2 and list the preserved history.
- [x] Complete a live v2 inspection on Windows using the planning diagnostics update. The CLI returned a run ID, completed S1 and S2, and reported two model calls and three reserved Studio actions.
- [x] Reopen the completed v2 run from a separate Windows process. Verify S1 with one action, S2 with two actions, two model calls, 4,096 reserved output tokens out of 8,192, no open questions, and all three policy decisions. See [Windows v2 checkpoint acceptance](https://github.com/HabibX34/RobloxAI/blob/d11ad08b48a3b37a3573d4bfe22fe17a1befcc84/docs/STEP19_INSPECTION_RUN.md#windows-v2-checkpoint-readback-accepted).
- [ ] Persist human decision provenance and resumable job ownership. Historical read decisions cannot authorize resumption.

Job Metadata v0.2 passed 95 focused checks and 4,293 full-suite checks locally, with two skips. Local Linux validation passed 76 focused tests and 4,298 full-suite tests, with two skips.

- [x] Hold an OS-backed exclusive lock for each read-only inspection job. Verify cross-process contention and release after abrupt process exit.
- [x] Restart an interrupted attempt with an exact intent and policy check, fresh Studio pairing, and new read evidence. Preserve prior checkpoints and fence their stale attempt writes.
- [x] Reject restart when the linked run already reached a terminal outcome, including a crash before attempt finalization. Limit a job to three attempts.
- [x] Test schema 3 upgrade and downgrade without discarding history. Refuse downgrade while durable jobs exist.
- [x] Verify native job completion, separate-process job readback, and refusal to restart a completed job. See [Windows durable-job evidence](https://github.com/HabibX34/RobloxAI/blob/d0b996c930ef42d66afcf8cfed6c6f5f9b774bbf/docs/STEP19_INSPECTION_RUN.md#windows-durable-job-completion-verified).
- [x] Interrupt a separate native job at the first pairing prompt, restart it, and verify both attempts from a separate Windows process. See [Windows interrupted-job restart evidence](https://github.com/HabibX34/RobloxAI/blob/f89f1ca832a1591b17fb72e7613f282572dd06b0/docs/STEP19_INSPECTION_RUN.md#windows-interrupted-job-restart-accepted).

Local validation passed 110 focused tests and 4,301 full-suite tests, with two skips.

- [x] Implement intermediate read-only resume for deterministic ModuleScript discovery. Re-pair and compare a fresh, complete S1 hierarchy with its saved digest before S2. Keep the original run and store checkpoint lineage in schema 4.
- [x] Verify matching and reordered hierarchy responses, changed and truncated responses, and refusal when S2 may already have dispatched. Verify legacy checkpoint readback and transactional schema 4 upgrade and downgrade.
- [x] Verify v0.4 intermediate resume in native Windows Studio. Interrupt after S1, pair again, complete S1/S2, and reopen both attempt records. Windows passed **112 focused tests with 2 skips** and **4,287 full-suite tests with 20 skips**. [Windows evidence](https://github.com/HabibX34/RobloxAI/blob/c66928a1dc11dac782676682222ceb94988b2adb/docs/STEP19_INSPECTION_RUN.md#windows-intermediate-resume-execution-verified)
- [x] Reopen the completed run by its run ID and confirm the checkpoint links to the interrupted run ID. Readback showed both completed steps and both read decisions, two reserved actions, and zero model calls.

Intermediate Resume v0.4 passed **114 focused tests** in 5.15 seconds and **4,305 full-suite tests with 2 skips** in 83.20 seconds locally. Synthetic CLI validation verified interruption after S1, fresh pairing, a linked S1/S2 completion, and refusal after completion. See the [Windows validation guide](https://github.com/HabibX34/RobloxAI/blob/95ea2a64b0af2bf3e5dff98ec7fc2eae7253b539/docs/STEP19_INSPECTION_RUN.md#step-20-intermediate-resume-for-modulescript-discovery).

- [x] Restore the validated model plan and model-token reservations after an interruption following S1. Require fresh, complete matching hierarchy evidence before drafting the next read. Persist the plan and digest in schema 5.
- [x] Verify model-planned resume, changed-hierarchy refusal, corrupt-plan refusal, cumulative budget exhaustion, and schema migration locally. **163 focused tests and 4,309 full-suite tests passed**, with two full-suite skips.
- [x] Run the v0.5 Windows regression at `9cf42ea`. Focused results were **161 passed and 2 skipped** in 7.56 seconds. Full results were **4,291 passed and 20 skipped** in 109.59 seconds.
- [x] Verify that a model plan with open questions blocks before Studio dispatch and its terminal attempt is refused for resume. The first live v0.5 run took one model call and zero Studio actions.
- [x] Verify that a truncated Ollama planning response reports `ollama_output_limit` before opening an inspection run or reserving any Studio actions.
- [x] Locate the source of HTTP 500 in the Ollama server log. The CUDA runner crashed during model warmup with a shared-object initialization error and exit `0xc0000409`. The underlying CUDA cause remains unverified.
- [x] Verify a working local model profile with the RobloxAI provider. The fallback probe returned `OK`.
- [x] Interrupt at S1 and verify the native v0.5 checkpoint lineage and restored plan digest. Both comparisons returned `True`. The resumed record showed two cumulative model calls and 8,192 reserved output tokens.
- [ ] Diagnose `grounded_draft_refused` and complete S2 in a native Windows resume. The blocked run preserved S1 and dispatched no S2 read. [Windows evidence and diagnostic](https://github.com/HabibX34/RobloxAI/blob/9887276c3e8597ddfebed1f33992d5403f0abe2a/docs/STEP20_MODEL_PLANNED_RESUME.md#windows-s1-resume-verified-s2-draft-blocked)

## Remaining plan

1. Extend the v2 checkpoint metadata into general durable jobs. Persist versioned plans, dependencies, human decision provenance, ownership, and terminal or uncertain outcomes.
2. Validate model-planned S1 resume on Windows. Extend resumption beyond S1 and restore outstanding decisions with current project, target, policy, session, and approval checks.
3. Integrate write reconciliation with the Step 18 boundary (#21) and Step 19 runner (#22). Preserve ambiguous delivery for reconciliation and prevent non-idempotent replay. Record verified completion durably.
4. Add reversible SQLite migrations and test upgrade and downgrade against existing inspection data. Test crash boundaries, concurrent ownership, stale approvals and hashes, and durable completion before accepting recovery.

## Acceptance criteria

- [ ] Crash and restart preserve completed steps and never replay a write.
- [ ] Resumption rejects stale approvals and target hashes.
- [ ] Outstanding decisions and questions survive restart and can be reviewed.
- [ ] SQLite migrations are reversible and tested.
- [ ] Run the full local suite and verify the restart and recovery scenarios on Windows.

## Implementation boundaries

- Depends on the Step 19 orchestrator (#22).
- Keep durable jobs separate from conversation history. Preserve the current CLI, conversation records, and project memory until tested integrations are ready.
- New Python files use the RobloxAI decorative banner and explanatory inline comments. Commit only after the full local suite passes.
- `require_approval` controls discretionary human confirmation. Validation, exact-target verification, risk limits, authentication, audit, and stop controls always apply.
- Use dotted substeps for any new work discovered between stages. See the [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3).

## Progress tracking

After each development change or validation run, update this issue body with the current status and remaining plan. Add a dated comment recording the change, evidence, blockers, and next action. Keep the issue open until its acceptance criteria are verified.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

### Comment 1 by HabibX34

Posted 2026-11-05 23:05:43 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6668031168)

<!-- BEGIN ARCHIVED COMMENT 1 -->

## 2026-11-05 — Windows checkpoint reopen verified

- The checkpoint-enabled Studio run completed S1 and S2 with two read actions.
- After the demo exited, `--list-runs` found the completed run. A new CLI process used the UUID exactly as listed and `--show-run` returned both saved step records, one action per step, and no recorded failure.
- Latest developer-reported Windows regression: **4,261 passed, 20 skipped** in 109.26 seconds. Source verified at [a149b41](https://github.com/HabibX34/RobloxAI/commit/a149b41582f819a7980917a30f5571ff6b4ebf87).

This accepts durable inspection history and lookup. The remaining Step 20 work is general job state, decision provenance, safe restart and reconciliation, and reversible migrations. Step 20 remains open.

<!-- END ARCHIVED COMMENT 1 -->

### Comment 2 by HabibX34

Posted 2026-11-05 23:22:54 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6668385979)

<!-- BEGIN ARCHIVED COMMENT 2 -->

## 2026-11-05 — Grounded runs connected to inspection checkpoints

The new Step 19 controller saves read evidence before advancing and stores the terminal outcome in the existing inspection database. The synthetic CLI run reopened both completed steps in a separate process. Loopback tests also verify stored outcomes for blocked, cancelled, and budget-exhausted runs. Local Linux validation passed 87 focused checks and 4,285 full-suite checks, with two skips.

This extends checkpoint coverage to model-planned reads. The history schema and readback commands remain compatible. General job state, migration, and restart revalidation remain open.

<!-- END ARCHIVED COMMENT 2 -->

### Comment 3 by HabibX34

Posted 2026-11-05 23:42:13 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6668833765)

<!-- BEGIN ARCHIVED COMMENT 3 -->

## 2026-11-05 — Native blocked history and discovery checkpoint coverage

The developer's Windows history list contained the blocked Ollama-planned run alongside the earlier completed run. The detail command omitted its UUID because PowerShell `Read-Host` displayed the UUID as a prompt and returned empty input. The guide now shows direct UUID assignment.

The discovery preset reuses the current checkpoint schema. A separate CLI process reopened both saved steps in the synthetic success run. The no-module and class-change cases saved S1 and an explicit blocked reason.

The developer verified **4,267 passed, 20 skipped** in 107.50 seconds on Windows at [184bd53](https://github.com/HabibX34/RobloxAI/commit/184bd53bcdebaf009d22cb58b7be213bc6258df8). The follow-up candidate passed 90 focused checks and 4,288 full-suite checks, with two skips, on Linux. Full job persistence and restart revalidation remain open.

<!-- END ARCHIVED COMMENT 3 -->

### Comment 4 by HabibX34

Posted 2026-11-05 23:49:57 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6669053534)

<!-- BEGIN ARCHIVED COMMENT 4 -->

## 2026-11-05 — Native discovery checkpoint reopen accepted

Verified GitHub main at [1fa6ddd](https://github.com/HabibX34/RobloxAI/commit/1fa6ddd4b17f87c4ddd8109b0748bae5562c24b5). Developer-reported Windows regression: **4,270 passed, 20 skipped** in 106.34 seconds.

After the live discovery run exited, `--list-runs` found it as completed. A separate `--show-run` call returned S1 and S2 with one action per step, two reserved actions total, two stored manifest fingerprints, and no recorded stop or read failure. Earlier completed and blocked runs also remained visible.

This verifies durable inspection history for the native discovery preset. General job state, restart revalidation, write reconciliation, and migrations remain open.

<!-- END ARCHIVED COMMENT 4 -->

### Comment 5 by HabibX34

Posted 2026-11-06 00:03:52 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6669467986)

<!-- BEGIN ARCHIVED COMMENT 5 -->

## 2026-11-06 — Native Ollama-planned run with checkpoints

The live Windows run completed S1 and S2 using two Studio reads and returned a run ID with checkpoints enabled. The separate-process readback for this run remains pending. The fixed-plan discovery run already passed that readback check.

General job persistence, restart revalidation, and reversible migrations remain open.

<!-- END ARCHIVED COMMENT 5 -->

### Comment 6 by HabibX34

Posted 2026-11-06 00:09:20 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6669620166)

<!-- BEGIN ARCHIVED COMMENT 6 -->

## 2026-11-06 — Native Ollama checkpoint readback accepted

A separate Windows `--show-run` process reopened the native Ollama-planned inspection as completed. It returned both historical step records in order, each with a manifest fingerprint and one action. The stored outcome had two reserved actions and no stop or read failure.

This verifies persisted inspection evidence for the native model-planned path. General job state, safe resumption, and migration acceptance remain open.

<!-- END ARCHIVED COMMENT 6 -->

### Comment 7 by HabibX34

Posted 2026-11-06 00:24:57 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6669941282)

<!-- BEGIN ARCHIVED COMMENT 7 -->

## 2026-11-06 — Durable inspection job metadata and schema v2

On baseline `1fa6ddd`, the local candidate saves model output reservations and unresolved questions, and journals read policy decisions before Studio dispatch. A policy record identifies the action and policy fingerprints. Completed step evidence remains separate.

The synthetic CLI upgraded an existing v1 database, preserved prior history, and reopened a new run containing both model reservations and both read decisions. Tests cover rollback, non-destructive downgrade, abrupt exit, and refusal to dispatch when a checkpoint write fails.

Local Linux validation passed 95 focused checks and 4,293 full-suite checks, with two skips. Windows upgrade and live v2 readback are next. General job ownership and restart revalidation remain open.

<!-- END ARCHIVED COMMENT 7 -->

### Comment 8 by HabibX34

Posted 2026-11-06 00:48:01 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6670422183)

<!-- BEGIN ARCHIVED COMMENT 8 -->

## 2026-11-06 — Native v2 migration verified

Developer-reported Windows Job Metadata v0.2 regression passed with **4,275 passes and 20 skips** in 131.72 seconds. The copied checkpoint database upgraded to schema 2 and retained its completed and blocked run history. Two subsequent native model runs stopped before validation, so no new run rows were expected or listed.

The diagnostic follow-up in #22 passed a synthetic v2 success and readback check. Native validation of new reservations and read decisions remains open. Local Linux validation passed 76 focused tests and 4,298 full-suite tests, with two skips.

<!-- END ARCHIVED COMMENT 8 -->

### Comment 9 by HabibX34

Posted 2026-11-06 00:56:19 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6670582248)

<!-- BEGIN ARCHIVED COMMENT 9 -->

## 2026-11-06 — Live v2 inspection completed

GitHub source baseline [89568a3](https://github.com/HabibX34/RobloxAI/commit/89568a314943386e129d051555740ca7d92dd9d2). Developer-reported Windows validation passed **76 focused tests** in 5.11 seconds and **4,280 full-suite tests with 20 skips** in 133.68 seconds.

The developer completed a live Ollama-planned inspection against the migrated Windows checkpoint copy. The CLI returned a run ID, two completed steps, 4,096 reserved model output tokens, and three reserved Studio actions. This verifies live execution on v2. The new run's persisted model counters and policy decisions still need the separate `--show-run` check described in the [Windows acceptance notes](https://github.com/HabibX34/RobloxAI/blob/92b43982f74cf27614ae8d4b4f5cf19eab0b01b8/docs/STEP19_INSPECTION_RUN.md#windows-acceptance-of-planning-diagnostics).

<!-- END ARCHIVED COMMENT 9 -->

### Comment 10 by HabibX34

Posted 2026-11-06 01:01:17 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6670676536)

<!-- BEGIN ARCHIVED COMMENT 10 -->

## 2026-11-06 — Native v2 metadata readback accepted

The developer reopened the completed run in a separate Windows CLI process. SQLite returned both step manifests, three reserved actions, two model calls, 4,096 reserved output tokens out of 8,192, no open questions, and all three policy decisions. The run had no stop reason or read failure.

Published [Windows v2 checkpoint acceptance](https://github.com/HabibX34/RobloxAI/blob/d11ad08b48a3b37a3573d4bfe22fe17a1befcc84/docs/STEP19_INSPECTION_RUN.md#windows-v2-checkpoint-readback-accepted) directly on GitHub. This completes the v2 inspection metadata milestone. Durable job ownership and restart revalidation remain open.

<!-- END ARCHIVED COMMENT 10 -->

### Comment 11 by HabibX34

Posted 2026-11-06 01:13:44 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6670914893)

<!-- BEGIN ARCHIVED COMMENT 11 -->

## 2026-11-06 — Durable read-only restart candidate

The v0.3 candidate adds schema 3, kernel-backed ownership, and a bounded attempt history. An interrupted job requires the original intent fingerprint and current policy, then starts with fresh pairing and read evidence. A saved terminal run prevents another attempt even if the host exited before recording finalization.

The tests exercised cross-process contention, abrupt exit, scope and policy changes, stale attempt fencing, migration, and the attempt cap. The synthetic CLI interrupted and restarted a job, saved both fresh reads, and refused another restart after completion. Local validation passed 110 focused tests and 4,301 full-suite tests, with two skips.

Windows validation is next. The [durable restart guide](https://github.com/HabibX34/RobloxAI/blob/80a028e7c8586b7218d0536565dd1187bb3fe3c9/docs/STEP19_INSPECTION_RUN.md#step-20-durable-read-only-restart) was published directly in `docs/`. Intermediate-step resumption, human decisions, and write reconciliation remain open.

<!-- END ARCHIVED COMMENT 11 -->

### Comment 12 by HabibX34

Posted 2026-11-06 01:26:31 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6671161002)

<!-- BEGIN ARCHIVED COMMENT 12 -->

## 2026-11-06 — Native durable-job completion verified

GitHub source baseline [5207986](https://github.com/HabibX34/RobloxAI/commit/5207986f27ba4e16d477b74990a04524efbd0cb3). Developer-reported Windows regression passed **108 focused tests with 2 skips** in 5.14 seconds and **4,283 full-suite tests with 20 skips** in 109.23 seconds.

The live discovery job completed both reads. `--show-job` reopened a single completed attempt with a linked completed run. The restart command correctly refused this completed job. The separate interrupted-job restart check remains pending because the first attempt ran to completion.

Recorded in [Windows durable-job evidence](https://github.com/HabibX34/RobloxAI/blob/d0b996c930ef42d66afcf8cfed6c6f5f9b774bbf/docs/STEP19_INSPECTION_RUN.md#windows-durable-job-completion-verified).

<!-- END ARCHIVED COMMENT 12 -->

### Comment 13 by HabibX34

Posted 2026-11-06 01:36:06 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6671338512)

<!-- BEGIN ARCHIVED COMMENT 13 -->

## 2026-11-06 — Cross-window restart test clarification

PowerShell A reopened a completed attempt. PowerShell B reported the job as unknown when using its own checkpoint variables. This does not verify an interruption or a restart. Confirm both shells use the same checkpoint file with `--show-job`, or run the interruption and restart in one shell.

Updated the [cross-window database instructions](https://github.com/HabibX34/RobloxAI/blob/3f288d26780e3ea34167dc5a032042b2b0dccb2f/docs/STEP19_INSPECTION_RUN.md#step-20-durable-read-only-restart). The native interrupted-attempt check remains pending.

<!-- END ARCHIVED COMMENT 13 -->

### Comment 14 by HabibX34

Posted 2026-11-06 01:42:00 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6671442892)

<!-- BEGIN ARCHIVED COMMENT 14 -->

## 2026-11-06 — Native interrupted-job restart accepted

The developer interrupted a newly created job at the first pairing prompt. A separate invocation restarted the same job with fresh Studio pairing and completed S1 and S2. A separate `--show-job` readback confirmed attempt 1 as `interrupted` with `operator_interrupted` and no linked run, then attempt 2 as `completed` with a linked completed inspection run.

This accepts the Windows restart-before-first-read milestone. Intermediate-step resumption remains open. Published the [Windows interrupted-job restart evidence](https://github.com/HabibX34/RobloxAI/blob/f89f1ca832a1591b17fb72e7613f282572dd06b0/docs/STEP19_INSPECTION_RUN.md#windows-interrupted-job-restart-accepted) directly on GitHub.

<!-- END ARCHIVED COMMENT 14 -->

### Comment 15 by HabibX34

Posted 2026-11-06 01:55:31 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6671683138)

<!-- BEGIN ARCHIVED COMMENT 15 -->

2026-11-06 — Intermediate Resume v0.4 is ready for Windows validation. The deterministic discovery path can pause after committing S1, then resume under the same job with a fresh pairing and matching hierarchy evidence. Schema 4 preserves the earlier run and links the refreshed checkpoint. An earlier S2 decision, changed hierarchy, or truncated response blocks S2.

Local validation passed **114 focused tests** in 5.15 seconds and **4,305 full-suite tests with 2 skips** in 83.20 seconds. A synthetic CLI run verified pause, fresh pairing, both attempt records, checkpoint lineage, and terminal resume refusal. Next, validate the same interruption point in Windows Studio. Model-planned resume, human decisions, and write reconciliation remain open.

[Windows validation guide](https://github.com/HabibX34/RobloxAI/blob/95ea2a64b0af2bf3e5dff98ec7fc2eae7253b539/docs/STEP19_INSPECTION_RUN.md#step-20-intermediate-resume-for-modulescript-discovery)

<!-- END ARCHIVED COMMENT 15 -->

### Comment 16 by HabibX34

Posted 2026-11-06 02:05:31 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6671853978)

<!-- BEGIN ARCHIVED COMMENT 16 -->

2026-11-06 — Windows v0.4 passed 112 focused tests with 2 skips (6.44s) and 4,287 full-suite tests with 20 skips (105.89s). Live Studio resumed after the S1 pause, paired again, and completed both steps with two read actions and zero model calls. A separate process confirmed both attempt records. The final lineage lookup needs the completed attempt’s `run_id`. The submitted command used the job ID.

[Windows evidence and corrected command](https://github.com/HabibX34/RobloxAI/blob/d984d6adbe9f4f9ef864ff9131ea644eab79f339/docs/STEP19_INSPECTION_RUN.md#windows-intermediate-resume-execution-verified)

<!-- END ARCHIVED COMMENT 16 -->

### Comment 17 by HabibX34

Posted 2026-11-06 02:07:20 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6671885305)

<!-- BEGIN ARCHIVED COMMENT 17 -->

2026-11-06 — Windows acceptance for the v0.4 ModuleScript discovery resume is complete. The separate `--show-run` lookup confirmed that `discovery_checkpoint.refreshed_from_run_id` matches the interrupted attempt’s run ID. The completed record contains S1 and S2, the hierarchy and script-read decisions, two reserved actions, and zero model calls. Next is model-planned resume. Human decision recovery and write reconciliation remain open.

[Windows acceptance](https://github.com/HabibX34/RobloxAI/blob/c66928a1dc11dac782676682222ceb94988b2adb/docs/STEP19_INSPECTION_RUN.md#windows-intermediate-resume-execution-verified)

<!-- END ARCHIVED COMMENT 17 -->

### Comment 18 by HabibX34

Posted 2026-11-06 02:24:30 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672150928)

<!-- BEGIN ARCHIVED COMMENT 18 -->

2026-11-06 — Model-Planned Resume v0.5 is ready for Windows validation. The focused suite passed 163 tests in 5.65s. The full suite passed 4,309 tests with 2 skips in 121.97s. A simulated Ollama and Studio CLI run confirmed one planning call before interruption, one drafting call after revalidation, and matching checkpoint lineage and plan digests. The documentation write to `main` returned an internal error. The validation commands are recorded here.

### Step 20 model-planned inspection resume

Model-Planned Resume v0.5 extends `--resume-job` to durable `--goal` runs. It supports the S1 boundary for plans with at least two inspection steps and no open questions. `--pause-after-s1` works with both read-only modes. The earlier `--pause-after-discovery` flag remains an alias.

Schema 5 saves the validated plan JSON and its digest in the same transaction as the first complete hierarchy checkpoint. Plan text stays in the local checkpoint database. `--show-run` displays the plan digest alongside the hierarchy digest and run lineage. The migration preserves earlier history and refuses downgrade while saved resume plans exist.

Resume requires the same goal, scope, effective model settings, and current policy. It validates the saved plan again and registers a fresh proposal. A fresh Studio session must return a complete S1 hierarchy matching the checkpoint before the model can draft a later read. A later read decision from the interrupted attempt makes it ineligible. Model call and reserved-token totals carry forward from the interrupted attempt. Studio action and elapsed time budgets apply separately to each attempt.

Install v0.5 over the Windows-accepted v0.4 source. With Ollama and Studio ready, run the following from `server` in one PowerShell window. Use a copy of your existing `$validationDb`.

```powershell
rpy -m pytest -q tests/test_inspection_job.py tests/test_inspection_checkpoint_store.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_write_target_lock.py tests/test_orchestrator.py
rpy -m pytest -q
$modelDb = Join-Path (Split-Path -Parent $validationDb) ("model-resume-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath "$validationDb" -Destination "$modelDb"
$goal = "Plan exactly two read-only inspection steps. First inspect ServerScriptService. Then read any ModuleScript found by the first step through the Studio Bridge. Any observed ModuleScript is acceptable."
$modelArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--goal", $goal, "--checkpoint-db", $modelDb)
rpy .\try_grounded_inspection_run.py @modelArgs --durable-job --pause-after-s1
```

Copy the job ID, pair Studio, and press Enter. Press Ctrl+C at the `S1 checkpoint saved` prompt. Keep the Studio hierarchy stable, start the resume below, and pair again using the new token.

```powershell
$jobId = Read-Host "Paste the Inspection job ID"
rpy .\try_grounded_inspection_run.py @modelArgs --resume-job "$jobId"
$job = rpy .\try_read_only_executor.py --checkpoint-db "$modelDb" --show-job "$jobId" | ConvertFrom-Json
$job.attempts | Format-Table ordinal, status, run_id, run_status
$oldRun = rpy .\try_read_only_executor.py --checkpoint-db "$modelDb" --show-run ($job.attempts[0].run_id) | ConvertFrom-Json
$newRun = rpy .\try_read_only_executor.py --checkpoint-db "$modelDb" --show-run ($job.attempts[-1].run_id) | ConvertFrom-Json
$newRun | ConvertTo-Json -Depth 8
$newRun.discovery_checkpoint.refreshed_from_run_id -eq $oldRun.run_id
$newRun.discovery_checkpoint.model_plan_sha256 -eq $oldRun.discovery_checkpoint.model_plan_sha256
```

For a successful two-step run, expect an interrupted attempt followed by a completed one, two cumulative model reservations (one plan and one draft), and both comparisons to return `True`. A model draft may request multiple in-scope reads, so the Studio action count can vary.

Native Windows validation is pending. Recovery after later steps, human decision recovery, and write reconciliation remain open in [Step 20](https://github.com/HabibX34/RobloxAI/issues/23).


<!-- END ARCHIVED COMMENT 18 -->

### Comment 19 by HabibX34

Posted 2026-11-06 02:34:58 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672338714)

<!-- BEGIN ARCHIVED COMMENT 19 -->

2026-11-06 — Windows v0.5 regression passed at `9cf42ea` with 161 focused passes and 2 skips (7.56s), and 4,291 full-suite passes and 20 skips (109.59s). The first live plan had two open questions, so it blocked before S1 with zero Studio actions. Resume refused the blocked job. The next validation starts a new job with the Bridge and fixture assumptions stated explicitly, then interrupts at the saved S1 checkpoint.

[Windows retry guide](https://github.com/HabibX34/RobloxAI/blob/b784fbff7a91f662193b51e0febdd8e0bd6be06d/docs/STEP20_MODEL_PLANNED_RESUME.md)

<!-- END ARCHIVED COMMENT 19 -->

### Comment 20 by HabibX34

Posted 2026-11-06 02:41:34 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672471032)

<!-- BEGIN ARCHIVED COMMENT 20 -->

2026-11-06 — The clarified-goal retry stopped at `ollama_output_limit`. It reserved 2,048 tokens in one model call and produced no validated plan, run ID, or Studio actions. Start a new job with 4,096 tokens per call and 8,192 total, then retain those settings on resume. Native S1 interruption and lineage validation are pending.

[Windows retry guide](https://github.com/HabibX34/RobloxAI/blob/64d56b725c59c16915a54d3561b66c4106e904ba/docs/STEP20_MODEL_PLANNED_RESUME.md)

<!-- END ARCHIVED COMMENT 20 -->

### Comment 21 by HabibX34

Posted 2026-11-06 02:49:34 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672606873)

<!-- BEGIN ARCHIVED COMMENT 21 -->

2026-11-06 — The Windows retry with a 4,096-token per-call cap reported `ollama_http_error` on its planning call. It produced no validated plan or run ID and reserved zero Studio actions. The CLI category alone cannot identify the server failure. Next, inspect the Ollama generation error in its server log before changing the budget again.

[Windows diagnostics](https://github.com/HabibX34/RobloxAI/blob/398cbf7344c48b3af50c537a3bc4bef2671fd28a/docs/STEP20_MODEL_PLANNED_RESUME.md#ollama-http-failure)

<!-- END ARCHIVED COMMENT 21 -->

### Comment 22 by HabibX34

Posted 2026-11-06 02:52:12 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672649527)

<!-- BEGIN ARCHIVED COMMENT 22 -->

2026-11-06 — The Ollama log traced the Windows HTTP 500 to a CUDA runner crash during model warmup. The runner reported `shared object initialization failed` and exited with `0xc0000409`. RobloxAI never reached S1. Next, verify a smaller installed model through the project provider, then start a new job and keep that profile fixed through resume.

[Windows model fallback](https://github.com/HabibX34/RobloxAI/blob/5eb20cbc604001cb4940fc90db74f888150bfa26/docs/STEP20_MODEL_PLANNED_RESUME.md#cuda-runner-crash-during-model-warmup)

<!-- END ARCHIVED COMMENT 22 -->

### Comment 23 by HabibX34

Posted 2026-11-06 03:01:36 +0300. [Original comment](https://github.com/HabibX34/RobloxAI/issues/23#issuecomment-6672794901)

<!-- BEGIN ARCHIVED COMMENT 23 -->

2026-11-06 — The fallback model passed the provider probe. Native Windows interruption and resume reached a fresh, matching S1. The stored model-plan digest and previous-run link matched, and the resumed run carried two model calls and 8,192 reserved output tokens. S2 stopped at `grounded_draft_refused` before any S2 dispatch. Next, isolate the draft refusal using the existing Step 16 demo.

[Windows evidence and diagnostic](https://github.com/HabibX34/RobloxAI/blob/9887276c3e8597ddfebed1f33992d5403f0abe2a/docs/STEP20_MODEL_PLANNED_RESUME.md#windows-s1-resume-verified-s2-draft-blocked)

<!-- END ARCHIVED COMMENT 23 -->
