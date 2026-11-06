# Step 19 inspection run

[Documentation index](../README.md) · [Step 19 issue archive](../open_issues/Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)

The read-only run executes registered inspection actions in the proposal's dependency order. It uses the existing trusted executor for each operation and the same manifest checks for step completion. The result contains step evidence references, the stop reason and budget usage. Source and plugin response bodies stay in the executor's in-memory receipts.

A run stops at an open question, an unsupported step, a refused draft or review, a failed read, cancellation or budget exhaustion. A dependent step needs current evidence for its prerequisites. Reads with matching successful receipts can count in the same executor session. Failed actions remain failed for that session. The runner caps each read wait by the remaining run time and checks cancellation after the read returns. Ctrl+C in the demo ends the session and closes the Bridge. The runner uses registered drafts and makes zero model calls. Step 19's model budgeting, grounded replanning, trusted write and test integration, and live acceptance remain open. Step 20 adds optional durable inspection checkpoints. Automatic resumption and revalidation of restored work remain open.

## Run on Windows

From `server`, start the existing read-only demo.

```powershell
rpy .\try_read_only_executor.py
```

Pair the existing RobloxAI read-only Bridge on port 8765 using the temporary local token. Enter the following in the `trusted-read>` prompt, substituting an existing script's exact path. Use double quotes around a path containing spaces.

```text
run ServerScriptService ServerScriptService/Checkpoint
```

A valid read pair reports `Run status: completed`, `Completed steps: S1, S2` and two reserved actions. If the selected script is missing, the run reports `target_not_found` at S2 and retains the completed S1 inspection. Use `progress` to inspect completion and `exit` to close the demo. Run the V2 connection lab and this demo separately when both use port 8765.

## Windows and Studio evidence for the previous delivery

