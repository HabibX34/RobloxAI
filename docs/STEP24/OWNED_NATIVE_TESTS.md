# Owned offline Studio module tests

19 November 2026. Native worker and integrated repair acceptance, full local
regression and all four exact-head hosted jobs passed. Integrated by
[PR #33](https://github.com/HabibX34/RobloxAI/pull/33).

The fixed adapter requires explicit enablement, an operator-selected installed
`RobloxStudioBeta.exe` with its exact SHA-256, and immutable operator-registered
test suites. Neither executable paths nor test registration come from model
output. The ordinary server test runner receives one copied ModuleScript in a
fresh private XML world with no production IDs, imported assets or other game
scripts. HTTP and dynamic source execution must be disabled. This supports
server ModuleScript unit/integration cases, not player-client or visual QA.

The privileged CLI bootstrap is fixed application code. Model/test source never
enters it. Studio echoes bootstrap source into its log, so the current request
proof is instead held in protected normal-Script source, outside public test
arguments/attributes. The server runner captures its trusted primitives before
requiring the module. Every passing case must execute at least one check.
Host parsing requires one exact-prefix result, exact current request/proof,
source/suite hashes, registered case order, strict types and bounded counts.
Duplicate keys/results, invented cases, zero checks, early EndTest, nil output
and model printouts cannot establish success. Raw XML/log/proof stays private;
the returned receipt omits the proof and source.

Windows containment creates a new process suspended, assigns it to a private
Job Object before resuming, and holds noninheritable kernel handles. There is
no attach/kill-by-existing-PID API, shell, breakaway or uncontained fallback.
Limits are 4 GiB aggregate job memory, 16 processes, 120 CPU seconds, and a
caller-bounded wall deadline. Cancellation/deadline closes only the owned tree;
controller death triggers kernel kill-on-close. Windows Job Objects are a
lifecycle/resource boundary, not an OS security sandbox. The accepted local-PC
trust model still applies. Non-Windows native execution refuses explicitly.

The host monitors output and accepts at most 2 MiB. This is an acceptance and
polling threshold, not a filesystem quota. It waits for root-process exit and
confirmed descendant cleanup before accepting results. Studio flushes CLI
output on exit; incomplete output while Studio is running is never a pass.

## Native findings and retained corrections

- Initial CLI probe used `.txt`; Studio rejected it because output must end in
  `.log`. The corrected bootstrap was witnessed independently through MCP.
- Without `--quitAfterExecution`, the log remained empty during the run. The
  first clean-exit parser also encountered the CLI's source echo; parsing now
  accepts only exact result-prefix lines.
- This Studio build did not expose LoadStringEnabled in Edit and rejected a
  nil ExecuteRunModeAsync argument. The bootstrap tolerates an unavailable
  Edit property, but the actual ordinary server runner tests that a fixed
  loadstring constant cannot produce executable code. The Run argument is `{}`;
  it contains no private proof.
- Early launch sometimes ended while Studio was still starting the test,
  returning nil. Those records stayed unknown and one integrated job exhausted
  its two evidence retries. A two-second settling yield before the transition
  made the repeated acceptance cases return their expected results. This is
  not a platform guarantee: future missing results still fail closed and all
  startup remains inside the owned wall deadline.

[Repeated arithmetic acceptance](../evidence/2026-11-19/native-owned-module-tests-settled-launch.json)
failed the deliberately bad module and passed all three cases on corrected
source. [Repeated fault acceptance](../evidence/2026-11-19/native-owned-test-faults-settled-launch.json)
observed runtime/syntax failures, zero-check failure, forged/early results
remaining unknown, protected-source checks passing, and actual non-yielding
server busy markers before **25-second timeout** and **20-second cancellation**.
Every owned tree confirmed cleanup. The pre-settling records remain separate.

The [integrated workflow](../STEP19/MODULE_WORKFLOW.md) then used real local
model generation, the installed editor and two native test workers to repair
a failure. [Abrupt controller recovery](../STEP20/WORKFLOW_RECOVERY.md) passed
separately. The original cloud game stayed outside every mutation/test scope.

Current focused warning-strict acceptance: **77 passed, 1 skipped (12.98s)**
across workflow, console, storage, native-result contracts and actual Windows
owned-process tests. Fake peers/model/native-test fixtures in Python regression
are explicitly labelled; they do not count as native Studio evidence.

Full local Windows regression passed **4,855 tests / 21 skips / 214 subtests
in 258.08s**. The [source manifest](../evidence/2026-11-19/owned-workflow-source-manifest.json)
was unchanged throughout that run. [Exact core hosted matrix and merge](../evidence/2026-11-19/github-owned-workflow-ci.json).
