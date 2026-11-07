# Steps 19–20: dependency scheduler and durable step state v0.12

Prepared 8 November 2026 (Asia/Riyadh) against GitHub `9f4b1f0e365ef03fa0fb7efd8d801ad072f7996f`, following accepted [v0.11 shared runtime](SHARED_JOB_RUNTIME.md#native-shared-runtime-recovery-and-readback-accepted). All 330 baseline Python/Lua/PowerShell/TOML source blobs were verified against that GitHub tree before development.

**v0.12 is accepted in its bounded read-only scope**, based on the Windows regression and native recovery/readback recorded below. It was delivered as a source ZIP; assistant source code was not pushed. This advances [Batch 2](../STEPS18_20_COMPLETION_PLAN.md); broader operation adapters, decision/approval recovery and write reconciliation remain open.

## What changed

The controller can now use a provider-independent serial dependency scheduler and persist the step lifecycle around the existing trusted read executor. Add **`--durable-step-state` together with `--cumulative-job-budget`** to a NEW durable job.

| State or event | Meaning |
| --- | --- |
| pending | No step start has been committed |
| running; started=true | The step has begun, possibly still preparing a draft; this is not proof of HTTP delivery |
| verified | The trusted executor produced matching current completion evidence, and the existing checkpoint plus verified event committed atomically |
| blocked / failed / cancelled / budget_exhausted | The run stopped at this step; an unstarted step retains started=false |
| stale in the in-memory scheduler | A previously verified evidence fingerprint no longer matches; further selection is refused |

A started step cannot release dependents. Only verified evidence can do so. The generic graph supports the planner's bounded ordered DAG, including branch/join dependencies, but the **live inspection adapter supports inspect only**. It blocks an implement/test/design/review step rather than skipping it or inventing a handler. Scheduling never approves or dispatches an operation itself.

The scheduler uses an explicit trusted current-evidence callback. Caller-supplied booleans and model statements are not verification. Actual reads retain existing policy, scope, receipt, class, budget, stop and fingerprint checks.

## Durable records and recovery

Schema **12** adds `inspection_schedules` and `inspection_schedule_events`. The definition contains only a schema number, exact registered-plan fingerprint, step IDs/kinds and dependencies. Events bind the run, step, state, sequence, time, previous event digest and verified manifest fingerprint where applicable. Goals, generated descriptions and script source are not copied into this metadata.

- Step start commits before preparation/dispatch. Duplicate, unsupported, dependency-incomplete and stale-owner starts are refused.
- The verified event commits in the **same SQLite transaction** as the existing step receipt and any discovery/read checkpoint. Failure or process exit inside that transaction preserves neither half.
- A crash can leave a durable running state. It is not promoted to verified. Existing owner/attempt and conservative recovery checks continue to apply.
- A resumed attempt registers a **fresh** schedule. It re-inspects saved read dependencies and records new evidence. Historical verified rows never become current execution grants.
- Unresolved questions block step starts. Typed module review retains its original question/answer/choice provenance and uses fresh observations.
- Current runtime ownership, committed stop and original cumulative deadline are checked before supported step work/checkpoint commits.
- Completion of a scheduled run requires every scheduled step to have matching verified checkpoints and completion receipts.
- History readback exposes `schedule.historical_only: true`, `can_authorize_execution: false` and `requires_fresh_verification_on_resume: true`. Readback is not process-liveness proof or independent Studio identity.
- Schedules are bounded to 30 steps and 128 lifecycle events per run. The controller remains serial; parallel execution is not introduced.
- Versions 1–11 remain readable. Empty schema 12 can downgrade transactionally; used schedule history refuses downgrade rather than discarding it.

The event chain checks consistency; it does not independently attest a machine or prevent its owner replacing the entire private database. Existing commands retain their defaults when the new flag is absent. The opt-in participates in the intent fingerprint, so it cannot silently be added/removed while recovering an older job.

## Delivered files

All **12 files** must be installed together: **5 new, 7 replacements**.

| File group | Responsibility |
| --- | --- |
| `app/services/dependency_scheduler.py` | Generic bounded readiness, deterministic selection, current-evidence checks and no execution capability |
| `app/storage/inspection_schedule_store.py` | Schema 12, owned step starts, event integrity, atomic verification and source-free readback |
| Existing grounded controller / read executor / intent helper | Opt-in binding and scheduler integration around existing trusted work |
| Existing checkpoint store and both CLIs | Migration, atomic checkpoint hooks, history display and explicit argument validation |
| Three new scheduler/storage/HTTP test files | Graph, fault, storage, real Python HTTP peers and real CLI recovery |
| Existing `tests/test_job_runtime_cli.py` | Reusable scenario hook; the accepted v0.11 case still runs unchanged by default |

The ZIP also includes the full review patch, baseline/payload digest manifest, read-only compatibility checker, installation instructions and native procedure. The checker does not install code, access private databases or connect to Studio.

## Local verification

- Linux / Python 3.12 / real pytest 9.2: **4,445 passed, 2 skipped, 53 passing subtests in 108.35s**.
- Focused scheduler/runtime/inspection/orchestrator regression: **283 passed, 53 passing subtests in 21.94s**.
- Warning-strict unittest: **119 passed in 11.589s**.
- All **45 added tests** are included in the final full suite.
- No native Studio or Luau execution was performed by the assistant. Developer-reported Windows/native acceptance is now recorded below.

Tests exercise branch/join readiness, missing/boolean/stale evidence, unsupported operation kinds, question blocking, duplicate starts, current owner fencing, cancellation before dispatch, cumulative exhaustion, late read expiry, typed module review, event/checkpoint tampering, migrations and downgrade refusal. A real child process exits abruptly **inside the receipt/verified-event transaction**; recovery retains only the earlier running state and no verified receipt. Real CLI processes interrupt and resume with fresh synthetic peers, verifying both independent schedule histories and cumulative budgets.

## Windows regression and native scheduled recovery accepted

Recorded 8 November 2026 (Asia/Riyadh) from developer-supplied Windows console evidence. The developer reported GitHub up to date; all twelve delivered source/test Git blobs match [`5b495e8`](https://github.com/HabibX34/RobloxAI/commit/5b495e8dedb5c5c77b6a1abb5d07e5620057e62e). This pins repository bytes, not independent process or Studio identity.

### Windows regression

| Command scope | Reported result |
| --- | --- |
| Warning-strict unittest: three new scheduler/storage/HTTP suites | 45 passed in 3.878s |
| Focused pytest: scheduler plus runtime suites | 83 passed, 30 passing subtests in 8.31s |
| Full pytest | **4,427 passed, 20 skipped, 53 passing subtests in 136.72s** |

Windows and final Linux runs each collected 4,447 ordinary cases. These are distinct command scopes; the Windows focused result is not the broader 283-test Linux command.

### Native scheduled recovery and separate-process readback

| Record | Developer-reported value |
| --- | --- |
| Job | `2ec39f54-3afc-449e-bb8e-1525b395c05f` |
| First attempt | `5ef24180-8469-42f8-83bc-c215e1a3464e` |
| First run | `17618362-104d-4b22-963b-0a09d63c63d8` — unfinished; attempt interrupted after saved S1 |
| Resumed attempt | `1bc8a653-559c-41bc-98a3-61740ce7f4fa` |
| Resumed run | `37b40096-cb6e-4fb8-bb62-f85e1040a505` — completed |
| Original schedule | S1 verified/started=true; S2 pending/started=false |
| Resumed schedule | S1 and S2 verified/started=true; event sequence 4 |
| Current-run / cumulative actions | **2 / 3** |
| Model calls / output reservation / input character reservation | **0 / 0 / 0** |
| Runtime phase / sequence | completed / 9 |
| Original wall budget / remaining at completion response | 900 seconds / 856.7122738361359 seconds |
| Runtime state digest | `a6fae0326581b7c7f63ae5c76d5767fb0d732d19341b29e49de5816d887b0282` |

The first process used `--discover-module --cumulative-job-budget --durable-step-state --durable-job --pause-after-s1`, fresh read-only Bridge pairing, and Ctrl+C at the saved S1 prompt. The second attempt used the same intent and limits with `--resume-job` and fresh pairing. It completed new S1/S2 reads with no planning/draft/read failure.

Separate CLI processes reopened both actual run IDs. Job history showed interrupted → completed attempts. **All ten comparisons returned True:** original S1 verified; original S2 pending; every resumed step verified; schedule sequence 4; schedule definition fingerprint matches the run; schedule cannot authorize execution; current actions 2; cumulative actions 3; model calls 0; and refreshed discovery references the first run.

**v0.12 bounded read-only milestone acceptance is complete.** No source fix or repeat regression is needed for this acceptance record. It accepts the tested scheduler/checkpoint integration and native recovery/readback, not broader operation-specific execution, approval recovery or uncertain-write reconciliation. The native smoke used no model calls or writes. The separate Step 18 v2 peer/write gates remain open. The receipt retains `can_authorize_execution: false` and `quiescence_confirmed: false`.

## Windows validation commands

After running the package checker and copying all twelve files, from `server`:

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_dependency_scheduler tests.test_inspection_schedule_store tests.test_dependency_scheduler_http tests.test_job_runtime tests.test_job_runtime_http tests.test_job_runtime_cli tests.test_inspection_job_control tests.test_inspection_module_review tests.test_inspection_question_review
rpy -m pytest -q tests/test_dependency_scheduler.py tests/test_inspection_schedule_store.py tests/test_dependency_scheduler_http.py tests/test_job_runtime.py tests/test_job_runtime_http.py tests/test_job_runtime_cli.py tests/test_inspection_job_control.py tests/test_inspection_module_review.py tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_orchestrator.py
rpy -m pytest -q
```

## Native scheduled recovery check

Use the existing read-only Bridge with an observed fixture ModuleScript under ServerScriptService. This exercises Studio reads and private local checkpoint metadata. Keep pairing tokens and script contents local. Start a fresh job; do not change the flags of an existing job.

From `server` in one PowerShell:

```powershell
$scheduleFolder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $scheduleFolder | Out-Null
$scheduleDb = Join-Path $scheduleFolder ("scheduled-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
$scheduleArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $scheduleDb, "--cumulative-job-budget", "--durable-step-state")

rpy .\try_grounded_inspection_run.py @scheduleArgs --durable-job --pause-after-s1
```

Pair, start, then press **Ctrl+C at the saved S1 prompt**. Resume within the configured job deadline (normally 900 seconds, including pairing and pauses):

```powershell
$scheduleJobId = Read-Host "Paste the NEW interrupted Inspection job ID"
rpy .\try_grounded_inspection_run.py @scheduleArgs --resume-job "$scheduleJobId"
```

Pair with the newly printed local credential. Expect S1/S2 completed, 2 current-run actions, 3 cumulative actions and zero model calls.

Reopen both run histories by their actual run IDs:

```powershell
$scheduledJob = rpy .\try_read_only_executor.py --checkpoint-db "$scheduleDb" --show-job "$scheduleJobId" | ConvertFrom-Json
$originalRun = rpy .\try_read_only_executor.py --checkpoint-db "$scheduleDb" --show-run ($scheduledJob.attempts[0].run_id) | ConvertFrom-Json
$scheduledRun = rpy .\try_read_only_executor.py --checkpoint-db "$scheduleDb" --show-run ($scheduledJob.attempts[-1].run_id) | ConvertFrom-Json
$scheduledJob.attempts | Format-Table ordinal, status, run_id, run_status
$originalRun.schedule.steps | Format-Table id, kind, state, started
$scheduledRun.schedule.steps | Format-Table id, kind, state, started

$originalRun.schedule.steps[0].state -eq "verified"
$originalRun.schedule.steps[1].state -eq "pending"
@($scheduledRun.schedule.steps | Where-Object { $_.state -ne "verified" }).Count -eq 0
$scheduledRun.schedule.sequence -eq 4
$scheduledRun.schedule.definition.plan_fingerprint -eq $scheduledRun.plan_fingerprint
$scheduledRun.schedule.can_authorize_execution -eq $false
$scheduledRun.actions_reserved -eq 2
$scheduledJob.runtime.actions_reserved -eq 3
$scheduledJob.runtime.model_calls -eq 0
$scheduledRun.discovery_checkpoint.refreshed_from_run_id -eq $scheduledJob.attempts[0].run_id
```

Expect interrupted → completed; old S1 verified/S2 pending; new S1/S2 verified; and **ten True comparisons**. A running state is not verified work. Record any refusal/expiry rather than resetting history or adjusting limits to obtain a pass.

## Remaining stage work

This provides generic dependency selection and durable state around the current read adapter. It does not complete operation-specific design/edit/test/review execution, general mid-run decisions and approval revalidation, active transport abortion, test/diagnose/replan integration or uncertain-write reconciliation. Those remain on the [full plan](../STEPS18_20_COMPLETION_PLAN.md). Step 18's native v2 peer and reviewed write gates remain separate prerequisites for later write integration.
