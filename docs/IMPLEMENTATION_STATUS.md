# Current implementation status

## All 28 steps complete — v0.1.0 published, 20 November 2026

The user explicitly validated the documented release scope and authorized
publication: **Validate and publish v0.1.0**. Annotated tag `v0.1.0` points to
`c006a2fc4fa0ce367494de29aa9e7b7b67b545fb`; the
[GitHub release](https://github.com/HabibX34/RobloxAI/releases/tag/v0.1.0) is
published. The two tested plugin packages, release manifest and checksum file
were verified against GitHub's stored digests before publication, then all four
authenticated downloads were hashed independently afterward. The private
repository's visibility was unchanged; anonymous download returned expected 404.

[Final acceptance and supported scope](STEP28/RELEASE_ACCEPTANCE.md) and
[user/publication evidence](evidence/2026-11-20/README.md) complete Step 28.
The release retains the exact tested runtime/plugin bytes: local Windows
**4,893 passed / 21 skips / 214 subtests (274.95s)**, and four exact-head hosted
jobs per candidate. Windows 3.11/3.14 each **4,913 / 1 skip / 214 subtests**;
Ubuntu 3.11/3.14 each **4,906 / 8 skips / 214 subtests**. Source freeze and
native evidence boundaries remain unchanged. Final record integration changes
documentation only; the released tag stays on the validated candidate.

Completion is within the accepted trusted-local, selected-ModuleScript workflow
and the documented chat/memory/retrieval scope. Bulk scene editing, production
publishing, public backend and player/visual QA remain outside v0.1.0. Earlier
checkpoints below retain their original pending status.

## 27 of 28 steps complete — 19 November 2026

[PR #34](https://github.com/HabibX34/RobloxAI/pull/34) merged at
`1f025f589bebc50eed9114bfde7c6c7fe912138d`. Steps **19, 25, 26 and 27**
are closed. A fresh read of every numbered issue confirms **27 closed, only
Step 28 / issue #29 open**. [Actual issue snapshot](evidence/2026-11-19/panel-integration-checkpoint.json).

Exact source head `3928aeda18f3eb531be322dd736d7b6587b14b31` passed all four
hosted jobs: Windows 3.11/3.14 each **4,913 passed / 1 skip / 214 subtests**;
Ubuntu 3.11/3.14 each **4,906 passed / 8 skips / 214 subtests**. Windows' only
skip is the explicit non-Windows refusal check; Ubuntu skips six Windows Job
Object checks and two PowerShell/CIM checks. Applicable platform cases passed.
Final local Windows: **4,893 / 21 skips / 214 subtests in 274.95s**, unchanged
19-file source/package freeze and package checkout rule. [Exact CI](evidence/2026-11-19/github-panel-audit-hardening-ci.json).

Final native evidence covers real local-model repair with discretionary prompts
disabled after explicit user approval, the installed reviewed panel's completed
job and second-job Stop without stale pass indicators, independent source/UI
witnesses and real source-free audits. The cloud game was untouched. The
accepted source editor and ten historical pins remain unchanged. New provider
pins, console/storage races and protected diagnostic retention are integrated.

**Remaining:** explicit user validation of the documented v0.1.0 scope, then its
first deliberate tag/publication and acceptance record. The
[candidate/setup/demo/checklist](STEP28/RELEASE_CANDIDATE.md) and
[proposed release notes](STEP28/RELEASE_NOTES_v0.1.0.md) are concrete. No tag or
release has been created. Choice A trusts local Studio/PC/plugins; the integrated
AI loop supports one existing ModuleScript and operator-registered server cases.
Bulk scene edits, arbitrary execution, public backend, production save/publish
and player/visual QA remain outside this first release. Earlier checkpoints
below preserve their original pending states.

## Panel, privacy and hardening candidate — 19 November 2026

The numbered count remains **23/28** pending final candidate integration. The
user explicitly approved the disposable full `require_approval=false` workflow
test, resolving its earlier automatic-review block. Both the first authorized
native run and the final provider-pinned repeat passed real model/edit/failing
test/new repair/passing test. The final run used two model calls, 16 actions and
three passing cases; independent MCP source readback matched. [Actual result](evidence/2026-11-19/native-full-workflow-approval-false-final-provider-pin.json).

The separate Studio panel, source-free audit/explicit diagnostic retention and
integrated provider/console/storage hardening are implemented. Warning-strict
integration passed **104 tests (29.66s)**. The 19-file freeze and ten historical
connection pins are unchanged. Final installed native UI acceptance passed a
reviewed complete job and a second-job Stop with no stale pass badge. The
hosts-closed full Windows suite passed **4,893 tests / 21 skips / 214 subtests
in 278.05s**. The earlier two fixed-port bind failures are retained separately;
the same frozen source passed after native hosts closed. Exact-head hosted
integration remains required before closing Steps 19/25/26/27.

A pre-commit exact-byte package rule/equality assertion was then added; runtime
and native-tested plugin/controller bytes are unchanged. Its focused check passed,
and its final complete repeat passed **4,893 tests / 21 skips / 214 subtests
in 274.95s**, with the new freeze unchanged. The candidate is ready for its PR
and exact-head hosted matrix; no release tag is implied.

Current guides: [panel](STEP25/WORKFLOW_PANEL.md),
[audit/privacy](STEP26/AUDIT_AND_PRIVACY.md),
[hardening](STEP27/SECURITY_AND_HARDENING.md),
[candidate scope/setup/demo/checklist](STEP28/RELEASE_CANDIDATE.md).
Step 28 additionally requires explicit user validation before its release tag.
Older dated checkpoints below preserve their original pending status.

## Durable workflow and native tests integrated — 19 November 2026

**23 of 28 numbered steps are complete.** [PR #33](https://github.com/HabibX34/RobloxAI/pull/33)
merged at `5674e6ababdbf5a5919b42f83a0eb1d9c1ac1cba`. Steps **20 and 24**
are closed within the documented choice-A ModuleScript workflow/native test
scope. All four exact-head hosted jobs passed: Windows **4,875 passed / 1 skip**,
Ubuntu **4,868 passed / 8 skips**, each with **214 subtests**.
[Exact CI and scope](evidence/2026-11-19/github-owned-workflow-ci.json).

Remaining: **19, 25, 26, 27 and 28**. Step 19 retains its additional full native
approvals-disabled case, which was rejected by automatic approval review and
awaits an explicit user answer. Work continues on the separate Studio panel,
audit/privacy and hardening. The new panel controller passed 18 focused tests;
the Lua plugin compiled in native Studio without executing its body. Those are
development checks, not a completed native panel demonstration or full-suite
acceptance for the next candidate. Older dated checkpoints follow.

## Owned workflow candidate — 19 November 2026

The next candidate adds a real bounded ModuleScript read/model/edit/test/repair
loop, cumulative durable jobs and current operator decisions, and native test
workers held in kill-on-close Windows Job Objects. The installed editor and ten
historical connection pins are unchanged. Actual local-model/native acceptance
passed with approvals enabled, including an abrupt controller crash followed by
same-job recovery without replay, retained charges/deadline, a new repair, and
three passing cases. Focused warning-strict regression: **77 passed / 1 skipped**.
The full Windows suite passed **4,855 tests / 21 skips / 214 subtests in
258.08s**; its 16-file source freeze and ten historical pins were unchanged.
Integration and exact-head hosted CI remain pending.
The count stays **21/28**. [Workflow guide](STEP19/MODULE_WORKFLOW.md),
[recovery](STEP20/WORKFLOW_RECOVERY.md), [native tests](STEP24/OWNED_NATIVE_TESTS.md).

An additional approvals-disabled live workflow test was rejected by automatic
approval review and was not run. An explicit user question remains pending;
development continues with approvals enabled. Studio UI, audit/retention,
hardening and release validation retain their separate open acceptance work.

## Step 18 integrated — 19 November 2026

**21 of 28 numbered steps are complete.** [PR #32](https://github.com/HabibX34/RobloxAI/pull/32)
merged at `efd57c3685a45ce998691a1e686769b8b9b46fa9`; Step 18 / issue #21
is closed. Its exact final head `cf9d107` passed all four hosted jobs: Windows
**4,798 passed**, Ubuntu **4,796 passed / 2 skipped**, with **214 subtests** in
every job. [Final CI](evidence/2026-11-19/github-editor-final-ci.json) and
[all-28 live issue snapshot](evidence/2026-11-19/editor-integration-checkpoint.json).

The accepted choice-A boundary covers selected existing script source edits,
private backup/conditional restore, native identity/source/review refusal,
uncertainty quarantine, reviewed observation-only reconciliation and new
conditional recovery without replay. All three source classes have native
apply/restore evidence. Thirteen private backups verified, all four disposable
fixtures are baseline, and the original cloud game was untouched. The earlier
pending checkpoints below retain their dates and scope.

Remaining: **19, 20, 24, 25, 26, 27 and 28**. Development continues on
`codex/autonomous-workflow` with actual run/test/repair, durable jobs/reviews,
plugin UI, audit/privacy, hardening and release validation. Separate finite
runtime probes have begun in an empty disposable place; no general test or
hard-stop capability is accepted from those probes alone.

## Choice A development — 19 November 2026

The user explicitly selected **trusted local Studio (A)**. The release choice
is resolved; see the [accepted decision](STEP18/RELEASE_TRUST_DECISION.md).
On branch `codex/trusted-local-editor`, a separate opt-in editor candidate
now binds registered previews/policy/reviews to one live read session and
selected Instance nonces. Private backups and durable one-shot intent precede
delivery; a peer claim requires fresh source readback, and uncertainty blocks
restart. The plugin defaults to disconnected/disarmed and rechecks its pinned
Instance, exact baseline, scope, lease and retry cap on every callback.

Full Windows regression passed **4,756 tests and 214 subtests**, with 20 skips
in 236.49s; focused warning-strict acceptance passed **56 Python tests**.
The candidate compiled in Studio, and its extracted callback core passed
**21 Luau cases with simulated editor dependencies**. Separately, the installed
plugin performed real apply/conditional-restore tests in disposable Place1
under both approval settings. Native default denial, stale source, replaced
Instance, deliberate pending/rejected review and lost-result quarantine were
observed. The same journal refused restart before listeners, unchanged.
[Dated evidence](evidence/2026-11-19/README.md).

The follow-up adds reviewed read-only reconciliation: two fresh reads,
exact current acknowledgement, append-only provenance and no edit delivery.
Native same-journal migration/reconciliation/new conditional restore passed;
the original unknown row and backups remain intact. All three supported source
classes passed native apply/restore (Script/LocalScript stayed disabled).
Combined warning-strict acceptance: **91 passed / 28 subtests**. Corrected full
Windows regression: **4,778 passed / 20 skipped / 214 subtests in 246.22s**.
The failed old rehearsal-fixture run is retained; its strict test assertions
were preserved in the complete-frame correction. [Current guide](STEP18/TRUSTED_LOCAL_EDITOR.md).

All four hosted jobs passed the first editor commit `e1b4ef2`; the subsequent
reconciliation/fixture source needs its own CI pass and merge before Step 18
closure. General runner/test/recovery integration and the other open stages
remain. [PR #32](https://github.com/HabibX34/RobloxAI/pull/32).

**20 of 28 numbered steps are closed.** Steps 21–23 were integrated by
[PR #30](https://github.com/HabibX34/RobloxAI/pull/30) at merge commit
`8eff3ca3fb026535e9f25cca4a697c8ab9a0673d` on 18 November 2026.
The [live GitHub step snapshot](evidence/2026-11-18/integration-checkpoint.json)
confirms that Steps 18–20 and 24–28 remain open. The release trust choice is
now A; those stages still need their implementation and native acceptance.

## Final fixture validation — 18 November 2026

The final-record PR #31 also corrects two older test fixtures exposed during
repeat CI: recovery now services its simulated peer through an explicit
bounded controller budget, and the CAS client sends complete bounded frames.
All 23 recovery assertions and all 26 CAS test-function ASTs are preserved.
Production/runtime sources and policy defaults are unchanged.

Final local regression passed **4,700 tests**, **20 skips** and **214 subtests
in 224.39s**; combined warning-strict CAS/recovery acceptance passed **38 tests**.
[Exact fixture/source/evidence manifest](evidence/2026-11-18/final-fixture-validation.json).
Final hosted acceptance is tracked by
[PR #31 checks](https://github.com/HabibX34/RobloxAI/pull/31/checks); four
passing Windows/Ubuntu Python 3.11/3.14 jobs are required before its merge.

## Listener follow-up — 18 November 2026

A repeat hosted run on the documentation follow-up exposed an intermittent
Linux same-port restart failure after the initial four-job pass below.
The reader adapter now permits Linux closed-address reuse, keeps port
sharing disabled, and retains Windows exclusive binding. A new test checks
the actual kernel socket options; existing live-port/restart assertions stay.
Focused warning-strict retrieval checks passed **37 tests**. The corrected
complete local Windows suite passed **4,700 tests**, **20 skips** and
**214 subtests in 224.08s**. The corrected hosted matrix passed all four
jobs: Windows **4,720 passed**, Ubuntu **4,718 passed / 2 skipped**, with
**214 subtests** in every job.
[Exact corrected CI results](evidence/2026-11-18/github-retrieval-port-policy-ci-success.json).
The [follow-up evidence](evidence/2026-11-18/README.md#linux-restart-follow-up)
and separate source manifest preserve both the earlier pass and later failure.
The write-release trust decision remains pending.

## Retrieval checkpoint — 18 November 2026

Step 23 now connects explicit local knowledge registrations, bounded
project/conversation memory and selected fresh Studio reads to chat and
planning. References carry actual IDs, original-text SHA-256 and line ranges.
Every search re-reads sources; only bounded hash manifests are retained.
Changed, absent and unavailable sources are distinguished. Common credential
forms are redacted from excerpts and newly generated summaries.

Warning-strict combined acceptance passed **175 tests**. A native disposable
Place1 demonstration with installed Bridge and local `ministral-3:14b`
identified SpawnLocation and cited the supplied source ID and lines 3–6.
No game content was edited or published. An exclusive socket adapter refuses
occupied ports without modifying the ten pinned connection sources.
See the [retrieval guide](STEP23/PROJECT_RETRIEVAL.md) and
[dated evidence and regression follow-up](evidence/2026-11-18/README.md).
The write-release trust decision remains pending.

Final full Windows regression passed **4,699 tests**, **20 skips** and
**214 subtests** in **223.84s** on CPython 3.14.4. All earlier failures and
their explicit fixture reviews are retained. The hosted Windows/Ubuntu
Python 3.11/3.14 matrix also passed all four jobs on implementation commit
`1de7b4e`: Windows **4,719 passed**, Ubuntu **4,717 passed / 2 skipped**,
and **214 subtests** in every job.
[Exact hosted results](evidence/2026-11-18/github-retrieval-ci-success.json).
Integration is tracked by [PR #30](https://github.com/HabibX34/RobloxAI/pull/30).

## Conversation memory checkpoint — 18 November 2026

Steps 21 and 22 now have a complete local implementation: explicit bounded
summary generation, exact message/source provenance, project-scoped chat,
stable message review IDs, preview-bound permanent deletion and atomic
summary invalidation. Late chat/summary generations cannot save against
changed source history. SQLite handles now close on every file operation.

Focused warning-strict acceptance passed **109 tests**. A live local
`ministral-3:14b` fixture passed summary/prompt/deletion checks. Full Windows
regression passed **4,660 tests**, **20 skips**, **214 subtests** in **201.98s**.
See [summaries](STEP21/CONVERSATION_SUMMARIES.md),
[deletion](STEP22/MESSAGE_DELETION.md) and
[dated evidence](evidence/2026-11-18/README.md). GitHub integration is through
PR #30; the existing strict write-release decision remains pending.

## Native connection checkpoint — 18 November 2026

Created an unsaved disposable local Studio place and exercised the installed
plugins through their UI. Bridge pairing, one bounded hierarchy read and
disconnect passed. The V2 peer paired and exchanged idle traffic through
host sequence 23 before its 20-second window closed. Unknown diagnostic
state persisted, offline audit did not modify journals, and restart refused
before listening. Both plugins were left disconnected.
[Native smoke evidence and explicit fixture limitations](evidence/2026-11-18/README.md).
This supersedes the dated no-Studio observation below. It does not accept
the native gate, establish independent identity, or resolve the release
trust decision. No game content or runtime source was modified by this test.

## Continuation checkpoint — 16 November 2026

The next writing/release milestone needs a user trust-model decision before
its acceptance criteria can be implemented honestly. The current design
requires independent Studio identity and an external atomic authorization
guarantee; the inspected API evidence does not establish those guarantees.
No Studio instance is currently connected. A concrete comparison and proposed
disposable native test scope are in
[release trust decision](STEP18/RELEASE_TRUST_DECISION.md).
This is a pending decision, not a completed stage or a change to permissions.

## Validated foundation checkpoint — 15 November 2026

Updated **15 November 2026, Asia/Riyadh**. Inspected GitHub baseline:
[`585f766`](https://github.com/HabibX34/RobloxAI/commit/585f766316c0ada8fd35401a49a8522ab1232a06).
Use this page for the current batch; dated issue archives and supplied audit
reports retain their historical meaning.
`main` advanced during validation to
[`8017afb`](https://github.com/HabibX34/RobloxAI/commit/8017afb25fe21bb51c8348f4100f40172cc435b1),
which is the integration base for the pull request.

## Delivered development batch

1. Verified the seven v0.18 rehearsal implementation/test files against the
   supplied package. They were initially missing from GitHub; the developer
   synced the same files to `main` during this batch. All seven match the
   tested local files after CRLF normalization, and the package SHA-256 matches
   issue #21. Before edits, all 358 baseline Python/Lua/PowerShell files matched
   the developer checkout.
   [Source manifest](evidence/2026-11-15/source-sync.json)
2. Declared runtime/test dependencies with transitive version pins; added
   pytest configuration and Windows setup/test scripts. A new CPython 3.14
   environment installed successfully and passed `pip check`.
3. Added `server/robloxai.py` and `scripts/start.ps1` around the existing chat.
   New history uses private user storage outside Git. `--check` validates
   imports and context settings without opening a database, calling a model
   or connecting to Studio. Existing history is not migrated.
4. Fixed the selected `step20-validation` profile: its missing `num_predict`
   caused context-manager startup to raise `KeyError`. The output reservation
   is now explicitly 1,200 tokens against its 8,192-token context window.
5. Enforced LF checkout bytes for Lua. Two existing full-repository plugin
   generation checks failed on Windows CRLF copies; both passed after this
   correction. Reviewed LF source hashes remain unchanged.
6. Added Windows/Ubuntu Python 3.11/3.14 CI, corrected the root README,
   retained both supplied reports and recorded source-free local evidence.
7. Fixed an HTTP early-close race identified by Windows CI and made the
   pending-read deadline test independent of setup speed. Four additional
   HTTP tests cover bounded rejection cleanup; existing authorization and
   production deadline behavior are preserved. The initial CI failures and
   diagnoses are retained in the [development log](DEVELOPMENT_LOG.md).
8. Fixed atomic readiness publication in the synthetic crash drill. The
   parent now sees the final marker only after its complete write and fsync,
   preventing termination during a partial marker. Journal/lock/quarantine
   checks remain intact; two added regression tests cover publication order
   and retained staging conflicts.

Focused validation: **61 tests and 65 subtests passed** on Windows, CPython
3.14.4. The restored 38-test rehearsal suite also passed with resource warnings
treated as errors on the existing CPython 3.15 environment. Plugin regression
after LF correction: **68 passed, 4 skipped**. Final full Windows regression:
**4,601 passed, 20 skipped, 214 subtests passed in 197.64s**. See the
[development log](DEVELOPMENT_LOG.md) and
[retained output](evidence/2026-11-15/windows-full-suite.txt).

Hosted CI passed all four full-suite jobs on implementation commit
`1858538b091e25abe466de91fa1cf3fa68c12963`: Windows Python 3.11/3.14 each
passed **4,621 tests**, and Ubuntu Python 3.11/3.14 each passed **4,619 tests
with 2 skips**. Every job passed 214 subtests.
[Successful CI record](evidence/2026-11-15/github-ci-success.json)

The real chat startup/context/exit smoke also passed with a new private SQLite
database, one conversation and zero messages; the tracked historical database
was unchanged. [Smoke report](evidence/2026-11-15/chat-smoke.json)

The explicit synthetic rehearsal returned its offer and receipt/result
acknowledgements. Its separate closed audit recorded four events,
`state: unknown`, `quarantined: true` and `peer_reported_outcome: proposed_observed`.
Restart returned exit code 1; the journal hash stayed identical before/after
audit and restart refusal. [Evidence](evidence/2026-11-15/README.md)

## Numbered roadmap

| Workstream | Current position | Remaining acceptance |
| --- | --- | --- |
| Steps 1–17 | Closed on GitHub; context, chat, plans, review, inspection and preview foundations exist | Preserve regression coverage |
| [Step 18 / #21](https://github.com/HabibX34/RobloxAI/issues/21) | In progress. Five native connection scenarios are eligible for manual review; v0.18 synthetic exchange source is present in this candidate | Manual native gate decision; trusted read/policy/approval binding; command/editor transport; verification and uncertain-write recovery |
| [Step 19 / #22](https://github.com/HabibX34/RobloxAI/issues/22) | In progress. Bounded read, planning, scheduler and report-review workflows have prior acceptance | Integrated authorized act/verify/test/diagnose/repair workflow and cumulative limits |
| [Step 20 / #23](https://github.com/HabibX34/RobloxAI/issues/23) | In progress. Read/review checkpoints, owned attempts, stop and fresh review on restart have prior acceptance | General operation/approval recovery, write reconciliation and full migration/crash matrix |
| [Step 21 / #2](https://github.com/HabibX34/RobloxAI/issues/2) | Complete and merged through PR #30; full local/hosted checks and live-model summary fixture passed | Preserve regression coverage |
| [Step 22 / #1](https://github.com/HabibX34/RobloxAI/issues/1) | Complete and merged through PR #30; stable-ID review, confirmed deletion and derived-memory invalidation verified | Preserve regression coverage |
| [Step 23 / #24](https://github.com/HabibX34/RobloxAI/issues/24) | Complete and merged through PR #30; full local/hosted checks and native retrieval/model demonstration passed | Preserve regression coverage |
| [Step 24 / #25](https://github.com/HabibX34/RobloxAI/issues/25) | Planned; depends on trusted edits and orchestration | Bounded stoppable Studio tests, honest failure diagnostics and repair under cumulative budgets; disposable test scope distinct from production |
| [Step 25 / #26](https://github.com/HabibX34/RobloxAI/issues/26) | Planned; current plugin widgets are diagnostic connections | In-Studio chat/plans/diffs/progress/cancellation and policy-driven decisions; proposed, observed and executed states distinguished |
| [Step 26 / #27](https://github.com/HabibX34/RobloxAI/issues/27) | Planned; existing journals are component evidence | Integrated plan/action/policy/outcome audit, resource accounting, configurable retention and redacted diagnostics |
| [Step 27 / #28](https://github.com/HabibX34/RobloxAI/issues/28) | Planned; component negative tests already exist | Integrated threat/race/recovery/stop matrix, both approval modes and no replay, stale-target or cross-project escalation |
| [Step 28 / #29](https://github.com/HabibX34/RobloxAI/issues/29) | Planned; depends on Steps 1–27 | Reproducible complete native workflow, exact acceptance checklist, documented limitations and user validation before the integrated release tag |

New rehearsal evidence is synthetic. It does not accept the native gate,
enable general Studio writes or close Steps 18–20. The historical connection
report remains `native_gate_accepted: false`. Reviewed canonical connection
source pins and installed plugins are unchanged.

## Next implementation sequence

1. **Step 18 trusted binding:** connect the exchange foundation to current
   authenticated `HostReadBinding` evidence and registered plan/action,
   preview, policy and approval records. Bind exact target/class/source hashes,
   context, expiry, ownership and revocation. Test both approval settings and
   reject stale scope, replay, source conflicts and expired authority.
2. **Native contract and acceptance:** review retained connection evidence
   and record mutation-time trust/crash assumptions. Implement a separately
   versioned, default-disabled editor candidate against that concrete contract.
   Preserve uncertainty where an atomic fence remains unproven.
3. **Steps 19–20 integration:** extend the accepted operation adapters and
   durable scheduler; route edits through the accepted Step 18 boundary.
   Revalidate decisions against fresh evidence, ownership and budgets.
   Coordinate test/diagnosis/repair with Step 24; a peer result claim cannot
   replace independent verification.
4. **Product/API work:** implement the general API lifecycle and schemas on
   stable services, then the plugin UI. Memory controls and retrieval now
   have their own delivered implementation above. Optional C++
   inference remains a separate, unimplemented component.
5. **Steps 24–28 acceptance:** build stoppable disposable Studio tests and
   bounded repair on the accepted operation lifecycle; expose honest state
   and decision controls in the plugin; join audit/resource/retention records
   across the actual workflow; run adversarial/concurrency/recovery checks
   under both approval settings. Retain the end-to-end demonstration and
   obtain the issue's explicit user validation before tagging a release.

These are remaining deliverables. Each batch needs code, negative/fault tests,
local full-suite results, native evidence where required and a dated docs entry.

## Source context

- [Development log](DEVELOPMENT_LOG.md)
- [Steps 18–20 completion plan](STEPS18_20_COMPLETION_PLAN.md)
- [Supplied historical reports](reference_reports/README.md)
- [GitHub roadmap](https://github.com/HabibX34/RobloxAI/issues/3)
