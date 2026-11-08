# Steps 19–20: review-dependent inspection and recovery v0.15

## Source-sync confirmation — 9 November 2026

The earlier pending source-sync item is resolved. GitHub commit `b6d5940fc80d5829cc29f1bde8fe525f0439718d` matches all eleven v0.15 payload paths and all six v0.16 connection-evidence paths; all 356 relevant server/plugin source blobs match the tested candidate after LF normalization. The developer also supplied the accepted v0.16 Windows full regression: 4,535 passed, 20 skipped, 146 passing subtests in 171.27s. Existing v0.15 native approved-review interruption/resume/readback acceptance is unchanged. Step 18's separate native V2 connection gate remains open; see [the current connection guide](../STEP18/18.5/V2_CONNECTION_EVIDENCE.md).

Prepared 8 November 2026 (Asia/Riyadh) against GitHub `f0308a39933bf1451a4aad3f5bb95718a93060e3`. All **346** relevant baseline source blobs matched GitHub, including all eleven accepted [v0.14 payload files](INTERRUPTIBLE_TRANSPORTS.md).

**v0.15 local Windows regression and native approved-review recovery/readback are accepted from developer-supplied results. v0.15 source sync is verified at `b6d5940fc80d5829cc29f1bde8fe525f0439718d` (9 November 2026).** The candidate was delivered as one ZIP; assistant source was not pushed. The accepted v0.14 source sync is verified. This advances the shared operation/prerequisite and decision-recovery work in Batch 2; Steps 18–20 remain open.

## Concrete behavior and trust boundaries

The opt-in `--review-followup` extends the existing deterministic read/report-review preset into S1 hierarchy → S2 observed module read → S3 explicit report review → S4 a different observed ModuleScript read within the same scope.

The read executor now recognizes a current typed review completion when validating an inspect step's dependencies. It uses the same report-review adapter/ApprovalService and registered orchestrator; an unrelated adapter or fabricated read receipt cannot satisfy the review. The report subject binds the observed S1/S2 prefix, plan and policy; the later S4 receipt is not silently added to an already accepted subject.

Review is a workflow prerequisite, not a capability or action/write grant. The follow-up still requires current policy, scope, budget, stop/deadline, fresh class/source checks and current dependencies before dispatch and before accepting completion. Rejection, malformed/old confirmation, review expiry, evidence drift or policy denial cannot release S4. Explicit review still occurs in both approval preferences.

`observed_reads` adds source-free step/operation/target/outcome metadata to this mode's CLI summary. Completed steps are displayed in plan order. Read completion rows remain S1/S2/S4, with S3 represented by its typed decision; review is not counted as a Studio action.

## Recovery and storage

- Pending and approved review history remains durable. Recovery repeats the authenticated reads and issues a NEW review request even after a previous approval was committed. No saved decision is imported as authority.
- A single shared validator recognizes only the accepted three-step terminal preset or the exact four-step follow-up chain. Unsupported graphs, a saved dependency bypass, missing review history and mixed-prefix gaps refuse continuation.
- Existing schema 13 already represents this history; no schema or plugin change is needed. A read checkpoint may span S3 only alongside a valid original scheduled review/evidence record.
- The one new dispatch recovery allowance is a started, unfinished S4 `studio.read_script` with an unattended policy observation after verified S3. The old decision is not a success receipt. Fresh reads/review are required before repeating this strictly read-only operation, and the original action reservation stays charged.
- A crash after S4 checkpoint commit but before run finalization revalidates that saved S4 action and source too. Missing or changed source blocks completion.
- Default inspection-only and terminal-review behavior remains accepted. Original intent/configuration, ownership, attempt limits, cumulative deadline, cancellation and history safeguards remain active. The frozen Bridge source is unchanged.
- This does not implement arbitrary mid-run questions, action-grant restoration, uncertain-write replay, a test capability or an edit/repair loop.

## Files delivered together

**Eleven files: four new, seven replacements.**

New:
- `server/app/services/inspection_review_workflow.py`
- `server/tests/test_midrun_review.py`
- `server/tests/test_midrun_review_http.py`
- `server/tests/test_midrun_review_cli.py`

Replacements:
- `server/app/services/grounded_inspection_run.py`
- `server/app/services/inspection_job.py`
- `server/app/services/operation_adapters.py`
- `server/app/services/read_only_executor.py`
- `server/app/storage/inspection_checkpoint_store.py`
- `server/app/storage/inspection_schedule_store.py`
- `server/try_grounded_inspection_run.py`

