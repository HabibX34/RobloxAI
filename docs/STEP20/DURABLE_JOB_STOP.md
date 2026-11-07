# Step 20 durable operator stop v0.10

[Documentation index](../README.md) · [Accepted explicit module review](EXPLICIT_MODULE_REVIEW.md) · [Step 20 issue](https://github.com/HabibX34/RobloxAI/issues/23)

## Scope

This candidate adds a durable negative operator decision: stop one inspection job and prevent its later revival. The history CLI accepts `--cancel-job JOB_ID` and records the request in the dedicated checkpoint database. The command does not wait for the running job's OS lock, so a second CLI process can request a stop while the first process is paused or working.

Grounded inspection runs with a durable attempt automatically bind the persisted stop check to their existing shared run budget. They observe it before and after bounded model/read operations. Once observed, cancellation stays latched. Pending question jobs can also be stopped; their old records remain historical and later answer/restart/resume attempts are refused.

## Semantics and limits

The command returns `cancel_requested: true`, `quiescence_confirmed: false`, and `can_authorize_execution: false`. This is a committed request, not proof that an in-flight transport was instantly aborted. A request already in flight may still return or reach its configured timeout. Late model/read replies cannot certify new dependent work after the stop is observed. Bounded timeouts remain in force.

Stop checks do not refund already-reserved model tokens or actions. Completion checkpoints and model/read policy reservations are fenced by the persisted decision. The receipt-to-checkpoint cancellation race is reported as cancelled rather than a generic storage failure.

The final run commit and stop request serialize through SQLite. A stop recorded first yields a cancelled terminal result. If the run already committed completion, the stop command refuses rather than claiming it cancelled completed work, including a crash before attempt finalization. Repeated stop requests return the original audit record.

An unknown job or missing database never creates a new checkpoint database. Context damage is refused. A committed stop cannot be revoked through this interface. It does not authorize tools, expand scope, add Studio writes, or provide independent Studio identity attestation.

This applies to the durable read-only inspection workflow. It does not claim immediate hard abort of a blocking model transport or the full Step 19 action/test loop, and it does not reconcile uncertain write delivery.

## Storage and compatibility

Schema 10 adds `inspection_job_cancellations` with the job ID, request time, fixed operator-CLI provenance, fixed operator-cancelled reason, and a context digest bound to the original intent. Existing schemas 1–9 remain readable. Empty schema-10 cancellation tables can be downgraded transactionally. Downgrade refuses to discard stop history.

`--show-job` reports a `cancellation` record only when a stop exists. It does not rewrite old completed/pending run evidence. Running processes must use the newly installed code before a stop command upgrades their database. Test with a fresh validation database after installation.

## Local evidence and pending acceptance

The local warning-strict unittest suite passed **36 tests**: 12 new job-control tests, ten explicit-module tests, and fourteen question-review tests. Coverage includes stop before planning, a late model response, a late read response, stop after S1 from a separate CLI process, cancellation between receipt and checkpoint, completion/stop ordering, immutable stop history, idempotency, independent jobs, prevented restart/resume/review, unknown-job non-mutation, migration/history preservation, rollback and downgrade refusal.

A real two-CLI subprocess simulation with a synthetic authenticated Studio peer saved S1, recorded a stop from the second process, continued from the first process's pause, and ended cancelled without dispatching S2. Separate-process run/job readback and restart refusal passed. The scenario used zero model calls. The existing explicit-module CLI simulation also passed.

Local tests used pip's vendored requests as a temporary dependency adapter. No test-framework shim was used. The adapter is excluded from the package. Full pytest is unavailable locally. Windows v0.10 regression is accepted from the developer's supplied output: 36 warning-strict unittest passes, 155 focused pytest passes with 23 passing subtests, and 4,344 full-suite passes with 20 skips and 23 passing subtests. Native two-PowerShell stop, separate-process cancelled readback, and stopped-job restart refusal are accepted in the evidence below. The accepted v0.9 Windows milestone remains unchanged.

## Install and regression

Install the seven-file v0.10 ZIP over accepted v0.9 using README_INSTALL.md and the compatibility checker. From server:

```powershell
rpy -W error::ResourceWarning -m unittest -v tests.test_inspection_job_control tests.test_inspection_module_review tests.test_inspection_question_review
rpy -m pytest -q tests/test_inspection_job_control.py tests/test_inspection_module_review.py tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py
rpy -m pytest -q
```

## Native two-PowerShell validation

This deterministic discovery test requires no Ollama calls. Use the same disposable Studio fixture and the paired read-only Bridge. Both PowerShell windows must run from the installed repository's server folder. Variables are local to each window, so copy the exact database path and job ID explicitly.

### PowerShell A

Create a fresh dedicated database path and print it before starting:

```powershell
$stopFolder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $stopFolder | Out-Null
$stopDb = Join-Path $stopFolder ("stop-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Write-Host "Copy this exact database path into PowerShell B:" $stopDb

$stopArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $stopDb)
rpy .\try_grounded_inspection_run.py @stopArgs --durable-job --pause-after-s1
```

Copy the new job ID. Pair the Bridge and press Enter. Wait until `S1 checkpoint saved` appears. Leave A at that prompt.

### PowerShell B

Enter the exact values printed by A:

```powershell
$stopDb = Read-Host "Paste the exact database path from PowerShell A"
$stopJobId = Read-Host "Paste the new Inspection job ID from PowerShell A"
rpy .\try_read_only_executor.py --checkpoint-db "$stopDb" --cancel-job "$stopJobId"
```

Expect `cancel_requested: true`, `quiescence_confirmed: false`, and `can_authorize_execution: false`. This records the stop without waiting for A's ownership lock.

### Back in PowerShell A

Press **Enter** at the saved-S1 prompt so the runner observes the persisted stop. Do not use Ctrl+C for this acceptance scenario. Expect `inspection_status: cancelled`, `reason: operator_cancelled`, one reserved Studio action, no S2 completion, zero model calls, and zero reserved model tokens. A nonzero CLI exit for the cancelled outcome is expected.

### Readback in PowerShell B

After A exits:

```powershell
$stopped = rpy .\try_read_only_executor.py --checkpoint-db "$stopDb" --show-job "$stopJobId" | ConvertFrom-Json
$stopped.attempts | Format-Table ordinal, status, run_id, run_status
$stopped.cancellation | ConvertTo-Json -Depth 4

$stopRunId = $stopped.attempts[-1].run_id
$stopRun = rpy .\try_read_only_executor.py --checkpoint-db "$stopDb" --show-run "$stopRunId" | ConvertFrom-Json
$stopRun.historical_steps | Format-Table step_id, action_count
$stopRun.read_decisions | Format-Table step_id, operation

$stopped.cancellation.cancel_requested -eq $true
$stopped.cancellation.quiescence_confirmed -eq $false
$stopped.attempts[-1].status -eq "cancelled"
$stopRun.status -eq "cancelled"
$stopRun.reason -eq "operator_cancelled"
@($stopRun.historical_steps).Count -eq 1
@($stopRun.read_decisions | Where-Object { $_.step_id -eq "S2" }).Count -eq 0
```

Expect all seven comparisons to return True, one saved S1 action, and no S2 dispatch decision. Finally test refusal to revive the stopped job:

```powershell
rpy .\try_grounded_inspection_run.py --project "Local Studio Demo" --root ServerScriptService --discover-module --checkpoint-db "$stopDb" --restart-job "$stopJobId"
```

Expect refusal mentioning the durable operator stop before any listener or pairing token is created. Record Windows regression and native outputs before accepting this milestone. Human approval-grant recovery, general free-text resolution, uncertain-provider recovery and write reconciliation remain open.

## Windows v0.10 regression accepted

The developer reported GitHub up to date and supplied successful Windows output on 2026-11-07:

- Warning-strict unittest: **36 tests passed in 4.229 seconds**.
- Focused pytest: **155 passed, 23 subtests passed in 16.16 seconds**.
- Full pytest: **4,344 passed, 20 skipped, 23 subtests passed in 120.36 seconds**.

This accepts the Windows regression for the candidate. Native stop execution, cancelled history readback, and refusal to revive the stopped job remain pending. The next validation is the model-free two-PowerShell discovery scenario above. No implementation change or repeat full regression is needed before that check.

## Native two-process stop observed after S1

On 2026-11-07, the developer supplied native PowerShell A/B output for job `05c3b333-9f21-4dbb-a548-a912bc42adea`. PowerShell B persisted an operator-CLI cancellation request with `cancel_requested: true`, `quiescence_confirmed: false`, and `can_authorize_execution: false`. The receipt does not claim instant transport abortion.

PowerShell A continued from the saved-S1 prompt and returned `cancelled` / `operator_cancelled`. Attempt `b61526a7-e617-4ef1-bad9-586ff72940ac`, run `7b70e5fd-bbc9-44c9-8352-f51470bb8411`, preserved completed S1, stopped at S2, and reported one reserved Studio action. There were zero model calls, zero reserved model tokens, no open questions, and no planning/draft/read failure. This verifies live stop observation before S2 execution.

Separate-process job/run history readback and stopped-job restart refusal have not yet been supplied. Complete those checks before accepting the full bounded stop milestone. The Windows regression remains accepted: 36 warning-strict unittest passes, 155 focused passes, and 4,344 full-suite passes with 20 skips and 23 passing subtests.

## Native durable stop and restart refusal accepted

On 2026-11-07, separate CLI invocations reopened job `05c3b333-9f21-4dbb-a548-a912bc42adea` and run `7b70e5fd-bbc9-44c9-8352-f51470bb8411` after the live two-PowerShell stop. Readback showed one cancelled attempt and a cancelled run. The persisted operator-CLI cancellation retained its request time and context digest, with cancel_requested=true, quiescence_confirmed=false, and can_authorize_execution=false.

The historical step table retained only S1 with one action. The policy-decision table retained only S1/studio.inspect_hierarchy. All four supplied comparisons returned True: cancelled attempt, cancelled run, operator_cancelled reason, and no S2 read decision.

A restart using the same discovery intent and database was refused with: `A durable operator stop prevents further job attempts.` The refusal occurred during setup, before any listener/pairing token was reported.

Together with the accepted Windows regression (36 warning-strict unittest passes; 155 focused pytest passes and 23 subtests; 4,344 full-suite passes, 20 skips and 23 subtests), this completes native acceptance of the bounded v0.10 durable-stop milestone. It verifies stop after saved S1, preserved evidence, durable cancellation provenance and prevention of revival. It does not claim instant abortion of an in-flight transport or complete general approval/write recovery. Those remain open in Steps 19–20. No code change or repeated test run is required for this acceptance update.
