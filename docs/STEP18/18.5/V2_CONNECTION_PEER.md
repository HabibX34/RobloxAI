# V2 connection-only Studio peer candidate v0.1

Prepared 5 November 2026, Asia/Riyadh, against GitHub `0d3253e006c577f5d732f78515d2d48b4c4327b6`. All 364 reconstructed text/empty baseline files were verified against their Git blobs. The preceding [host-binding stage is accepted on Windows](V2_HOST_BINDING_WINDOWS_ACCEPTANCE.md). This new candidate requires separate Windows and native Studio validation.

## What is delivered

| File | Responsibility |
| --- | --- |
| `server/app/services/v2_connection_lab.py` | Own read-only Bridge, host snapshot, correlation journals and a bounded connection-only listener |
| `server/try_v2_connection_lab.py` | Default-disabled launcher; explicit serve, local setup credentials and manual arming |
| `studio_plugin/RobloxAI_V2_Connection_Peer_Disabled.lua` | Disabled plugin widget; one pairing attempt, serialized idle poll/probe and disconnect |
| `server/try_v2_connection_peer_source.py` | Check the reviewed LF-normalized source; optionally generate a separate enabled lab copy |
| `server/tests/test_v2_connection_lab.py` | Public read handshake and real Python loopback session, timeout, cleanup and quarantine tests |
| `server/tests/test_v2_connection_peer_source.py` | Source pin, sole-boolean copy delta, exclusive creation and static capability guards |
| `server/tests/test_trusted_write_dispatcher_http.py` | Existing test helper now waits for enqueue instead of replaying a consumed idle sequence |

No existing runtime, snapshot adapter, protocol, journal implementation or legacy plugin is changed. One existing HTTP test helper gains explicit enqueue synchronization after a full-suite run exposed its scheduling race; the malformed-hash assertions and protocol replay protection are preserved. The old read-only plugin is used solely to supply host-held session continuity; this launcher never enqueues a read or write. Application/model endpoints are not started. Neither channel supplies a write capability, lease, approval or command delivery.

The lab checks both dedicated diagnostic journals before opening a listener. It starts the existing read-only Bridge on loopback port **8765**, waits up to 120 seconds for a read peer, then waits up to 120 seconds for the exact local arming phrase. Only `ARM CONNECTION ONLY` opens the V2 listener on **8769**. Port conflicts fail without fallback. There is a maximum **20-second** peer window, an independent host timer and CLI deadline polling. These are best-effort local timeouts, not real-time scheduling or atomic fencing guarantees. The immutable read snapshot has a 30-second TTL and requires activity within 5 seconds; activity does not renew the snapshot. Session idle timeout remains 10 seconds.

The peer uses the prototype's four existing POST routes and canonical UUID4 context. It validates exact paired/idle fields, echoed nonce/challenge, protocol, sequence, false command/lease flags and context continuity. Its flat reply scanner rejects duplicate decoded keys, nested values, malformed/trailing JSON and bodies over 4,096 bytes. One in-flight request is allowed. Cancellation, expiry and unload invalidate a generation so late results cannot restore the session. No automatic pairing retry or renewal exists; reloading is needed for a separately armed experiment.

## Evidence boundary

Python tests execute real host classes, SQLite commits and HTTP with **synthetic Python peers**. Static guards inspect the actual Lua text; they do **not execute its scanner, compile Luau or test Studio UI/HTTP scheduling**. No Luau compiler or Studio was available here. Source pins establish reviewed bytes, not behavior or provenance. Native loading, the custom decoder, response headers, permission prompts and unload behavior remain manual acceptance requirements.

This assumes a trusted local machine and loopback endpoint. Tokens are temporary bearers. The widgets and local terminal show them briefly; never record or share tokens, screenshots of credentials or authentication headers. No settings persist them. The plugin rejects oversized replies after RequestAsync returns; it cannot bound the engine's initial response buffering or cancel an already in-flight HTTP request. HTTP transport/permission behavior and Studio scheduling are residual dependencies. Context labels do not independently identify Roblox Studio, a place or a user. No editor mutation API is present in the new peer. No atomic mutation-time fence is established.