ZIP: `RobloxAI_Steps19_20_Midrun_Review_v0.15.zip`, **94,135 bytes**. SHA-256: `0876648b977b9b0de46286d8e61f40475fd14aac458bc60a3e8d7475f4c43d95`.

The read-only compatibility checker accepted baseline/candidate bytes, rejected intentional drift and verified the review patch reconstructs all eleven payload files exactly. The ZIP includes the manifest/checker, installation instructions, review patch, local validation evidence and native guide.

## Local verification

- Full Linux/Python 3.12/pytest 9.2.0: **4,525 passed, 2 skipped, 112 passing subtests in 110.25s**.
- Focused regression: **353 passed, 109 passing subtests in 39.09s**.
- Warning-strict unittest: **26 tests passed in 9.187s**.
- `git diff --check` passed; final package bytes match the tested source.
- Actual Python CLI subprocesses recovered from pending review, approved review, abrupt host loss during S4 and abrupt exit after S4 checkpoint commit. Separate CLI history queries verified fresh request lineage, mixed scheduled completion and preserved accounting. Old approval-phrase replay was refused.
- Further tests covered both approval preferences, current policy denial, source/class/evidence drift, expiry, durable stop, original deadline/action exhaustion, fake read-as-review completion, missing decision history, a saved graph bypass and read-prefix gaps.
- These tests used synthetic local HTTP peers and temporary journals. No native Studio, Luau execution, production write or independent Studio identity attestation occurred here. Local Windows regression and native approved-review recovery/readback are accepted as recorded below; v0.15 source sync is verified at `b6d5940fc80d5829cc29f1bde8fe525f0439718d` (9 November 2026).

## Windows regression accepted — 8 November 2026

The developer supplied these local Windows results:

| Check | Result | Duration |
| --- | --- | --- |
| Warning-strict unittest: three new mid-run review modules | 26 tests passed | 13.987s |
| Focused pytest: the same three modules | 26 passed, 28 passing subtests | 14.14s |
| Full pytest | 4,507 passed, 20 skipped, 112 passing subtests | 162.27s |

Both the Linux and Windows full runs account for 4,527 ordinary test cases. The subprocess tests exercise mixed read/review crash recovery with synthetic peers; this is separate from native Studio acceptance.

GitHub main at `de51827cff3c50926db8b6358c7629ea651c7a5b` has not yet received v0.15: the four new payload files are absent and the seven replacement files still match the accepted v0.14 baseline. These are accepted developer-reported local Windows results, not execution of the current GitHub tree. v0.15 source sync is verified at `b6d5940fc80d5829cc29f1bde8fe525f0439718d` (9 November 2026).

**Native v0.15 approved-review interruption/resume and separate-process readback are now accepted**, with fresh reads/new review before S4, current actions 3/cumulative actions 5, zero model calls and fourteen True comparisons. See the native acceptance record below. No code fix or automated test rerun is requested for this documentation update. Earlier accepted v0.14 evidence is unchanged; Steps 18–20 remain open.

## Windows and native commands

Install all eleven payload files together over accepted, synced v0.14. The
new `--review-followup` flag requires `--review-inspection`, which already
requires deterministic discovery, durable step state and cumulative job limits.
The follow-up flag is part of the durable intent. Use a NEW job for this mode.
No schema or Studio plugin change is introduced. The frozen Bridge is unchanged.

The workflow is exactly:

1. S1 inspect the selected hierarchy.
2. S2 read the first observed ModuleScript in scope.
3. S3 explicitly review the current S1/S2 report.
4. S4 read one different, observed ModuleScript within the same scope, after
   rechecking the current review, policy, budget, stop and prerequisites.

This accepts a report as a workflow prerequisite; it does not grant a read
capability or authorize Studio writes. Existing policy is still the dispatch
boundary. The review subject covers the observed prefix, so adding S4 does not
silently alter the report already reviewed. Unsupported operations/graphs remain
refused. `require_approval=false` does not erase an explicitly requested review.

## Automated acceptance

