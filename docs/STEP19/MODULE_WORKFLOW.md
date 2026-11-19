# Bounded module development workflow

19 November 2026. Core workflow integrated through [PR #33](https://github.com/HabibX34/RobloxAI/pull/33),
merge `5674e6ababdbf5a5919b42f83a0eb1d9c1ac1cba`. Its full local Windows
regression passed **4,855 tests / 21 skips / 214 subtests in 258.08s** with the
16-file freeze unchanged; all four exact-head hosted jobs passed. The next
panel/audit/provider-hardening candidate retains a separate source freeze and
final checks in [current status](../IMPLEMENTATION_STATUS.md).

The opt-in workflow now executes a real four-step preset: inspect one selected
existing ModuleScript, propose a source change, run registered native cases
and repair failures within the original budget, then verify the final source
and test receipt. Existing model-planned inspection and chat remain available.
Model output supplies only replacement source or a necessary question. It
cannot choose handlers, targets, tests, executables, scope, permissions or
success claims. Unsupported scene/object operations remain outside this scope.

`ModuleWorkflow` reuses the real Orchestrator, ActionService, ApprovalService,
ActionAuthorizationService, preview service, trusted read executor, source
editor, BackupVault and dependency scheduler. A durable budget adapter charges
the existing cumulative runtime before reads, model calls, writes and tests.
Both internal edit verification reads are reserved before delivery. Source
text and full diagnostic traces stay in private content storage, outside Git.

An unchanged draft creates no edit intent and still faces real tests. A
definite failed test requires a new model proposal, preview, current review
when needed, backup and conditional write. Missing native evidence can cause
only a bounded, newly charged disposable test after confirmed worker cleanup.
It cannot certify a step or replay a write. Timeouts, stop, exhausted limits,
pending/rejected reviews and source drift cannot become success.

## Native acceptance

[Full native run](../evidence/2026-11-19/native-full-workflow-approval-true-settled-cli.json):
job `8e500968-c161-40b6-bd06-1a15098dcd58` used the real local
`ministral-3:14b`, installed editor plugin, source readback and owned Studio
test processes. Approval mode was **true**, with explicitly reviewed exact
write/test scopes. A declared first-draft fixture fault left bad arithmetic
unchanged; the native cases failed, a NEW local-model repair changed Studio
source, and all three cases then passed. Usage: **2 model calls, 4,096 reserved
output tokens, 2,475 input characters, 13 reserved actions, one S3 repair**.
[Independent MCP source readback](../evidence/2026-11-19/native-full-workflow-true-independent-readback.json)
matched `b63630975e9b141ad287830f69e64142ca496de5fd2f650ed5b208eafdc4dc76`.

This was a generated local `RobloxAI_WorkflowAcceptance.rbxlx`, place/universe
0/0, targeting only `ServerStorage/RobloxAI_Workflow_Fixture`. No cloud place,
save, publish or production game data was selected. Local-plugin observations
retain the accepted choice-A trust assumptions; this is not platform identity
attestation. The installed plugin/package stayed unchanged in this milestone.

Earlier attempts are retained: the empty-write refusal, a restart with a
changed trusted-scope fingerprint, and an unsettled Studio launch that exhausted
its two evidence retries. None reported completion. The launch correction and
native faults are documented in [owned tests](../STEP24/OWNED_NATIVE_TESTS.md).

Automatic approval review initially rejected the additional full native
`require_approval=false` test; [that record is preserved](../evidence/2026-11-19/native-no-discretionary-review-test-approval-rejection.json).
The user then explicitly answered **Allow this disposable test**. The
[first authorized full run](../evidence/2026-11-19/native-full-workflow-approval-false-explicit-user-approved.json)
passed with genuine pairing, reviewed scope, source/CAS/backups/budgets and stop.

The [final provider-pinned repeat](../evidence/2026-11-19/native-full-workflow-approval-false-final-provider-pin.json)
also completed, job `9fe05eb9-6868-4740-88d4-c3e3bc191445`. Starting from the
previous good source, its declared bad first proposal caused an actual new
conditional edit and failing native cases. A NEW local-model repair caused a
second conditional edit and all three cases passed, with cleanup confirmed.
Usage: **2 model calls, 4,096 reserved output tokens, 2,473 input characters,
16 actions, one S3 retry**. All six cumulative editor rows/backups verified.
[Independent MCP readback](../evidence/2026-11-19/native-full-workflow-false-provider-pin-independent-readback.json)
again matched the tested source. No production game was selected.

New jobs pin actual local provider configuration and controller provenance;
configuration drift refuses before another model dispatch. Prototype jobs without
that pin remain readable/exportable but refuse automatic resume. This is not
model-weight attestation. See [hardening](../STEP27/SECURITY_AND_HARDENING.md).

## Console

`server/try_module_workflow.py` is disabled by default. Running it without
`--run` creates no files/listeners and makes no model/Studio calls. Use a
pre-existing absolute private directory outside every Git checkout, an explicit
local place identity and ModuleScript target, a pinned installed Studio binary,
and an operator-reviewed suite file. The included
`examples/arithmetic-module-tests.json` tests a module exposing `add(a,b)`.

Example from the repository root; replace the explicit operator values:

```powershell
.\server\.venv\Scripts\python.exe -B .\server\try_module_workflow.py --run `
  --data-dir C:\Private\RobloxAI-ModuleJob `
  --project ArithmeticFixture --target ServerStorage/Arithmetic `
  --place-name ArithmeticFixture.rbxlx --allow-unpublished `
  --studio-exe C:\Path\To\RobloxStudioBeta.exe --studio-sha256 VERIFIED_BINARY_SHA256 `
  --suite-file 'C:\Users\Admin\Documents\ChatGPT\ROBLOX AI\examples\arithmetic-module-tests.json' `
  --suite-id Arithmetic --request 'Fix add(a,b) to return the sum.'
```

The console prints a temporary private pairing code. Pair the installed Local
Editor plugin, inspect its displayed exact scope, arm that scope, then type
`ready`. The run uses the configured local Ollama model. The execution thread
keeps checking durable stop/deadline while the operator console waits for a
decision. Enter exact displayed phrases; questions use `answer REQUEST_ID
JSON_OBJECT`. `stop` records durable cancellation. Never paste the private
console or raw source/test logs into GitHub.

For an explicitly pre-approved work scope, add `--approved-work-scope` and a
timezone-aware `--scope-expires-utc` within 30 minutes. Preserve that exact
expiry and all original scope/configuration values when resuming. This flag
is an operator declaration; it cannot come from model JSON or saved job history.

`--show-job JOB_ID` and `--cancel-job JOB_ID`, with the original `--data-dir`,
inspect history or request a stop without opening Studio listeners. Resume
with `--run --resume JOB_ID` and the same scope, registry, private root and
policy arguments. [Recovery rules](../STEP20/WORKFLOW_RECOVERY.md) still apply.