## First: offline Windows checks

After checking/copying the package as described in its root README, from `server`:

```powershell
rpy -m pytest -q tests/test_v2_connection_lab.py tests/test_v2_connection_peer_source.py
rpy -m pytest -q
rpy .\try_v2_connection_peer_source.py
rpy .\try_v2_connection_lab.py
rpy .\try_step18_5i_acceptance.py
rpy .\try_v2_live_protocol_design.py
```

The source check must report `source_matches: true`, `copy_created: false`, `commands_enabled: false`, `luau_execution_verified: false`. Default lab must report DISABLED with no listeners or journal access. Existing I/design report digests must remain unchanged. Review actual Windows skips; do not infer acceptance from Linux totals alone.

## Then: supervised disposable Studio experiment

Only proceed after reviewing this candidate and passing offline checks. Use a disposable local place with no valuable unsaved edits. Stop your existing RobloxAI host normally first; the test owns 8765/8769 and never takes over another listener. Disable all CAS/scoped writer plugins, the old shadow plugin and duplicate Bridge plugins. Keep the old shadow source disabled. Do not run the application server or model worker alongside this lab.

1. Review `RobloxAI_V2_Connection_Peer_Disabled.lua`. Create a new private work folder outside the repository and a fresh journal subdirectory for **this separately recorded experiment**. Keep all earlier experiment directories. From `server`:

   ```powershell
   $labRoot = Join-Path $env:LOCALAPPDATA ("RobloxAI\ConnectionPeer-" + [guid]::NewGuid().ToString())
   $journal = Join-Path $labRoot "journal"
   New-Item -ItemType Directory -Path $journal | Out-Null
   $peerFile = Join-Path $labRoot "RobloxAI_V2_Connection_Peer_Lab.lua"
   rpy .\try_v2_connection_peer_source.py --make-lab-copy $peerFile
   ```

   This generates a separate file with only `ENABLE_CONNECTION_PEER = false` changed to `true`. It refuses source drift, symlinks and existing output files. It does not install or load a plugin. Compare its reported lab-copy hash with the package evidence.

2. Install this reviewed **lab copy** as a local plugin using Studio's local-plugin authoring workflow in the disposable place. If using a temporary Script to save a local plugin, remove that authoring Script before testing; do not leave it as a game script. Do not publish it. Enable one existing `RobloxAI_Bridge.lua` local plugin and this new connection peer only. Open both widgets. The new peer should show READY; loading the original disabled source should show DISABLED and make no HTTP requests.

3. In PowerShell, still in `server`, launch explicitly:

   ```powershell
   rpy .\try_v2_connection_lab.py --serve --journal-dir $journal
   ```

   The host prints a **PRIVATE READ TOKEN**. Paste it into the existing read-only Bridge widget, port 8765, and press Connect. Keep its heartbeat running. Allow only the expected localhost plugin request permission if Studio prompts. Do not paste the read token into the V2 widget.

4. Once the host observes the read peer, prepare the V2 widget and type the exact phrase `ARM CONNECTION ONLY` in PowerShell. Paste the newly printed **PRIVATE V2 TOKEN** and **V2 PAIR CHALLENGE** into the V2 widget and press Pair once promptly. The host window starts at arming and lasts at most 20 seconds; do not expect a new window if setup is slow. Both token inputs clear before the request. No secret should appear in Output/status messages.

5. Observe PAIRED then IDLE with increasing sequence. After timeout, the host closes; the final source-free summary should have `unresolved: 1`, `state: unknown`, a positive `last_sequence`, and all command/lease/attestation/fence flags false. If no pair was committed, `state: empty` and `unresolved: 0` are possible; that is **not** a successful pairing observation. Record the displayed status and summary without credentials.

