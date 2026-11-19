# Trusted local Studio editor

Started 19 November 2026 after the user's explicit choice A. Development
branch: `codex/trusted-local-editor`. This is the supported trust contract;
the older strict-design and simulation records remain historical.

## Contract

Trust the local operator, PC and installed plugin. Pairing authenticates
possession of local credentials; place/instance labels remain plugin claims.
An authorized in-flight callback may finish after backend disconnection.
Unknown results are quarantined and never automatically replayed.

The first native scope is unsaved disposable Place1 and these exact
ModuleScripts, with public fixture contents and no require/gameplay run:

- `ServerStorage/RobloxAI_Scoped_Test_A`
- `ServerStorage/RobloxAI_Scoped_Test_B`

The open cloud game is outside this scope. No publishing or release tag is
part of this first acceptance batch.

## Implementation boundary

Use a new versioned editor protocol and opt-in entrypoint. Preserve the ten
reviewed connection pins and old lab channels. Bind the writer peer to the
actual host-owned read session; take fresh source receipts from that session.
Use registered plans/actions, previews, policy, action review and BackupVault.
JSON identifiers and model responses are never capabilities.

Before delivery: recheck the exact registered preview, policy/review state,
scope, current session, source baseline, deadline and action budget; save a
private verified backup and durable intent while holding the target lock.
Delivery is one-shot. A delivered/unknown record survives restart.

Inside every non-yielding editor callback: check the pinned instance and
class, unique path resolution, selected place context, local session/stop,
lease, retry cap and exact editor baseline bytes. Return no replacement on
mismatch. Verify proposed bytes through a new correlated read after the peer
result. Restore is a separate reviewed conditional action.

## Acceptance

Test both approval settings; default denial; correct apply and conditional
restore; changed source/instance/scope; stale or denied review; cancellation,
expiry, duplicate delivery, lost response and restart quarantine. Retain
private backups/journals and publish source-free evidence. Run focused checks
and the full local suite before pushing code, then the hosted matrix.

Native bounded apply/restore and fault observations are recorded below.
This candidate is an explicit source-edit capability; it is not yet integrated
with the general autonomous run/test/recovery loop and does not close Step 18.

## Candidate usage

The new console is separate from the normal chat launcher and defaults to
disabled. Startup without `--run` creates no listeners, files or Studio work.
Use the generated `studio_plugin/RobloxAI_Trusted_Local_Editor.rbxmx` local
plugin; its packaged Source is checked against the reviewed Lua in CI.
Keep the existing read-only Bridge disconnected while using this candidate.

Create the exact two ModuleScripts in a fresh unsaved Place1 before pairing.
Use non-running public fixture contents such as `return {value=1}`. The scope
pins those actual Instance references once. Deleting/recreating a script at
the same path does not inherit the selection, even if its source is identical.

From the repository root, with a pre-existing private directory outside Git:

```powershell
.\server\.venv\Scripts\python.exe -B server/try_trusted_local_editor.py
.\server\.venv\Scripts\python.exe -B server/try_trusted_local_editor.py --run --data-dir C:\PrivateData\RobloxAI\EditorRun --project RobloxAI_Disposable --place-name Place1 --allow-unpublished --target ServerStorage/RobloxAI_Scoped_Test_A=ModuleScript --target ServerStorage/RobloxAI_Scoped_Test_B=ModuleScript
```

The default read/editor ports are 8765/8767. Paste the temporary combined
pairing code only into the candidate's Local Editor widget in that place.
Review the displayed project/targets and arm the scope. Pairing alone cannot
arm the plugin. Disconnect disarms locally before any network wait.

The console supports:

```text
status
preview ServerStorage/RobloxAI_Scoped_Test_A C:\PrivateData\proposed.lua
apply PREVIEW_ID
restore BACKUP_ID
apply RESTORE_PREVIEW_ID
stop
```

Previews show the full registered diff before dispatch. The configured
`assistant.require_approval` is respected. Exact current plan/action phrases
are requested when policy requires review; an interrupted/wrong confirmation
can resume the same pending request. Existing pending/denied decisions never
disappear under unattended mode. `--no-discretionary-review` is an explicit
local preference override, not a capability expansion.

For already reviewed routine work, the trusted operator may explicitly pass
`--approved-work-scope`. This registers ten-minute bounded scopes for only
the exact configured targets. They can avoid repeated discretionary prompts
with approval mode on. They do not override a deliberate pending/denied
review, a disabled operation, a source conflict, session loss or budget limit.

The supported operation replaces an existing Script/LocalScript/ModuleScript
source, at most 16 KiB per source. No object creation/deletion, properties,
arbitrary Luau execution, saving or publishing endpoint exists. The current
plugin supplies source reads only for its selected targets; the existing
general read-only inspection plugin remains a separate capability.

## Current verification

Full Windows regression: **4,756 passed, 20 skipped, 214 subtests passed**
in 236.49s. Warning-strict real HTTP/SQLite/registry/backup tests: **56 passed**. The first
focused run correctly rejected the operator plan's wrong E1 step identifier;
it was aligned to the existing S1 contract before these passes. The actual
plugin compiled in Studio without running its body. Its unchanged extracted
guard functions passed **21 Luau cases** with simulated editor dependencies,
including retry conflict, cancellation, expiry, object replacement, duplicate
paths, class/place changes, postcheck failure and callback/spent limits.

[Dated evidence](../evidence/2026-11-19/README.md) distinguishes simulated
guards from real plugin/UpdateSourceAsync acceptance. In Studio
`0.748.0.7481526`, the installed exact candidate paired, denied unarmed edits,
applied A and conditionally restored A with both approval modes. Separate MCP
editor reads matched every apply/restore. A changed baseline and same-source
replacement Instance were refused without an intent. Deliberately pending
and rejected reviews still blocked with discretionary review disabled.

The final controlled host fault discarded B's result after the real plugin
changed it. Backend outcome stayed `unknown`, the plugin disarmed and the
same private journal refused restart before either listener was constructed.
The journal bytes were unchanged and all eight private backups verified.
B remains at the proposed public fixture bytes pending the next explicit
reconciliation implementation; A is at its original baseline. No game was
run, saved or published, and the cloud game was not modified.
