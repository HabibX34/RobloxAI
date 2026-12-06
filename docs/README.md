# ROBLOXAI documentation

**20 November 2026: all 28 roadmap steps are complete for the user-accepted
v0.1.0 scope.** The user explicitly answered **Validate and publish v0.1.0**;
the [tag/release](https://github.com/HabibX34/RobloxAI/releases/tag/v0.1.0) is
published and all four downloaded assets matched their expected SHA-256 values.
[Final acceptance](STEP28/RELEASE_ACCEPTANCE.md),
[setup/demo](STEP28/RELEASE_CANDIDATE.md), and
[publication/validation evidence](evidence/2026-11-20/README.md).
The repository and release assets are public as of 6 December 2026.
Older pending/count statements below
retain their historical checkpoint meaning. See the root
[security policy](../SECURITY.md), [contribution guide](../CONTRIBUTING.md),
and [changelog](../CHANGELOG.md) for current public-repository guidance.

**Latest integrated checkpoint — 19 November 2026:** **27/28 numbered stages
are closed**. [PR #34](https://github.com/HabibX34/RobloxAI/pull/34) integrated the
panel, audit/privacy and hardening after all four exact-head hosted jobs passed.
[Actual CI/skip totals](evidence/2026-11-19/github-panel-audit-hardening-ci.json)
and [all-28 issue snapshot](evidence/2026-11-19/panel-integration-checkpoint.json).
Only Step 28 remains: validate the [concrete v0.1.0 candidate/demo](STEP28/RELEASE_CANDIDATE.md)
and [proposed release notes](STEP28/RELEASE_NOTES_v0.1.0.md), then publish after
the user's explicit acceptance. No release tag is present. Older checkpoints
below retain their original counts and pending states.

**Current candidate — 19 November 2026:** the durable module workflow and owned
native tests are merged; **23/28 numbered stages are closed**. Final panel,
audit/privacy and hardening checks continue, including the explicitly approved
native false-mode workflow, which passed. Start with
[current status](IMPLEMENTATION_STATUS.md),
[the release candidate/demo/checklist](STEP28/RELEASE_CANDIDATE.md),
[panel use](STEP25/WORKFLOW_PANEL.md),
[audit/privacy](STEP26/AUDIT_AND_PRIVACY.md) and
[hardening](STEP27/SECURITY_AND_HARDENING.md).
The dated issue tables and checkpoints below are historical snapshots.

**19 November 2026:** Step 18 is merged and closed; **21/28 steps are complete**.
The [current status](IMPLEMENTATION_STATUS.md) and [merged editor guide](STEP18/TRUSTED_LOCAL_EDITOR.md)
link native editing/recovery evidence and the green final hosted matrix.
Steps 19–20 and 24–28 remain in active development. Earlier checkpoints below
retain their previous pending status.

## Trusted local editor development — 19 November 2026

The user selected **A, trusted local Studio**. The
[decision record](STEP18/RELEASE_TRUST_DECISION.md) and
[candidate guide](STEP18/TRUSTED_LOCAL_EDITOR.md) track the new scoped editor.
Host tests and extracted Luau guard tests pass; real native editor acceptance
is separate. The numbered roadmap remains 20/28 complete during development.

## Source-aware retrieval — 18 November 2026

[Project retrieval](STEP23/PROJECT_RETRIEVAL.md) now connects registered
knowledge, scoped saved context and explicitly selected read-only Studio
targets to chat/planning. Native Bridge-to-local-model citation checks passed.
Latest full Windows regression passed **4,700 tests / 20 skips / 214 subtests**.
The [corrected hosted matrix](evidence/2026-11-18/github-retrieval-port-policy-ci-success.json)
also passed: Windows 4,720 tests and Ubuntu 4,718 tests with two skips, plus
214 subtests in every job. Steps 21–23 are delivered through
[PR #30](https://github.com/HabibX34/RobloxAI/pull/30), now merged, bringing
the [verified roadmap](evidence/2026-11-18/integration-checkpoint.json) to
**20 of 28 closed steps**. The release trust
decision and remaining eight workstreams are described in the current status.

## Conversation memory — 18 November 2026

New [conversation summaries](STEP21/CONVERSATION_SUMMARIES.md) and
[individual message deletion](STEP22/MESSAGE_DELETION.md) are implemented.
Generation is explicit; deletion invalidates derived views atomically.
Focused regression and a live local-model fixture passed. Full Windows
regression passed **4,660 tests**, **20 skips** and **214 subtests**; details
and retained output are in the development log and dated evidence folder.

## Native connection check — 18 November 2026

The installed Bridge and V2 connection peer passed native UI/HTTP smoke
checks in a fresh local Studio place. See the
[results, source hashes and limitations](evidence/2026-11-18/README.md).
Both plugins were left disconnected. The release trust choice remains open;
this smoke does not enable AI editing or accept the canonical native gate.

## Current decision — 16 November 2026

Continuation identified a required release trust-model choice before the
next live writer milestone. See the concrete
[decision and native acceptance scope](STEP18/RELEASE_TRUST_DECISION.md).
The current strict guarantees remain in effect; no Studio is connected and
no new native acceptance or stage completion is claimed.

## Current development — 15 November 2026

Start with [implementation status](IMPLEMENTATION_STATUS.md), the dated
[development log](DEVELOPMENT_LOG.md) and [validation evidence](evidence/2026-11-15/README.md).
This batch verifies v0.18 source parity with the developer's new upstream sync, adds pinned
dependencies and setup/chat/test commands, fixes the active profile's missing
output-token limit and Windows Lua checkout bytes, and adds regression CI.
Local Windows regression passed **4,601 tests and 214 subtests**, with 20 skips.
The [four-environment CI matrix](evidence/2026-11-15/github-ci-success.json)
also passed: Windows 4,621 tests and Ubuntu 4,619 tests per Python version.
The supplied [historical audit reports](reference_reports/README.md) are
retained unchanged. Steps 18–20 remain in progress; native connection evidence
is ready for manual review and general write acceptance remains open.

The archive below is a historical snapshot. Current issues and the status/log
links above contain later developments.

## GitHub issue archive

Captured on 6 November 2026 in Asia/Riyadh from [HabibX34/RobloxAI](https://github.com/HabibX34/RobloxAI).

The archive includes **29 issues**, with **12 open**, **17 closed** and **78 discussion comments**. Each issue has a detailed overview, source references, the original issue body and the captured discussion.

Source and documentation links use the inspected [main commit `72141b4`](https://github.com/HabibX34/RobloxAI/commit/72141b4ddcc92c326d409b16c0b7e4808c253ef3). Issue status, bodies and comments reflect the GitHub issue snapshot. Validation results are attributed to their recorded runs.

Issue #3 is the master roadmap. Step 21 maps to #2 and Step 22 maps to #1. Dotted Step 18 milestones appear in the parent issue file. The `open_issues/` and `closed_issues/` directories reflect the GitHub issue states.

## Workflow guides

- [Full Steps 18–20 completion plan, delivery batches and acceptance gates](STEPS18_20_COMPLETION_PLAN.md)
- [Step 18.5 protocol and validation history](STEP18/18.5/README.md)
- [Step 19 read-only inspection and durable restart](STEP19/STEP19_INSPECTION_RUN.md)
- [Step 20 model-planned resume and Windows validation](STEP20/STEP20_MODEL_PLANNED_RESUME.md)

## Issue index

| Step | Issue | GitHub state | Implementation status | Markdown file                                                                                                                              | Comments |
| --- | --- | --- | --- |--------------------------------------------------------------------------------------------------------------------------------------------| ---: |
| Roadmap | [#3](https://github.com/HabibX34/RobloxAI/issues/3) | Open | Roadmap | [RobloxAI implementation steps and autonomy policy](open_issues/Roadmap_issue-003.md)                                                      | 0 |
| 1 | [#4](https://github.com/HabibX34/RobloxAI/issues/4) | Closed | Completed | [Context Manager v0.1](closed_issues/Step_01_issue-004_context-manager-v0-1.md)                                                            | 0 |
| 2 | [#5](https://github.com/HabibX34/RobloxAI/issues/5) | Closed | Completed | [ChatService ↔ Context Manager integration](closed_issues/Step_02_issue-005_chatservice-context-manager-integration.md)                    | 0 |
| 3 | [#6](https://github.com/HabibX34/RobloxAI/issues/6) | Closed | Completed | [Activate Context Manager in the CLI](closed_issues/Step_03_issue-006_activate-context-manager-in-the-cli.md)                              | 0 |
| 4 | [#7](https://github.com/HabibX34/RobloxAI/issues/7) | Closed | Completed | [Planner v0.1 — validated JSON proposals](closed_issues/Step_04_issue-007_planner-v0-1-validated-json-proposals.md)                        | 0 |
| 5 | [#8](https://github.com/HabibX34/RobloxAI/issues/8) | Closed | Completed | [Planner v0.2 — project-aware /plan CLI](closed_issues/Step_05_issue-008_planner-v0-2-project-aware-plan-cli.md)                           | 0 |
| 6 | [#9](https://github.com/HabibX34/RobloxAI/issues/9) | Closed | Completed | [Orchestrator v0.1 — proposals and read-only reviews](closed_issues/Step_06_issue-009_orchestrator-v0-1-proposals-and-read-only-reviews.md) | 0 |
| 7 | [#10](https://github.com/HabibX34/RobloxAI/issues/10) | Closed | Completed | [Approval System v0.1 — explicit plan review](closed_issues/Step_07_issue-010_approval-system-v0-1-explicit-plan-review.md)                | 0 |
| 8 | [#11](https://github.com/HabibX34/RobloxAI/issues/11) | Closed | Completed | [Orchestrator v0.2 — review lifecycle integration](closed_issues/Step_08_issue-011_orchestrator-v0-2-review-lifecycle-integration.md)      | 0 |
| 9 | [#12](https://github.com/HabibX34/RobloxAI/issues/12) | Closed | Completed | [Trusted Action System v0.1 — validated drafts](closed_issues/Step_09_issue-012_trusted-action-system-v0-1-validated-drafts.md)            | 0 |
| 10 | [#13](https://github.com/HabibX34/RobloxAI/issues/13) | Closed | Completed | [Action-Level Authorization v0.1](closed_issues/Step_10_issue-013_action-level-authorization-v0-1.md)                                      | 0 |
| 11 | [#14](https://github.com/HabibX34/RobloxAI/issues/14) | Closed | Completed | [Trusted Studio tool interface and versioned contracts](closed_issues/Step_11_issue-014_trusted-studio-tool-interface-and-versioned-contracts.md) | 0 |
| 12 | [#15](https://github.com/HabibX34/RobloxAI/issues/15) | Closed | Completed | [Autonomy and risk policy from settings.toml](closed_issues/Step_12_issue-015_autonomy-and-risk-policy-from-settings-toml.md)              | 0 |
| 13 | [#16](https://github.com/HabibX34/RobloxAI/issues/16) | Closed | Completed | [Roblox Studio plugin ↔ local server bridge](closed_issues/Step_13_issue-016_roblox-studio-plugin-local-server-bridge.md)                  | 0 |
| 14 | [#17](https://github.com/HabibX34/RobloxAI/issues/17) | Closed | Completed | [Live read-only hierarchy and script inspection](closed_issues/Step_14_issue-017_live-read-only-hierarchy-and-script-inspection.md)        | 0 |
| 15 | [#18](https://github.com/HabibX34/RobloxAI/issues/18) | Closed | Completed | [Read-only executor and step prerequisite verification](closed_issues/Step_15_issue-018_read-only-executor-and-step-prerequisite-verification.md) | 0 |
| 16 | [#19](https://github.com/HabibX34/RobloxAI/issues/19) | Closed | Completed | [Grounded model-to-action drafting and iterative inspection](closed_issues/Step_16_issue-019_grounded-model-to-action-drafting-and-iterative-inspection.md) | 0 |
| 17 | [#20](https://github.com/HabibX34/RobloxAI/issues/20) | Closed | Completed | [Write previews, source hashes, backups, and rollback design](closed_issues/Step_17_issue-020_write-previews-source-hashes-backups-and-rollback-design.md) | 0 |
| 18 | [#21](https://github.com/HabibX34/RobloxAI/issues/21) | Open | In progress | [Trusted write dispatcher with action-scope policy enforcement](open_issues/Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md) | 33 |
| 19 | [#22](https://github.com/HabibX34/RobloxAI/issues/22) | Open | In progress | [Autonomous orchestrator run loop with safe iteration](open_issues/Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)     | 22 |
| 20 | [#23](https://github.com/HabibX34/RobloxAI/issues/23) | Open | In progress | [Durable jobs, checkpoints, and restart recovery](open_issues/Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)                 | 23 |
| 21 | [#2](https://github.com/HabibX34/RobloxAI/issues/2) | Open | Planned | [Persistent conversation summarization with optional local model](open_issues/Step_21_issue-002_persistent-conversation-summarization-with-optional-local-model.md) | 0 |
| 22 | [#1](https://github.com/HabibX34/RobloxAI/issues/1) | Open | Planned | [Delete individual conversation messages safely](open_issues/Step_22_issue-001_delete-individual-conversation-messages-safely.md)                 | 0 |
| 23 | [#24](https://github.com/HabibX34/RobloxAI/issues/24) | Open | Planned | [Source-aware project retrieval and memory grounding](open_issues/Step_23_issue-024_source-aware-project-retrieval-and-memory-grounding.md)       | 0 |
| 24 | [#25](https://github.com/HabibX34/RobloxAI/issues/25) | Open | Planned | [Automated Roblox testing, playtest diagnostics, and repair loop](open_issues/Step_24_issue-025_automated-roblox-testing-playtest-diagnostics-and-repair-loop.md) | 0 |
| 25 | [#26](https://github.com/HabibX34/RobloxAI/issues/26) | Open | Planned | [Roblox Studio plugin UI and user decision controls](open_issues/Step_25_issue-026_roblox-studio-plugin-ui-and-user-decision-controls.md)         | 0 |
| 26 | [#27](https://github.com/HabibX34/RobloxAI/issues/27) | Open | Planned | [Observability, audit trail, cost/resource limits, and privacy](open_issues/Step_26_issue-027_observability-audit-trail-cost-resource-limits-and-privacy.md) | 0 |
| 27 | [#28](https://github.com/HabibX34/RobloxAI/issues/28) | Open | Planned | [Security, fault injection, concurrency, and recovery hardening](open_issues/Step_27_issue-028_security-fault-injection-concurrency-and-recovery-hardening.md) | 0 |
| 28 | [#29](https://github.com/HabibX34/RobloxAI/issues/29) | Open | Planned | [End-to-end acceptance suite and first integrated RobloxAI release](open_issues/Step_28_issue-029_end-to-end-acceptance-suite-and-first-integrated-robloxai-release.md) | 0 |

## Active work

- Step 18 has accepted offline Windows evidence for the connection-only v2 peer. Supervised native peer validation and general write dispatch remain open.
- Step 19 has accepted native read-only inspection, deterministic ModuleScript discovery and Ollama-planned reads. The integrated edit, test and repair loop remains open.
- Step 20 has accepted native read-only recovery after S3 through S4 with separate-process lineage, S2/S3 checkpoint, and saved-plan digest verification. Windows v0.7.2 passed 119 focused tests and 4,308 full-suite tests, with 20 skips. [Accepted recovery](STEP20/READ_CHECKPOINT_RECOVERY.md#windows-s3-recovery-readback-accepted)
- Step 20 v0.8.1 Windows regression passed 4,322 tests with 20 skips and 15 passing subtests. Native free-text review remained blocked on repeated planning questions and exhausted its job attempts. [Question review history](STEP20/OPERATOR_QUESTION_REVIEW.md)
- Step 20 v0.9 explicit module continuation is accepted on Windows. Regression passed 4,332 tests with 20 skips and 18 passing subtests. A live blocked-question job completed S1/S2 with fresh pairing and one cumulative model call; separate-process choice/answer readback verified all five comparisons. Broader approval recovery and write reconciliation remain open. [Native acceptance](STEP20/EXPLICIT_MODULE_REVIEW.md#native-explicit-module-continuation-and-readback-accepted)

- Step 20 v0.10 durable operator stop is accepted on Windows: 4,344 full-suite passes, 20 skips and 23 passing subtests; native stop after S1, cancelled history readback, preserved S1-only evidence and restart refusal all verified. This does not claim instant transport abortion. Broader decision and write recovery remain open. [Native acceptance](STEP20/DURABLE_JOB_STOP.md#native-durable-stop-and-restart-refusal-accepted)

- Steps 19–20 v0.11 shared runtime is accepted in its bounded scope: opt-in cumulative reservations, owned lifecycle history and a job deadline including downtime. Linux verification passed 4,400 tests with 2 skips and 39 passing subtests. Windows regression is now accepted: 4,382 passed, 20 skipped and 39 passing subtests in 124.80s; native paired Studio recovery/readback is now accepted with current-run actions 2, cumulative actions 3, zero model calls and all five comparisons True. [Accepted evidence](STEP20/SHARED_JOB_RUNTIME.md#native-shared-runtime-recovery-and-readback-accepted)

- Steps 19–20 v0.12 dependency scheduler/durable step state is accepted in its bounded read-only scope: Windows regression 4,427 passed, 20 skipped and 53 passing subtests; native old S1 verified/S2 pending, fresh resumed S1/S2 verified, current actions 2/cumulative actions 3, zero model calls and all ten readback comparisons True. [Acceptance record](STEP20/DEPENDENCY_SCHEDULER.md#windows-regression-and-native-scheduled-recovery-accepted)

- Steps 19–20 v0.13 operation-adapter/report-review milestone is accepted in its bounded read-only scope. It reuses ApprovalService, persists pending/decided provenance and reissues review after fresh reads. Linux regression passed 4,477 tests with 2 skips and 66 passing subtests; Windows regression is accepted: 4,459 passed, 20 skipped and 66 passing subtests (133.53s). Native interrupted-review/reissue/readback is accepted: fresh request lineage, all S1/S2/S3 verified, current actions 2/cumulative actions 4, zero model calls and twelve True comparisons. [Guide and commands](STEP20/OPERATION_REVIEW.md)

- Steps 19–20 v0.14 interruptible read/model wait candidate is delivered as 11 files. Frozen Bridge pins are preserved; cancellation withdraws read tickets and stops the local model worker without claiming remote quiescence. Linux regression: 4,499 passed, 2 skipped, 84 passing subtests. Local Windows regression is accepted: 4,481 passed, 20 skipped, 84 passing subtests (149.17s). Native compatibility is accepted: S1/S2 complete, current/cumulative actions 2, zero model calls and four True comparisons. GitHub source sync is verified at `f0308a39933bf1451a4aad3f5bb95718a93060e3`. [Implementation and commands](STEP20/INTERRUPTIBLE_TRANSPORTS.md)

- Steps 19–20 v0.15 review-dependent inspection/recovery candidate is delivered as 11 files. A fresh report review gates a further scoped read; pending/approved decisions and S4 crash boundaries require fresh evidence/review on recovery. Linux regression: 4,525 passed, 2 skipped, 112 passing subtests. Local Windows regression is accepted: 4,507 passed, 20 skipped and 112 passing subtests (162.27s). Native approved-review recovery is accepted: fresh review before S4, current actions 3/cumulative actions 5, zero model calls and fourteen True comparisons. v0.15 source sync remains pending. [Implementation and commands](STEP20/MIDRUN_REVIEW.md)
