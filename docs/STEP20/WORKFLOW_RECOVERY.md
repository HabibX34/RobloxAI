# General module workflow persistence and recovery

19 November 2026. Integrated by [PR #33](https://github.com/HabibX34/RobloxAI/pull/33)
after native acceptance, full local regression and four green exact-head CI jobs.
This extends the supported bounded module workflow, while keeping
the accepted inspection and conversation databases unchanged.

`workflow.sqlite3` in a private directory stores versioned validated plans,
target/test/policy/editor-root fingerprints, attempts, stop requests, pending
questions/reviews and append-only receipt chains. Source, full model replies
and diagnostic traces use separate bounded content-addressed private files.
An OS-backed job lock must be held before opening an attempt. SQLite FULL
synchronous transactions serialize reservations, decisions, stop and completion.

The new backend reuses the existing inspection runtime's budget and history
validation engine through trusted class-level table/schema adapters. It does
not copy or reset accounting. Limits, charged failed/abandoned model requests,
output reservations, input-character counts, actions, retries and the wall
deadline survive process downtime. These are reservations and character
counts, not measured provider token costs.

Final completion commits its receipt, runtime phase and attempt outcome in one
transaction against stop. A terminal job cannot restart. Recovery creates a
new current attempt and new in-memory registries; no saved approval boolean
becomes an ApprovalService or action grant. Pending decisions are reissued
with predecessor/context provenance, fresh source and current policy. Answers
are task data. Decision rows must match their immutable request/decision events.

An unmatched model dispatch intent retains its charge and requires current
operator acknowledgement before a new charged request. A saved edit preview
is linked to the original editor journal before preparation. Recovery inspects
that journal even if a crash prevented saving the workflow result. A verified
write is adopted only after a new source read matches its exact proposed hash.
It is never delivered again. Source drift blocks. Unresolved editor uncertainty
blocks the normal host before listeners; use the existing observation-only
reconciliation flow. An acknowledged observation can permit entirely new
planning/review/backup/conditional delivery, never certify or replay the old edit.

Schema 1 contains jobs/runtime/receipts; schema 2 adds durable decisions.
Upgrade/downgrade is transactional. Downgrading an unused decision table keeps
jobs, receipts and budgets intact; any used decision history prevents a lossy
downgrade. Existing inspection migrations remain unchanged.

## Actual abrupt-controller acceptance

[Crash checkpoint](../evidence/2026-11-19/native-full-workflow-approval-true-crash-after-write.json)
deliberately used `os._exit(77)` after an actual plugin edit was read back and
committed to both journals. Python cleanup/finally did not execute. The plugin
subsequently showed disconnected/disarmed. No test worker was active at this
crash point.

The same job `15ccae97-d569-45ba-b315-fb13f9d2c129`, private editor journal,
backup vault and job database then [resumed in a new Python process](../evidence/2026-11-19/native-full-workflow-approval-true-resume-after-real-controller-crash.json)
with the same externally reviewed scope/configuration and fresh plugin pairing.
It repeated inspection, adopted the old verified edit without a command replay,
ran actual failing cases, requested a NEW local-model repair, applied a NEW
conditional edit and passed all three native cases.

[Separate history readback](../evidence/2026-11-19/native-workflow-crash-independent-history-readback.json)
verified the original deadline/created time, unchanged original editor rows,
interrupted/completed attempt lineage, one occurrence of the old transaction,
one new repair transaction and verified backups. Charges increased from **1 to
2 model calls** and **5 to 16 actions**, without a refund. A separate MCP source
read again matched the final native test hash
`b63630975e9b141ad287830f69e64142ca496de5fd2f650ed5b208eafdc4dc76`.

The earlier attempted restart with a different scope expiry was correctly
blocked by its changed policy fingerprint. Its terminal history is retained;
it was not reset or represented as the successful crash-recovery job.

Full local Windows regression passed **4,855 tests / 21 skips / 214 subtests
in 258.08s**. [Final core hosted matrix](../evidence/2026-11-19/github-owned-workflow-ci.json).
The later provider-hardening candidate pins actual provider configuration for
new jobs. Older prototype jobs without that immutable pin remain auditable but
cannot automatically resume under the newer controller; their definitions and
charges are preserved. The actual abrupt-crash experiment above remains evidence
for its original core version. Current pinned-job crash/review recovery has
separate regression coverage; no newer native crash is inferred from the old run.
