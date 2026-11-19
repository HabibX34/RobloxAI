# Workflow audit, resource accounting and privacy

Integrated by [PR #34](https://github.com/HabibX34/RobloxAI/pull/34) after full
Windows/native acceptance and four green exact-head hosted jobs; Step 26 is
closed. [Actual CI and skips](../evidence/2026-11-19/github-panel-audit-hardening-ci.json).

19 November 2026. Workflow evidence stays in an explicit private directory
outside Git. Export and diagnostic retention are opt-in maintenance operations;
neither command opens Studio, calls a model or authorizes execution.

## Trace a job

`workflow.sqlite3` validates its immutable job definition, attempt lineage,
decision provenance and hash-linked receipts before exporting. The source-free
projection connects the fixed plan, policy/suite/provider/controller digests,
model-draft intent, exact source versions, preview/action/backup/transaction
references, current decisions, actual test cases and cumulative runtime.
Receipts identify trusted-controller outcomes separately from model proposals.
Exports are local evidence under choice A, never imported execution grants.

Use the original private root and a real job ID:

~~~powershell
.\server\.venv\Scripts\python.exe -B .\server\workflow_audit.py `
  --data-dir C:\Private\RobloxAI-ModuleJob --job JOB_ID `
  --output C:\Private\Exports\new-job-audit.json
~~~

The output path must be absolute and new; overwrite is refused. By default,
project/target names are hashed. Source, prompts, full replies, questions/answers,
free text, credentials, native proof and private paths are omitted. Optional
`--include-project-names` explicitly includes redacted names. For additional
literal redaction, use `--redaction-file` with an absolute private UTF-8 JSON
array of up to 32 nonempty strings (at most 200 characters each). Keep secret
literals out of command arguments and repositories. Rules apply to every string
value, including identifiers when explicitly selected; local chain validation
precedes projection/redaction. Exported digests alone cannot reconstruct source.

## Resource limits

The UI and export show actions, model calls, reserved output tokens, input
Unicode characters, retries and a wall deadline including downtime. Reservation
happens before dispatch; failed/abandoned calls are not refunded. These are
resource reservations, not exact tokenizer usage, model-server compute or dollar
billing. Job limits and charges survive restart. Future-job settings cannot
reset an existing job or enable an operation. Owned native Studio workers have
their separate memory/process/CPU/wall limits and cleanup receipts.

## Diagnostic retention

Without an explicit retention policy, no pruning occurs. `--retention-days N`
(0–3650) previews eligible diagnostic copies. Add `--apply-retention` only to
apply the reviewed policy. The default service policy is disabled, seven days.

~~~powershell
.\server\.venv\Scripts\python.exe -B .\server\workflow_audit.py `
  --data-dir C:\Private\RobloxAI-ModuleJob --retention-days 30
~~~

This is diagnostic retention, not deletion of the whole history. It preserves
job databases, budgets, decisions, edit journals, backups, locks and cleanup
receipts. It protects all referenced artifacts of live, resumable and recent
jobs, including copies shared with an older completed job. An unresolved editor
intent blocks pruning. Native XML/bootstrap/raw logs are eligible only with an
old valid receipt confirming cleanup. Unknown files/workers are preserved.

The pruner takes its own OS lock, a SQLite writer transaction and each job's
ownership lock. It bounds scans and batches, checks exact regular-file identity,
single links, age, size, expected path and content digest before unlinking each
eligible file. Reparse points, linked paths, races, corruption and missing proof
refuse. A private append-only hash-chain ledger records removal intent before
unlink and the outcome afterward; an interrupted intent remains visible. No
recursive directory deletion occurs.

These controls deliberately retain immutable job metadata and recovery backups.
Chat message deletion has its own [preview/confirmation and summary invalidation](../STEP22/MESSAGE_DELETION.md).
Studio/platform logs and AutoRecovery files are outside application retention.
Operators must separately manage those local copies and access to the trusted
PC. This release provides no encrypted storage or tamper-proof remote audit.

## Verification

Focused tests cover actual temporary-file pruning/ledger validation, dry runs,
live-job and shared-artifact protection, preserved charges/history/backups,
unknown native cleanup, hard links, corrupt ledgers and replacement after intent.
Actual native workflow histories are separately exported with this product CLI;
public exports contain no raw source or pairing credentials. Results and exact
source freeze are linked from [the evidence index](../evidence/2026-11-19/README.md).

The product CLI exported the final real false-mode workflow and reviewed panel
job. A separate passive read validated every workflow receipt reference,
provider/controller pin and unchanged reservations/deadline/state; private
SQLite bytes were identical. Source/task/names/paths and pairing credentials
were absent. A real 30-day retention preview removed zero files and remained
dry-run. Actual private evidence was preserved; deletion coverage uses disposable
synthetic files. [Independent checks](../evidence/2026-11-19/native-workflow-audit-independent-verification.json),
[false-mode audit](../evidence/2026-11-19/native-workflow-false-redacted-audit.json),
[reviewed panel audit](../evidence/2026-11-19/native-panel-reviewed-redacted-audit.json)
and [retention preview](../evidence/2026-11-19/native-workflow-diagnostic-retention-dry-run.json).
