# Steps 19–20: interruptible read/model waits v0.14

Prepared 8 November 2026 (Asia/Riyadh) against GitHub `49d307601b681f22ccd9aa6dceb5da97b71ab81b`, following accepted [v0.13 report-review recovery](OPERATION_REVIEW.md#native-interrupted-review-and-readback-accepted--8-november-2026). All **340** relevant baseline Python/Luau/PowerShell/TOML source blobs matched the GitHub tree before development.

**v0.14 local Windows regression and native read-only compatibility are accepted from developer-supplied results. GitHub source sync remains pending.** The source candidate was delivered as one ZIP; assistant source was not pushed. This advances the active wait/stop portion of Batch 2 and Step 19-B. It does not close Steps 18–20 or enable Studio writes.

## Delivered behavior

- New opt-in `--interruptible-transports` requires a durable cumulative job. It is bound into intent, so old jobs cannot silently switch their transport behavior on recovery.
- A trusted wait adapter observes the existing budget, durable stop and original deadline while awaiting a Bridge read. It withdraws only that request's queued/in-flight ticket on cancellation, expiry, callback failure or Ctrl+C. Late results cannot become verified evidence.
- A fixed, host-owned Python worker runs the **existing OllamaProvider**. The host supervises private pipes and checks stop/deadline while waiting, then checks again before accepting output. No shell, executable from model text or alternate approval stack is introduced.
- Pipe I/O runs off the supervisor thread, including Windows' synchronous stdin write path. Host cleanup stops and reaps its owned worker and joins the pipe thread; unresolved cleanup raises an error.
- Action/model/output reservations remain charged. There is no automatic request retry or refund after failure, timeout or cancellation.
- Normal chat and grounded commands without the flag retain their accepted provider/read-wait behavior. Model worker reports are per-invocation, source-free console metadata; cumulative reservations and stops remain in the existing durable ledger. No schema or Studio plugin change is included.

## Preserve the frozen Step 18 baseline

The original `server/app/tools/studio_bridge.py` remains **byte-for-byte unchanged**. Controlled waiting lives in `interruptible_bridge_wait.py` over the same application-owned ticket registry/lock; it adds no listener, session or wire protocol.

The first complete diagnostic regression correctly found fourteen failures when the initial implementation edited the frozen Bridge source. The implementation was moved into this adapter, preserving every old integrity guard and inventory pin. The final Bridge/offline acceptance subset passed **116 tests and 8 subtests in 3.49s**, and the final full regression passed below. This does not replace the separate native v2 connection gate or expand the old offline acceptance scope.

## Files delivered together

**Eleven payload files: six new, five replacements.**

New:
- `server/app/llm/interruptible_ollama.py`
- `server/app/llm/ollama_worker.py`
- `server/app/tools/interruptible_bridge_wait.py`
- `server/tests/test_interruptible_ollama.py`
- `server/tests/test_interruptible_reads.py`
- `server/tests/test_interruptible_transport_cli.py`

Replacements:
- `server/app/services/grounded_inspection_run.py`
- `server/app/services/inspection_job.py`
- `server/app/services/read_only_executor.py`
- `server/app/tools/studio_inspection.py`
- `server/try_grounded_inspection_run.py`

ZIP: `RobloxAI_Steps19_20_Interruptible_Transports_v0.14.zip`, **77,063 bytes**. SHA-256: `f8622355e0132c815066f246461bf50d0e92a4e4fc8471f103883b8e90ad5c6f`.

The ZIP includes a read-only compatibility checker, source manifest, review patch, installation instructions, validation evidence and native guide. Baseline/candidate checks passed, intentional drift was refused, and the patch reconstructed all eleven payload files exactly.

## Local verification

- Final full Linux/Python 3.12/pytest 9.2.0 regression: **4,499 passed, 2 skipped, 84 passing subtests in 101.22s**.
- Final warning-strict unittest: **22 tests passed in 10.149s**.
- Final changed-wait/frozen-acceptance subset: **116 passed, 8 passing subtests in 3.49s**.
- `git diff --check` passed. Existing frozen Bridge bytes and offline source pins remain intact.
- Real child processes and localhost HTTP exercised delayed model cancellation, post-reply stop, Ctrl+C cleanup, bounded deadlines, preserved provider failure categories, direct read withdrawal, late plugin-result refusal and a stop from a second CLI. Durable histories retained reservations and refused revival of the stopped job.
- Local Windows regression and native read-only compatibility are accepted as recorded below; GitHub source sync remains pending. Local tests used synthetic provider/plugin peers and temporary databases; no Studio, Luau execution, production write or independent identity attestation occurred.

## Windows regression accepted — 8 November 2026

Developer-supplied local Windows results:

| Check | Result | Duration |
| --- | --- | --- |
| Warning-strict unittest: three new interruptible transport modules | 22 tests passed | 13.484s |
| Focused pytest: the same three modules | 22 passed, 18 passing subtests | 13.82s |
| Full pytest | 4,481 passed, 20 skipped, 84 passing subtests | 149.17s |

Both the Linux and Windows full runs account for 4,501 ordinary test cases. The synthetic tests exercise real local HTTP and subprocess cancellation/cleanup, not native Studio identity or remote quiescence.

GitHub main at `8ae625f866a63051184368312d12d1593372a11a` does not match the delivered v0.14 package: all eleven payload paths differ, and the five replacement files still match the accepted v0.13 baseline. Windows execution is accepted as developer-reported local evidence; it is not attributed to execution of the current GitHub tree. Source sync remains pending.

**Native v0.14 read-only compatibility is now accepted**, with S1/S2 complete, current/cumulative actions 2, zero model calls and four True readback comparisons; see the native acceptance record below. Earlier v0.13 report-review recovery remains accepted separately. No source change or automated test rerun is requested for this documentation update. Steps 18–20 remain open.

## Windows and native commands

Install all eleven payload files together over accepted v0.13. The new opt-in
`--interruptible-transports` requires a durable job with `--cumulative-job-budget`.
It is part of the intent fingerprint: create a NEW job, and keep that flag on
any supported continuation. Existing commands retain their default provider and
read-wait behavior without the flag. No database schema upgrade is introduced. The byte-pinned legacy Bridge source
is unchanged; controlled waits use a separate adapter over its existing tickets.

## Automated acceptance

From `server`:

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_interruptible_ollama tests.test_interruptible_reads tests.test_interruptible_transport_cli
rpy -m pytest -q tests/test_interruptible_ollama.py tests/test_interruptible_reads.py tests/test_interruptible_transport_cli.py tests/test_operation_adapters.py tests/test_operation_review_http.py tests/test_operation_review_cli.py tests/test_job_runtime.py tests/test_job_runtime_http.py tests/test_job_runtime_cli.py tests/test_studio_bridge.py tests/test_studio_bridge_http.py tests/test_studio_inspection.py tests/test_ollama_provider.py
rpy -m pytest -q
```

The 22 new unittest tests use real localhost HTTP and actual child processes.
They cover stopped/delayed model requests, preserved provider failure categories,
late output refusal, worker/pipe cleanup, cancelled/expired read waits, late
plugin-result refusal, a durable operator stop from a second CLI, charged
reservations and stopped-job revival refusal. They require no Ollama installation,
GPU, Roblox Studio, model download or private script content. Servers and SQLite
fixtures are temporary. These are synthetic peer/provider tests, not Studio
identity attestation or proof that a remote model stopped generating.

## Native read-only compatibility accepted — 8 November 2026

Native v0.14 read-only compatibility is accepted from developer-supplied evidence: S1/S2 completed, current and cumulative actions 2, zero model calls, both schedule steps verified and all four readback comparisons True.

| Evidence | Recorded value |
| --- | --- |
| Job | `6170cb95-2112-496f-a1c0-8bd9ab98bcac` |
| Attempt | `c27e6394-0077-4eb0-9cf8-007b1f0121ff` |
| Completed run | `fff030be-7071-4a93-8709-862994c587c6` |
| Completed steps | S1, S2 |
| Current / cumulative actions | 2 / 2 |
| Model calls / reserved output tokens | 0 / 0 |
| Model transport reports | empty (deterministic discovery invokes no model) |
| Runtime phase / sequence | completed / 5 |
| Separate CLI readback | four True comparisons |

The existing paired read-only Bridge supplied the native observations. No planning, draft or read failure was reported. The original cumulative deadline remained in effect, and runtime `can_authorize_execution` and `quiescence_confirmed` remained false.

This accepts compatibility of the opt-in read-wait adapter with native receipts. It does **not** claim native in-flight cancellation or real-model cleanup was observed in this smoke: those cases are covered by the accepted synthetic Windows HTTP/subprocess tests. It supplies no independent Studio identity attestation, remote-quiescence proof or Studio write authorization.

**GitHub source sync remains pending.** At checked main commit `a744a3a6620983c245bbf26c6fb7cb4a04e194c8`, none of the eleven payload blobs matches the v0.14 package; six new paths are absent and the five replacement paths still contain the accepted baseline. Windows/native evidence is developer-reported local execution, not execution of this GitHub tree. Sync all eleven delivered source/test files together; no source fix or extra test rerun is requested for this documentation-only update. Earlier v0.13 recovery acceptance remains unchanged. Steps 18–20 remain open.

## Native read-only compatibility smoke

Keep the pairing credential local. Use an existing ModuleScript fixture under
ServerScriptService with the existing read-only Bridge. From the same PowerShell:

```powershell
$transportFolder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $transportFolder | Out-Null
$transportDb = Join-Path $transportFolder ("transport-validation-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
$transportArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $transportDb, "--cumulative-job-budget", "--durable-step-state", "--interruptible-transports")
rpy .\try_grounded_inspection_run.py @transportArgs --durable-job
```

Pair and press Enter. Expected: completed S1/S2, current and cumulative actions 2,
zero model calls and `model_transport_reports: []` (discovery needs no model).
The existing read-only plugin is unchanged.

```powershell
$transportJobId = Read-Host "Paste the NEW Inspection job ID"
$transportJob = rpy .\try_read_only_executor.py --checkpoint-db "$transportDb" --show-job "$transportJobId" | ConvertFrom-Json
$transportRun = rpy .\try_read_only_executor.py --checkpoint-db "$transportDb" --show-run ($transportJob.attempts[-1].run_id) | ConvertFrom-Json
$transportJob.runtime.actions_reserved -eq 2
$transportJob.runtime.model_calls -eq 0
$transportRun.actions_reserved -eq 2
@($transportRun.schedule.steps | Where-Object { $_.state -ne "verified" }).Count -eq 0
```

Expected: four True comparisons. This smoke verifies compatibility of the new
read wait with native receipts; the automated tests exercise deterministic
in-flight cancellation. Local Windows regression and native v0.14 compatibility
are accepted above. These commands remain as a reproducible validation procedure.

## Optional real-model cancellation observation

For a NEW `--goal` job, add `--interruptible-transports` alongside the durable
cumulative flags. In a second PowerShell, initialize the SAME absolute database
path and job ID explicitly (variables are not shared between windows):

```powershell
$transportDb = Read-Host "Paste the exact database path printed/used in PowerShell A"
$transportJobId = Read-Host "Paste the NEW job ID from PowerShell A"
rpy .\try_read_only_executor.py --checkpoint-db "$transportDb" --show-job "$transportJobId"
rpy .\try_read_only_executor.py --checkpoint-db "$transportDb" --cancel-job "$transportJobId"
rpy .\try_read_only_executor.py --checkpoint-db "$transportDb" --show-job "$transportJobId"
```

A stop during generation should return cancelled/operator_cancelled, with the
model call/output reservation retained. The final console summary's
`model_transport_reports` identifies `abandoned` and `local_worker_reaped: true`
if the worker was started and stopped; cancellation before spawn can instead
report `not_started`. A fast model may finish before the stop, which is not an
in-flight cancellation observation. Do not repeat a completed job or loosen its
budgets merely to manufacture a cancellation result. Runtime reservations and
cancellation are durable; these per-worker cleanup summaries are console-only,
not new durable attestation records.

## Exact limits

The host checks trusted stop/deadline state around 100 ms wait slices (plus OS,
process-start, scheduling and database latency). This is not a hard real-time
latency guarantee. A fixed application worker runs the existing Ollama HTTP
provider using the same interpreter; prompts/configuration travel through private
pipes, never command-line arguments. Pipe I/O is supervised on a separate thread,
including on Windows. Cleanup requests kill only of that owned worker, waits up
to five seconds for exit and up to five seconds for pipe-thread completion, and
reports an error if cleanup cannot be confirmed. No shell or model-supplied
executable is launched. Serialized pipe input and output are each capped at
8 MiB, in addition to the cumulative character/output reservations. There is
no automatic request retry or budget refund.

Withdrawing a local Bridge ticket prevents a late reply from becoming evidence;
it cannot undo a plugin read already in progress. Reaping the local HTTP worker
cannot prove Ollama stopped remote generation. `remote_quiescence_confirmed` and
`can_authorize_execution` remain false. The existing durable stop receipt retains
`quiescence_confirmed: false`.

Human pairing/review prompts remain blocking console waits; cancellation is
checked when they return, as before. Abrupt host termination is not an OS job
object/process-tree cleanup guarantee: an orphaned model HTTP worker can outlive the host; configured network
timeouts do not guarantee a total orphan-process lifetime. The original cumulative deadline and reservations
remain durable and no abandoned result can release a step in the dead host.
General crash supervision, remote acknowledgement, write reconciliation and the
test/diagnose/repair loop remain separate work. Steps 18–20 stay open.

