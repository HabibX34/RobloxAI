# Step 20 read checkpoint recovery v0.7

[Documentation index](../README.md) · [Earlier inspection recovery milestones](STEP20_MODEL_PLANNED_RESUME.md) · [Step 20 issue](https://github.com/HabibX34/RobloxAI/issues/23)

v0.7 extends the accepted S1 and S2 recovery path to subsequent completed reads in a validated inspection plan of up to eight steps. Each recoverable step contains one successful read with a complete hierarchy or validated script evidence. The saved checkpoints must form a contiguous prefix. Resume restores the plan and model reservations, pairs a fresh Studio session, and repeats each saved read against current observations, scope, and policy. Every evidence digest must match before the run advances.

The model drafts or selects only the remaining reads. Returned script source stays in memory. Checkpoints store the read request and evidence digest. A prior read decision beyond the saved prefix, changed source or hierarchy, a damaged checkpoint, or a gap in the prefix prevents recovery.

Schema 7 adds checkpoints for S3 through S8 and preserves schemas 1 through 6. Empty schema-7 checkpoint tables can be downgraded transactionally. Downgrade is refused after later checkpoints have been recorded. Existing S2 checkpoint digests keep their representation.

The generic `--pause-after-step S3` command pauses at an intermediate checkpoint. The earlier S1 and S2 pause commands remain available. `--select-observed-modules` supports the later steps of bounded inspection plans. The selection mode and model configuration must remain the same across attempts.

The next candidate, [operator question review v0.8](OPERATOR_QUESTION_REVIEW.md), adds explicit answers for jobs blocked on pre-inspection questions. Its Windows acceptance is pending.

## Validation

Local direct execution passed six later-checkpoint scenarios and sixteen existing loopback scenarios, plus schema migration and historical readback. Recovery succeeded after S3 in a four-step plan and after S7 in an eight-step plan. Changed evidence, corrupt checkpoints, missing checkpoints, and an earlier S4 decision were refused. A separate CLI simulation paused after S3, paired again, revalidated S1 through S3 without model redrafting, and completed S4. A generic S1 pause in a two-step plan also passed.

Windows regression for the corrected v0.7.2 source passed: 119 focused tests in 10.73 seconds, all six recovery cases collected in 0.22 seconds, and 4,308 full-suite passes with 20 skips in 114.73 seconds. These are developer-reported native Windows results. The local workspace still lacks pytest. Live Studio recovery after S3 completed through S4, and separate-process readback verified both attempts, all four completed steps, and all four lineage/digest comparisons.

## Windows acceptance

Install the v0.7 package over v0.6.3 using its README_INSTALL.md and apply both test collection corrections described below. Use the same working model profile. In a disposable Studio place, put three ModuleScripts named Checkpoint, CheckpointTwo, and CheckpointThree directly under ServerScriptService. Keep the hierarchy and their source stable between attempts.

From server, run the focused and full regression:

```powershell
rpy -m pytest -q tests/test_inspection_read_recovery.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py
rpy -m pytest -q
```

Create a copy of the existing checkpoint database for a new four-step job:

```powershell
$sourceDb = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection\checkpoints.sqlite3"
$recoveryDb = Join-Path (Split-Path -Parent $sourceDb) ("read-recovery-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath $sourceDb -Destination $recoveryDb
$recoveryGoal = "Plan exactly four read-only inspect steps. S1 inspects ServerScriptService. S2 depends on S1 and reads Checkpoint. S3 depends on S2 and reads CheckpointTwo. S4 depends on S3 and reads CheckpointThree. These are observed ModuleScripts. Use exactly one read per step. The Bridge is paired and no operator decision is needed, so return an empty open_questions array."
$recoveryArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--goal", $recoveryGoal, "--checkpoint-db", $recoveryDb, "--tokens-per-call", "4096", "--output-tokens", "16384", "--select-observed-modules")
rpy .\try_grounded_inspection_run.py @recoveryArgs --durable-job --pause-after-step S3
```

Copy the new job ID, pair the Bridge, and press Enter. At `S3 checkpoint saved`, press Ctrl+C. Resume using the same profile and arguments, then pair with the new token:

```powershell
$recoveryJobId = Read-Host "Paste the new interrupted job ID"
rpy .\try_grounded_inspection_run.py @recoveryArgs --resume-job "$recoveryJobId"
$job = rpy .\try_read_only_executor.py --checkpoint-db "$recoveryDb" --show-job "$recoveryJobId" | ConvertFrom-Json
$job.attempts | Format-Table ordinal, status, run_id, run_status
$oldRun = rpy .\try_read_only_executor.py --checkpoint-db "$recoveryDb" --show-run ($job.attempts[0].run_id) | ConvertFrom-Json
$newRun = rpy .\try_read_only_executor.py --checkpoint-db "$recoveryDb" --show-run ($job.attempts[-1].run_id) | ConvertFrom-Json
$newRun.historical_steps | Format-Table step_id, action_count
$newRun.discovery_checkpoint.refreshed_from_run_id -eq $oldRun.run_id
$newRun.s2_checkpoint_sha256 -and ($newRun.s2_checkpoint_sha256 -eq $oldRun.s2_checkpoint_sha256)
$newRun.read_checkpoint_sha256.S3 -and ($newRun.read_checkpoint_sha256.S3 -eq $oldRun.read_checkpoint_sha256.S3)
$newRun.discovery_checkpoint.model_plan_sha256 -and ($newRun.discovery_checkpoint.model_plan_sha256 -eq $oldRun.discovery_checkpoint.model_plan_sha256)
```

Expect an interrupted first attempt and a completed second attempt. The resumed run should contain S1 through S4 with one action per step and four cumulative model calls. All four comparisons should return True.

Human decision recovery and uncertain write reconciliation remain open in Step 20.

## v0.7.1 test collection correction

The first Windows v0.7 focused pytest command stopped during collection because the new recovery test used a bare sibling-module import. v0.7.1 changes it to `from tests.test_read_only_executor_http import TOKEN, answer, pair, post`, matching the repository's `tests` package. No application or schema change is involved.

The earlier direct harness added `tests/` to the import path and masked this problem. The corrected check imports the package without that path addition and directly exercises all six recovery scenarios. Full pytest and native Windows acceptance remain pending. Install the v0.7.1 test-file hotfix over v0.7 and rerun the focused and full commands above before the live recovery validation.

## v0.7.2 parametrization correction

The Windows v0.7.1 focused command exposed a second collection error: pytest forbids default values on parametrized arguments. The corrected signature is `def test_resume_after_s3_revalidates_every_saved_read(tmp_path, mode, step_count, pause_at):`. Keep the v0.7.1 package-qualified helper import.

An AST check confirmed that all six cases have no parameter/default conflict. Earlier direct invocation bypassed pytest collection and missed this defect. Real pytest is unavailable in the local environment and installation failed, so no pytest pass is claimed. Next run the focused command with `--collect-only`, then the focused suite and full suite before native recovery validation. This change affects the test signature only.


## Windows v0.7.2 regression accepted

The developer reported GitHub up to date and successful Windows validation after both test collection corrections:

- Focused checkpoint, job, executor, HTTP, and recovery suite: **119 passed in 10.73 seconds**.
- Recovery test collection: **6 tests collected in 0.22 seconds**, covering matching four/eight-step recovery, changed evidence, tampering, a checkpoint gap, and a later decision.
- Full regression: **4,308 passed, 20 skipped in 114.73 seconds**.

This resolves the import and parametrization collection failures. It does not yet establish live Studio recovery after S3. Next use the copied-database four-step validation above, interrupt at the S3 checkpoint, resume with fresh pairing, and reopen both attempts to compare the predecessor, plan, S2, and S3 digests. No application source changes are needed for this validation.

## Windows S3 resume completed through S4

On 2026-11-07, the developer interrupted the live four-step job at `S3 checkpoint saved`, resumed the same job with fresh Bridge pairing, and received a completed outcome for S1 through S4.

- Job ID: `871b0802-dfc8-4b49-91c1-e9287803ede9`.
- Interrupted attempt ID: `0d05ee6e-52aa-465c-8d18-e85b52900c3d`.
- Completed attempt ID: `bea9a565-bdfa-409d-8600-c28a37727055`.
- Completed run ID: `6ab2971d-4c43-4fb5-ba6b-0b12817321fc`.
- Four cumulative model calls, 16,384 reserved output tokens, and four reserved Studio actions.
- No open questions, planning failure, draft failure, read failure, stop step, or terminal failure reason was reported.

This verified live execution after S3 interruption. The subsequent separate-process readback below completes native acceptance of this read checkpoint recovery milestone. The full Step 20 issue remains open for human decision recovery and write reconciliation.

## Windows S3 recovery readback accepted

On 2026-11-07, the developer reopened job `871b0802-dfc8-4b49-91c1-e9287803ede9` and both linked runs through separate CLI invocations:

| Attempt | Status | Run ID | Run status |
| --- | --- | --- | --- |
| 1 | interrupted | `86a6c9b6-031c-4065-990d-8f44dc3a89b9` | unfinished |
| 2 | completed | `6ab2971d-4c43-4fb5-ba6b-0b12817321fc` | completed |

The completed run retained S1, S2, S3, and S4 with exactly one action each. All four readback comparisons returned `True`: the predecessor link, S2 checkpoint digest, S3 checkpoint digest, and saved model-plan digest.

Together with the accepted Windows regression (119 focused passes and 4,308 full-suite passes with 20 skips), this completes native acceptance of the v0.7.2 read checkpoint recovery milestone. The live acceptance covers recovery after S3 in a four-step plan. Eight-step recovery remains covered by deterministic tests rather than a native Studio run. Human decision recovery, broader job state, and uncertain write reconciliation remain separate open work in Step 20.
