# Step 20 explicit module review v0.9

[Documentation index](../README.md) · [Question review history](OPERATOR_QUESTION_REVIEW.md) · [Read checkpoint recovery](READ_CHECKPOINT_RECOVERY.md) · [Step 20 issue](https://github.com/HabibX34/RobloxAI/issues/23)

**Status: Windows regression and native explicit-module continuation accepted on 2026-11-07.** General free-text question resolution and broader approval recovery remain open.

## Why this candidate exists

The native v0.8.2 job asked another environment question even after the operator supplied an exact fixture path. Its third attempt ended blocked/open_questions with three cumulative model calls, 12,288 reserved output tokens, and zero Studio actions. The job reached its three-attempt limit. General model-led question resolution is not accepted.

A question about whether a path exists should be checked through fresh hierarchy evidence. This candidate offers an explicit operator-selected continuation for the narrow, already-validated S1 then S2 inspection plan. It does not depend on another planning response to accept the operator's path choice.

## Explicit continuation and retained checks

The operator must provide answers for every saved question and the new `--review-module PATH` option together with `--answer-questions JOB_ID --answers-file FILE`. The saved source plan must contain exactly two inspection steps, S1 followed by dependent S2. The source must still be a question-blocked run with no prior Studio dispatch.

The operator command selects a deterministic continuation of that inspected plan shape. Trusted code builds a separate resolved plan while preserving the original pending questions and answer history. This is distinct from silently removing questions from ordinary model replanning. Without the new flag, unanswered/new model questions continue to block as before.

S1 collects fresh hierarchy evidence. S2 is registered for exactly the operator-selected path only when an untruncated hierarchy freshly observes it as a ModuleScript strictly within the chosen root. A missing target, changed class, incomplete hierarchy, out-of-scope path, damaged context or changed current intent prevents continuation. The script receipt must still report the expected class and validate its source digest.

The current job fingerprint, policy, scope, budgets, paired session, action validation, stop controls and read-only dispatcher remain in force. Neither the answer record nor the path record grants execution authority or independently attests Studio identity. No write capability is added.

The continuation makes no new model request. A fresh job that spent one call planning should still report one cumulative model call and 4,096 reserved output tokens after S1/S2 complete. It reserves two Studio read actions. A resume after interruption at S1 restores the exact chosen target and repeats fresh evidence checks, without asking the model to select another module.

## Schema and compatibility

Schema 9 adds a separate module-choice table. Each choice records its attempt, source question run, target, and a digest bound to job intent and source plan. Existing schema-8 question answer digests retain their representation. Existing schemas 1–8 remain readable. Empty choice tables can be downgraded transactionally. Downgrade refuses to discard choice history.

Job history reports `operator_module_choice`, including target, source question run, context digest, mode, and `can_authorize_execution: false`. A resumed attempt carries a separately bound choice record. Ordinary restart is refused for this continuation; checkpoint resume is required. Existing attempt limits and terminal-outcome refusals are preserved.

Install the seven-file v0.9 package over v0.8.2 using its README and compatibility checker. Source is delivered for operator installation. Documentation is published directly on GitHub.

## Validation

Local standard-library unittest ran **24 tests** with ResourceWarning treated as an error. This includes ten new explicit-choice tests and fourteen existing question-review tests. Matching evidence and exact-target resume passed. Missing/changed/truncated hierarchy, a changed script class, changed intent, tampered target, unanswered questions, incompatible plan shape and out-of-scope requests were refused. Schema/history migration through versions 9 to 1, rollback, and used-choice downgrade refusal passed.

A real subprocess CLI simulation with synthetic Ollama and Studio peers passed question blocking, explicit answers/path submission, fresh pairing, S1/S2 completion, one initial model call only, answer/choice readback and terminal-job refusal. Package compatibility checks and patch reconstruction passed.

A temporary local adapter supplied pip's vendored requests. No test-framework shim was used for these unittest or CLI checks. The adapter is excluded from the package. Full pytest is unavailable locally. The subsequent Windows regression and native explicit-module continuation results below are accepted. Native recovery after S1 for this typed mode is covered by deterministic tests rather than a reported live interruption run. General free-text question resolution remains unaccepted.

## Windows regression commands

From server after installation:

```powershell
rpy -W error::ResourceWarning -m unittest -v tests.test_inspection_module_review tests.test_inspection_question_review
rpy -m pytest -q tests/test_inspection_module_review.py tests/test_inspection_question_review.py tests/test_inspection_checkpoint_store.py tests/test_inspection_job.py tests/test_inspection_read_recovery.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py
rpy -m pytest -q
```

## Native Windows validation

Use the same working model profile and a disposable Studio place with the Checkpoint ModuleScript. Keep the PowerShell window open. Preserve exhausted job `be14faa3-02d4-46f5-b271-fe3608d39eb0` as history; do not try to revive it.

Create a copied database and a new job:

```powershell
$sourceDb = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection\checkpoints.sqlite3"
$typedDb = Join-Path (Split-Path -Parent $sourceDb) ("module-review-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
Copy-Item -LiteralPath $sourceDb -Destination $typedDb

$typedGoal = "Before choosing the script to read, ask me which ModuleScript should be selected. I have not chosen yet. Plan exactly two read-only inspect steps: S1 inspects ServerScriptService, and S2 depends on S1 and reads the selected observed ModuleScript. Preserve this unresolved operator choice in open_questions."
$typedArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--goal", $typedGoal, "--checkpoint-db", $typedDb, "--tokens-per-call", "4096", "--output-tokens", "16384", "--select-observed-modules")
rpy .\try_grounded_inspection_run.py @typedArgs --durable-job
```

Pair and start. The first result must be blocked/open_questions with zero Studio actions to exercise this review scenario. Retrieve and explicitly answer every actual saved question:

```powershell
$typedJobId = Read-Host "Paste the NEW blocked Inspection job ID"
$before = rpy .\try_read_only_executor.py --checkpoint-db "$typedDb" --show-job "$typedJobId" | ConvertFrom-Json
$questions = $before.attempts[-1].planning_questions
if (-not $questions) { throw "This job did not save reviewable questions." }
$operatorAnswers = [ordered]@{}
foreach ($question in $questions.PSObject.Properties) {
    Write-Host "$($question.Name): $($question.Value)"
    $operatorAnswers[$question.Name] = Read-Host "Your answer (must not be blank)"
}
$typedAnswers = Join-Path (Split-Path -Parent $typedDb) ("module-answers-" + $typedJobId + ".json")
$operatorAnswers | ConvertTo-Json | Set-Content -LiteralPath $typedAnswers -Encoding utf8

rpy .\try_grounded_inspection_run.py @typedArgs --answer-questions "$typedJobId" --answers-file "$typedAnswers" --review-module "ServerScriptService/Checkpoint"
```

Pair afresh. The explicit path supplies the selected module; its existence/class is established by S1, not by the answer text. No private answer contents or pairing tokens should be published. Expected successful outcome: S1 and S2 completed, two reserved Studio actions, one cumulative model call, 4,096 reserved output tokens, no open questions or failures. If the source job consumed more calls before this review, its counters remain cumulative rather than reset.

Read back the durable records:

```powershell
$after = rpy .\try_read_only_executor.py --checkpoint-db "$typedDb" --show-job "$typedJobId" | ConvertFrom-Json
$after.attempts | Format-Table ordinal, status, run_id, run_status
$choice = $after.attempts[-1].operator_module_choice
$review = $after.attempts[-1].question_review

$choice.question_run_id -eq $before.attempts[-1].run_id
($choice.target -join "/") -eq "ServerScriptService/Checkpoint"
$choice.can_authorize_execution -eq $false
$review.source_run_id -eq $before.attempts[-1].run_id
$review.can_authorize_execution -eq $false

$completed = rpy .\try_read_only_executor.py --checkpoint-db "$typedDb" --show-run ($after.attempts[-1].run_id) | ConvertFrom-Json
$completed.historical_steps | Format-Table step_id, action_count
$completed.job_state | ConvertTo-Json -Depth 4
```

Expect a blocked then completed attempt, five True comparisons, and one action each for S1/S2. Record the native output and regression results before acceptance. General free-text question resolution, broader human approval recovery, uncertain provider recovery and write reconciliation remain open.

## Windows v0.9 regression accepted

The attached developer Windows output verifies:

- Warning-strict unittest: **24 tests passed in 2.704 seconds**.
- Focused pytest: **143 passed, 18 subtests passed in 14.67 seconds**.
- Full pytest: **4,332 passed, 20 skipped, 18 subtests passed in 115.51 seconds**.

## Native explicit module continuation and readback accepted

On 2026-11-07, the developer created job `a4ef5142-a6f1-43ff-8a55-8155265260e4` against a copied checkpoint database. Its first attempt stopped on two pending questions with one model call, 4,096 reserved output tokens, and zero Studio actions. Explicit answers and an operator-selected module path were submitted under the same job configuration, followed by fresh Bridge pairing. The reviewed attempt completed S1 and S2 without another model call.

| Attempt | Attempt ID | Run ID | Outcome |
| --- | --- | --- | --- |
| 1 | `5622ccdf-10fa-4c1a-9ab9-d7a62c5edc83` | `4280dc9f-8fb6-4b84-8552-ed4de60f9a73` | blocked/open_questions |
| 2 | `45c94819-e4f6-4036-98ac-2421c6d7a276` | `5b504f04-202a-4c99-a213-896747ec2e7e` | completed |

The completed output reported one cumulative model call, 4,096 reserved tokens, two Studio actions, no open questions, and no planning, draft, read or terminal failure reason. Separate CLI readback verified blocked then completed attempts and one saved action each for S1/S2. The run job_state preserved one call and 4,096 reserved tokens out of 16,384, with no unresolved questions.

All five readback comparisons returned `True`: the module-choice source question run, the exact fixture target, the non-authorizing choice marker, the answer-review source run, and the non-authorizing answer marker. This completes acceptance of this bounded explicit-module continuation milestone. It does not establish general model-led free-text resolution, broader approval grants, or write authority. Those remain open in Step 20. No private answer text, pairing token or script contents are recorded here.

## Next decision type: durable operator stop

The [v0.10 durable stop candidate](DURABLE_JOB_STOP.md) adds a persisted operator stop for inspection jobs, observed at model/read boundaries and preventing later restart, resume or question review. It preserves the accepted v0.9 milestone. Windows v0.10 regression and native acceptance remain pending.
