# Step 20 model-planned inspection resume

The next recovery milestone is documented in [Read checkpoint recovery v0.7](READ_CHECKPOINT_RECOVERY.md). Native Windows acceptance for v0.7 is pending.

[Documentation index](../README.md) · [Step 19 inspection guide](../STEP19/STEP19_INSPECTION_RUN.md) · [Step 20 issue archive](../open_issues/Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)

Model-Planned Resume v0.5 restores a saved read-only plan and its model-token reservations after an interruption at S1. The resumed attempt pairs a fresh Studio Bridge and checks a fresh hierarchy against the stored checkpoint before drafting later reads. Eligible plans have at least two inspection steps and no open questions. Schema 5 records a plan digest alongside the hierarchy digest and checkpoint lineage.

## Windows validation, 2026-11-06

At [`9cf42ea`](https://github.com/HabibX34/RobloxAI/commit/9cf42ea7a72acf5813bc762c8c8f0a98b4c9a97e), the Windows focused suite passed 161 tests with 2 skips in 7.56 seconds. The full suite passed 4,291 tests with 20 skips in 109.59 seconds.

The first live attempt stopped with `open_questions`, one model call, and zero Studio actions. The planner asked whether the selected hierarchy contained a ModuleScript and whether the Bridge was available. The attempt was blocked before S1, so resume correctly refused it. The next live attempt reported `ollama_output_limit` after reserving 2,048 tokens. It produced no validated plan or run ID and reserved zero Studio actions. Native model-planned checkpoint lineage remains pending.

## Retry on Windows

Open a place with a known ModuleScript under ServerScriptService. Use the existing checkpoint database copy and create a new job with this goal. Pair the Bridge before pressing Enter. PowerShell variables are session-local. In a new window or after restarting Windows, paste the full setup block again and enter the existing validation database path. This retry reserves up to 4,096 output tokens per model call and 8,192 total for the plan and subsequent draft. Use the same token settings on resume because they are part of the job intent.

```powershell
$modelDb = (Resolve-Path -LiteralPath (Read-Host "Full path to the existing model-resume SQLite database") -ErrorAction Stop).Path
$goal = "Create exactly two read-only inspect steps. S1 inspects ServerScriptService to discover ModuleScripts. S2 depends on S1 and reads any observed ModuleScript through the paired read-only Studio Bridge. I confirm the Bridge is paired and a ModuleScript exists under this root. S1 discovers its path. If no module is observed at runtime, stop. No operator decision is needed before S1, so return open_questions as an empty array."
$modelArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--goal", $goal, "--checkpoint-db", $modelDb, "--tokens-per-call", "4096", "--output-tokens", "8192")
rpy .\try_grounded_inspection_run.py @modelArgs --durable-job --pause-after-s1
```

Press Ctrl+C only after `S1 checkpoint saved`. Then use the new job ID and the same arguments to resume. Keep the hierarchy stable and pair again with the new token.

```powershell
$jobId = Read-Host "Paste the new interrupted job ID"
rpy .\try_grounded_inspection_run.py @modelArgs --resume-job "$jobId"
$job = rpy .\try_read_only_executor.py --checkpoint-db "$modelDb" --show-job "$jobId" | ConvertFrom-Json
$oldRun = rpy .\try_read_only_executor.py --checkpoint-db "$modelDb" --show-run ($job.attempts[0].run_id) | ConvertFrom-Json
$newRun = rpy .\try_read_only_executor.py --checkpoint-db "$modelDb" --show-run ($job.attempts[-1].run_id) | ConvertFrom-Json
$newRun.discovery_checkpoint.refreshed_from_run_id -eq $oldRun.run_id
$newRun.discovery_checkpoint.model_plan_sha256 -and ($newRun.discovery_checkpoint.model_plan_sha256 -eq $oldRun.discovery_checkpoint.model_plan_sha256)
```

Expect both comparisons to return True for a completed resume.

## Ollama HTTP failure

The 4,096-token retry returned `ollama_http_error` before a validated plan or run ID was available. It reserved zero Studio actions. The CLI category does not expose the HTTP status or server message. Inspect the Ollama server log for the failed generation request before changing the budget again.

```powershell
$ollamaLog = Join-Path $env:LOCALAPPDATA "Ollama\server.log"
Get-Content -LiteralPath $ollamaLog -Tail 80
```

For a manually started `ollama serve`, use its terminal output. If RobloxAI uses a remote Ollama endpoint, use the logs on that server. Share only the error lines around the failed generation request and omit pairing tokens. [Ollama troubleshooting](https://docs.ollama.com/troubleshooting)

## CUDA runner crash during model warmup

The Ollama log confirmed HTTP 500 from `POST /api/generate`. The CUDA runner reported `shared object initialization failed` during warmup and then exited with `0xc0000409`. This identifies the failing component. The log alone does not identify the underlying CUDA or driver cause.

Use `ollama list` to check for a smaller installed model that previously generated successfully. For example, if `ministral-3:14b` is installed, add a local validation profile in `config/models.toml`:

```toml
[profiles.step20-validation]
provider = "ollama"
model = "ministral-3:14b"
num_ctx = 8192
```

Set `active_profile = "step20-validation"` in the existing `[llm]` section of `config/settings.toml`. Use the project provider to test the configured model from `server`:

```powershell
@'
from app.core.config import load_config
from app.llm.ollama_provider import OllamaProvider
cfg = load_config()
llm = cfg['llm']
provider = OllamaProvider(llm['base_url'], llm['model'], llm['timeout_seconds'],
                          {**cfg['generation'], 'num_predict': 4096})
try:
    print('Model:', llm['model'])
    print(provider.generate('Reply with only OK.'))
finally:
    provider.close()
'@ | rpy -
```

If the probe succeeds, start a new job with the retry arguments above. Keep the same selected profile for both attempts. The model and effective generation settings are part of the job intent. Native model-planned resume remains pending.

## Windows S1 resume verified, S2 draft blocked

On 2026-11-06, the fallback profile passed the provider probe. The operator interrupted a new job at the saved S1 checkpoint. On resume, a fresh Studio session completed S1, and both checkpoint lineage and the saved model-plan digest matched the interrupted run. The resumed record carried two cumulative model calls and 8,192 reserved model output tokens.

The run then stopped at S2 with `grounded_draft_refused`. Its history shows one reserved Studio action and one S1 hierarchy decision. No S2 read was dispatched. The native checkpoint and plan restoration checks passed. Completion through S2 remains pending.

The existing Step 16 demo can isolate draft validation with the same configured model and live Studio hierarchy. Start it from `server`:

```powershell
rpy .\try_grounded_action_drafting.py --project "Local Studio Demo"
```

Pair with the new token, then enter `inspect`, `draft`, and `exit`. Capture the `Reason:` line if the demo refuses the draft. The demo has its own plan, goal, and provider settings, so a successful draft there does not establish the cause of the earlier refusal.

## Grounded draft JSON v0.5.1

The native Step 16 diagnostic reproduced a strict action JSON rejection after a successful hierarchy inspection found a ModuleScript. The raw response was unavailable, so the exact invalid field or syntax is unknown.

v0.5.1 requests Ollama JSON mode in both grounded demos. The draft prompt supplies an example using the current proposal and step IDs and distinguishes the action response from instructions for planning. The existing ActionService, evidence, scope, and policy checks continue to govern dispatch. The inspection CLI reports a safe `draft_failure` code alongside `grounded_draft_refused`, such as `invalid_action_json` or `invalid_action_schema`.

Install v0.5.1 over v0.5. Run these tests from `server` before the live retry:

```powershell
rpy -m pytest -q tests/test_grounded_action_service.py tests/test_ollama_provider.py tests/test_read_only_executor_http.py
rpy -m pytest -q
rpy .\try_grounded_action_drafting.py --project "Local Studio Demo"
```

Pair the Bridge and enter `inspect`, `draft`, and `exit`. A successful diagnostic lists a validated `studio.read_script` draft for the observed module. Then start a new durable job using the existing `$modelArgs` and the same working profile. Interrupt at `S1 checkpoint saved`, resume with the new job ID, and check both lineage and plan digest as shown above.

```powershell
rpy .\try_grounded_inspection_run.py @modelArgs --durable-job --pause-after-s1
$jobId = Read-Host "Paste the new interrupted job ID"
rpy .\try_grounded_inspection_run.py @modelArgs --resume-job "$jobId"
```

Before the live retry, local validation passed 132 focused tests and 4,311 full-suite tests with two skips. A simulated Ollama and Studio CLI run confirmed JSON mode on both model calls and completed S1/S2. An invalid JSON draft was refused before S2 dispatch.

### Windows v0.5.1 drafting check

On 2026-11-06, the Windows focused suite passed 132 tests in 6.06 seconds. The full suite passed 4,293 tests with 20 skips in 108.83 seconds. In the live Step 16 demo, the paired Bridge returned a complete hierarchy and `ministral-3:14b` generated a validated `studio.read_script` draft for the observed ModuleScript. The operator exited after drafting.

The subsequent Step 20 command stopped during argument parsing with missing `--project` and `--root`, consistent with the PowerShell argument array being lost after restart. The operator then rebuilt the session variables and started the successful run below.

### Windows v0.5.1 resume completed through S2

On 2026-11-06, the operator stopped a new durable job after S1 saved, then paired Studio again and resumed the same job. The resumed CLI reported `completed` with S1 and S2, two cumulative model calls, 8,192 reserved model output tokens, and two reserved Studio actions. Planning, drafting, and read failure fields were all null.

Separate-process Windows readback confirmed that the first attempt was interrupted and its run remained unfinished. The second attempt and its run were completed. The completed run’s history contained S1 and S2 with one action each. Both checkpoint checks returned `True`: the refreshed checkpoint linked to the interrupted run, and its saved model-plan digest matched. This completes native Windows acceptance for the v0.5.1 model-planned resume through S2.

## Resume after S2 in v0.6

Schema 6 adds recovery after S2 for durable model-planned jobs with at least three read-only inspection steps. S2 must complete exactly one read with verifiable evidence. The checkpoint stores the validated request and an evidence digest. A script checkpoint records a digest of the path, class, and validated source hash. The database does not store the returned source text. A hierarchy checkpoint requires a complete snapshot.

Resume re-pairs Studio, checks fresh S1 evidence, and revalidates the saved S2 request against current observations, scope, and policy. It performs the S2 read again and compares the new evidence before drafting S3. The S2 model draft is not regenerated. The model budget carries over. Resume refuses a prior attempt with a read decision beyond its saved checkpoint. Earlier database schemas remain readable. Downgrade from schema 6 is refused while S2 checkpoints exist.

Local verification covered 11 loopback scenarios, reversible migration of an empty schema-6 checkpoint table, and a simulated CLI pause after S2 followed by completion through S3. Changed S2 source blocked S3. A prior S3 read decision prevented resume. The local full pytest suite and native Windows validation are pending.

### Windows S2 recovery check

Install v0.6 over v0.5.1. In Studio, use a test place with two ModuleScripts named Checkpoint and CheckpointTwo under ServerScriptService. Keep both scripts and the hierarchy stable during the test. From server, run the regression and start the job on a copy of the checkpoint database:

```powershell
rpy -m pytest -q tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_grounded_action_service.py tests/test_read_only_executor_http.py
rpy -m pytest -q
$s2Db = Join-Path (Split-Path -Parent $modelDb) ("s2-resume-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath "$modelDb" -Destination "$s2Db"
$s2Goal = "Plan exactly three read-only inspect steps. S1 inspects ServerScriptService. S2 depends on S1 and makes exactly one script read of the observed Checkpoint ModuleScript. S3 depends on S2 and makes exactly one script read of the observed CheckpointTwo ModuleScript. Both exist and the Bridge is paired. No operator decision is needed before inspection, so return an empty open_questions array."
$s2Args = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--goal", $s2Goal, "--checkpoint-db", $s2Db, "--tokens-per-call", "4096", "--output-tokens", "12288")
rpy .\try_grounded_inspection_run.py @s2Args --durable-job --pause-after-s2
```

Copy the new job ID, pair Studio, and press Enter. Press Ctrl+C when `S2 checkpoint saved` appears. Resume using the same database, profile, and arguments. Pair again before pressing Enter.

```powershell
$s2JobId = Read-Host "Paste the new interrupted job ID"
rpy .\try_grounded_inspection_run.py @s2Args --resume-job "$s2JobId"
$job = rpy .\try_read_only_executor.py --checkpoint-db "$s2Db" --show-job "$s2JobId" | ConvertFrom-Json
$job.attempts | Format-Table ordinal, status, run_id, run_status
$oldRun = rpy .\try_read_only_executor.py --checkpoint-db "$s2Db" --show-run ($job.attempts[0].run_id) | ConvertFrom-Json
$newRun = rpy .\try_read_only_executor.py --checkpoint-db "$s2Db" --show-run ($job.attempts[-1].run_id) | ConvertFrom-Json
$newRun.historical_steps | Format-Table step_id, action_count
$newRun.discovery_checkpoint.refreshed_from_run_id -eq $oldRun.run_id
$newRun.s2_checkpoint_sha256 -and ($newRun.s2_checkpoint_sha256 -eq $oldRun.s2_checkpoint_sha256)
```

Expect S1 through S3 to complete, three cumulative model calls, and both comparisons to return True.

### Windows v0.6 result and v0.6.1 retry

On 2026-11-06, Windows v0.6 passed 130 focused tests. The full suite reported 4,295 passes, 20 skips, and one `WinError 10053` failure in the localhost CAS forbidden-route test. That test sent a request body to a handler that rejects unknown routes before reading the body. v0.6.1 tests the same forbidden POST routes with an empty body, preserving the 404 assertion.

In live Studio, the operator interrupted at the saved S2 checkpoint and resumed the same job. S1 and S2 completed again. The third cumulative model call reached S3 drafting, which stopped at `grounded_draft_refused` with `draft_guard_refused`. The run reserved two Studio actions and did not dispatch S3. The generic code does not identify which guard refused the draft.

v0.6.1 includes the current step description in the grounded prompt, uses an unread observed script for the response example when one is available, and assigns distinct codes to grounding refusals. Current target, policy, scope, and evidence checks still govern dispatch.

Local checks passed 14 loopback scenarios, schema migration, and 10 repetitions of the forbidden-route test on Linux. The full pytest suite and native Windows v0.6.1 acceptance remain pending.

Install v0.6.1 over v0.6. Run the focused tests and full suite from `server`, then start a new job using the same `$s2Args`. The previous attempt has a terminal blocked outcome.

```powershell
rpy -m pytest -q tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_grounded_action_service.py tests/test_read_only_executor_http.py tests/test_scoped_cas_transport.py
rpy -m pytest -q
rpy .\try_grounded_inspection_run.py @s2Args --durable-job --pause-after-s2
```

Pair Studio, interrupt at the saved S2 checkpoint, and use the new job ID with the resume and readback commands in [Windows S2 recovery check](#windows-s2-recovery-check). If S3 is refused, capture the `draft_failure` code.

### Windows v0.6.1 result and v0.6.2 module selection

On 2026-11-06, Windows v0.6.1 passed 169 focused tests in 8.54 seconds and 4,297 full-suite tests in 111.96 seconds, with 20 skips. The validation profile resumed through S2 and stopped at S3 with `draft_script_target_unobserved`. GPT-OSS first returned `ollama_http_error`. After the operator ran the model manually, a new job reached the S2 pause and resumed through S2 before S3 returned `invalid_action_schema`. Both S3 refusals occurred before dispatch. The logs do not establish the cause of the HTTP error.

v0.6.2 adds `--s3-select-module` for a durable three-step model-planned inspection. S3 presents only fresh, in-scope ModuleScripts that have not been read and accepts one candidate number. Trusted code creates the read packet, validates it against current observations and policy, and checks the returned class. An empty candidate list or invalid response blocks S3. The flag is part of the job intent.

Local verification passed 14 loopback scenarios, including invalid candidate and empty candidate cases, schema migration, and a simulated CLI resume through S3 with bounded module selection. Full pytest and native Windows v0.6.2 validation remain pending.

Install over v0.6.1 and retain the `step20-validation` profile for both attempts. Use the existing `$s2Args` and a new job. The earlier attempts have terminal outcomes.

```powershell
rpy -m pytest -q tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_grounded_action_service.py tests/test_read_only_executor_http.py tests/test_scoped_cas_transport.py
rpy -m pytest -q
rpy .\try_grounded_inspection_run.py @s2Args --s3-select-module --durable-job --pause-after-s2
```

Pair Studio and press Enter. Interrupt at `S2 checkpoint saved`, then resume with the same profile and flag. Pair again before pressing Enter.

```powershell
$s2JobId = Read-Host "Paste the new interrupted job ID"
rpy .\try_grounded_inspection_run.py @s2Args --s3-select-module --resume-job "$s2JobId"
```

Expect S1 through S3 to complete with three cumulative model calls. Then verify the saved S2 digest and predecessor link using the readback commands in [Windows S2 recovery check](#windows-s2-recovery-check).

### Windows v0.6.2 empty-candidate result

On 2026-11-06, Windows v0.6.2 passed 172 focused tests in 9.26 seconds and 4,300 full-suite tests in 114.86 seconds, with 20 skips. The live run interrupted after S2, resumed, and revalidated S1 and S2. S3 returned `no_unread_module` before its model call or Studio dispatch. The run reported two cumulative model calls and two Studio actions. This verifies the empty-candidate guard in native Studio. Completion through S3 and readback remain pending.

Before creating another job, verify the fixture using the same Studio place and the existing read-only hierarchy demo:

```powershell
rpy .\try_grounded_action_drafting.py --project "Local Studio Demo"
```

Pair the Bridge and enter `inspect`, then `exit`. Confirm that the untruncated output lists two distinct direct children, `ServerScriptService/Checkpoint` and `ServerScriptService/CheckpointTwo`, both with class `ModuleScript`. If either is missing or has the wrong class, correct the test fixture in Studio and inspect again. Once both are visible, create a new v0.6.2 job with `--s3-select-module --durable-job --pause-after-s2`. Keep the hierarchy and both scripts stable between attempts.

The native preflight reported an untruncated hierarchy with two nodes: the service root and one ModuleScript, `Checkpoint`. It did not report `CheckpointTwo`. Use a disposable fixture containing both ModuleScripts and repeat the preflight before the positive S3 test.

### Two-module fixture confirmed and v0.6.3 S2 selection

On 2026-11-07, the native preflight reported the service root and both `Checkpoint` and `CheckpointTwo` as ModuleScripts in an untruncated hierarchy. A new job then stopped at S2 with `invalid_action_schema` after S1 completed. The job used one Studio action and two cumulative model calls. This attempt reached neither the S2 pause nor S3.

v0.6.3 adds `--select-observed-modules`. Both S2 and S3 select from fresh, in-scope, unread ModuleScripts by candidate number. Trusted code creates each action packet, validates it, and checks the returned class. On resume, the saved S2 read is repeated and compared before S3 selection. This mode requires exactly three inspection steps and is part of the job intent.

Local verification passed 16 loopback scenarios, schema migration, and a simulated CLI completion through S3. The CLI refused resume with a changed selection mode before pairing. Full pytest and native Windows v0.6.3 validation remain pending.

Install v0.6.3 over v0.6.2. Keep the same working model profile and both fixture scripts. Use a new job with the existing `$s2Args` and the new flag:

```powershell
rpy -m pytest -q tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_grounded_action_service.py tests/test_read_only_executor_http.py tests/test_scoped_cas_transport.py
rpy -m pytest -q
rpy .\try_grounded_inspection_run.py @s2Args --select-observed-modules --durable-job --pause-after-s2
```

Pair Studio and press Enter. At `S2 checkpoint saved`, press Ctrl+C. Resume with the same mode and pair again:

```powershell
$s2JobId = Read-Host "Paste the new interrupted job ID"
rpy .\try_grounded_inspection_run.py @s2Args --select-observed-modules --resume-job "$s2JobId"
```

Expect three completed steps and three cumulative model calls. Use the saved-step, predecessor, and S2 digest comparisons in [Windows S2 recovery check](#windows-s2-recovery-check) for the final readback.

### Windows v0.6.3 completed after S2 resume

On 2026-11-07, Windows v0.6.3 passed 174 focused tests in 10.75 seconds and 4,302 full-suite tests in 114.99 seconds, with 20 skips. The operator interrupted a new job after its S2 checkpoint saved, paired Studio again, and resumed the same job using `--select-observed-modules`.

The resumed run completed S1, S2, and S3 with three cumulative model calls, 12,288 reserved model output tokens, and three reserved Studio actions. Planning, drafting, and read failure fields were null. Separate-process Windows readback confirmed an interrupted first attempt with an unfinished run and a completed second attempt with a completed run. S1, S2, and S3 each persisted one action. The predecessor link, S2 checkpoint digest, and model-plan digest comparisons all returned `True`. Native Windows acceptance for v0.6.3 recovery after S2 is complete.

Use the same checkpoint database and reopen the interrupted and completed attempts:

```powershell
$job = rpy .\try_read_only_executor.py --checkpoint-db "$s2Db" --show-job "6644b530-e49e-486b-be86-7413356fecb1" | ConvertFrom-Json
$job.attempts | Format-Table ordinal, status, run_id, run_status
$oldRun = rpy .\try_read_only_executor.py --checkpoint-db "$s2Db" --show-run ($job.attempts[0].run_id) | ConvertFrom-Json
$newRun = rpy .\try_read_only_executor.py --checkpoint-db "$s2Db" --show-run "4876da18-d87f-4b0d-97b4-c3288d54488b" | ConvertFrom-Json
$newRun.historical_steps | Format-Table step_id, action_count
$newRun.discovery_checkpoint.refreshed_from_run_id -eq $oldRun.run_id
$newRun.s2_checkpoint_sha256 -and ($newRun.s2_checkpoint_sha256 -eq $oldRun.s2_checkpoint_sha256)
$newRun.discovery_checkpoint.model_plan_sha256 -and ($newRun.discovery_checkpoint.model_plan_sha256 -eq $oldRun.discovery_checkpoint.model_plan_sha256)
```

Expect interrupted then completed attempt records, all three historical steps with one action each, and True from all three comparisons.
