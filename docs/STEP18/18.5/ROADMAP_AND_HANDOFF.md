# Step 18.5 â€” Current checkpoint and next gates

## Current checkpoint â€” 15 November 2026

The seven v0.18 files are synced upstream at `8017afb` and match the tested
package. Explicit Windows synthetic offer/receipt/result, closed audit and
same-directory refusal evidence is [retained](../../evidence/2026-11-15/README.md).
Local regression passed **4,601 tests and 214 subtests**, with 20 skips.
Five native connection scenarios are eligible for manual review; the gate
remains unaccepted. Next is trusted current read/policy/approval binding and
the separately reviewed native mutation contract. See
[current status](../../IMPLEMENTATION_STATUS.md) and
[development log](../../DEVELOPMENT_LOG.md). Steps 18â€“20 remain open.

### Historical connection-peer checkpoint

The latest accepted checkpoint for this workstream is [connection-peer Windows offline acceptance](V2_CONNECTION_PEER.md#windows-offline-acceptance): 4,246 passed / 20 skipped at that recorded run. Host binding/correlation was accepted earlier. Supervised disposable Studio validation of the connection-only peer remains pending. This stage has no command, lease or mutation support. The [full Steps 18â€“20 completion plan](../../STEPS18_20_COMPLETION_PLAN.md) connects this gate to general job execution and recovery. Earlier checkpoint notes below preserve history.

**Combined I accepted:** developer-reported Windows **3,962 passed / 18 skipped in 103.54s**, with an exactly matching candidate report and source synced in `8c47784`. See [Acceptance](I_WINDOWS_ACCEPTANCE.md). The prior I3G checkpoint below is historical.

As of the evidence received **5 November 2026 (Asia/Riyadh)**, I3G is accepted offline on user-reported Windows results: **70 focused passed; 3,854 full-suite passed; 17 skipped; 15 private journal entries / 0 unresolved**. The connected GitHub head was checked at **`f4803b3708eb5174becbc2be88eccffc15b5b6f3`**. The console does not state its test execution date. See [Validation history](VALIDATION_HISTORY.md) for exact commands and fingerprints.

## Combined Step 18.5I candidate

All I1â€“I3G files and the remaining offline acceptance tools are delivered together. See [Offline completion](I_OFFLINE_COMPLETION.md) for inventory, scope, local validation and the completion checklist. The existing Bridge, shadow, I3F/I3G and Lua files retain their reviewed bytes.

The new command checks source fingerprints, runs the 71-case symbolic phase matrix, runs all 4,096 length-three symbolic schedules and executes 76 real-class synthetic scenarios. These are three distinct evidence categories. It does not connect to Studio, read private journals, run pytest, change sources or start a listener.

From the repository's `server` folder with the configured `rpy` helper:

```powershell
rpy -m pytest -q tests/test_scoped_v2_execution_evidence.py tests/test_step18_5i_offline_acceptance.py tests/test_step18_5i_offline_cli.py tests/test_step18_5i_offline_static_guard.py
rpy -m pytest -q
rpy .\try_step18_5i_acceptance.py --pretty
rpy .\try_scoped_v2_shadow.py
.\RobloxAI-Python.ps1 -Action audit
```

Offline acceptance success reports `offline_checks_passed: true` and exit 0, while `windows_candidate_regression: pending_user_run`, `step18_complete: false` and `live_v2_ready: false` remain explicit. The tool cannot ingest console output as authorization or self-accept a Windows run. The last audit is a separate human-local check using the existing tool. An unresolved journal blocks later live work; never delete it or a lock to obtain a clean report.

The combined I Windows results have now been supplied and accepted; see `I_WINDOWS_ACCEPTANCE.md`. The deterministic tool intentionally retains its pending-user status because it does not ingest pytest output. This separate acceptance record completes that evidence gate without changing reviewed runtime source. A source digest is reproducibility evidence, not independent process attestation.

## Next concrete design stage

The [live v2 design package](v2_live_design/README.md) now specifies the next exchange, trust assumptions, source/capability binding, conservative local-clock leases and uncertainty rules. Its offline reference and tests are delivered for Windows validation. After design review, the next bounded implementation is a **command-free HTTP/session and durable-intent prototype against synthetic peers**, not a writer. See the detailed [gate plan](v2_live_design/ACCEPTANCE_PLAN.md).

## Remaining live engineering gates

1. **Identity design:** decide the actual trust model and what can be verified independently of plugin claims. Matching PlaceId/UniverseId/challenge labels do not establish independent Roblox process/place attestation.
2. **Mutation-time crash behavior:** document whether Roblox offers an actual atomic authority fence at the editor mutation point. The last successful probe can race a host crash; absent such a guarantee retain `unknown` and quarantine, with an explicit reviewed residual-risk decision.
3. **Separate live v2 protocol:** specify command delivery, result correlation, bounded capability, replay/deadline handling, exact source/target binding and revocation semantics. Do not reinterpret idle shadow traffic or design-only frames as executable commands. No silent v1 fallback.
4. **Reviewed plugin candidate and supervised disposable acceptance:** only after the previous design gates, prepare reviewed code and a concrete lab plan. Independently record real Luau loading, source conflicts, disconnect/restart/expiry, result/readback and recovery observations. These were not performed by the combined offline package.
5. **General Step 18 integration:** enforce action/policy/dependency checks, exact target scope, private backups, transaction-lifetime locking, durable uncertainty and readback for the accepted future transport. Close Step 18 only against its actual issue criteria, not offline test volume.

Keep the current shadow plugin disabled and general/model/production writes disabled. The combined package does not install plugins, terminate workers, queue commands or finalize recovery. Existing source pins must be reviewed on drift rather than automatically updated to obtain a pass.

## Reference links

- [Stage index](README.md)
- [Offline completion and install checklist](I_OFFLINE_COMPLETION.md)
- [Architecture and security](SECURITY_AND_ARCHITECTURE.md)
- [Validation and incident history](VALIDATION_HISTORY.md)
- [Step 18 issue](https://github.com/HabibX34/RobloxAI/issues/21)

## Command-free prototype candidate

The [v2 session/durability prototype](V2_SESSION_PROTOTYPE.md) now implements an isolated default-disabled session channel and a dedicated synthetic intent journal. It delivers no commands and mints no lease. The [design Windows acceptance](V2_DESIGN_WINDOWS_ACCEPTANCE.md) is recorded separately. Prototype Windows validation is now accepted in its synthetic scope; host binding/correlation is also accepted separately. Command/result delivery remains future work.

## Host-owned binding candidate

The [command-free prototype passed Windows acceptance](V2_PROTOTYPE_WINDOWS_ACCEPTANCE.md). The next [host-owned read binding and correlation candidate](V2_HOST_BINDING.md) replaces synthetic read-label provenance in optional bound mode with a private I3D snapshot mapping and a dedicated durable host correlation record. Its Windows acceptance is now recorded separately; it still delivers no command or lease and does not establish Studio identity or an atomic fence.
