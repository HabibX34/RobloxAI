# Steps 19–20: shared durable job runtime v0.11

Prepared 8 November 2026 (Asia/Riyadh) against GitHub `ae00b5f269c2aa13f8dcc9d3b2321cacc8d7f8f1`, with accepted Durable Operator Stop v0.10 source. This is a **candidate delivered as a source ZIP**. Assistant source code was not pushed. Windows regression is accepted on developer-reported results; native paired Studio recovery acceptance remains pending.

This delivers the cumulative resource and lifecycle foundation within [Batch 2 of the completion plan](../STEPS18_20_COMPLETION_PLAN.md). It does not complete the general scheduler, recovered authorization grants, uncertain-write reconciliation or Steps 18–20.

## Behavior

Add `--cumulative-job-budget` to a new durable inspection job. Use the same flag and original limits for resume/restart/question review.

- Actions, model calls, output reservations, prompt/system character counts and explicit per-step retry counts are recorded across attempts.
- Initial model reservations commit before provider construction, even before a valid plan/run exists. Failure, interruption or provider uncertainty does not refund them.
- A single persisted UTC wall deadline includes initial pairing, operator pauses and downtime between attempts. It does not reset on recovery.
- Existing per-attempt limits still apply. Read revalidation consumes real additional actions. A saved read does not become free authority to skip fresh inspection.
- `actions_reserved` in the normal run result remains the current attempt's accounting. `job_runtime.actions_reserved` reports the cumulative total.
- `--job-input-chars` defaults to 262144 and bounds prompt plus system Unicode characters across model requests. This is **not measured token usage**. Supplying a nondefault input limit without the runtime flag is refused.
- CLI model-call cap is the smaller of 64 and the number of complete per-call output allocations fitting the selected output budget. Other limits derive from current autonomy settings. A separate hard history cap is 2048 events.
- Saved limits participate in the intent fingerprint. Changed limits, omitted opt-in on recovery and attempts to retrofit the feature onto old attempts are refused.
- Durable stop still fences future supported progress. It does not prove immediate termination of an in-flight transport. `quiescence_confirmed` and `can_authorize_execution` stay false.
- Existing question answers and explicit module-choice records retain their own provenance and fresh-observation checks. Runtime metadata cannot approve tools.

Without the new flag, accepted inspection commands keep their existing behavior.

## Source and storage

| Files | Role |
| --- | --- |
| `app/services/job_runtime.py` | Provider-independent limits, storage protocol and owned runtime adapter |
| `app/storage/inspection_runtime_store.py` | Inspection database adapter with atomic reservations and source-free chained lifecycle events |
| Existing inspection controller, budget, owner and read executor | Bind runtime, preserve reservation high-water marks and enforce limits around dispatch/results |
| Existing checkpoint store and both CLIs | Schema migration, cumulative readback, explicit opt-in and limit binding |
| `tests/test_job_runtime.py`, `test_job_runtime_http.py`, `test_job_runtime_cli.py` | Resource/storage/crash tests, real Python HTTP peers and two real CLI recovery processes |

The ZIP contains **five new source/test files and seven replacements**. Copy all twelve after the package checker passes. It also includes the complete review patch, installation instructions, baseline/payload digests and local validation evidence.

Schema **11** appends private `inspection_runtime_events` linked to existing jobs/attempts. Model prompt/source bodies are not stored in these events. Current ownership, cancellation and reservations are checked in serialized SQLite transactions. Unknown runtime paths do not create a database.

Versions 1–10 remain readable. Empty schema 11 can downgrade transactionally; used runtime history blocks downgrade rather than losing reservations. Stop requests on schema 11 preserve the newer schema instead of forcing a downgrade.

The event digest chain detects inconsistent history; it is not independent attestation or protection from a machine owner replacing an entire database. Last persisted phase and attempt status are historical records, not live process-liveness proof. Expired jobs are not extended or silently recreated.

## Local verification

- Linux / Python 3.12 / pytest 9.2: **4,400 passed, 2 skipped, 39 passing subtests in 96.82s**.
- Focused runtime/inspection/orchestrator regression: **238 passed, 39 passing subtests in 17.92s**.
- Warning-strict unittest: **74 passed in 7.767s**, including the existing stop/module/question suites.
- All 38 added tests are included in the final full run. Package reconstruction and compatibility are verified separately in its evidence file.
- Windows regression: **accepted**, as recorded below. Native paired Studio recovery: **pending developer run**.