The developer reported 4,256 Windows passes and 20 skips in 104.52 seconds. The Studio Bridge paired, S1 completed and S2 reported `read_failed` after the request for `ServerScriptService/Checkpoint`. That output established a real partial run. The original CLI hid the exact error code, so the cause remains undetermined and a two-step native success is still pending. The verified source was [GitHub commit 7f3a5b7](https://github.com/HabibX34/RobloxAI/commit/7f3a5b7ad4d15ccb8d7ed9020087a83ab1b43fb1).

A later native Windows run verified S1 and S2, both with and without checkpoints. A separate CLI process reopened both saved steps. The Windows suite reported 4,261 passes and 20 skips in 109.26 seconds on [GitHub commit a149b41](https://github.com/HabibX34/RobloxAI/commit/a149b41582f819a7980917a30f5571ff6b4ebf87).

## Step 20 durable inspection checkpoints

Create a dedicated local folder and pass its SQLite path when starting the demo. The database is created when the first plan run starts. The existing manual `inspect` and `read` commands can help find a target. Start a fresh demo session before running a whole plan.

```powershell
$folder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$db = Join-Path $folder "checkpoints.sqlite3"
rpy .\try_read_only_executor.py --checkpoint-db "$db"
```

After pairing, use `run ServerScriptService "ServerScriptService/Actual Script Name"` with the exact path of a Script, LocalScript, or ModuleScript in your place. If you need to locate one, run `inspect ServerScriptService 3` in a separate demo session and check the reported paths and classes. The example names are placeholders.

The demo prints the run ID and the specific error code on a failed read. After exiting, inspect the saved run.

```powershell
rpy .\try_read_only_executor.py --checkpoint-db "$db" --list-runs
rpy .\try_read_only_executor.py --checkpoint-db "$db" --show-run "<RUN_ID>"
```

The history commands open the database in read-only mode and exit before starting a Studio listener. Each completed step is committed before the next read. An abrupt exit leaves the run `unfinished` with its last committed steps. That label also applies while a run is still active. A checkpoint write failure blocks the run. A terminal result records the stop reason and budget counters. The database stores IDs, timestamps and evidence fingerprints. Source, paths, project labels, tokens and raw plugin messages stay out of checkpoint history.

Saved evidence is historical. A fresh run requires current plan and Studio validation, and receives its own ID. Loading history grants no authority. Durable queueing, automatic restart and write authorization remain future work.

## Delivery batches for Steps 19–28

| Batch | Deliverable | Gate |
| --- | --- | --- |
| 19 and 20 | Bounded execution, then SQLite job checkpoints using the same step evidence | Keep Step 18 native acceptance on its own track. Connect mutation only after its prerequisites. |
| 21 and 22 | Summary coverage and single-message deletion with invalidation in one storage transaction | Verify restart behavior and prompt exclusion of deleted content together. |
| 23 | Project-isolated retrieval using source pointers and freshness checks | Use the established read and memory boundaries. |
| 24, 25 and 26 | Studio test results, progress and decisions, and audit events using the same run identifiers | Validate each capability with a real end-to-end scenario where available. |
| 27 and 28 | Integrated fault testing, Windows installation and first release acceptance | Close stages against their issue criteria and verify the release candidate as a whole. |

Use focused checks while iterating and a full regression at each delivery boundary. Bundle interdependent files together for one Windows handoff. Keep production behavior gated by the relevant issue criteria. See the [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3), [Step 19](https://github.com/HabibX34/RobloxAI/issues/22) and [Step 20](https://github.com/HabibX34/RobloxAI/issues/23).

## Model-planned, grounded inspection milestone

This optional demo connects the existing Planner, grounded action drafter, and trusted read executor. The operator sets an exact Studio root. The first inspect step reads its hierarchy. Later inspect steps can draft reads from observed nodes after their prerequisites complete. The runner checks that every action stays inside the selected root. Plans with open questions stop before reading. A non-inspection step stops the run at that boundary and preserves completed inspection evidence.

Start Ollama with the configured model available. From `server`, start the demo in a place with a ModuleScript inside the selected service. If another demo owns port 8765, exit it first.

```powershell
rpy .\try_grounded_inspection_run.py --project "Local Studio Demo" --root ServerScriptService --goal "Inspect the hierarchy, then read an observed ModuleScript." --checkpoint-db "$db"
```

Omit `--checkpoint-db` if you want an in-memory run. To use checkpoints, set `$db` as shown above. Pair the existing read-only Studio Bridge with the local token and press Enter in the demo terminal. The report lists the planned step types, completed steps, open questions, stop reason, and model output tokens reserved. The model can propose different valid inspection plans for the same goal. Treat the completed step evidence as the result of the actual reads.

For a saved run, list and inspect its history using the existing CLI. Assign the reported UUID directly to the variable without surrounding angle brackets. If using Read-Host instead, paste the UUID at its input prompt.

```powershell
rpy .\try_read_only_executor.py --checkpoint-db "$db" --list-runs
$runId = "88a01ae3-480d-4318-8400-3fc0cfa76356"  # Replace with the UUID printed by your run
rpy .\try_read_only_executor.py --checkpoint-db "$db" --show-run "$runId"
```

Each model request reserves its output cap before dispatch. Both planning and grounded drafting share the total allocation. The defaults reserve 2,048 output tokens per call and 8,192 for the run. The existing action and time budgets govern Studio reads. Model requests use the lesser of the configured HTTP timeout and the remaining run time. Late results are discarded after cancellation or budget expiry. These are configured output limits and reservation counters. Exact input token accounting and immediate interruption of an in-flight provider call remain open.

The checkpoint schema stays compatible with existing inspection history. The demo writes completed read evidence and the terminal reason. Model counters and open questions are displayed in the terminal. Persisting them as resumable job state remains part of Step 20. Trusted live edits, Studio test dispatch, and automatic repair and retry remain open.


### Discover and read any observed ModuleScript

The first native model-planned run on Windows stopped at `open_questions` before reading. The model asked for the script name and content location even though discovery was part of the goal. The run reserved zero Studio actions and its blocked checkpoint appeared in history. The Windows regression at [184bd53](https://github.com/HabibX34/RobloxAI/commit/184bd53bcdebaf009d22cb58b7be213bc6258df8) reported 4,267 passed and 20 skipped.

Use the explicit discovery preset when any observed ModuleScript is acceptable.

```powershell
rpy .\try_grounded_inspection_run.py --project "Local Studio Demo" --root ServerScriptService --discover-module --checkpoint-db "$db"
```

Pair the existing Studio Bridge and press Enter. The preset runs two bounded Studio reads. It inspects the hierarchy, then reads the first observed ModuleScript in lexical path order. This preset uses a fixed plan and makes zero model calls. If no eligible module is visible at the selected depth, it reports `no_module_observed` and saves S1. If the reply reports a different script class after discovery, it reports `observed_module_changed` and leaves S2 incomplete.

Use `--goal` in place of `--discover-module` to test the Ollama-planned path. Its planning context now explains what the hierarchy read can resolve. A model plan with unresolved questions still stops before dispatch. For a goal that delegates the choice, say that any ModuleScript found within the selected subtree is acceptable.

### Step 20 job metadata and schema migration

The checkpoint reader supports schema versions 1 and 2. It opens history read-only. The first new checkpoint write upgrades an existing v1 database in one SQLite transaction and preserves previous runs and step records. Older records show `job_state: null` and an empty `read_decisions` list.

New grounded runs save reserved model output tokens, the output limit, the reservation count, and bounded open questions. The initial planning allocation is recorded when the validated plan receives a run ID. Later reservations commit before a model request. A planning failure before validation remains outside checkpoint history. The reservation counts describe budget held, which can include a failed or interrupted request.

Policy decision records identify the checked operation, outcome, risk, and policy and action fingerprints. They are saved before Studio dispatch. A stored decision can precede an interrupted or refused read, so use `historical_steps` for completed evidence. Question text is retained in the local checkpoint database. It remains untrusted historical text. The checkpoint contains no prompt body, script source, pairing token, or target path field. Restoring active decisions and resuming jobs remain open.

To validate an upgrade, use a copy of the existing v1 database while the demo is closed. Run from `server` with `$db` set to the original checkpoint path.

```powershell
$validationDb = Join-Path (Split-Path -Parent $db) ("checkpoints-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath "$db" -Destination "$validationDb"
rpy .\try_read_only_executor.py --checkpoint-db "$validationDb" --checkpoint-schema 2
rpy .\try_read_only_executor.py --checkpoint-db "$validationDb" --list-runs
```

Then repeat the known Ollama-planned test against the copy.

```powershell
rpy .\try_grounded_inspection_run.py --project "Local Studio Demo" --root ServerScriptService --goal "Plan exactly two read-only inspection steps. First inspect ServerScriptService. Then read any ModuleScript found by the first step through the Studio Bridge. Any observed ModuleScript is acceptable." --checkpoint-db "$validationDb"
$runId = Read-Host "Paste the UUID printed by the new run"
rpy .\try_read_only_executor.py --checkpoint-db "$validationDb" --show-run "$runId"
```

A successful two-read run should show both historical steps, two model reservations under `job_state`, and two read decisions. At the default cap, two model calls reserve 4,096 output tokens. Existing history should still be visible. An explicit downgrade to schema 1 is available for databases whose v2 tables are empty. The command refuses a downgrade when it would discard job metadata or decision records.

### Diagnose a native planning failure

A Windows v2 migration test preserved the copied database's earlier history. Two live Ollama attempts then stopped with `planning_failed` before a plan or run ID existed. Those attempts did not reach Studio reads or create new checkpoint rows. The prior CLI output was insufficient to identify the planning cause.

The follow-up adds a `planning_failure` code alongside the existing stop reason. It distinguishes provider transport, timeout, HTTP, API, invalid envelope, empty output, output cap, and invalid plan. The grounded demo prints the code without printing raw provider errors, prompts, or generated plans.

From `server`, repeat the original run on the migrated copy:

```powershell
rpy -m pytest -q tests/test_ollama_provider.py tests/test_planner.py tests/test_read_only_executor_http.py tests/test_inspection_checkpoint_store.py
rpy -m pytest -q
rpy .\try_grounded_inspection_run.py --project "Local Studio Demo" --root ServerScriptService --goal "Plan exactly two read-only inspection steps. First inspect ServerScriptService. Then read any ModuleScript found by the first step through the Studio Bridge. Any observed ModuleScript is acceptable." --checkpoint-db "$validationDb"
```

If it reports `ollama_output_limit`, try the same command with `--tokens-per-call 4096 --output-tokens 8192`. If it reports `invalid_plan`, the provider returned text that the planner rejected. Connection, HTTP, and timeout codes point to the configured local Ollama endpoint or model service. Keep the code from the failing run when reporting it.

Use the preset to validate Studio dispatch and v2 policy records independently of model planning:

```powershell
rpy .\try_grounded_inspection_run.py --project "Local Studio Demo" --root ServerScriptService --discover-module --checkpoint-db "$validationDb"
```

A successful preset run should have two completed steps and two persisted read decisions. It should have zero model reservations. A successful Ollama run exercises both the decision records and model budget persistence.

### Windows acceptance of planning diagnostics

On 2026-11-06, the developer validated [89568a3](https://github.com/HabibX34/RobloxAI/commit/89568a314943386e129d051555740ca7d92dd9d2) on Windows. The focused suite passed **76 tests** in 5.11 seconds. The full suite passed **4,280 tests** with 20 skips in 133.68 seconds.

The Ollama-planned run completed S1 and S2 against the live Studio Bridge using the migrated database copy. It reported two model calls, 4,096 reserved model output tokens, three reserved Studio actions, and no planning or read failure. The CLI returned a run ID.

To reproduce the v2 readback, reopen a completed run from a separate process:

```powershell
$runId = Read-Host "Paste the UUID printed by the completed run"
rpy .\try_read_only_executor.py --checkpoint-db "$validationDb" --show-run "$runId"
```

Verify the completed status, both historical steps, the model counters in `job_state`, and the saved `read_decisions`. A live completion verifies execution. The separate readback verifies what persisted.

### Windows v2 checkpoint readback accepted

On 2026-11-06, a separate Windows CLI process reopened the completed native Ollama run. SQLite returned S1 with one action and S2 with two actions, each with its saved manifest fingerprint. The run was completed with three reserved Studio actions and no stop or read failure.

The saved job metadata showed two model calls, 4,096 reserved output tokens against an 8,192-token limit, and no open questions. The three decision rows recorded two hierarchy inspections and one script read. All three reported routine risk and an unattended policy outcome.

This verifies v2 metadata persistence and readback on Windows. General job ownership and restart revalidation remain open in [Step 20](https://github.com/HabibX34/RobloxAI/issues/23).

### Step 20 durable read-only restart

The Durable Restart v0.3 package adds `--durable-job` and `--restart-job`. A job stores an intent fingerprint and a history of attempts. The fingerprint covers the operator's goal, project label, scope and depth, current policy, and effective model settings when planning is enabled. A restart requires the same inputs and configuration.

The owner holds a kernel lock in the checkpoint database's private folder. A second process cannot take over while that lock is held. After process exit, an explicit restart can replace an unfinished attempt. The prior run and its saved evidence remain available. A linked terminal run prevents restart even if the process exited before finalizing the attempt. Each job allows at most three attempts.

A new attempt pairs a fresh read-only Bridge, builds a new plan, and starts with a fresh hierarchy read. Prior checkpoints provide history only. The project label and pairing confirm operator selection and the local session, with independent Studio identity attestation still open.

Schema 3 adds jobs and attempts alongside the existing v1 and v2 history. Starting a durable job upgrades the database transactionally. `--checkpoint-schema 3` can also upgrade a copy explicitly. Downgrade to v2 is available only before any durable jobs are stored.

On Windows, close the demo and run the following from `server` using a copy of the validated database. Set `$validationDb` to the existing checkpoint file.

```powershell
rpy -m pytest -q tests/test_inspection_job.py tests/test_inspection_checkpoint_store.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_write_target_lock.py
rpy -m pytest -q
$jobDb = Join-Path (Split-Path -Parent $validationDb) ("restart-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath "$validationDb" -Destination "$jobDb"
$jobArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $jobDb)
rpy .\try_grounded_inspection_run.py @jobArgs --durable-job
```

Use the same PowerShell window for the interruption and restart test. Create a new job, copy its printed UUID, then press Ctrl+C at the pairing prompt before pairing or pressing Enter. Wait for the PowerShell prompt to return. Run the restart command with the new job ID, pair with the new token, and press Enter.

When using two windows, print `$jobDb` in the first window. Assign that exact database path in the second window and rebuild `$jobArgs` using the same project, root, and mode. Use `--show-job` in the second window to confirm it can find the same job before attempting restart. `Unknown inspection job` means the selected database lacks the ID. Once both windows can see the same job, a completed attempt should still be refused for restart.

```powershell
$jobId = Read-Host "Paste the Inspection job ID"
rpy .\try_grounded_inspection_run.py @jobArgs --restart-job "$jobId"
rpy .\try_read_only_executor.py --checkpoint-db "$jobDb" --show-job "$jobId"
```

Expect an interrupted attempt followed by a completed attempt with a linked run ID. Repeating the restart command after completion should be refused before pairing. An `active` record means the attempt was unfinalized. The kernel lock determines whether it still has an owner.

Local validation passed 110 focused tests and 4,301 full-suite tests with two skips. A synthetic Studio CLI run confirmed fresh pairing and new step evidence after restart. Native Windows results are recorded below. Resuming from an intermediate step, human decision provenance, and write reconciliation remain open.

#### Windows durable-job completion verified

On 2026-11-06, the developer reported **108 focused passes and 2 skips** in 5.14 seconds and **4,283 full-suite passes and 20 skips** in 109.23 seconds at [5207986](https://github.com/HabibX34/RobloxAI/commit/5207986f27ba4e16d477b74990a04524efbd0cb3).

A live discovery job completed S1 and S2 with two reserved Studio actions. The restart command correctly refused that completed job. A separate `--show-job` process reopened one completed attempt with its linked completed inspection run.

This verifies native completion, durable readback, and the completed-job restart guard.

#### Windows interrupted-job restart accepted

On 2026-11-06, the developer stopped a new job at its first pairing prompt. A separate invocation restarted the same job against the same database, paired a fresh Studio Bridge, and completed S1 and S2 using two reserved Studio actions.

A separate `--show-job` process reported attempt 1 as `interrupted` with `operator_interrupted` and no linked inspection run. It reported attempt 2 as `completed` with a linked completed inspection run. This verifies restart before the first read on Windows. The separate automated process-exit test covers preservation of already committed evidence after an abrupt exit.

Intermediate-step resumption is covered below. Write reconciliation remains open in [Step 20](https://github.com/HabibX34/RobloxAI/issues/23).

### Step 20 intermediate resume for ModuleScript discovery

The Intermediate Resume v0.4 package adds `--pause-after-discovery` and `--resume-job JOB_ID` to the deterministic, read-only `--discover-module` workflow. This milestone supports interruption after S1 has committed and before any S2 read decision. Resume uses the latest interrupted attempt, the same database and job ID, and the same intent and current policy. The job still allows three attempts total.

Pair Studio again on resume. The new attempt re-reads S1 under the current policy. A complete hierarchy response must match the saved fingerprint across root, depth, node paths, classes, and child counts. Node order can vary. A match saves a new S1 and permits S2 to select from the new receipt. A changed or truncated response blocks the attempt before S2. A prior S2 read decision also prevents resume because dispatch may already have occurred.

Schema 4 stores the hierarchy digest and, after successful revalidation, a reference to the previous run. The old attempt and its S1 remain available in history. The new checkpoint stores neither script source nor the hierarchy payload. Older checkpoints remain readable. Schema 4 downgrades to 3 only while the discovery checkpoint table is empty.

Run the focused suite and full regression from `server` on Windows after installing the package.

```powershell
rpy -m pytest -q tests/test_inspection_job.py tests/test_inspection_checkpoint_store.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_write_target_lock.py
rpy -m pytest -q
```

Use a fresh copy of the existing `$validationDb` and the same PowerShell window for both attempts. Open the Studio place with a ModuleScript under `ServerScriptService` and keep the hierarchy stable between attempts.

```powershell
$resumeDb = Join-Path (Split-Path -Parent $validationDb) ("resume-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath "$validationDb" -Destination "$resumeDb"
$resumeArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $resumeDb)
rpy .\try_grounded_inspection_run.py @resumeArgs --durable-job --pause-after-discovery
```

Copy the job UUID, pair the Bridge, and press Enter to start S1. When `S1 checkpoint saved` appears, press Ctrl+C. Then run the commands below. Pair again with the new token, press Enter, then use the latest attempt’s `run_id` for `--show-run`. The job ID is used to look up the attempt history.

```powershell
$jobId = Read-Host "Paste the Inspection job ID"
rpy .\try_grounded_inspection_run.py @resumeArgs --resume-job "$jobId"
$job = rpy .\try_read_only_executor.py --checkpoint-db "$resumeDb" --show-job "$jobId" | ConvertFrom-Json
$job.attempts | Format-Table ordinal, status, run_id, run_status
$runId = $job.attempts[-1].run_id
rpy .\try_read_only_executor.py --checkpoint-db "$resumeDb" --show-run "$runId"
```

Expect attempt 1 to be interrupted with an unfinished linked run and attempt 2 to be completed with S1 and S2, two reserved read actions, and zero model calls. The completed run’s `discovery_checkpoint.refreshed_from_run_id` should equal attempt 1’s run ID.

Local validation passed 114 focused tests and 4,305 full-suite tests with two skips. The synthetic CLI test verified interruption at the S1 pause, fresh pairing, completed readback with checkpoint lineage, and refusal after completion. General model-planned resume, human decision provenance, and write reconciliation remain open in [Step 20](https://github.com/HabibX34/RobloxAI/issues/23).

#### Windows intermediate resume execution verified

On 2026-11-06, the developer reported **112 focused tests passed, 2 skipped** in 6.44 seconds and **4,287 full-suite tests passed, 20 skipped** in 105.89 seconds. In live Studio, attempt 1 stopped at the S1 checkpoint prompt. Attempt 2 paired again, completed S1 and S2, and reported two reserved read actions and zero model calls. A separate Windows process read both attempt records from the same database and confirmed an interrupted attempt with an unfinished run followed by a completed attempt with a completed run.

The Windows `--show-run` readback confirmed the completed attempt persisted S1 and S2, one hierarchy inspection decision and one script read decision, two reserved actions, and zero model calls. Its `discovery_checkpoint.refreshed_from_run_id` matched the interrupted attempt’s run ID. This completes the Windows acceptance for intermediate ModuleScript discovery resume.

See the [model-planned resume Windows guide](../STEP20/STEP20_MODEL_PLANNED_RESUME.md) for the v0.5 workflow and validation results.
