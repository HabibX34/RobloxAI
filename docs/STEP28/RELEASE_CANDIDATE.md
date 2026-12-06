# v0.1.0 setup and accepted release demo

**Validated and published on 20 November 2026.** The user explicitly answered
**Validate and publish v0.1.0** for this documented scope. The
[GitHub release](https://github.com/HabibX34/RobloxAI/releases/tag/v0.1.0) and
annotated tag are published on **`c006a2fc4fa0ce367494de29aa9e7b7b67b545fb`**.
[Final acceptance](RELEASE_ACCEPTANCE.md),
[user validation](../evidence/2026-11-20/user-release-validation.json), and
[verified publication/downloads](../evidence/2026-11-20/release-publication.json).

All **28 roadmap steps** meet the accepted first-release checklist. The exact
[source/package freeze](../evidence/2026-11-19/panel-audit-hardening-source-manifest.json)
remains unchanged. Implementation head `3928aeda18f3eb531be322dd736d7b6587b14b31`
was integrated through PR #34; documentation PR #35 produced the validated
candidate with identical runtime/plugin/checkout-rule objects. Final local
Windows regression: **4,893 / 21 skips / 214 subtests in 274.95s**. Both
[implementation](../evidence/2026-11-19/github-panel-audit-hardening-ci.json) and
[documentation](../evidence/2026-11-20/github-release-documentation-ci.json)
candidates passed four exact-head hosted jobs: Windows 3.11/3.14 each
**4,913 / 1 skip / 214 subtests**, Ubuntu 3.11/3.14 each **4,906 / 8 / 214**.
Native false-mode repair and the installed panel/review/Stop checks passed
separately. The publication assets were independently downloaded and hashed.

The repository and release assets are public as of 6 December 2026.
The dated publication receipts below describe the original private release.
The original user-validation-before-tag requirement in issue #29 is satisfied
by the explicit release answer recorded above. Dated earlier checkpoints retain
their original candidate/pending status.

## Supported capabilities

Persistent local chat, project memory, structured proposals, scoped source-aware
retrieval, optional local conversation summaries and exact single-message deletion
are available in the console. A separate Studio workflow panel can develop one
selected existing ModuleScript through live inspection, a fixed dependency plan,
current exact review, backup-first conditional source editing, owned offline
native cases, bounded model repair and fresh final verification. Jobs retain
attempts, decisions, charges, stop and recovery evidence. Source-free audit export
and explicit diagnostic retention are separate local maintenance tools.

The supported contract is [choice A](../STEP18/RELEASE_TRUST_DECISION.md): trust
the local operator, installed plugins, backend, PC and local model server. No
independent Studio identity attestation or atomic revocation of an in-flight edit
is promised. The broader source editor accepts existing ModuleScript/Script/
LocalScript source with its reviewed controls; the integrated AI workflow and
native unit-test adapter currently support ModuleScript only.

Bulk scene creation/deletion, arbitrary tool/Luau execution, a public backend,
production save/publish, multi-client/player playtests and visual gameplay QA
are outside this first release. Registered test coverage cannot establish a whole
game's correctness. Chat and workflow UI are separate entrypoints; no generic
port-8000 `/api/chat` service is advertised.

## Windows installation

Use a fresh checkout of the accepted candidate, Windows with an installed Roblox
Studio, Python 3.11+ and the pinned dependencies in `server/requirements-dev.txt`.
Hosted regression covers Windows/Ubuntu Python 3.11/3.14; native worker execution
is Windows-only. Native acceptance used installed Studio 0.748.0.7481526 and
local Ollama `ministral-3:14b`. Re-hash the actual installed executable after any
Studio update; a different binary is refused until the operator explicitly pins it.
No Windows clean-OS installation has been claimed: hosted clean runner setup and
fresh native fixture/plugin sessions are separate evidence.

~~~powershell
.\scripts\setup.ps1 -PythonExe C:\Path\To\Python\python.exe
.\scripts\start.ps1 -Check
.\scripts\test.ps1
~~~

Stop native development hosts before the complete regression; historical lab
tests use the fixed editor port. Keep private databases, raw logs and backups
outside every Git checkout. Setup does not install plugins, download a model or
start Studio/Ollama. Install/run Ollama separately and ensure `ollama list`
contains the model selected by `llm.active_profile` in `config/settings.toml`.
The current `step20-validation` profile selects `ministral-3:14b`; the summary
profile uses that local model separately. The module workflow overrides each
draft's output reservation to 2048 and pins the actual provider configuration.

Copy the two `.rbxmx` packages described in the [panel guide](../STEP25/WORKFLOW_PANEL.md)
to the local Studio plugin folder and open a fresh Studio window. Compare file
SHA-256 values with the candidate manifest. The accepted Local Editor package
is unchanged; Workflow is separately versioned. Leave the historical lab plugins
uninstalled for the normal demo. Do not enable public networking or LoadString.

## Reproducible disposable module demo

1. Create a fresh local unpublished place, named `ArithmeticFixture.rbxlx`, with
   one existing ModuleScript at `ServerStorage/Arithmetic`. Set its source to
   `return {add=function(a,b) return a-b end}`. Use place/universe IDs 0/0. Do not
   select a production game. The app does not save or publish the edited place.
2. Create an empty private directory, for example `C:\Private\RobloxAI-ModuleJob`,
   outside Git. Review `examples/arithmetic-module-tests.json`: positive,
   negative and zero cases require `add(a,b)` to return a sum.
3. Record the installed executable SHA-256 with `Get-FileHash -Algorithm SHA256`
   and start the panel host from the repository root, replacing the literal paths
   and binary digest below. Keep `assistant.require_approval=true` for this demo.

~~~powershell
.\server\.venv\Scripts\python.exe -B .\server\try_module_workflow.py --run --panel `
  --data-dir C:\Private\RobloxAI-ModuleJob `
  --project ArithmeticFixture --target ServerStorage/Arithmetic `
  --place-name ArithmeticFixture.rbxlx --allow-unpublished `
  --studio-exe C:\Path\To\RobloxStudioBeta.exe --studio-sha256 VERIFIED_BINARY_SHA256 `
  --suite-file 'C:\Path\To\RobloxAI\examples\arithmetic-module-tests.json' `
  --suite-id Arithmetic
~~~

4. Pair Local Editor with its temporary combined code. Review the exact displayed
   local project/place/target, then arm the scope. Pair Workflow with its separate
   code. Enter `Fix add(a,b) to return the sum. Preserve the module API.`
5. Review and approve each current plan/write/test decision when shown. Inspect
   the hashes and full diff; do not approve a different target/source. The model
   may ask a necessary question or produce an invalid answer; that is not success.
   Expected successful result: a source-verified addition implementation, all three
   checked native cases passing, worker cleanup confirmed, and completed job.
6. Send a second explicit request, then Stop while a current review is pending.
   Expect durable cancellation, no new edit/test receipt, and no inherited pass
   badge. Stop/disconnect the host. Preserve its job ID/private root for export.
7. Export the real job with [the audit command](../STEP26/AUDIT_AND_PRIVACY.md).
   Verify the controller/suite/source references and reservations. Keep full raw
   history local. Restart/resume uses the original configuration and job, a fresh
   pairing/current review, and [recovery rules](../STEP20/WORKFLOW_RECOVERY.md).

The product demo uses actual model output; it cannot guarantee the first draft
will fail. The acceptance harness separately declared a first-proposal arithmetic
fault to prove native failure → new model repair → new conditional edit → pass.
That intervention is explicit in the evidence. It never fabricated test results.

## Acceptance checklist and evidence

| Original capability | Accepted evidence / reproducible guide |
| --- | --- |
| Steps 1–17: context, planning, action/approval registries, transport, reads and previews | [Numbered issue archive](../README.md), retained original reports and their dated counts; current full regression includes these contracts |
| Step 18: exact trusted mutation/conflict/restore | [Editor](../STEP18/TRUSTED_LOCAL_EDITOR.md), native three-class apply/restore, stale/replaced-source refusal, lost-result quarantine and reconciliation |
| Step 19: bounded inspect/act/test/repair under both approval modes | [Module workflow](../STEP19/MODULE_WORKFLOW.md), actual local-model/native true and explicitly user-approved false runs |
| Step 20: durable progress/restart without replay | [Recovery](../STEP20/WORKFLOW_RECOVERY.md), abrupt controller exit/new-process same-job readback, retained charges/deadline, new repair |
| Step 21: optional local summaries | [Summaries](../STEP21/CONVERSATION_SUMMARIES.md), exact source IDs/digests and native local-model fixture |
| Step 22: exact message deletion and invalidation | [Deletion](../STEP22/MESSAGE_DELETION.md), restart/cancel/wrong-scope/race tests and actual private fixture |
| Step 23: grounded memory/file/Studio retrieval | [Retrieval](../STEP23/PROJECT_RETRIEVAL.md), real local-model citation checks and current source freshness |
| Step 24: verified tests/repair/stop/resources | [Owned tests](../STEP24/OWNED_NATIVE_TESTS.md), actual server failures/forged results/non-yielding timeout and cancellation |
| Step 25: current decisions, source/test trust UI, stop/new jobs | [Panel](../STEP25/WORKFLOW_PANEL.md), installed-package native demonstration and retained UI correction |
| Step 26: audit/redaction/retention/resource history | [Audit/privacy](../STEP26/AUDIT_AND_PRIVACY.md), real-job product export plus synthetic exact-file retention and ledger tests |
| Step 27: integrated trust/fault/concurrency/recovery boundaries | [Hardening](../STEP27/SECURITY_AND_HARDENING.md), current warning-strict group, full suite, native faults and hosted matrix |
| Step 28: candidate acceptance and deliberate first release | User validated on 20 November; tag/release published and downloads verified; [final acceptance](RELEASE_ACCEPTANCE.md) |

The [dated evidence index](../evidence/2026-11-19/README.md) records actual results,
skips, failed attempts, current source hashes and the distinction between native,
simulation and source/static checks. No historical total is presented as a new
run. Prototype jobs lacking the new provider pin remain readable/auditable but
are refused for automatic resume. Diagnostic retention preserves immutable job
metadata and source backups; platform AutoRecovery/logs require separate local
management. Resource counts are reservations/characters, not billed tokens.
