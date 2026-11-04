# Step 18.5 — Architecture, trust boundaries and operating rules

## 1. Separate channels — never merge them accidentally

| Channel / component | Address / role | Permission boundary |
| --- | --- | --- |
| `StudioBridge` (`server/app/tools/studio_bridge.py`) | localhost **8765**, read-only | Session/sequence and nonce-handshake authenticated *plugin reports*. **No write authority**. |
| Legacy scoped CAS lab v1 (`server/app/tools/scoped_cas_transport.py`) | localhost **8767**, supervised disposable lab | One human-reviewed action, exact allowed ModuleScript target. Legacy contract must remain isolated; not a general writer. |
| Shadow v2 (`server/app/tools/scoped_v2_shadow_transport.py`) | localhost **8768**, independent optional channel | `/pair`, `/poll`, `/disconnect` only; **no command delivery**. Default coordinator `shadow_enabled=False`. |
| Shadow Studio UI (`studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua`) | Studio candidate | `ENABLE_SHADOW_TRANSPORT = false` by default; no `ScriptEditorService` or source editor callback. |
| I1 / I2 / I3A / I3B2 / I3C / I3D / I3E / I3F / I3G models | Python services | Offline validators/simulations or host-only observations. Source and tests in Git do **not** establish live v2 integration or Studio identity. |

**Protocol names:** scoped v1 `robloxai-scoped-cas-lab-v1`; I3A draft `robloxai-scoped-cas-lab-v2-design-only`; I3B shadow `robloxai-scoped-cas-lab-v2-shadow`. These are deliberately **not wire compatible**. No silent downgrade, fallback or replay.

## 2. Architecture evolution

1. **Legacy scoped CAS:** explicit human plan and action review -> policy gate -> bind exact target, source, expected digest and proposed digest -> durable private backup/journal -> optional single queue -> Studio human reviews full source and confirms -> CAS with callback preconditions -> separate read-only reconciliation. No model-direct mutation path.
2. **H2.2:** legacy Lua plugin tests a 150-second local pending deadline and short 2-second lease. Checks are repeated inside each `ScriptEditorService:UpdateSourceAsync` callback invocation. This narrows stale windows but is **not an atomic last-probe-to-mutation fence**.
3. **I1:** isolated callback/session-boundary state machine; conservative unknown/quarantine after ambiguous delivery.
4. **I2:** offline `EpochBoundEnvelope` binds two synthetic role generations, transaction UUID, request UUID, exact allowlisted target, hashes and original deadline; rejects mismatch, replay and expired probe.
5. **I3A:** strict JSON draft contract; rejects unknown versions, fields, duplicate keys, malformed sources/hashes, wrong target and missing human phrase. The output is a **design-only** frame, not a live delivered command.
6. **I3B Phase 1:** a separate optional shadow coordinator with rotating session/generation, contiguous sequences, strict loopback HTTP, idle-only responses, no source or queue operations; Studio plugin remains hard-disabled by source.
7. **I3B Phase 2:** `OfflineDualRoleContinuity` models one host-issued challenge and two *plugin-reported* role/session claims with bounded receipt skew, expiry and revocation. Even a match produces `independently_attested=False`, `can_deliver_commands=False` and `permits_studio_mutation=False`.
8. **I3C accepted offline:** `ScopedV2ShadowBindingPilot` simulates linking I3A’s offline frame to an in-process I3B shadow idle session. The read epoch is hypothetical; it does **not** authenticate the real Bridge or deliver the frame to Studio.
9. **I3D accepted offline:** `ReadonlyBridgeSnapshotAdapter` captures an opaque HMAC tag from the host-held read-only `StudioBridge` session under its lock and enforces bounded freshness and disconnect/replace invalidation. The snapshot is **not independent Roblox Studio identity attestation**, and does not grant write authority or bind to the live shadow.
10. **I3E accepted offline:** `ScopedV2HostRoleCorrelation` couples an I3D read-only snapshot to an independently paired **in-process** I3B shadow peer. It checks Bridge continuity before and after strict idle-only shadow polling, quarantines mismatches, and exposes no deliver/write authority. These sequential observations do **not** establish a single Roblox Studio identity, atomicity, or a live command transport.

