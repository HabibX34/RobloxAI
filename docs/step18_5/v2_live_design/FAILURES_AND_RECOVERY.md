# Failure, callback and recovery semantics

## Host state requirements

The names here describe the proposed durable semantics. They are not a migration or a claim that the current scoped-v1 journal implements this v2 design. `OfflineUncertaintyLedger` is a symbolic reference with no filesystem or journal operations.

```mermaid
flowchart TD
    A["New"] -->|"fresh checks and backup"| B["Prepared"]
    B -->|"durable offer intent"| C["Offer may exist"]
    C -->|"matching receipt"| D["Plugin reports pending"]
    D -->|"matching result"| E["Plugin reports proposed source"]
    E -->|"separate fresh readback"| F["Proposed source observed"]
    C -->|"loss or contradiction"| U["Unknown; quarantined"]
    D -->|"loss or contradiction"| U
    E -->|"loss or contradiction"| U
    U -->|"later observations"| U
```

A final proposed-source observation is still channel-scoped evidence, not platform attestation, durable publish or a promise of future state. A new command is a new reviewed transaction/session, never a graph edge out of unknown. The general system may later support a separately reviewed human recovery decision, but this design does not supply an automatic recovery operation.

## Required outcomes

| Boundary or fault | Required treatment |
| --- | --- |
| Preflight fails before durable offer intent | Record blocked preparation, release only under current safe preflight rules; no network offer exists |
| Backup/journal/lock acquisition fails | Stop before offer; never send source then attempt to create backup retrospectively |
| Crash after durable intent but before a confirmed response | `unknown`; intent is enough to require quarantine because the restarted host cannot establish nondelivery |
| Response write, receipt or receipt-ack loss | `unknown`; no retry or second offer; receipt absence is not evidence of nondelivery |
| Read session disconnect/replace/expire | Revoke host mapping and pending grants; plugin must invalidate local pending authority when detected; delivery of revocation is not guaranteed |
| Plugin reload/re-pair, scoped epoch or host restart | New labels/credentials; reject all stale offers, probes and results; preserve previous journal uncertainty |
| Duplicate/gapped request sequence or consumed probe challenge | Reject and quarantine any session with possible delivery; no independent watchdog counter |
| Delayed lease response | Compute deadline from local probe send, not arrival; expired responses do not renew pending state |
| Human cancel or deadline/lease expiry | Clear approval/UI; no automatic replacement; after possible offer keep conservative uncertainty unless separately justified by reviewed recovery evidence |
| Callback retries with same baseline | Re-run local checks for each invocation of the single editor call, bounded at 16 |
| Callback retries with changed source/object/ancestry/class | Return nil and invalidate authority; never overwrite a newer user edit |
| Host dies after last successful probe | Residual race remains; short lease is not an atomic fence; record uncertainty, not guaranteed nondelivery |
| Editor call returns/throws but result transport fails | Preserve uncertainty; do not infer baseline or success from the exception alone |
| Result reports proposed hash | Record plugin claim; a separate fresh readback is still required |
| Result labels baseline/other but hash contradicts label | Reject correlation; do not turn malformed reporting into success |
| Fresh baseline read after an interrupted offer | Current observation only; cannot prove no later pending callback or prior nondelivery |
| Source readback disagrees or cannot be obtained | `unknown` with quarantine; no automatic retry/rollback |
| Unknown journal at restart | Block new preparation under the lifetime target lock even if no kernel lock remains held |

## Callback and approval boundaries

One approval is consumed for one editor-call attempt bound to exact target and bytes. Internal callback retries are not additional commands, and they do not refresh approval. Local guard matches are observations, never executable capabilities in the reference model. An approval cannot be reused after disconnect, a fresh session, a policy change, a timeout or a source conflict.

Never move a remote request into the non-yielding editor callback. Never interpret the last successful HTTP grant as an authority that survives indefinitely while Studio is paused. The future clock provider's behavior across suspension, clock reversal and long scheduler stalls is a separate acceptance item; no choice of clock in this package solves the external atomic-fence gap.

## Private durable evidence and locks

A future host must hold the exact project/target kernel lock across backup, durable intent, attempted offer, response correlation and final readback or durable uncertainty. The private journal must be flushed before an offer can leave the process. Lock release after a crash is not journal resolution. The same private lock namespace must be used by every participating writer; uncooperative editors remain outside it.

Keep private backup bodies, journals, tokens, typed confirmations, transport IDs and raw payload logs off Git. Repository artifacts contain only synthetic examples and aggregate evidence. A content hash is not a substitute for a private backup, a signature or a platform identity assertion.

## Recovery proposal

This stage performs no recovery. A later procedure must first identify the actual prior worker and plugin configuration, invalidate old pending state, preserve journal/locks and observe an appropriate conservative grace interval under the reviewed protocol. An interval alone cannot prove an atomic crash fence.

Then use a separately authorized authenticated read-only observation. Compare exact source to recorded expected/proposed digests while retaining its plugin-reported provenance. Any human finalization must name the transaction and disposition, remain separate from evidence collection and avoid requeueing the old request. Existing v1 recovery commands must not be reused as v2 journal migrations without review.
