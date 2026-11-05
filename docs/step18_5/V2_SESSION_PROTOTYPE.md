# Command-free v2 session/durability prototype v0.1

Source baseline: GitHub `37d40c1d7967bee0d5ca4c46206769408c6efa35` (Windows test hotfix). All 352 reconstructed text/empty files matched their Git blobs before this work. Prepared 5 November 2026, Asia/Riyadh.

## Scope and behavior

This is the next bounded implementation from the accepted design: a dedicated, default-disabled session coordinator, actual bounded loopback HTTP adapter and separate synthetic SQLite intent journal. It is not a live command transport or plugin and does not complete every Gate B integration requirement. No existing application/Lua source is modified or wired to it.

Protocol: `robloxai-v2-session-prototype-1`. It rejects v1, shadow and proposal literals. It cannot be upgraded to a writer by changing a boolean. The only routes are:

| Route | Input | Output / authority |
| --- | --- | --- |
| `/v2/pair` | Exact hello with protocol, plugin nonce, pair challenge; private token header | Context labels and a private response session header; commands false |
| `/v2/poll` | Exact context, protocol, kind, contiguous sequence; session header | Idle only; commands false, lease false |
| `/v2/probe` | Same envelope with probe kind | Idle only; no lease or authorization grant |
| `/v2/disconnect` | Same envelope with disconnect kind | Closed response and revoked session |

POST only. Four handlers maximum, backlog four, one-second accepted-connection IO timeout, 4,096-byte JSON body limit. Host must match the bound loopback port; Origin/Referer, duplicate framing/auth headers, transfer/content encoding and query routes are rejected. Slow bodies close after timeout. Pairing tokens and session credentials never appear in response bodies, status or logs; sessions are returned only in the dedicated response header. No listener exists until the explicit server constructor is called.

Each session has one lock and contiguous sequence counter across poll/probe/disconnect. An authenticated replay, gap, context mismatch or expired/reversed/nonfinite clock revokes it. A wrong unauthenticated secret cannot consume the legitimate sequence. The first authenticated pairing attempt consumes the one-use setup; no silent re-pair after failure. Closing revokes sessions. A fresh coordinator uses fresh credentials and labels.

The context's `read_binding` is currently a **synthetic label**, not an I3D Bridge snapshot mapping. All labels are consistency metadata, not Studio/process/place identity. No receipt, result, source, capability, offer, queue, editor update, policy grant or recovery route exists. Linking actual trusted read/policy records and transaction correlation remains future work.

## Durable diagnostic intent

`PrototypeJournal` owns only `v2_session_prototype.sqlite` in an existing private off-Git directory. It never opens/migrates legacy journals. SQLite exclusive locking prevents cooperating processes from concurrently owning that file across commits. FULL synchronization commits intent before returning. Unknown schemas, corrupt data, linked journal files and busy ownership fail closed. Close coordinator/server before closing its journal.

The host-only `record_diagnostic_intent()` generates a fresh UUID and records pending diagnostic uncertainty. It accepts no source, target, capability or peer permission. It has **no HTTP route**. It is not a queue or real offer intent. Orderly closure marks an existing record unknown; abrupt child exit can leave pending. Either state blocks a fresh enabled coordinator. There is no resolve/delete/retry API, and no recommendation to delete a user's private journal to bypass quarantine.

Before-commit failure closes the coordinator with no falsely reported durable row. Commit-then-exception remains quarantined. Tests use a separate synthetic child process that exits after recording intent; no managed RobloxAI worker, Studio or Ollama is stopped.

Filesystem checks assume a trusted local machine. SQLite locking and sync are not independently verified platform identity, a hostile local-filesystem sandbox or an atomic fence joining Python state to an editor update. Process-exit durability is tested; power-loss and network-filesystem durability are not validated. Read-only status is not a fresh liveness/identity attestation. This prototype deliberately has no editor commit to fence.

## Files and validation commands

- `server/app/tools/v2_session_prototype.py`: journal, coordinator and bounded HTTP adapter.
- `server/try_v2_session_prototype.py`: default-disabled CLI; optional owned synthetic self-test.
- `server/tests/test_v2_session_prototype.py`: state, replay, clock, ownership and durable uncertainty tests.
- `server/tests/test_v2_session_prototype_http.py`: actual HTTP framing, concurrent duplicate requests, timeout, overload and CLI tests.

From `server`:

```powershell
rpy -m pytest -q tests/test_v2_session_prototype.py tests/test_v2_session_prototype_http.py
rpy -m pytest -q
rpy .\try_v2_session_prototype.py
rpy .\try_v2_session_prototype.py --self-test
rpy .\try_step18_5i_acceptance.py --pretty
```

Default invocation opens no listener or journal. `--self-test` explicitly creates a temporary synthetic SQLite journal, binds an ephemeral loopback port, pairs its own fake peer, checks idle poll/probe and commits diagnostic intent. It then closes/reopens that owned journal and observes quarantine. Its temporary directory is cleaned after the synthetic test; it never accesses your private journals. The report truthfully states that a temporary synthetic journal was written and that Studio/mutation/identity/atomic-fence flags remain false. There are no user journal-directory or serve/install/write flags.

## Next gates

Windows validation of this candidate is pending. The accepted design remains accepted on its separately reported Windows results; this prototype has new code and new acceptance requirements. After validation, next integrate command-free session labels with actual host-owned read-snapshot provenance and extend synthetic durable transaction correlation before any connection-only Studio plugin candidate. Full command/result delivery and editor mutation remain separate reviewed scopes. Step 18 stays open.

## Local candidate results

Linux / Python 3.12.14 / pytest 9.2.0: **66 focused passed in 2.88s**; **4,166 full-suite passed / 2 skipped in 66.96s** (4,168 total cases). Default-disabled output and explicit synthetic self-test succeeded. Both accepted I/design report digests remained unchanged. Compileall, Python 3.11 syntax and document-link checks passed. These are local/synthetic results, not Windows or Studio validation.
