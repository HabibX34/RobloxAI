# Trusted local editor development evidence — 19 November 2026

For the current workflow/panel/audit candidate, see
[the latest checkpoint](#latest-panel-audit-and-hardening-candidate) at the end
of this dated record. Earlier pending/count statements describe their own stage.

**Latest integrated count: 27/28.** [PR #34 final CI](github-panel-audit-hardening-ci.json)
and [fresh all-28 issue state](panel-integration-checkpoint.json) confirm that
only release validation remains. No release tag has been created.

**Integrated:** [PR #32](https://github.com/HabibX34/RobloxAI/pull/32) merged at
`efd57c3685a45ce998691a1e686769b8b9b46fa9`. The final head `cf9d107` passed
the [four-job hosted matrix](github-editor-final-ci.json). Step 18 is closed;
the [live issue snapshot](editor-integration-checkpoint.json) confirms 21/28.
Later native runtime probes are separate Step 24 research, not editor acceptance.

The user explicitly selected choice A. This candidate trusts the operator's
local PC/plugin while preserving scope, source CAS, approvals, backups,
budgets, expiry, stop and uncertainty controls. It does not claim platform
attestation or atomic external revocation.

- Focused warning-strict Python acceptance: **56 passed in 8.62s**.
  Real loopback sockets, SQLite, backup vault and existing trusted registries;
  synthetic peer only, not native Studio write evidence.
- Native Studio compiler accepted the whole candidate inside an uncalled
  function. The plugin body was not executed by that compilation check.
- [Extracted guard results](luau-editor-guard-tests.json): **21 passed** in
  the actual Luau runtime, with explicitly simulated ScriptEditorService and
  Instance dependencies. No real editor write occurred in this harness.
- [Exact assembled guard harness](local-editor-guard-harness.luau.txt).
- [Complete local suite output](windows-local-editor-full-suite.txt):
  **4,756 passed, 20 skipped and 214 subtests passed in 236.49s** on Windows
  with CPython 3.14.4. This includes the new host/package tests. The generated
  package and CI sync check were added during that run; no Python runtime or
  test source changed during the run. Exact package sync was checked separately.

The new unsaved local Place1 was created for this work. Its initial selected
claims were place ID 0, universe ID 0, name Place1, Edit mode and an empty
ServerStorage. The existing cloud Mouse Escape game was not modified.

The candidate package is deterministic XML, with the exact reviewed Lua as
its ProtectedString Source. Native deployment and real apply/restore/fault
observations follow the complete local pass. Private tokens, backups and
journals stay outside Git; public fixture setup will be identified explicitly.

The official [ScriptEditorService reference](https://create.roblox.com/docs/reference/engine/classes/ScriptEditorService.md)
was checked on this date: the editor can retry callbacks; callbacks cannot
yield; returning nil cancels an update. GetEditorSource observes edit-time
text. These API semantics do not establish the stronger historical external
atomic guarantee, which choice A does not claim.

## Real native editor milestone

Installed package SHA-256:
`9ecebc2a087b462623a8587c527e66a0f747362c90ea2bafe9b9abb863a4ab8d`.
Lua SHA-256:
`629a0a4343a973e7247c58d95d013e8c8d3d1ccbe6dea240c8dae64699fa4c34`.
Both matched the reviewed checkout and deterministic package builder.
All ten older connection source pins passed unchanged.

The already-open empty Place1 did not reload a newly installed local plugin.
A second fresh unsaved Place1 loaded it. All actual fixtures/edits below used
Studio ID `bc934eae-ba3f-4d3c-b5a9-671a96988a2c`, native version
`0.748.0.7481526`, place/universe 0/0, Edit mode. Its initial ServerStorage
was empty. Only the public A/B ModuleScript fixtures were created. The earlier
empty Place1 and cloud Mouse Escape window were outside the mutation scope.

| Evidence | Actual observation |
| --- | --- |
| [Approval required](native-editor-approval-true.json) | Both channels paired; unreviewed request blocked before intent; unarmed edit denied; approved exact work scope applied A, restored A; external source change rejected before intent; newly previewed reset verified |
| [Discretionary review off](native-editor-approval-false.json) | Pair/arm still required; unselected target refused; unarmed edit denied; A apply/restore verified; B replaced with a different Instance carrying identical bytes, then rejected before intent |
| [Retained negative review and result fault](native-editor-fault.json) | Deliberately pending and rejected plan reviews refused with no intent; B's result was deliberately dropped by the host after actual native mutation; backend remained unknown and UI disarmed with “Outcome uncertain; do not replay” |
| [Separate Studio reads](native-editor-separate-read-witnesses.json) | MCP GetEditorSource reads independently of the custom plugin/host matched apply, restore, external conflict, replacement and final lost-result fixture bytes |
| [Restart quarantine](native-editor-restart-quarantine.json) | Same root/journal refused before either listener constructor; both ports closed; journal SHA unchanged; eight backups verified; one unresolved record preserved |

These native tests use **public setup pairing fixtures**, explicitly marked
in each report. They establish supported local choice-A operation and failure
behavior, not the older strict canonical native gate or independent platform
identity. No security/permission prompt appeared during this local-plugin
test. Scope was armed only after displaying and reviewing the exact A/B paths.
The host's private SQLite journal, backups and generated session secrets stay
outside Git; no journal reset or new-directory bypass was used.

The [first pairing attempt](native-editor-pairing-precondition-failure.json)
is retained: the harness called the authority-checking `binding()` before
pairing, deliberately causing the unbound channel to close. Corrected status
observation does not run an authority check. There was no edit intent.
The first negative-review run caught only EditorError, so expected
WriteGateError/PreviewError refusals were recorded as error types. The final
fault report repeats them with explicit current review status and no-intent
checks; none was bypassed or converted to an approval.

After the final fault, **A is baseline and B is proposal**, while the backend
correctly retains B as unknown. The supported reconciliation workflow is the
next implementation batch. No require, playtest, save, publish or cloud game
edit occurred in this milestone. No stage is closed by these counts alone.

The final supervised [host harness](native-editor-host-harness.py.txt) and
[restart probe](native-editor-restart-probe.py.txt) are retained as text for
review. They ran from `buffer/native-editor-2026-11-19/`; their relative paths
assume that location. Their earlier status/catch corrections are described
above. These are controlled public-fixture diagnostics, not product launchers.
The [implementation manifest](editor-milestone-source-manifest.json) records
exact source/package hashes, unchanged connection pins and actual local counts.

## Same-journal reconciliation and supported source classes

- [22 warning-strict reconciliation checks](reconciliation-focused-initial.txt).
- [Combined warning-strict acceptance](editor-reconciliation-warning-strict.txt):
  **91 passed / 28 subtests in 23.14s**.
- [Corrected full Windows suite](windows-editor-reconciliation-final-suite.txt):
  **4,778 passed / 20 skipped / 214 subtests in 246.22s**.
- [First full run, retained failure](windows-editor-reconciliation-full-suite.txt):
  Windows aborted an old split-frame request while the strict rehearsal server
  rejected `/v2/pair` early. [Fixture evidence](rehearsal-fixture-follow-up.json)
  verifies all 13 original test-function ASTs/assertions unchanged. Only the
  two client helpers changed to complete header/body frames; production
  rehearsal sources did not change. The focused import/log-path setup issues
  described in the guide are not counted as full passes.
- [First editor commit hosted CI](github-editor-first-milestone-ci.json): all
  four Windows/Ubuntu Python 3.11/3.14 jobs passed on `e1b4ef2`. This record
  deliberately excludes later reconciliation source, whose CI follows.

[Native reconciliation](native-editor-reconciliation.json) used the original
private journal, migrated schema 1 to 2 and preserved all eight edit rows.
Wrong acknowledgement kept one unresolved record. The exact reviewed
transaction/hash/classification plus a second fresh read appended one source-free
record, releasing quarantine while keeping edit delivery disabled. Direct
command offers were refused before and after acknowledgement. This is a
trusted-operator test confirmation, not a claim that a human typed it or that
the old write's execution was proven.

[A separate normal host](native-editor-recovered-restore.json) then started on
that same journal and restored B from its original private backup via a **new**
registered/approved-scope transaction. The original unknown row stayed identical.
[Separate Studio read witnesses](native-editor-reconciliation-separate-witnesses.json)
confirmed B's proposal before acknowledgement and A/B baseline after restore.
[Passive recovery audit](native-editor-final-recovery-audit.json) verified all
nine backups, one append-only reconciliation, zero unresolved records, no
dispatcher/offer on restart and unchanged journal bytes. The earlier eight-row
quarantine proof remains a separate historical checkpoint.

For supported class coverage, only two additional public fixtures were created
in this same disposable place: `ServerStorage/RobloxAI_Script_Fixture` (Script)
and `ServerStorage/RobloxAI_LocalScript_Fixture` (LocalScript), both disabled
before testing and throughout. A separately displayed exact scope selected
only those objects. [Native class results](native-editor-script-classes.json)
and [separate MCP witnesses](native-editor-script-class-witnesses.json) record
real apply/restore for both. All four fixtures are at baseline in Edit mode;
no gameplay, require, save or publish occurred. The original cloud game stayed
outside every mutation scope. The exact installed Lua/package did not change.

Final controlled diagnostic code is retained as text: [reconciliation/restore
host](native-editor-reconciliation-host.py.txt), [nine-row passive audit](native-editor-final-audit.py.txt)
and [disabled-class host](native-editor-class-host.py.txt). These ran from the
same `buffer/native-editor-2026-11-19/` location and reused its private-root
pointer; the private directory itself and credentials were not committed.

After class coverage, the [final 13-row audit](native-editor-final-class-audit.json)
verified all 13 private backups, the preserved original unknown row, one
reconciliation, zero unresolved rows, unchanged passive-restart journal bytes
and no queued action. Its [diagnostic](native-editor-final-class-audit.py.txt)
preserves the earlier nine-row audit separately. The final
[reconciliation source manifest](editor-reconciliation-source-manifest.json)
pins every current editor/reconciliation source/test file and the unchanged
native package and ten historical dependencies.

## Owned native tests and module workflow candidate

The new candidate and exact evidence boundaries are described in
[the module workflow guide](../../STEP19/MODULE_WORKFLOW.md),
[durable recovery](../../STEP20/WORKFLOW_RECOVERY.md) and
[owned native tests](../../STEP24/OWNED_NATIVE_TESTS.md).
Full local regression/CI and integration are pending. The numbered count remains
21/28; Steps 19/20/24 are not closed by this checkpoint.

The retained CLI/module/test JSON files include failed initial probes and
pre-settling unknown outcomes. The repeated `*-settled-launch.json` cases and
`native-full-workflow-approval-true-settled-cli.json` provide actual corrected
native outcomes. The abrupt-exit checkpoint, resumed result and separate history
readback preserve the same job/journal/deadline and show no old-write replay.
The additional live no-discretionary-review case was rejected by automatic
approval review and remains pending explicit user permission; it is not a pass.
Raw copied source, proof, XML, logs and backup contents remain private off Git.

Full owned-workflow Windows regression passed: **4,855 passed / 21 skipped /
214 subtests in 258.08s**. All 16 candidate source files and ten historical
connection pins matched the recorded freeze after the suite. Hosted CI and
integration remain pending; no new numbered stage is closed at this checkpoint.

## Latest panel, audit and hardening candidate

19 November 2026. [PR #34](https://github.com/HabibX34/RobloxAI/pull/34) merged at
`1f025f589bebc50eed9114bfde7c6c7fe912138d`; Steps 19/25/26/27 closed, **27/28**
numbered steps closed. The core workflow [PR #33](https://github.com/HabibX34/RobloxAI/pull/33)
previously closed Steps 20/24 at **23/28**. The
[exact core hosted matrix](github-owned-workflow-ci.json) passed all four jobs.
The records below and earlier pending text retain their historical checkpoints.
The current candidate has a separate
[19-file source/package freeze](panel-audit-hardening-source-manifest.json).
The final Windows regression, including the packaged-asset equality follow-up,
passed **4,893 tests / 21 skips / 214 subtests in 274.95s**. The previous passing
[freeze](panel-audit-hardening-before-packaging-check-manifest.json) and
[log](panel-audit-hardening-before-packaging-check-suite.txt) are retained.
Runtime/native-tested plugin/controller bytes are unchanged. The new exact-byte
Git rule prevents fresh Windows checkout newline conversion of the package.
All four exact-head hosted jobs passed and are [recorded with skip reasons](github-panel-audit-hardening-ci.json):
Windows 3.11/3.14 each **4,913 / 1 skip / 214 subtests**; Ubuntu 3.11/3.14 each
**4,906 / 8 skips / 214 subtests**. Windows skips only the non-Windows refusal
test; Ubuntu skips Windows Job Object/PowerShell/CIM checks. The
[all-28 issue snapshot](panel-integration-checkpoint.json) leaves only Step 28.
Explicit user validation precedes the first tag/release; neither is inferred.

| Check | Actual result and evidence |
| --- | --- |
| Full false-mode workflow after explicit user permission | [First pass](native-full-workflow-approval-false-explicit-user-approved.json), then [final provider-pinned repeat](native-full-workflow-approval-false-final-provider-pin.json): actual model, declared bad first proposal, real failing cases, NEW model repair/new conditional edit, three passing cases and confirmed cleanup |
| Independent final false-mode source | [Separate MCP and Node SHA-256 witness](native-full-workflow-false-provider-pin-independent-readback.json): tested digest matches, host closed, source omitted |
| Installed final Workflow panel | [Current histories](native-workflow-panel.json): genuine current plan/write/test UI decisions, one verified edit/backup, three native passes; second explicit job durably cancelled before write/test |
| Per-job UI truth | [Independent native labels](native-workflow-panel-ui-witness.json): first job completed, second has no native evidence, disconnect clears badges; [separate source read](native-workflow-panel-independent-source.json) unchanged after cancellation |
| Extracted Lua projections | [Eight assertions passed](panel-native-projection-checks.json), actual helper source but simulated UI dependencies; distinct from installed native UI |
| Audit and privacy | Product [false-mode export](native-workflow-false-redacted-audit.json), [reviewed panel export](native-panel-reviewed-redacted-audit.json), [real dry-run retention](native-workflow-diagnostic-retention-dry-run.json) and [independent history/budget/source-omission verification](native-workflow-audit-independent-verification.json) |
| Focused warning-strict integration | 104 passed in 29.66s: panel, hardening, privacy, module workflow/console/store and trusted editor; source frozen afterward |
| First full candidate regression | [Retained live-port conflict](panel-audit-hardening-live-port-conflict-suite.txt): 4,891 passed, two fixed-8767 bind failures, 21 skipped, 214 subtests, 280.79s; native host held that port |
| Hosts-closed full candidate regression | [Passing run before package-test follow-up](panel-audit-hardening-before-packaging-check-suite.txt): **4,893 passed / 21 skipped / 214 subtests in 278.05s**, unchanged original freeze |
| Package-test follow-up final repeat | [Full log](panel-audit-hardening-final-suite.txt): **4,893 passed / 21 skipped / 214 subtests in 274.95s**, unchanged final freeze including the shipped-asset equality assertion and byte-preserving Git rule |

The final installed panel package is
`e932cc7d284a94f4c1134c65344777bf2f98c339e2f8291ded6f94f47d9b4019`.
The [pre-correction native report](native-workflow-panel-pre-badge-fix.json),
[stale-badge finding/correction](native-workflow-panel-stale-badge-correction.json)
and [first strict pairing refusal](native-workflow-panel-first-pairing-refusal.json)
are preserved. They are not replaced by the later pass. The earlier automatic
review rejection of false-mode native testing also remains; the user then
explicitly authorized this disposable test. No approval was inferred.

Only generated local 0/0 fixtures were in mutation/native-test scope; the open
cloud game was untouched. UI review clicks were trusted automated operator
decisions on that reviewed fixture, not claims of manual human typing. Private
source, full prompts, native proof/XML/raw logs and backup contents remain off
Git. [Panel guide](../../STEP25/WORKFLOW_PANEL.md),
[audit/privacy](../../STEP26/AUDIT_AND_PRIVACY.md),
[trust/fault boundaries](../../STEP27/SECURITY_AND_HARDENING.md) and
[release/demo/acceptance checklist](../../STEP28/RELEASE_CANDIDATE.md).