Tests include abrupt child-process exit after reservation, simultaneous reservation contention, stale owners, budget exhaustion, initial planning failure/interruption, stop during a model call, late read expiry, migration rollback, lossy-downgrade refusal, explicit-module decision provenance and fresh-read recovery.

The real two-CLI synthetic test interrupts after saved S1, starts a fresh paired Python peer for resume, executes S1/S2 and verifies cumulative **3** actions versus current-run **2**, zero model calls and retained lineage. These are synthetic Python peer observations; no Studio or Luau execution was performed here.

One preliminary full run encountered a missing local protocol JSON fixture after the repository docs reorganization. Its current GitHub bytes were verified and mirrored at the new path; no protocol source/test behavior was changed by this package. The final full run includes the finished source and tests.

## Windows regression accepted — 8 November 2026

On 8 November 2026 (Asia/Riyadh), the developer reported **74 warning-strict unittest tests passed in 8.040s**; the three new runtime suites passed **38 tests and 16 subtests in 4.12s**; the full Windows suite passed **4,382 tests, with 20 skips and 39 passing subtests, in 124.80s**. The Windows and final Linux runs each account for 4,402 ordinary test cases. This accepts the Windows regression gate only. Native paired Studio interruption/resume and cumulative readback remain pending.

No new source changes were needed for these passing results. No test rerun is required solely for this documentation update. The existing native protocol instructions below are the next acceptance check.

## Windows tests

From `server`, after installing all twelve files:

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_job_runtime tests.test_job_runtime_http tests.test_job_runtime_cli tests.test_inspection_job_control tests.test_inspection_module_review tests.test_inspection_question_review
rpy -m pytest -q tests/test_job_runtime.py tests/test_job_runtime_http.py tests/test_job_runtime_cli.py tests/test_inspection_job_control.py tests/test_inspection_module_review.py tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_orchestrator.py
rpy -m pytest -q
```

## Native read-only recovery smoke

Use the existing read-only Bridge and a fixture ModuleScript under ServerScriptService. This exercise performs hierarchy/script reads and writes only private local checkpoint metadata. Keep pairing credentials and source private.

Start from `server`. These assignments are self-contained; PowerShell variables do not survive a terminal/device restart:

```powershell
$runtimeFolder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $runtimeFolder | Out-Null
$runtimeDb = Join-Path $runtimeFolder ("runtime-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
$runtimeArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $runtimeDb, "--cumulative-job-budget")

rpy .\try_grounded_inspection_run.py @runtimeArgs --durable-job --pause-after-s1
```

Pair the read-only Bridge, press Enter to start, then press **Ctrl+C at the S1 checkpoint prompt**. Finish the following within the configured job deadline (normally 900 seconds including setup and pauses):

```powershell
$runtimeJobId = Read-Host "Paste the NEW interrupted Inspection job ID"
rpy .\try_grounded_inspection_run.py @runtimeArgs --resume-job "$runtimeJobId"
```

Pair again with the newly printed local credential. Expected completion: S1/S2; current-run actions 2; cumulative job actions 3; model calls 0.

Read back the actual latest run ID from job history:

```powershell
$runtimeJob = rpy .\try_read_only_executor.py --checkpoint-db "$runtimeDb" --show-job "$runtimeJobId" | ConvertFrom-Json
$runtimeJob.attempts | Format-Table ordinal, status, run_id, run_status
$runtimeJob.runtime | ConvertTo-Json -Depth 5
$runtimeRun = rpy .\try_read_only_executor.py --checkpoint-db "$runtimeDb" --show-run ($runtimeJob.attempts[-1].run_id) | ConvertFrom-Json

$runtimeJob.runtime.actions_reserved -eq 3
$runtimeJob.runtime.model_calls -eq 0
$runtimeJob.runtime.phase -eq "completed"
$runtimeRun.actions_reserved -eq 2
$runtimeRun.discovery_checkpoint.refreshed_from_run_id -eq $runtimeJob.attempts[0].run_id
```

Expect interrupted then completed attempts and five True comparisons. Retain the actual database path. Do not paste a job ID into `--show-run`; job and run IDs remain different identifiers. If the job expires, record that outcome rather than changing limits or deleting history to force recovery.

## Remaining work

General scheduling across operation types, broader mid-run decision handling, recovered approval revalidation/reissue, exact provider token measurement, active transport cancellation and uncertain-write reconciliation remain on the [stage plan](../STEPS18_20_COMPLETION_PLAN.md). Native v2 connection acceptance remains a separate Step 18 gate. No new write, shell or Lua execution capability is introduced.