From `server`:

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_midrun_review tests.test_midrun_review_http tests.test_midrun_review_cli
rpy -m pytest -q tests/test_midrun_review.py tests/test_midrun_review_http.py tests/test_midrun_review_cli.py
rpy -m pytest -q
```

The 26 new tests use actual Python subprocesses, local HTTP peers and temporary
SQLite journals. They cover pending/approved review interruption, abrupt host
loss while S4 awaits a reply, and abrupt exit after S4 checkpoint commit but
before run finalization. Each resume repeats reads and requires a fresh review.
They also cover old-phrase replay, missing/tampered decision history, mixed-prefix
gaps, a saved dependency bypass, changed saved source, class/evidence drift,
policy denial, both approval preferences, expiration, stop and action/time limits.
No Ollama installation, GPU, Studio or private script source is required by these
automated tests. Synthetic tests are not independent Studio identity attestation.

## Native approved-review recovery accepted — 8 November 2026

Native v0.15 approved-review interruption/resume and separate-process readback are accepted from developer-supplied evidence: the prior approval remains historical, fresh S1/S2 reads lead to a NEW review, S4 reads a different observed module, all S1–S4 complete, current actions 3/cumulative actions 5, zero model calls and all fourteen comparisons True.

| Evidence | Recorded value |
| --- | --- |
| Job | `16e9e469-8967-4a94-af08-ef4648d96182` |
| Interrupted attempt | `6505eda2-4d53-4092-bf23-660adcc13b71` |
| Original run (unfinished) | `9a8e9edf-9313-403b-adc7-315731fe0de4` |
| Completed attempt | `e257f03c-3c2d-48e1-9a5b-52772e21347d` |
| Completed run | `7ba8141a-fd57-4406-ab78-b5c5e85225c3` |
| Completed / reviewed steps | S1, S2, S3, S4 / S3 |
| S2 / S4 observed script target | ServerScriptService/Checkpoint / ServerScriptService/CheckpointThree |
| Current / cumulative read actions | 3 / 5 |
| Model calls / reserved output tokens | 0 / 0 |
| Model transport reports | empty (deterministic workflow) |
| Runtime phase / sequence | completed / 11 |
| Resumed schedule sequence | 8 |
| Separate CLI assertions | 14 True |

The first S3 report was approved and committed, then the operator interrupted at the saved-review checkpoint before S4. The second attempt refreshed both reads and required a different request with superseding lineage before the follow-up read. Readback confirmed both historical/current reviews approved, different request IDs, predecessor linkage, `can_authorize_execution: false`, all schedule steps verified, matching discovery lineage, matching saved S2 and plan digests, and an S4 checkpoint.

S4 selected another observed ModuleScript within the declared scope; it is not hard-coded to a particular fixture name. No planning, drafting or read failure was reported. The original cumulative deadline remained in effect, and runtime `quiescence_confirmed` remained false.

This accepts the documented mixed read/report-review recovery workflow, not a Studio write capability, independent Studio identity or remote model-quiescence proof. Source and execution remain distinct: **v0.15 source sync is still pending**. At checked main `e4977e98618ec73b00ca5f78a56cebfebf945f4e`, the four new payload paths are absent and seven replacement paths still contain the v0.14 baseline. These Windows/native results describe developer-reported local execution, not execution of that GitHub tree. Sync all eleven delivered files together; no code fix or extra test rerun is requested for this documentation-only update. Earlier v0.14/v0.13 acceptance remains unchanged. Steps 18–20 remain open.

The commands below remain as the reproducible native procedure.

## Native approved-review interruption and fresh review

Use the existing read-only Bridge and a disposable fixture containing at least
two observed ModuleScripts under ServerScriptService (for example the existing
Checkpoint and CheckpointTwo). Create/adjust fixtures manually if needed; this
workflow performs no Studio writes. Keep credentials and decision phrases local.

From `server`, initialize the entire setup in ONE PowerShell:

```powershell
$followupFolder = Join-Path $env:LOCALAPPDATA "RobloxAI\Inspection"
New-Item -ItemType Directory -Force -Path $followupFolder | Out-Null
$followupDb = Join-Path $followupFolder ("midrun-review-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
$followupArgs = @("--project", "Local Studio Demo", "--root", "ServerScriptService", "--discover-module", "--checkpoint-db", $followupDb, "--cumulative-job-budget", "--durable-step-state", "--review-inspection", "--review-followup", "--interruptible-transports")
rpy .\try_grounded_inspection_run.py @followupArgs --durable-job --pause-after-review
```

Pair locally and press Enter. At the FIRST report-review prompt, review the
metadata and paste its exact current APPROVE phrase. Then, at:

`S3 review checkpoint saved. Press Ctrl+C to interrupt for fresh review on resume, or Enter to continue:`

press **Ctrl+C**. This deliberately interrupts AFTER the first review has been
approved and committed, before any S4 read. Do not interrupt at the earlier
review prompt in this particular acceptance scenario.

Resume within the original 900-second job deadline (including setup, review,
pauses and downtime):

```powershell
$followupJobId = Read-Host "Paste the NEW interrupted Inspection job ID"
rpy .\try_grounded_inspection_run.py @followupArgs --resume-job "$followupJobId"
```

Pair with the fresh local credential. S1/S2 must be read again. Despite the
previous approval, a NEW review request must appear. Review the current report
and paste its NEW exact APPROVE phrase. S4 should then read another observed
module in the same scope.

Expected: completed S1/S2/S3/S4 in plan order, reviewed_steps S3, three current
read actions, five cumulative job actions, zero model calls and no failure
codes. `observed_reads` reports source-free operation/target/outcome metadata in
S1/S2/S4 order. Its S4 target should differ from S2. Review is not counted as a
Studio action or fabricated read receipt.

## Separate-process readback

In that same PowerShell:

```powershell
$followupJob = rpy .\try_read_only_executor.py --checkpoint-db "$followupDb" --show-job "$followupJobId" | ConvertFrom-Json
$oldFollowupRun = rpy .\try_read_only_executor.py --checkpoint-db "$followupDb" --show-run ($followupJob.attempts[0].run_id) | ConvertFrom-Json
$newFollowupRun = rpy .\try_read_only_executor.py --checkpoint-db "$followupDb" --show-run ($followupJob.attempts[-1].run_id) | ConvertFrom-Json
$oldFollowupReview = $oldFollowupRun.operation_reviews[0]
$newFollowupReview = $newFollowupRun.operation_reviews[0]
$followupJob.attempts | Format-Table ordinal, status, run_id, run_status
$oldFollowupRun.schedule.steps | Format-Table id, kind, state, started
$newFollowupRun.schedule.steps | Format-Table id, kind, state, started

$oldFollowupReview.status -eq "approved"
$newFollowupReview.status -eq "approved"
$newFollowupReview.request.request_id -ne $oldFollowupReview.request.request_id
$newFollowupReview.request.supersedes_request_id -eq $oldFollowupReview.request.request_id
$newFollowupReview.can_authorize_execution -eq $false
$newFollowupRun.actions_reserved -eq 3
$followupJob.runtime.actions_reserved -eq 5
$followupJob.runtime.model_calls -eq 0
$newFollowupRun.schedule.sequence -eq 8
@($newFollowupRun.schedule.steps | Where-Object { $_.state -ne "verified" }).Count -eq 0
$newFollowupRun.discovery_checkpoint.refreshed_from_run_id -eq $oldFollowupRun.run_id
$newFollowupRun.s2_checkpoint_sha256 -eq $oldFollowupRun.s2_checkpoint_sha256
$newFollowupRun.discovery_checkpoint.model_plan_sha256 -eq $oldFollowupRun.discovery_checkpoint.model_plan_sha256
[bool]$newFollowupRun.read_checkpoint_sha256.S4
```

Expected: interrupted → completed attempts and **fourteen True comparisons**.
Old S1/S2/S3 should be verified, old S4 pending. The resumed schedule verifies
all four steps with sequence 8. Historical read rows are S1/S2/S4; S3 is a typed
review record rather than a third read.

If the first process is instead interrupted while the S3 request is pending,
the old review should remain pending; the fresh request/approval rules and
2+3=5 action accounting are the same. Do not erase history to make an expected
state match a different interruption boundary.

## Recovery semantics and remaining scope

Schema 13 already represents the required records. Mixed read checkpoint prefixes
can skip S3 only when the original stored schedule and approved review evidence
validate together. A started, unfinished S4 read may be repeated after fresh
reads/review because the supported operation is strictly read-only; its original
action reservation stays charged. An old S4 policy decision is not a successful
receipt and is never promoted into a completion. Crashes after S4 checkpoint
commit revalidate that saved source too. Interrupted S4 scenarios reserve three
reads in each attempt, so their cumulative total is six rather than five.

No saved approval enters a new process's ApprovalService. Existing cancellation,
intent/configuration checks, original deadlines, ownership, attempt limits and
lossless-history safeguards remain active. Unsupported graphs and missing or
damaged review state refuse continuation. Earlier accepted terminal review and
inspection-only workflows keep their default behavior.

This is one explicit mixed read/report-review chain, not arbitrary mid-run
questions or generic action-grant recovery. It adds no model-driven edits, write
transport, test capability or repair loop. Human input prompts retain their
existing cooperative-stop behavior. v0.14 local-worker cleanup still does not
prove remote quiescence or abrupt-host process-tree cleanup. Independent Studio
identity and Step 18's separate native v2 gate remain unresolved. Steps 18–20
stay open. Local Windows regression and native approved-review recovery/readback
are accepted above; v0.15 source sync is verified at `b6d5940fc80d5829cc29f1bde8fe525f0439718d` (9 November 2026).

