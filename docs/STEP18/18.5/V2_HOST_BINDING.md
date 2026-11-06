# Host-owned v2 read binding and durable correlation candidate v0.1

Prepared 5 November 2026, Asia/Riyadh. Baseline: GitHub `b7cb5a434dcaede69468f6506d9194a79707233d`, the accepted command-free prototype. All 358 relevant baseline text/empty files were verified against Git blobs before this work.

## Delivered behavior

The existing `SessionPrototype` gains an optional, host-only bound mode. The default remains disabled. Existing unbound synthetic mode is preserved for compatibility. The peer cannot select the binding mode or supply trusted transaction IDs. Wire routes/protocol are unchanged: pairing, idle poll, idle probe and disconnect only. There is no command, lease, source, receipt/result, queue or mutation route.

`HostReadBinding` requires the exact existing `ReadonlyBridgeSnapshotAdapter` in its fresh state. It captures the actual host-held Bridge session through the I3D adapter, retains that snapshot privately and maps it to one opaque UUID4 label. The adapter/snapshot decision must retain all nonauthorizing flags. A binding can be claimed by one coordinator only; expiry, disconnect, replacement, invalid clock, adapter revocation or an unexpected decision permanently invalidates it. No snapshot renewal or rebind is attempted.

Bound pairing and every authenticated poll/probe check continuity before and after their operation. Pairing places the host-generated mapping label in `read_binding`; matching that label in a later peer frame is only a consistency check. The actual snapshot, HMAC tag and Bridge session ID remain private. A wrong unauthenticated bearer does not consume a legitimate sequence. Authenticated context/replay faults close the session as before.

These checks are **sequential**. A Bridge change can still happen after the last check and before an HTTP response is consumed. No atomic cross-process snapshot, independently attested Studio identity or editor mutation fence is established. Status and protocol labels alone must not be used to infer that bound mode was configured; that is a trusted-host construction decision.

## Durable host-side correlation

`CorrelationJournal` owns a new file, `v2_host_correlation.sqlite`, with its own versioned schema. It never migrates or resolves the earlier prototype or legacy scoped journals. SQLite exclusive ownership and FULL synchronization are used as in the preceding prototype. The directory must already exist, be off Git and not traverse symlinks. Linked files, corrupt/unknown schemas, oversize files and multiple persisted records are refused.

Before returning a bound pairing response, the host commits one diagnostic transaction with fresh host-generated transaction/request UUIDs, the four public session context labels, state `pending` and sequence zero. These IDs are not bearer credentials, executable capabilities or peer-supplied approvals, and are not sent over HTTP. The journal stores no source, target, token, actual Bridge session ID or snapshot HMAC tag.

Every successful authenticated poll/probe durably checks the exact stored IDs/context and next sequence, then records `correlated`. The host then rechecks the read binding. A mismatch, IO failure, post-commit observation change, disconnect or orderly closure revokes the coordinator and marks retained correlation `unknown` where possible. If the process exits before that update, `pending`/`correlated` remain unresolved anyway. **All persisted states block a fresh bound coordinator.** Reopening a journal does not recreate a live owner identity. No automatic resolve, retry, rollback, deletion or migration operation is provided.

The earlier one-UUID diagnostic-intent method is refused on a bound coordinator because a bound pairing already has its correlated durable intent; it cannot create an unrelated second intent. The old prototype journal is still required as its separate resource/ownership prerequisite and must be clear. Close coordinator/server first, then both journals. Repeated coordinator closure is idempotent.

The transaction is a **diagnostic host correlation**, not a delivered write request. Full command/receipt/result correlation is not implemented by this candidate. SQLite process-exit durability is tested with an owned synthetic child; power-loss/network-filesystem durability and hostile local-filesystem races are not proven. Journals assume a trusted local machine.

## Files

| File | Change |
| --- | --- |
| `server/app/services/v2_host_binding.py` | New host mapping and dedicated correlation journal |
| `server/app/tools/v2_session_prototype.py` | Optional exact-type bound configuration, continuity/correlation hooks and idempotent revocation |
| `server/try_v2_host_binding.py` | New default-disabled diagnostic; explicit owned synthetic HTTP self-test |
| `server/tests/test_v2_host_binding.py` | Snapshot lifecycle, journal failures, replay, corruption, restart and ownership tests |
| `server/tests/test_v2_host_binding_http.py` | Actual loopback integration and real CLI checks |

The reviewed I3D snapshot adapter, old Bridge, I3E model, Lua plugins and the accepted I source-pin manifest are unchanged. New code does not wire model/application commands to this prototype.

## Windows checks

From `server`:

```powershell
rpy -m pytest -q tests/test_v2_host_binding.py tests/test_v2_host_binding_http.py tests/test_v2_session_prototype.py tests/test_v2_session_prototype_http.py
rpy -m pytest -q
rpy .\try_v2_host_binding.py
rpy .\try_v2_host_binding.py --self-test
rpy .\try_step18_5i_acceptance.py --pretty
rpy .\try_v2_live_protocol_design.py --pretty
```

Default CLI opens no listener, journal or Studio connection. Explicit `--self-test` seeds artificial host-session state in a fresh real Bridge object, captures its real I3D snapshot, uses a fake peer over an ephemeral loopback server, correlates one poll and disconnects that artificial read session. The next probe is rejected; the temporary correlation reopens quarantined. Its owned temporary journals are then removed. It does not authenticate with Studio or access your private journals. The report distinguishes real classes/HTTP from synthetic peer/host state and keeps command/lease/identity/fence flags false.

The I and design report hashes must remain `a3b5fb8511afa3c7f86386b775430d340ad0c1580ec46e45dc0d9563a0e094ca` and `42f22f7071a2fb85520e3eb495173d04df7c0dab59bd026c6cbc0feea955c191`. New candidate Windows results are pending; do not reuse earlier prototype acceptance as acceptance of this added binding.

## Next boundary

After this candidate passes Windows checks, prepare a separately reviewed **connection-only Studio peer** for the command-free protocol and test actual read/peer continuity in a disposable place. It must contain no editor mutation APIs and cannot be inferred to attest identity. Live command/result delivery, trusted write-capability integration and the unresolved mutation-time crash guarantee remain separate later work. The broader Step 18 stays open.

## Local candidate validation

Linux / Python 3.12.14 / pytest 9.2.0: **45 new focused passed in 5.94s**; full suite **4,211 passed / 2 skipped in 126.30s** (4,213 total cases). An earlier combined binding/prototype run passed 105 cases before six additional binding tests were added; the final full run covers all new and existing cases. Both accepted report hashes stayed unchanged. Actual loopback and owned synthetic child-exit tests ran; no Studio peer or managed worker did. Candidate Windows verification remains pending.
