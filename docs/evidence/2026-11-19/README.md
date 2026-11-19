# Trusted local editor development evidence — 19 November 2026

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
