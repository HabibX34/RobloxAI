# Steps 19–20: trusted operation adapters and durable report review v0.13

Prepared 8 November 2026 (Asia/Riyadh) against GitHub `03c09fa6f9a75bf325f625d731b81af412d27370`, following accepted [v0.12 scheduling](DEPENDENCY_SCHEDULER.md#windows-regression-and-native-scheduled-recovery-accepted). All **335** relevant baseline source blobs were verified against the GitHub tree.

**v0.13 Windows regression and native interrupted-review/reissue/readback are accepted from developer-supplied results in the documented bounded read/report-review scope.** The source ZIP was installed and synced by the developer; assistant source was not pushed. This advances the operation-adapter and decision-provenance work in [Batch 2](../STEPS18_20_COMPLETION_PLAN.md). It does not complete general action authorization or the autonomous edit/test/repair loop.

## Concrete workflow

Add `--review-inspection` to a NEW deterministic discovery job using `--discover-module --cumulative-job-budget --durable-step-state`.

1. **S1 inspect:** use the existing trusted hierarchy read.
2. **S2 inspect:** read an observed ModuleScript through the same trusted executor.
3. **S3 review:** present the observed targets, receipt digests and exact current review phrases to the operator. Save the explicit report decision through the existing `ApprovalService`.

The report review accepts/rejects observed read metadata. It is not a code-correctness test, action-level authorization or permission to modify Studio. No private script body is printed by the review adapter or copied into its durable records.

The new application-owned adapter registry has concrete read and report-review implementations. Models cannot register handlers or submit approval decisions. Unsupported edit, test, design or arbitrary operation handlers remain refused. Review is deliberately terminal in this fixed three-step preset; it is not a shortcut for satisfying write prerequisites.

The ordinary workflow and flags keep their accepted behavior when `--review-inspection` is absent. The new option is included in the job intent fingerprint and cannot silently be added/removed on recovery. An explicitly requested report review still asks the operator in either approval setting.

## Review and recovery semantics

- A pending request commits **before** the trusted console callback. It binds the current run/proposal/step, plan fingerprint, policy fingerprint and a digest of the actual read evidence.
- The subject digest covers both current read manifests and normalized receipt evidence, including the observed hierarchy/script fingerprint. It is not based on a model's claim of completion.
- The UI displays actual observed operation targets and receipt digests alongside the current approval request. Only its exact local APPROVE or REJECT phrase is accepted.
- Original runtime deadline and durable cancellation checks apply before and after the human wait. Wrong/expired confirmation, changed evidence or a stop cannot become a saved approval.
- Approved decision provenance and the verified review event commit in **one SQLite transaction**. An interrupted transaction leaves the pending request and running step, not a partial approval.
- Rejection is retained as a historical decision and stops the run without verifying S3. Invalid confirmation blocks the attempt; it is not automatically retried.
- Recovery refreshes the read evidence and **creates a new review request**. Its `supersedes_request_id` references the prior request. The prior pending or decided record remains historical.
- No approval is loaded into a new process's approval registry. A new operator decision is required, including when the previous process may have committed an approval but not finalized its run.
- Saved S2 content/evidence drift on checkpoint resume blocks continuation before a new review is issued. Changed intent/configuration remains refused by the existing owner checks.
- Fresh restart also preserves prior request lineage while repeating the reads/review; checkpoint resume additionally verifies the original saved read evidence.
- ApprovalService remains the decision implementation. ActionAuthorizationService and the Step 18 write boundary remain separate.

There are **two Studio actions per attempt**, not three. Review completion is a distinct `OperationCompletion`; it never fabricates an extra read. The main output lists S1/S2/S3 and `reviewed_steps: ["S3"]`. Historical read-step rows remain S1/S2; the schedule additionally verifies S3.

## Storage and delivered files

Schema **13** adds `inspection_operation_reviews`. It retains source-free request/decision JSON, digest bindings and reissue lineage. History CLI `--show-job` and `--show-run` expose `operation_reviews` with:

- `status`: pending, approved or rejected, representing recorded history.
- `request`: request identity, plan/subject/policy bindings, times and prior request ID.
- `decision`: typed ApprovalService provenance when a decision committed.
- `manifest_fingerprint`: accepted review evidence digest where applicable.
- `can_authorize_execution: false`.
- `requires_fresh_review_on_resume: true`.

Readback is not current approval, process liveness or independent Studio identity. `quiescence_confirmed` remains false; a blocking console/transport operation is not claimed to be forcibly aborted. The original wall deadline includes pairing, pauses and downtime.

Versions 1–12 remain readable. Empty schema 13 can downgrade transactionally; used pending/decision history refuses downgrade rather than losing a human decision or outstanding request.

Install **all 12 files together: 5 new and 7 replacements**.

| New file | Responsibility |
| --- | --- |
| `app/services/operation_adapters.py` | Concrete registry, trusted read delegation, explicit report-review adapter and distinct operation completion |
| `app/storage/inspection_operation_review_store.py` | Pending/decided provenance, context/lineage, atomic verification and schema migration |
| `tests/test_operation_adapters.py` | Adapter isolation, confirmation lifecycle, intent compatibility and migrations |
| `tests/test_operation_review_http.py` | Real Python HTTP reads, review decisions, interruption/reissue, drift/stop/expiry and atomic rollback |
| `tests/test_operation_review_cli.py` | Real CLI processes, fresh pairing and recovery after EOF or crash inside decision commit |

Replacements integrate the grounded controller, intent helper, trusted read executor, checkpoint/schedule stores and both CLIs. The ZIP includes a read-only compatibility checker, complete review patch, digest manifest, installation guide and this native procedure.

## Local verification

- Final Linux / Python 3.12 / real pytest 9.2: **4,477 passed, 2 skipped, 66 passing subtests in 112.28s**.
- Focused operation/scheduler/runtime/inspection/orchestrator regression: **315 passed, 66 passing subtests in 32.28s**.
- Warning-strict unittest: **151 passed in 19.080s**.
- All **32 added tests** are included in the final full run.
- Windows regression of v0.13: **accepted from developer-supplied results below**. Native Studio interrupted-review/reissue/readback: **accepted from developer-supplied evidence below**.

Real Python HTTP/CLI tests cover approval, rejection, malformed confirmation, expiry, cancellation, changed evidence, failed read, changed saved source on resume, old-decision replay refusal, both approval settings, pending-history readback and migration protections. A child process exits abruptly inside the decision/verified-event transaction; the next owned attempt recovers the SQLite journal, refreshes reads and asks for a new decision. No native Studio, Luau execution or production write was performed here.

## Windows regression accepted — 8 November 2026

The developer reported GitHub up to date and supplied these Windows results:

| Check | Result | Duration |
| --- | --- | --- |
| Warning-strict unittest: operation adapters, review HTTP and review CLI | 32 tests passed | 6.889s |
| Focused pytest: the same three test modules | 32 passed, 13 passing subtests | 7.30s |
| Full pytest | 4,459 passed, 20 skipped, 66 passing subtests | 133.53s |

All twelve delivered v0.13 source/test files match GitHub commit `e965e8e3e5be913e6502237e24913072c368610c` by Git blob SHA. This verifies synced source bytes; test execution evidence is developer-reported. The Windows and local Linux full runs each account for 4,479 ordinary test cases.

**Native v0.13 interrupted review, fresh request reissue and separate-process readback are now accepted**, with two reads in each attempt, four cumulative actions, zero model calls and twelve True comparisons. See the native acceptance record below. Earlier v0.12 evidence remains accepted separately. No source fix or automated test rerun is requested for this documentation update. Steps 18–20 remain open.

## Windows tests

After checking compatibility and copying all twelve files, from `server`:

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_operation_adapters tests.test_operation_review_http tests.test_operation_review_cli
rpy -m pytest -q tests/test_operation_adapters.py tests/test_operation_review_http.py tests/test_operation_review_cli.py tests/test_dependency_scheduler.py tests/test_inspection_schedule_store.py tests/test_dependency_scheduler_http.py tests/test_job_runtime.py tests/test_job_runtime_http.py tests/test_job_runtime_cli.py tests/test_inspection_job_control.py tests/test_inspection_module_review.py tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_orchestrator.py
rpy -m pytest -q
```

## Native interrupted review and readback accepted — 8 November 2026

Native interrupted-review/reissue and separate-process readback are accepted from developer-supplied evidence: interrupted → completed attempts, refreshed S1/S2 reads, newly issued S3 request linked to the prior pending request, explicit approval of the new request, current actions 2/cumulative actions 4, zero model calls, schedule sequence 6, all three resumed steps verified and all twelve comparisons True.

| Evidence | Recorded value |
| --- | --- |
| Job ID | `1d4f2457-2c34-4876-a8fe-0b7193886e56` |
| Interrupted attempt | `c4597d01-4f1f-41fb-bc01-8ae8fa330c0e` |
| Original run (unfinished) | `2a665653-a74b-4c06-a766-78cc3736fb9f` |
| Completed attempt | `54787ef1-78c4-4d6a-9f35-7f83b28779be` |
| Completed run | `78e00e14-3eb9-4bc4-a2aa-66a87af8067c` |
| Completed steps / reviewed steps | S1, S2, S3 / S3 |
| Current / cumulative Studio read actions | 2 / 4 |
| Model calls / reserved output tokens | 0 / 0 |
| Runtime phase / sequence | completed / 10 |
| Resumed schedule sequence | 6 |
| Readback assertions | 12 True |

The first process was interrupted at the report-review prompt. Separate CLI readback preserved the old pending review, confirmed the new approved review has a different request ID and references its predecessor, and confirmed `can_authorize_execution: false`. Refreshed discovery points to the original run; the saved S2 checkpoint digest matches. All resumed schedule entries are verified. The runtime retains `quiescence_confirmed: false`; no instantaneous transport-abort claim is made.

This accepts v0.13 in its bounded read/report-review scope alongside the Windows regression above. It does not establish independent Studio identity, authorize Studio writes, restore old grants, or complete generic mid-run decisions and the test/repair loop. Steps 18–20 remain open. No additional rerun is requested for this evidence-only documentation update. The commands below remain as a reproducible validation procedure.

## Native interrupted review and reissue check

Use the existing read-only Bridge and an observed ModuleScript under ServerScriptService. Start a **new** job with the new flags; keep credentials and script contents local.

From `server`, initialize the complete argument list:

```powershell
$reviewFolder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $reviewFolder | Out-Null
$reviewDb = Join-Path $reviewFolder ("report-review-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
$reviewArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $reviewDb, "--cumulative-job-budget", "--durable-step-state", "--review-inspection")

rpy .\try_grounded_inspection_run.py @reviewArgs --durable-job
```

Pair the read-only Bridge and press Enter to start. After S1/S2 reads, the console shows **OBSERVED READ REPORT REVIEW**, the observed targets/digests and two exact decision phrases. **At this FIRST review prompt, press Ctrl+C instead of approving.** This leaves a durable pending review.

Resume within the original configured deadline (normally 900 seconds including setup and both attempts):

```powershell
$reviewJobId = Read-Host "Paste the NEW interrupted Inspection job ID"
rpy .\try_grounded_inspection_run.py @reviewArgs --resume-job "$reviewJobId"
```

Pair again with the fresh local credential. Both reads execute again. Review the displayed metadata, then paste the **new exact APPROVE phrase printed by this attempt**. Do not reuse the earlier request phrase.

Expected: completed S1/S2/S3, reviewed step S3, current-run actions **2**, cumulative job actions **4**, zero model calls. The extra cumulative action compared with v0.12's smoke is expected: the first attempt completed both reads before review interruption.

Read back the actual two run IDs:

```powershell
$reviewJob = rpy .\try_read_only_executor.py --checkpoint-db "$reviewDb" --show-job "$reviewJobId" | ConvertFrom-Json
$oldReviewRun = rpy .\try_read_only_executor.py --checkpoint-db "$reviewDb" --show-run ($reviewJob.attempts[0].run_id) | ConvertFrom-Json
$newReviewRun = rpy .\try_read_only_executor.py --checkpoint-db "$reviewDb" --show-run ($reviewJob.attempts[-1].run_id) | ConvertFrom-Json
$oldReview = $oldReviewRun.operation_reviews[0]
$newReview = $newReviewRun.operation_reviews[0]
$reviewJob.attempts | Format-Table ordinal, status, run_id, run_status
$oldReviewRun.schedule.steps | Format-Table id, kind, state, started
$newReviewRun.schedule.steps | Format-Table id, kind, state, started

$oldReview.status -eq "pending"
$newReview.status -eq "approved"
$newReview.request.request_id -ne $oldReview.request.request_id
$newReview.request.supersedes_request_id -eq $oldReview.request.request_id
$newReview.can_authorize_execution -eq $false
$newReviewRun.actions_reserved -eq 2
$reviewJob.runtime.actions_reserved -eq 4
$reviewJob.runtime.model_calls -eq 0
$newReviewRun.schedule.sequence -eq 6
@($newReviewRun.schedule.steps | Where-Object { $_.state -ne "verified" }).Count -eq 0
$newReviewRun.discovery_checkpoint.refreshed_from_run_id -eq $oldReviewRun.run_id
$newReviewRun.s2_checkpoint_sha256 -eq $oldReviewRun.s2_checkpoint_sha256
```

Expect interrupted → completed attempts; original S1/S2 verified and S3 running; resumed S1/S2/S3 verified; old review pending/new review approved; and **twelve True comparisons**. Preserve the database path. On a refusal, expiry or changed source, retain the evidence rather than changing limits or deleting history.

## Remaining work

The terminal report-review adapter is a bounded decision-provenance milestone. General mid-run question resolution, design/edit/test adapters, recovered action authorization, test/diagnose/replan integration, active transport cancellation and uncertain-write reconciliation remain on the [full stage plan](../STEPS18_20_COMPLETION_PLAN.md). Step 18's separate native v2/write gates remain prerequisites for Studio mutation.
