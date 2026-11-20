# Studio workflow panel

19 November 2026. The separate installed plugin passed final native verification
and the complete final Windows regression (4,893 passed / 21 skipped / 214 subtests,
274.95s, including shipped-package equality). Integrated by
[PR #34](https://github.com/HabibX34/RobloxAI/pull/34) after four green exact-head
hosted jobs; Step 25 is closed. [Actual matrix](../evidence/2026-11-19/github-panel-audit-hardening-ci.json).

The Workflow panel accepts a short development request for one operator-selected
existing ModuleScript. It shows the fixed inspect → implement → test/repair →
verify plan, progress, exact source hashes, a unified diff, full original/proposed
source, current reviews, cumulative usage and a persistent Stop button. Model
questions appear as task questions. Answers supply data and cannot grant access.
This panel is a module development conversation; the broader persistent chat,
memory and retrieval commands remain in the [chat launcher](../../README.md).

## Install and connect

Copy `studio_plugin/RobloxAI_Trusted_Local_Editor.rbxmx` and
`studio_plugin/RobloxAI_Workflow_Panel.rbxmx` to the local Studio plugin folder,
then open a fresh Studio window. Use only one active host on the selected ports.
Do not install the historical lab plugins as part of this setup. Verify the
packages against the [candidate source manifest](../evidence/2026-11-19/panel-audit-hardening-source-manifest.json).

Follow the [release demo](../STEP28/RELEASE_CANDIDATE.md) to start the host with
`--run --panel`, a private directory, explicit project/place/target, an installed
Studio executable and SHA-256, and operator-reviewed test suites. Without
`--run`, the launcher creates no files/listeners and makes no Studio/model calls.

In **Local Editor**, enter the host's temporary read/editor pairing code,
Connect, review the displayed project/place/selected target, and arm that scope.
In **Workflow**, enter its separate temporary panel code and Connect. Codes are
local credentials: do not paste the console or pairing fields into GitHub.
The installed plugins default to disconnected and edits disarmed.

Enter a request and choose Develop and test. Review the current plan and exact
diff when prompted. Approve/reject applies only to the displayed request ID and
its full context fingerprint. A stale/double/replayed decision refuses. The host
uses the genuine plan/action approval services; a button does not import an
approval from model text. Policy can omit discretionary prompts only when its
other authorization requirements are met.

## Indicators and stop

Proposed source, a source-verified edit and passing native cases are separate
facts. Every new job clears prior source/test badges; a cancelled job with no
native run shows no native evidence. Successful completion requires a fresh
source read matching the tested source and confirmed worker cleanup. A test
failure, absent receipt, timeout or cancellation cannot produce completion.

Stop durably cancels the current job. Requested cancellation and confirmed local
worker cleanup have separate states. A lost UI heartbeat or changed editor
binding also requests stop. Disconnect closes the UI session; it does not prove
that an already-authorized Studio callback was atomically revoked. Preserve
private history on unknown outcomes and follow [recovery](../STEP20/WORKFLOW_RECOVERY.md).

After a terminal job, another explicit request gets a new job/graph and fresh
budget. The old graph is retired only while idle with no unresolved intent;
its previews stay cancelled and cannot revoke or act through the new graph.
There are at most ten explicit jobs per panel connection. A busy or uncertain
old editor prevents the next job and requires reconnection/reconciliation.

## Project controls and transport

While idle, the panel can adjust future-job action/model/output/input/retry/time
limits within operator-configured caps. Existing job charges never reset.
Project, target, tests, provider, executable, operation enablement and approval
policy remain host configuration. They cannot be changed by UI/model responses.

The control listener is exclusive `127.0.0.1:8769` by default, separate from
read 8765 and editor 8767. Pairing binds the exact live read session, host epoch,
plugin nonce and place claims. Every command needs the session secret and the
next sequence number. Strict framing rejects browser Origin, CORS, GET mutations,
duplicate keys, non-finite numbers, oversized/deep JSON and unknown fields/routes.
The listener bounds concurrency and read time; it is not a remote/public API.

The scrolling body and full-source controls use native
[ScrollingFrame](https://create.roblox.com/docs/reference/engine/classes/ScrollingFrame)
and [TextBox](https://create.roblox.com/docs/reference/engine/classes/TextBox)
widgets. RichText is disabled for all untrusted text. The panel never runs source
directly; the accepted Local Editor package remains unchanged.

## Retained corrections

The first native pairing refused an extra place-claim field before creating a
job. A later native success/second-job cancellation exposed stale test text from
the first job. Both records are preserved. The final package derives every badge
from the current job only, clears absent source/runtime data, and has eight
extracted Luau projection assertions plus native re-verification. See
[the evidence index](../evidence/2026-11-19/README.md) for actual outcomes and
the distinction between Python fixtures, extracted Luau checks and installed UI.

The final installed package `e932cc7d284a94f4c1134c65344777bf2f98c339e2f8291ded6f94f47d9b4019`
passed a real local-model job with current plan/write/test UI approvals, one
verified transaction/backup, all three native cases and confirmed cleanup.
Usage was one model call, 2,048 output reservation, 935 input characters and
nine actions. A second explicit job on the same connection had its own model
call and pending plan, then the pinned Stop button durably cancelled it with
two actions, zero new transactions and no native receipt. The widget correctly
displayed **Native cases have not run for this job**, then cleared evidence on
disconnect. [Actual histories](../evidence/2026-11-19/native-workflow-panel.json),
[independent UI witness](../evidence/2026-11-19/native-workflow-panel-ui-witness.json)
and [fresh source witness](../evidence/2026-11-19/native-workflow-panel-independent-source.json).
These clicks were trusted automated operator decisions on the disposable
fixture, not a claim that a person manually typed each review.
