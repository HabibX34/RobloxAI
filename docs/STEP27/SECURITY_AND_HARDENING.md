# Supported trust model and hardening

Integrated by [PR #34](https://github.com/HabibX34/RobloxAI/pull/34); Step 27 is
closed within the supported contract below. All four exact-head hosted jobs
passed; [actual results and platform skips](../evidence/2026-11-19/github-panel-audit-hardening-ci.json).

19 November 2026. This release uses the user's explicit
[trusted-local-Studio choice A](../STEP18/RELEASE_TRUST_DECISION.md).
The local operator, PC, installed editor/panel plugins, backend and Ollama
server are trusted. Model output, source text, retrieved files, summaries,
network input and saved diagnostic text cannot supply permissions or receipts.
Windows Job Objects contain owned process lifetime/resources; they are not an
OS security sandbox. This contract does not attest Roblox identity independently
or promise atomic cross-process revocation of an already-authorized callback.

| Boundary | Evidence and refusal |
| --- | --- |
| Local listeners | Explicit startup; exclusive loopback bind; exact Host/routes/framing; no browser Origin/CORS or public API; bounded bodies/threads/read deadline |
| Pairing | One current setup code, host/read epoch, peer nonce, exact place/target and monotonic UI sequence; stale/replayed/cross-context commands refuse |
| Model/provider | Strict source-or-question JSON; registered target/handler/tests; local Ollama configuration pin, JSON mode and 2048 output reservation; changed configuration refuses before dispatch |
| Plan/action decisions | Genuine current registry/service checks with exact context/source and expiry; saved decisions and summaries cannot manufacture grants; false approval mode retains core policy |
| Source mutation | Selected Instance/class/nonces, exact baseline, private backup, durable one-shot intent, CAS, fresh readback; source drift and wrong project/target refuse |
| Unknown outcomes | Journal quarantine survives process death/restart; reviewed observation-only reconciliation; any later edit is new, reviewed and conditional; no blind replay |
| Job/review recovery | OS ownership, validated SQLite history, cumulative charges/deadline, fresh current decisions and source; terminal/cancelled jobs refuse restart |
| Native tests | Fresh offline world, operator-pinned executable/cases, protected proof, exact ordered checked results, confirmed owned-tree cleanup; logs/model claims cannot certify pass |
| Memory/retrieval | Exact source IDs/digests/project scope; unreviewed summaries; deletion/edit invalidates derived views atomically; retrieved old source never supplies a current write baseline |
| Retention | Explicit diagnostic policy, live/recovery protection, exact file identity/content checks and durable pruning ledger; no backup/job/journal deletion |

## Provider and recovery compatibility

New module jobs pin the actual local provider configuration in their immutable
definition. Resume checks the pin before work, and every later draft rechecks it
before reservation/dispatch. The pinned source controller version/digest identifies
the creating implementation. This is configuration provenance; model files and
Ollama server internals remain in local trust. Cancellation withdraws/stops the
owned model HTTP worker, without claiming remote model-server quiescence.

Prototype jobs created before this configuration pin remain readable/exportable.
The new controller refuses their automatic resume instead of guessing their model
configuration. It does not rewrite old definitions, refunds or evidence. New
pinned-job recovery is exercised by regression; the earlier actual native
controller-crash recovery retains its original version/evidence boundary.

## Concurrency and faults

Current regression covers malformed/deep/duplicate JSON, oversized frames,
replay/order errors, stale decisions/source/identity/policy, wrong projects,
scope expiry, both approval settings, exhausted budgets, stop/EOF, lost panel
heartbeat, pending questions, multiple explicit jobs, retirement races and old
handles. A busy/uncertain graph cannot be replaced. Retirement errors quarantine
the session and surface reconnection, rather than silently installing a new graph.

Store path validation now tolerates SQLite legitimately removing a rollback
journal between observation and `lstat`, while still rejecting links/unsafe
files. A deterministic disappearing-journal test preserves that race. Windows
operator input uses kernel file type for redirected pipes: a real anonymous
pipe reported seekable, so relying on that flag could block shutdown. A held-open
stdin subprocess test now exits without a dangling input thread. EOF requests
durable stop and never authorizes a review.

Actual native evidence covers stale/replaced sources and Instances, scope/review
refusal, lost-result quarantine, same-journal reconciliation/new conditional
restore, abrupt controller exit and non-yielding owned Studio timeout/cancel.
False-mode full workflow was run only after the user's explicit approval, with
all non-discretionary controls active. The final panel run separately checks
current-job badges and stop. Python fake peers and extracted Luau tests are
labelled separately from installed Studio results.

## Remaining platform limits

No bulk scene edits, arbitrary execution tools, public/cloud backend, production
save/publish, player/client tests or visual gameplay verification are supported.
Owned native tests execute a copied server ModuleScript and immutable cases in a
new world. Case coverage is only what the operator registered. Output monitoring
is bounded acceptance/polling, not a disk quota. Local UI loss requests stop but
cannot retract an in-flight editor CAS. Hash chains detect inconsistent history
within the trusted local storage model; they are not external attestation.

The full suite must run with native acceptance hosts stopped because historical
fixed-port labs share 8767. The retained first candidate run had two bind failures
while the disposable host owned that port; all other 4,891 tests passed. No
assertions or listener controls were relaxed. The same frozen source passed the
hosts-closed full suite: **4,893 passed / 21 skipped / 214 subtests in 278.05s**.
After adding the exact-byte checkout rule and shipped-package equality assertion,
the final full repeat passed the same counts in **274.95s**, with its freeze
unchanged and identical native-tested runtime/plugin bytes.
Hosted Windows/Ubuntu CI passed separately on the exact candidate head;
[the evidence index](../evidence/2026-11-19/README.md) records its actual outcome.
