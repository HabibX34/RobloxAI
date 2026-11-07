# Steps 19–20: shared durable job runtime v0.11

Prepared 8 November 2026 (Asia/Riyadh) against GitHub `ae00b5f269c2aa13f8dcc9d3b2321cacc8d7f8f1`, with accepted Durable Operator Stop v0.10 source. This milestone was delivered as a source ZIP. The developer has now supplied passing Windows regression and native paired Studio recovery/readback evidence; **v0.11 is accepted in that bounded scope**. Assistant source code was not pushed. The synced repository source is pinned in the native acceptance record below.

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
- Windows regression and native deterministic read-only recovery/readback: **accepted**, as recorded below.

Tests include abrupt child-process exit after reservation, simultaneous reservation contention, stale owners, budget exhaustion, initial planning failure/interruption, stop during a model call, late read expiry, migration rollback, lossy-downgrade refusal, explicit-module decision provenance and fresh-read recovery.

The real two-CLI synthetic test interrupts after saved S1, starts a fresh paired Python peer for resume, executes S1/S2 and verifies cumulative **3** actions versus current-run **2**, zero model calls and retained lineage. These are synthetic Python peer observations; no Studio or Luau execution was performed here.

One preliminary full run encountered a missing local protocol JSON fixture after the repository docs reorganization. Its current GitHub bytes were verified and mirrored at the new path; no protocol source/test behavior was changed by this package. The final full run includes the finished source and tests.

## Windows regression accepted — 8 November 2026

On 8 November 2026 (Asia/Riyadh), the developer reported **74 warning-strict unittest tests passed in 8.040s**; the three new runtime suites passed **38 tests and 16 subtests in 4.12s**; the full Windows suite passed **4,382 tests, with 20 skips and 39 passing subtests, in 124.80s**. The Windows and final Linux runs each account for 4,402 ordinary test cases. This originally accepted the Windows regression gate. Native paired Studio interruption/resume and cumulative readback are now accepted separately below.

No new source changes were needed for these passing results. No test rerun is required solely for this documentation update. The native recovery result is recorded below; its commands remain available for future validation.

## Native shared-runtime recovery and readback accepted

Recorded 8 November 2026 (Asia/Riyadh) from the developer's Windows console evidence. The developer reported GitHub up to date. All twelve delivered source/test file Git blobs were verified against [`45bf666`](https://github.com/HabibX34/RobloxAI/commit/45bf6662d4621421e581e6c0de4393a74744373b). This pins reviewed repository bytes; it is not independent process or Studio identity attestation.

| Record | Developer-reported value |
| --- | --- |
| Job | `13973e2a-0728-4ced-a9e4-8779ce4b80b7` |
| First attempt | `1aca76e0-d52f-4bfa-affe-d005a3acc0c1` |
| First run | `b9e64da9-0f70-4258-9b6c-0b22f5828458` — unfinished; attempt interrupted after saved S1 |
| Resumed attempt | `b435a897-b31c-46ab-ae04-25d1dd399986` |
| Resumed run | `21611640-81bf-4cae-b297-23191b882d1b` — completed S1/S2 |
| Current run actions | 2 |
| Cumulative job actions | 3 |
| Model calls / output reserved / input characters reserved | 0 / 0 / 0 |
| Runtime phase / sequence | completed / 9 |
| Fixed job wall budget | 900 seconds; deadline includes downtime |
| Remaining seconds at completion response | 849.5553479194641 |
| Persisted state digest | `4385e09fc244b35a320e6491b6e37c97daecdc78fa67bf5104192a22f48bdf55` |

The first process ran `--discover-module --cumulative-job-budget --durable-job --pause-after-s1`, paired the read-only Bridge and was interrupted with Ctrl+C at the saved S1 prompt. A new attempt used `--resume-job` with the original arguments and fresh pairing. It completed fresh S1 hierarchy inspection and S2 script read, reporting no questions or read/draft/planning failure.

Separate CLI processes reopened job history and the actual resumed run. They verified interrupted → completed attempts and **all five comparisons returned True**:

1. Cumulative actions equal 3.
2. Cumulative model calls equal 0.
3. Persisted runtime phase equals completed.
4. Current-run actions equal 2.
5. The refreshed discovery checkpoint references the first run ID.

**v0.11 bounded runtime acceptance is complete:** prior Windows regression plus this native deterministic read-only interruption/resume and durable readback. No source change or repeated regression is required for this acceptance record.

The receipt retains `can_authorize_execution: false` and `quiescence_confirmed: false`. This smoke exercised no model calls or writes; model reservations/crash boundaries are covered by the separately recorded automated tests. It does not accept general scheduling, recovered approval grants, uncertain-write recovery, independent Studio identity or the separate Step 18 v2 connection-peer gate.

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
