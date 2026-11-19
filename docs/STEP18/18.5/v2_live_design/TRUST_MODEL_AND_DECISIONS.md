# Trust model and explicit design decisions

> Historical strict-design record. On 19 November 2026 the user explicitly
> selected trusted local Studio (choice A). The new supported contract is in
> [the decision record](../../RELEASE_TRUST_DECISION.md) and
> [trusted local editor guide](../../TRUSTED_LOCAL_EDITOR.md). The original
> strict guarantees, tables and evidence below retain their historical
> meaning; the new editor uses a separately versioned protocol and does not
> relabel this design's unresolved guarantees as proven.

## Actors and claims

| Component / observation | What it can establish | What it cannot establish |
| --- | --- | --- |
| Host-held current action, policy decision and exact review fingerprints | Local authorization provenance if the trusted registries are intact | Which Roblox process/place received bytes |
| Kernel target lock and durable private journal | Exclusion among cooperating workers using the same lock root; recorded uncertainty | Exclusion of other plugins/editors; atomic coupling to Roblox's editor |
| Fresh host-owned Bridge snapshot | Continuity of that host's read session within the snapshot's bounds | Independent identity of the Studio process or place |
| Random pairing token and authenticated loopback session | Possession of the local secret under the stated trusted-local-machine assumption | Platform attestation, user intent, or protection from an equally privileged malicious local process |
| Plugin-reported place, universe, user, instance nonce and challenge echo | A correlated authenticated peer claim | Independent proof that the claimed application/place/user is real or correct |
| Human display comparison in a disposable place | Explicit operator intent for that displayed lab context | Cryptographic identity, remote-host authority at mutation time, or undo guarantees |
| Exact editor baseline bytes on every callback | A local condition on the editor-provided source for that invocation | An external server-crash fence or a guarantee about later unrelated edits |
| Separate read-only proposed-source observation | Source reported at that observation time under its channel's claims | Command causality, durable save/publish, future source state, or independent place attestation |

## Trust assumptions for any future disposable exercise

The host machine, trusted Python entrypoint, reviewed plugin installation and operator are assumed uncompromised. Pairing material remains private. Only one reviewed scoped writer candidate is enabled. The read-only plugin is separately identified. The place is disposable, the exact two named ModuleScripts are isolated and no gameplay/require action runs these fixtures. The operator verifies the visible context and full change before approving one attempt.

These assumptions are deliberately stronger than hostile-local-process resilience and weaker than independent Roblox platform attestation. Secret possession, OS PID inspection, source hashes, account lookup or matching labels must not be presented as stronger evidence than they provide. Unpublished place IDs of zero are claims, not a wildcard mapping to the intended project.

## Decision record

| Decision | Chosen design | Status |
| --- | --- | --- |
| Production or model-controlled writing | Remain disabled; identity and external atomic-fence requirements are unmet | Required by this design |
| First live target scope | At most the exact A/B ModuleScript fixtures in a supervised disposable place | Proposed future lab scope, not enabled here |
| Transport | Dedicated plugin-initiated loopback channel, no alias of existing channels | Design only |
| Protocol compatibility | Reject all old/design/shadow literals; no v1 fallback or upgrade-by-boolean | Required |
| Epoch representation | Four distinct canonical UUID4 labels; host privately maps read binding to its current snapshot | Required; replaces any idea of sending I3D's large Python integer directly |
| Capability | Resolve a private trusted record; a `capability_id` in JSON is merely an identifier | Required |
| Lease | Start local lease at probe send; charge round-trip delay; never extend original receipt deadline | Required |
| Callback | Local non-yielding checks repeated on every invocation, capped at 16 | Proposed conservative lab limit, not an API guarantee |
| Crash after last probe | Explicit residual race; keep unknown/quarantine and reject strict atomic-safety claims | Unresolved platform guarantee |
| Delivery/result loss | No automatic retry, requeue, rollback or timeout-as-nondelivery inference | Required |
| Same-source readback after interruption | Observation only; cannot release quarantine automatically | Required |

## Why the atomic gate remains open

The reviewed official API describes how editor updates retry source callbacks and how a callback cancels. It does not describe a transaction joining editor mutation to a Python authority record or kernel lock. **Design inference:** a remote probe followed by local checks cannot establish that the remote authority still exists at the editor's actual commit point. HTTP cannot be used inside a non-yielding callback as a replacement atomic fence.

We have not established that no possible Roblox mechanism could ever address this. We have established that this design and the inspected API evidence do not supply one. A short lease reduces the duration of exposure under normal scheduling; it cannot prove instant revocation after host death or rule out editor scheduling after the last local check.

## Two distinct future release decisions

1. **Strict production release:** blocked until an independently defensible identity model and required mutation-time guarantee are implemented and validated, or the product requirements are explicitly revised through a new review. A passing offline suite cannot satisfy this gate.
2. **Supervised disposable laboratory candidate:** may be prepared later with the assumptions and residual race visible in its concrete review package. Acceptance would mean a bounded lab experiment, not a production authorization or proof of an atomic fence. This package neither makes that residual-risk acceptance decision nor asks the operator to run a writer.

See [Platform review](PLATFORM_SOURCE_REVIEW.md) for source-backed facts and [Acceptance plan](ACCEPTANCE_PLAN.md) for the evidence required before any future experiment.
