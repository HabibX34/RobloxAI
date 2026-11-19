# Release trust decision — choice A accepted

## Accepted user decision — recorded 19 November 2026

The user explicitly answered **“A — Trust local Studio (recommended)”**.
The supported release will trust the operator's local PC and installed
Studio plugin. Policy/approvals, exact source checks, private backups,
scope, expiry, budgets, stop and uncertain-outcome quarantine remain
mandatory. An already-authorized in-flight edit may finish after backend
disconnection; independent platform attestation and atomic external
revocation are not release guarantees for this model.

This resolves the design choice. It does not claim that a writer exists or
native acceptance has passed. Start with the exact disposable A/B scope
below, then accept wider explicitly selected scopes after implementation
and native checks. Historical strict-design evidence and its false authority
flags remain unchanged. See [trusted local editor](TRUSTED_LOCAL_EDITOR.md).

The remainder preserves the original comparison; its “awaiting decision”
statements describe the pre-answer checkpoint.

Prepared 16 November 2026 (Asia/Riyadh), during the request to continue until
all 28 steps are complete or a user decision is needed. Status:
**awaiting user decision**. No release requirement or runtime permission has
been changed by this document.

**18 November continuation:** the installed Bridge/V2 plugins and the new
read-only retrieval path have now been exercised in a fresh local Studio
place. A local model cited a real hierarchy observation. See the
[native smoke evidence](../evidence/2026-11-18/README.md). These public-fixture
checks do not establish the strict write guarantees or answer the choice
below. No game content has been edited or published.

## Why development needs this decision

The existing [trust design](18.5/v2_live_design/TRUST_MODEL_AND_DECISIONS.md)
states that strict production writing remains blocked until independent
Studio identity and the required mutation-time guarantee are established,
or the product requirements are explicitly revised through a new review.
Its decision table keeps production/model-controlled writing disabled.

That is a product acceptance requirement, rather than another failing unit
test. Completing Steps 18, 19, 24 and 28 as an integrated editing assistant
requires an explicit choice of the supported trust model. More synthetic
tests cannot decide that choice or turn the existing lab into a production
authorization.

## Current platform review

The [official UpdateSourceAsync reference](https://create.roblox.com/docs/reference/engine/classes/ScriptEditorService#UpdateSourceAsync)
describes an editor callback that can run again on conflicts and must not
yield; returning nil cancels the update. The enclosing operation yields.
[Official documentation source](https://github.com/Roblox/creator-docs/blob/main/content/en-us/reference/engine/classes/ScriptEditorService.yaml)

[StudioService:GetUserId](https://create.roblox.com/docs/reference/engine/classes/StudioService#GetUserId)
returns the signed-in Studio account ID, or zero when not signed in.
An ID reported to Python by a plugin remains a claim by that plugin.

**Design inference:** these inspected APIs do not establish an atomic
transaction between an external Python authorization record and the editor
commit, or independent attestation of the particular Studio process/place.
A network check before the callback leaves a gap if the backend then stops.
This is a limit of the reviewed design and evidence, not a claim that every
possible future Roblox mechanism has been disproved.

## Concrete release choices

| Choice | Supported behavior | Consequence |
| --- | --- | --- |
| A — trusted local Studio, recommended | Trust the operator's local machine and installed plugin; authenticate pairing, check the selected project/instance and exact source on every callback; enforce one-use scope, approvals, backups, budgets, expiry and uncertain-outcome quarantine | Allows implementation of a useful local editing assistant under stated assumptions. An already-authorized in-flight edit can finish after a backend disconnect; independent platform attestation and instant cross-process revocation are not promised |
| B — retain the current strict guarantees | Keep production/model-controlled writing disabled until independent identity and the external atomic guarantee are implemented and validated | Read-only and memory development can continue, but the complete editing/recovery release cannot be accepted under the currently implemented platform evidence |

Choosing A would revise the release criteria, not disable the approval/risk
system. Models still cannot enable operations, expand targets or grant their
own permissions. Unknown delivery/results still block automatic replay.
Destructive operations and arbitrary code execution stay blocked unless a
separate supported capability is explicitly designed and tested.

## Proposed native acceptance scope for choice A

Use a fresh disposable local Studio place. No production game is selected.
The first editor experiments are limited to the existing public fixtures:

- `ServerStorage/RobloxAI_Scoped_Test_A` (ModuleScript)
- `ServerStorage/RobloxAI_Scoped_Test_B` (ModuleScript)

Implement the reviewed current read/policy/action bindings before offering an
edit. Then test default denial, one bounded apply, a separately validated
restore, source/identity conflicts, cancellation, disconnects, stale grants,
lost replies and durable uncertainty. Retain original journals and private
backups; publish source-free evidence. General project scope is enabled only
after that declared implementation and native acceptance pass.

At the **16 November preparation check**, the Studio connector returned
**zero connected instances**. The
process inventory also found no running Roblox Studio process. The native
gate cannot be claimed from this environment observation. If A is selected,
the next writing work includes the guarded candidate and exact A/B fixtures
in the now-prepared disposable place. An existing game would require its
name and explicit selection instead.

## Answer needed

May the first integrated release use **A, trusted local Studio**, with the
limits above, and use a **new disposable place** for native acceptance? Or
should **B, the current strict guarantees**, remain the release requirement?

At preparation time, production/model-controlled writes and native acceptance
remained unapproved. Choice A is now accepted as recorded above; remaining
stages still require implementation and acceptance evidence.
