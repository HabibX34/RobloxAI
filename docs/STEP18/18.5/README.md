# RobloxAI â€” Step 18.5 engineering reference

**Status reconciled:** 2026-11-15 (Asia/Riyadh); historical evidence dates retained.
**Repository:** `HabibX34/RobloxAI`, `main`
**Current integration baseline:** `8017afb25fe21bb51c8348f4100f40172cc435b1`, including all seven v0.18 files.
**Current local Windows regression:** **4,601 passed / 20 skipped / 214 subtests**, 197.64s. Synthetic exchange, separate audit and restart refusal are captured in the [15 November evidence](../../evidence/2026-11-15/README.md). Earlier 4,246-pass connection-peer acceptance remains a historical milestone.
**Next native gate:** all five connection scenarios are eligible for manual review, with `native_gate_accepted: false`. Trusted current read/policy/approval binding and a separately reviewed native command/editor transport remain open. See [current status](../../IMPLEMENTATION_STATUS.md), the [exchange guide](V2_EXCHANGE_REHEARSAL.md) and the [Steps 18â€“20 plan](../../STEPS18_20_COMPLETION_PLAN.md).

This directory is the durable reference for the Step 18.5 sequence. It summarizes **what exists**, **what was actually tested**, **what remains unverified**, and **what must stay disabled**. The Python/Luau source and the *current* audit are authoritative for behavior; documentation alone is never a permission, safety proof or source of Studio truth.

## Read these references

- [Progress and validation history](VALIDATION_HISTORY.md) â€” milestones H1 through I3, Windows observations, source fingerprints, evidence limitations.
- [Architecture and security boundaries](SECURITY_AND_ARCHITECTURE.md) â€” channels, sessions, approvals, locks, watchdogs, recovery/quarantine and prohibitions.
- [Next engineering stages and reproducibility](ROADMAP_AND_HANDOFF.md) â€” current gap, proposed sequence, acceptance gates, Windows commands, how to maintain this record.

## Current project state (precise)

| Area | State | Scope of the evidence |
| --- | --- | --- |
| Existing read-only Studio Bridge | Code present, prior paired observations reported | Plugin-reported reads; **not independently attested Studio identity** |
| Legacy disposable scoped CAS v1 | Code present; supervised lab experiments documented | **Do not** interpret queued as delivered or baseline read as proof of undelivered command |
| H2 / H2.1 / H2.2 scoped plugin | Candidate files present | H2.2 is the reviewed baseline, not a production-ready writer |
| I1 offline callback/session model | Accepted | Inert Python model and regression tests |
| I2 epoch-bound envelope model | Accepted | Inert Python model and regression tests |
| I3A strict v2 wire draft | Accepted | Offline parser and simulated human-review/callback flow |
| I3B Phase 1 v2 shadow | Accepted offline | Default-disabled connection-only channel; no command delivery |
| I3B Phase 2 dual-role continuity | Accepted offline | One-challenge correlation of hypothetical plugin-reported role/session snapshots; no live Bridge integration |
| I3C shadow binding pilot | **Accepted offline** | 75 focused and 3,538 full-suite passes; synthetic read epoch, no Studio connectivity |
| I3D host-bound read-only Bridge snapshot | Accepted offline | 53 focused and 3,591 full-suite passes; actual in-memory Bridge session snapshot, no independent Studio identity attestation |
| I3E host-bound cross-role correlation | Accepted offline | 70 focused and 3,661 full-suite passes; read-only Bridge snapshot checked around independent in-process shadow idle polling; no Studio identity attestation or write authority |
| **I3F read-only lifecycle fault testing** | **Accepted offline; source synchronized** | 123 focused and 3,784 full-suite passes; synthetic fault injection covering expiry, disconnect/reconnect, malformed replies and replay; exact source/test blobs committed to `main` |
| **I3G symbolic fault coverage** | **Accepted offline on user-reported Windows results** | 70 focused / 3,854 full-suite passes / 17 skips; 71 canonical symbolic cases and 4,096 length-three cases; symbolic evidence only |
| **Combined I offline workstream** | **Accepted offline on Windows** | 3,962 passed / 18 skipped; 61 synthetic faults plus 15 baselines; exact candidate report reproduced |
| Live v2 design/reference | Accepted offline on Windows | 4,084 passed / 18 skipped; no execution authority |
| Command-free session prototype | Accepted synthetic scope on Windows | 4,149 passed / 19 skipped; no Studio connection |
| Host-owned binding/correlation | Accepted synthetic scope on Windows | 4,194 passed / 19 skipped; host snapshot and durable context |
| Connection-only Studio peer | Windows offline acceptance complete; native Studio acceptance pending | Disabled plugin, explicitly armed lab, idle exchanges only |
| Live v2 command delivery / atomic crash fence | **Not implemented or proven by these stages** | General/model/production Studio writes remain **disabled** |

