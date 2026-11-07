# Step 20 operator question review v0.8

[Documentation index](../README.md) · [Accepted read checkpoint recovery](READ_CHECKPOINT_RECOVERY.md) · [Step 20 issue](https://github.com/HabibX34/RobloxAI/issues/23)

## Scope and behavior

This candidate adds an explicit review path for model-planned inspection jobs blocked on pre-inspection planning questions. The blocked attempt preserves the validated plan, bounded questions, and model reservations. `--show-job` exposes stable question IDs such as Q1 and Q2. A local operator supplies a UTF-8 JSON answer file and starts a new attempt using `--answer-questions JOB_ID --answers-file FILE`.

The same job intent, scope, policy fingerprint, model configuration, and budget settings must be supplied. The job's existing OS lock protects the claim and answers are committed before the next provider request. Prior clarification rounds are carried into the next planning context within its bound. The original model reservations are restored and every replanning reservation is persisted before dispatch to the provider.

Answers are task clarifications. They are never approval grants, script source evidence, independently attested identity, or authority to dispatch an action. The new plan must pass the existing parser. A fresh Bridge session supplies observations, and every action still passes scope, grounding, and policy checks. New questions block again. Completed jobs refuse further review.

Schema 8 adds question-plan and answer-provenance tables to the dedicated checkpoint database. Answer history records the source run, context digest, timestamp, fixed operator-file provenance, and pre-planning reservations. Existing schemas 1–7 remain readable. Empty schema-8 question tables can be downgraded transactionally. Downgrade is refused once question history exists.

## Boundaries still open

- Only questions recorded by v0.8 before any Studio dispatch are reviewable. Existing v0.7.2 blocked runs lack the new question checkpoint.
- The existing three-attempt job limit applies across question rounds, restart, and resume.
- Every saved question must receive exactly one answer. Files are limited to 16 KiB, at most 12 Q-number keys, and 500 characters per nonempty answer. Duplicate IDs are refused. The complete clarification context is bounded.
- A failed or interrupted replanning request before a new run checkpoint cannot be automatically replayed. Its reservation is preserved. Ordinary restart cannot reset that review budget. General uncertain-provider recovery remains open.
- This is pre-inspection clarification recovery. Outstanding tool approval grants, mid-run human decisions, scope expansion, write reconciliation, and the complete autonomous action/test loop remain separate work.

## Local validation and pending acceptance

Fourteen tests ran through real standard-library unittest collection and passed. They cover durable pending prompts and answers, exact answer coverage, changed-intent refusal, normal-restart refusal, plan and answer tampering, prior-dispatch refusal, cumulative budgets, pre-provider reservation on failure, interrupted review fencing, follow-up question lineage, input bounds, schema migration/rollback/downgrade, CLI argument validation, and fresh authenticated loopback reads.

Twenty-two earlier recovery scenarios passed by direct execution, along with schema/history migration checks. A real subprocess CLI simulation with synthetic Ollama and Studio peers verified blocked history, explicit answers, fresh pairing, S1/S2 completion, cumulative reservations, separate-process answer readback, and completed-job refusal.

Local validation used pip's vendored requests as a temporary dependency adapter. No test-framework shim was used for the new unittest suite or CLI simulation. The adapter is excluded from the deliverable. Full pytest remains unavailable in the local workspace. Windows v0.8.1 regression passed after the SQLite cleanup correction: 14 warning-strict unittest tests, 133 focused pytest passes with 15 passing subtests, and 4,322 full-suite passes with 20 skips and 15 passing subtests. Native question-review acceptance remains pending. The preceding v0.7.2 native recovery milestone remains accepted.

## Install and regression

Install v0.8 and its v0.8.1 cleanup correction, then apply the v0.8.2 clarified-planning update before repeating native acceptance. From server:

```powershell
rpy -m unittest -v tests.test_inspection_question_review
rpy -m pytest -q tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py
rpy -m pytest -q
```

The Windows results below verify all 14 new unittest tests and the focused/full pytest suites. Native validation is the next check.

## Native Windows question review

Use the same working model profile and disposable Studio fixture with an observed ModuleScript under ServerScriptService. Keep this PowerShell window open for the following commands. Copy the existing checkpoint database:

```powershell
$sourceDb = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection\checkpoints.sqlite3"
$questionDb = Join-Path (Split-Path -Parent $sourceDb) ("question-review-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath $sourceDb -Destination $questionDb

$questionGoal = "Before choosing the script to read, ask me which ModuleScript should be selected. I have not chosen yet. Plan exactly two read-only inspect steps: S1 inspects ServerScriptService, and S2 depends on S1 and reads the selected observed ModuleScript. Preserve this unresolved operator choice in open_questions."
$questionArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--goal", $questionGoal, "--checkpoint-db", $questionDb, "--tokens-per-call", "4096", "--output-tokens", "16384", "--select-observed-modules")

rpy .\try_grounded_inspection_run.py @questionArgs --durable-job
```

Pair the Bridge and press Enter. For this acceptance scenario, the initial outcome must be blocked/open_questions with zero reserved Studio actions. If the model proceeds without questions or fails planning, that run does not validate question review. Report the outcome rather than treating it as accepted.

Read the saved questions and enter the operator's answers locally:

```powershell
$questionJobId = Read-Host "Paste the blocked Inspection job ID"
$before = rpy .\try_read_only_executor.py --checkpoint-db "$questionDb" --show-job "$questionJobId" | ConvertFrom-Json
$questions = $before.attempts[-1].planning_questions
if (-not $questions) { throw "This job did not save reviewable planning questions." }

$operatorAnswers = [ordered]@{}
foreach ($question in $questions.PSObject.Properties) {
    Write-Host "$($question.Name): $($question.Value)"
    $operatorAnswers[$question.Name] = Read-Host "Your answer"
}
$answersFile = Join-Path (Split-Path -Parent $questionDb) ("operator-answers-" + $questionJobId + ".json")
$operatorAnswers | ConvertTo-Json | Set-Content -LiteralPath $answersFile -Encoding utf8

rpy .\try_grounded_inspection_run.py @questionArgs --answer-questions "$questionJobId" --answers-file "$answersFile"
```

For a question asking which module to read, an appropriate test-fixture answer is `Any observed ModuleScript is acceptable. Proceed within ServerScriptService.` Answer the questions actually saved by the model. Pair with the new token and press Enter. A simple successful review should complete S1/S2 with three cumulative model calls and 12,288 reserved output tokens: original planning, revised planning, and one module selection.

Verify provenance and preserved history through separate CLI processes:

```powershell
$after = rpy .\try_read_only_executor.py --checkpoint-db "$questionDb" --show-job "$questionJobId" | ConvertFrom-Json
$after.attempts | Format-Table ordinal, status, run_id, run_status
$review = $after.attempts[-1].question_review
$review | ConvertTo-Json -Depth 6
$review.source_run_id -eq $before.attempts[-1].run_id
$review.can_authorize_execution -eq $false

$answeredRun = rpy .\try_read_only_executor.py --checkpoint-db "$questionDb" --show-run ($after.attempts[-1].run_id) | ConvertFrom-Json
$answeredRun.historical_steps | Format-Table step_id, action_count
$answeredRun.job_state | ConvertTo-Json -Depth 4
```

Expect a blocked first attempt followed by a completed second attempt, correct explicit answers, `operator_answer_file` provenance, and both comparisons returning True. The successful run should have one action per step, no outstanding questions, and cumulative reservations. The review record's reservation counters cover replanning. The linked run's job_state includes subsequent drafting reservations. Do not publish pairing tokens, private answer text, or private script contents.

## Windows v0.8 cleanup failure and v0.8.1 correction

The 2026-11-07 Windows run exposed four test cleanup failures: `test_empty_schema8_migration_and_rollback_preserve_history`, `test_prior_action_prevents_question_review`, `test_tampered_answer_provenance_is_refused_on_readback`, and `test_tampered_plan_is_refused_without_new_attempt`. The unittest run reported 14 tests with four errors. Focused pytest reported **4 failed, 129 passed, 15 subtests passed in 11.60 seconds**. No full-suite result was supplied in this attachment.

All four failures were `WinError 32` during temporary-directory deletion, accompanied by unclosed SQLite connection warnings. The direct test connections used SQLite's transaction context manager, which commits or rolls back but does not close the handle. Application checkpoint transactions already use explicit closing.

v0.8.1 replaces only `server/tests/test_inspection_question_review.py`. Its four direct connections use `with closing(sqlite3.connect(self.path)) as db, db:`, so transaction handling completes before the connection closes. No application code or schema changes are included.

Local validation passed all 14 unittest tests with ResourceWarning treated as an error. A separate connection tracker retained references and detected four explicit-close failures in v0.8 and zero in v0.8.1 across the same 14 cases. This verifies deterministic handle release independently of garbage collection. An actual Windows rerun remains pending.

After installing the test-file hotfix over v0.8, run:

```powershell
rpy -W error::ResourceWarning -m unittest -v tests.test_inspection_question_review
rpy -m pytest -q tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py
rpy -m pytest -q
```

Keep native question-review acceptance pending until regression and the live scenario pass.

## Windows v0.8.1 regression accepted

On 2026-11-07 the developer supplied successful Windows results after the explicit SQLite connection cleanup fix:

- Warning-strict unittest: **14 tests passed in 0.930 seconds** using `-W error::ResourceWarning`.
- Focused pytest: **133 passed, 15 subtests passed in 11.65 seconds**.
- Full pytest: **4,322 passed, 20 skipped, 15 subtests passed in 116.36 seconds**.

The four Windows cleanup failures are resolved by this rerun. Native question-review acceptance is still pending: create a new question-blocked job, supply explicit answers, pair again, complete fresh reads, and reopen the source/answer provenance using the commands above. No application changes or repeat regression are required before this live validation.

## Native pending questions persisted

On 2026-11-07, the developer's new Windows job `93cbebf1-f140-4973-92c0-aff73be9e7db` stopped with `blocked` / `open_questions` before Studio dispatch. The run recorded two planning questions, one model call, 4,096 reserved output tokens, no completed steps, and zero reserved Studio actions. No planning, draft, or read failure was reported.

The developer reopened the job through `--show-job` and retrieved both stable IDs Q1 and Q2. The source attempt is `bd697c52-e0dd-4686-a0b2-390763ae1b85`; its blocked run is `5ace2909-7f27-4042-9a34-3d5fc14cc803`.

This verifies native blocking and saved-question readback. Answer-file submission, the reviewed attempt, fresh read completion, and answer-provenance readback remain pending. Every saved question requires a nonempty answer. A blank Read-Host response must be corrected in the operator answer mapping before saving it. No private answer contents are recorded here.

## Native reviewed attempt blocked again and v0.8.2 candidate

The operator submitted nonempty answers for both saved questions of job `93cbebf1-f140-4973-92c0-aff73be9e7db`. Reviewed attempt `63086e3f-64a9-4512-90e6-f67cc0bec5d7`, run `deeba704-f72f-46bf-a7de-73da0cf77968`, remained blocked/open_questions because the model repeated the module-choice question. It preserved two cumulative model calls, 8,192 reserved tokens, and zero Studio actions. This is a native safe-stop result, not successful reviewed execution. No private answer contents are published here.

Code inspection found that operator answers were appended only to project reference context, while the current request still instructed the model to ask the operator. This is a plausible contributor to the repeated question, not a proven model-internal cause. v0.8.2 places the complete recorded clarification lineage in the current follow-up request and frames the original objective as the prior request. It explicitly retains genuinely unresolved questions. It never clears questions automatically or grants action authority. Scope, policy, schema, token reservations, and attempt limits are unchanged.

All 14 warning-strict unittest tests passed locally after this change, including assertions that answers are in the current request rather than project reference data. The synthetic subprocess CLI flow passed. Full pytest and native v0.8.2 validation remain pending.

Do not retry the old job for completion acceptance: only 4,096 output tokens remain, while revised planning and module selection need two allocations. Changing its budget settings would also fail the intent check. Preserve it as history. Create a new job after v0.8.2 installation with a 16,384-token total limit, leaving the per-call limit at 4,096. Use exactly those settings throughout that job. Three successful planning/selection allocations still reserve 12,288 tokens; the extra capacity permits one additional clarification round within the existing three-attempt limit. Rerun the regression commands above before repeating the live scenario.

## Fresh v0.8.2 native question checkpoint

On 2026-11-07 the developer created job `be14faa3-02d4-46f5-b271-fe3608d39eb0` using a 16,384-token total budget and 4,096 tokens per call. Initial attempt `f5e3d5ec-1f59-4a9c-89e9-74baf7d0e94b`, run `30b2ea74-20b5-4f68-812b-afa8b17992cd`, stopped at blocked/open_questions with two questions, one model call, 4,096 reserved output tokens, no completed steps, and zero Studio actions. No planning, draft, or read failure was reported.

This verifies the new job's initial question checkpoint only. Next retrieve the questions using this new job ID, provide explicit nonempty answers, and submit them using the same arguments. Reviewed execution and provenance readback are pending. No v0.8.2 Windows regression output has been supplied in this update.

## v0.8.2 delegated choice remained blocked

On 2026-11-07, the developer submitted explicit answers for both questions of job `be14faa3-02d4-46f5-b271-fe3608d39eb0`. Reviewed attempt `5f664c28-faa8-4da5-82e1-3574c1598aa6`, run `40df605f-9dd4-4850-ba5e-894facffab44`, still returned blocked/open_questions with one question requesting a specific ModuleScript. The outcome retained two cumulative model calls, 8,192 reserved output tokens, no completed steps, and zero Studio actions. No planning, draft, or read failure was reported.

The active-follow-up prompt change has therefore not established native success for a delegated module choice. No questions will be cleared automatically. One attempt and 8,192 tokens remain in this job. The next bounded validation uses an explicit choice of the existing Checkpoint fixture, conditioned on fresh S1 observation of the exact path as a ModuleScript inside scope. This is a more specific operator clarification, with no change to goal, policy, model settings, token limits, or schema. A successful third attempt should use four cumulative model calls, 16,384 reserved tokens, and two Studio reads. If it blocks or fails, retain the outcome for diagnosis rather than retrying this exhausted job.

Native completion, separate-process answer provenance, and v0.8.2 Windows regression evidence remain pending. No private answer contents are recorded here.

## Third native question attempt exhausted; explicit continuation candidate

Job `be14faa3-02d4-46f5-b271-fe3608d39eb0` used its third attempt `d8dd6f33-fdfe-43c9-845f-e8cca22ccf53` and returned blocked/open_questions in run `a3a48cc4-e3b4-44d1-ab9c-e9d61f65dc6c`. The new question concerned runtime existence/class of the selected fixture path. It retained three cumulative model calls, 12,288 reserved output tokens, no completed steps and zero Studio actions. The job has reached its three-attempt limit. Free-text native question resolution remains unaccepted.

The [v0.9 explicit module continuation candidate](EXPLICIT_MODULE_REVIEW.md) introduces an operator-selected, recorded S1/S2 continuation. It requires answers for all saved questions and an explicit path flag, then checks fresh hierarchy evidence rather than asking another planning question about path existence. It preserves the source question/answer history and all current dispatch checks. Schema 9 records the choice and restores it during checkpoint resume. Local validation passed 24 warning-strict unittest tests and the synthetic CLI flow using only one initial model call. Windows regression and native acceptance remain pending. Use a fresh job; exhausted jobs are not revived.