11. **I3F (Windows-validated locally; GitHub source synchronized):** source-free lifecycle fault injection simulates Bridge disconnect/reconnect, shadow session turnover, TTL expiry, replay and unexpected idle responses. Its simulated worker-stop case does not terminate a real worker. Results do not enable commands or prove an atomic post-probe crash fence. The four I3F Python source/test files have been synchronized without modifications to `main` in commit `9254d3f`.

12. **I3G accepted offline:** source-free symbolic coverage reports enumerate the I3F oracle. They do not execute I3E, report pytest results or attest runtime provenance. The canonical 71-case matrix covers all 60 symbolic fault/phase pairs. The 4,096 length-three schedules necessarily miss 48 such pairs; this is a schedule-length limitation, not a failed acceptance gate.
13. **Combined I offline candidate:** `server/offline_checks/scoped_v2_execution.py` constructs fresh real Bridge/snapshot/shadow/correlation objects with artificial peers. It executes 61 faults and 15 baseline cases, including read changes during pairing/polling and replay after prior successful probes. Nineteen symbolic phase/fault pairs have no identical runtime interpretation and are explicitly excluded from executed evidence. No existing application or plugin source is changed.
14. **Acceptance diagnostics:** `try_step18_5i_acceptance.py` reads exact repository paths and compares LF-normalized SHA-256 pins, then produces separate symbolic and executed-memory reports. Missing, drifted and symlinked sources block checks. A matching digest is not signed provenance or process attestation; this diagnostic is not a security sandbox. It never reads private journals and cannot approve, deliver, recover, install or stop anything. Exit 0 is offline-check success only; Windows regression and all live gates remain separate.

## 3. Threat model and non-negotiable rules

- **Place/Studio identity:** `UniverseId`, `PlaceId`, a shared challenge echo, and matching plugin-reported labels are **not independent Roblox platform attestation**. False same-place evidence and hostile local processes remain threats.
- **Server crash after probe:** the Studio editor callback can still race a server termination after the last lease check. Never advertise the system as atomic crash-fenced or production-safe.
- **Queue ambiguity:** `queued` does not imply `delivered` and does not imply `undelivered`. An original source hash read later proves only a read at that time, not causal history.
- **Human approval:** exact plan and action authorization are separate operations; future writes still require a human-reviewed full source and exact Studio confirmation. Model text must not grant or emulate approval.
- **Target scope:** only `ServerStorage/RobloxAI_Scoped_Test_A` and `ServerStorage/RobloxAI_Scoped_Test_B` in a disposable Studio place for approved legacy exercises. Never widen to production by changing a boolean or relying on a shadow test.
- **Durable evidence:** keep backups, receipts, journal, hashes and locks in their **private** local roots under `$env:LOCALAPPDATA\RobloxAI`; do not put them in Git. Do not manually delete lock files to bypass quarantine.
- **Recovery:** after an interrupted queue, stop/review exact managed worker identity, disable old CAS plugin and pending approval UI, wait for required grace window, then perform a fresh authenticated **read-only** observation. No requeue, retry, automatic rollback, reconciliation or journal finalization from a diagnostic tool.
- **Local process controls:** use `RobloxAI-Python.ps1` for managed worker status and human-confirmed negative-test stop. Do not substitute a sample PID or terminate `py.exe`/Studio/Ollama wholesale.
- **Private credentials:** never commit/paste token, session ID, source backup, browserized local password, raw API header or local transient Python command trace. Documentation uses roles, command names and redacted examples only.

## 4. Safety status to preserve

```text
Production/model Studio writes enabled: FALSE
v2 shadow default listener: DISABLED
v2 Studio plugin default enable: FALSE
General automatic retry/requeue/reconcile: DISABLED
Independent Studio identity attestation: NOT ESTABLISHED
Atomic callback crash fencing: NOT ESTABLISHED
```

**Required gate before any future live disposable-place work:** code review, full Windows test regression, zero unresolved journal entries, reviewed plugin fingerprint, disambiguated legacy plugins, explicit separate human permission, strict target lock/quarantine handling and a separate recovery plan. Neither offline tests nor this documentation authorizes a Studio mutation.