## Model of evidence

1. **Code exists:** repository path was inspected; does not by itself verify runtime behavior.
2. **Offline tests passed:** a specific user's pytest output was reported; not an independent Studio validation.
3. **Live observation:** source hash was reported through an authenticated read-only plugin; it is still a plugin-reported observation, *not* platform attestation and not causality.
4. **Atomic safety:** not established. A server crash after the last successful liveness probe can race with the editor callback.

Never collapse these levels into a single claim that the system is production-safe. The presence of `unresolved: 0` in a journal audit does **not** prove independently attested place identity, nor prove that a queued command was never delivered.

## Important source map

- `server/app/tools/studio_bridge.py` â€” read-only Bridge.
- `server/app/tools/scoped_cas_transport.py` â€” legacy scoped lab v1 channel.
- `server/app/services/studio_session_continuity.py` â€” plugin-reported continuity model (not platform attestation).
- `server/app/services/scoped_session_boundary_model.py` â€” I1.
- `server/app/services/scoped_epoch_envelope_model.py` â€” I2.
- `server/app/services/scoped_v2_wire_contract.py` â€” I3A.
- `server/app/tools/scoped_v2_shadow_transport.py`, `server/try_scoped_v2_shadow.py`, `studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua` â€” I3B Phase 1.
- `server/app/services/scoped_v2_shadow_continuity.py` â€” I3B Phase 2.
- `server/app/services/scoped_v2_shadow_binding.py` â€” I3C accepted offline.
- `server/app/services/readonly_bridge_snapshot.py` â€” I3D host-bound, read-only session snapshot adapter.
- `server/app/services/scoped_v2_host_role_correlation.py` â€” I3E offline read/shadow session correlation; shadow remains idle-only.
- **I3F synchronized source/test paths (on `main`):** `server/app/services/scoped_v2_lifecycle_fault_model.py`, `server/tests/test_scoped_v2_lifecycle_fault_model.py`, `server/tests/test_scoped_v2_lifecycle_fault_injection.py`, `server/tests/test_step18_5i3f_static_guard.py`.
- `server/app/services/scoped_v2_fault_coverage_report.py`, `server/try_scoped_v2_fault_coverage.py` â€” I3G symbolic coverage only.
- `server/offline_checks/` â€” combined candidate's synthetic execution harness, reviewed source inventory and read-only acceptance checker; application services never import it.
- `server/try_step18_5i_acceptance.py` â€” combined offline report, exit 0 only when source integrity and all fixed offline checks pass.
- `studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua` â€” reviewed legacy H2.2 Lua candidate.

**Security note:** No private local backup/journal files, bearer tokens, local pairing secrets, full Studio source payloads, or machine-specific incident artifacts are included here. Keep those in the local private roots. See [Security boundaries](SECURITY_AND_ARCHITECTURE.md).

## Latest implementation candidate

The v2 design/reference stage passed the developer Windows rerun (121 focused / 4,084 full passed / 18 skipped). See [design acceptance](V2_DESIGN_WINDOWS_ACCEPTANCE.md). The next [command-free session prototype](V2_SESSION_PROTOTYPE.md) has passed Windows acceptance in its synthetic scope; it has no Studio command route.

## Host-owned binding candidate

The [command-free prototype passed Windows acceptance](V2_PROTOTYPE_WINDOWS_ACCEPTANCE.md). The next [host-owned read binding and correlation candidate](V2_HOST_BINDING.md) replaces synthetic read-label provenance in optional bound mode with a private I3D snapshot mapping and a dedicated durable host correlation record. Its Windows acceptance is recorded separately; it still delivers no command or lease and does not establish Studio identity or an atomic fence.