6. Re-run the launcher against the **same** `$journal`: it must refuse the persisted uncertainty before opening either listener. Do not delete or edit its databases/locks to get a pass. An `unknown` diagnostic transaction has no source mutation behind it, but remains deliberately quarantined because this prototype provides no recovery API.

7. Record a separate retained directory and reload the one-shot V2 peer for each further experiment. Test V2 Disconnect (host closes/unknown), read Bridge Disconnect (host revokes V2), peer disable/unload while paired (no restoration; host closes on idle timeout/window), and cancellation/expiry while a request is pending (late reply never restores PAIRED/IDLE). Read reconnect must not revive the old mapping. Do not call a test successful if the fault was not actually exercised; record inconclusive where necessary. Stop the lab normally; do not force-terminate unrelated workers.

Native acceptance needs: Studio version, source hashes, plugin load result, expected HTTP permission/response behavior, IDLE sequence, each fault and observed result, source-free host summaries, same-directory restart refusal and the actual Windows pytest counts. A source check alone does not accept the plugin. Source conflicts, command receipts/readback, crash-during-mutation and writer recovery are outside this connection-only experiment.

## Local validation

Linux / Python 3.12.14 / pytest 9.2.0: **53 new focused passed in 3.90s**. Combined focused command including the corrected existing HTTP helper: **59 passed in 4.91s**. Final complete suite: **4,264 passed / 2 skipped in 147.22s**, 4,266 total cases. The initial full run had one failure in the pre-existing HTTP helper because an early idle consumed a sequence that the helper replayed. Explicit enqueue synchronization corrected that test race; production runtime and malformed-hash rejection were unchanged. The final full run covers the finished helper cleanup. I/design report digests remain unchanged. No Studio or native Luau execution was performed.

## Next gate

Report the offline results first. Native connection observations can then accept or correct this peer. Keep general/model/production writes disabled. Future command/result delivery needs its own reviewed protocol, exact target/source binding, policy/approval integration, durable uncertainty and a documented mutation-time crash decision. This candidate does not close Step 18.

## API references reviewed

- [Roblox HttpService guidance](https://create.roblox.com/docs/cloud-services/http-service): plugin localhost requests and local permission behavior.
- [Plugin API](https://create.roblox.com/docs/reference/engine/classes/Plugin): dock widget construction and unload lifecycle.
- [HttpService API](https://create.roblox.com/docs/reference/engine/classes/HttpService): RequestAsync and JSON helpers.

These references informed API choices; they do not substitute for loading this candidate in your Studio version.

## Windows offline acceptance

On 5 November 2026, the developer reported 58 focused tests passed and one skipped in 7.43 seconds. The full Windows run had 4,246 passed and 20 skipped in 104.43 seconds. The 4,266 collected cases match the Linux candidate. The source checker matched the disabled peer digest `acb4292339962772fa1a972ac568462672cf093340c4e509deeb136ea514025c` and lab copy digest `38201b9a0886aa22e82475f2908730f1fd7660bdfb25c28ae953f0829f0af90d`. The default launcher reported disabled.

GitHub main includes the candidate in [commit 2430f5c](https://github.com/HabibX34/RobloxAI/commit/2430f5c40d8fc04529bd5b3684f5ea5e2ce75d0f). This accepts the Windows offline gate. The supervised native Studio run and broader Step 18 acceptance remain open.

## Supervised evidence recorder v0.16 — 8 November 2026

Use [V2_CONNECTION_EVIDENCE.md](V2_CONNECTION_EVIDENCE.md) for the new six-file observer package and concrete native evidence sequence. It wraps these unchanged host/peer sources; the 20-second window, disabled commands and native acceptance boundary above remain unchanged. Host receipts, closed-journal audit/restart refusal and separate operator declarations make missing scenarios explicit. Complete declared coverage is only ready for manual review and never automatically accepts the native gate. The v0.15 read/review recovery evidence does not substitute for this native V2 gate. Windows/native v0.16 validation is pending; source delivery is by ZIP. The existing Windows offline acceptance remains accepted.
