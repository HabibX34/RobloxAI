# Next Step 18.5 stage — live v2 protocol and trust-model design v0.1

Prepared 5 November 2026 (Asia/Riyadh). Source baseline: [`8c47784d96c1aeaf95d2e1d33bd6ae321497897c`](https://github.com/HabibX34/RobloxAI/commit/8c47784d96c1aeaf95d2e1d33bd6ae321497897c).

This stage delivers a concrete design and executable **offline reference**, not a listening transport or plugin. No new roadmap issue number is assigned. Step 18.5I remains accepted offline on the developer's Windows result: **3,962 passed, 18 skipped in 103.54 seconds**, with an exact matching 48-pin acceptance report. The broad Step 18 is still open.

## Design result

The proposed exchange binds one reviewed disposable-target change to one host epoch, one host-owned read binding, one scoped epoch and one plugin-instance nonce. All epoch labels are UUID4 strings, avoiding large-integer rounding across JSON implementations. It uses explicit one-offer fingerprints, bounded contiguous sequences, conservative local leases, repeated callback checks and durable uncertainty after offer intent.

The current Roblox API review establishes callback retry and no-yield constraints. It does **not** establish an atomic external-process authority fence. The design therefore keeps production delivery blocked and describes a separately reviewed, supervised disposable-lab path with an explicit residual-race decision. Matching plugin labels or a fresh lease do not upgrade this into independently attested or atomic execution.

| Read | Purpose |
| --- | --- |
| [Trust model and decisions](TRUST_MODEL_AND_DECISIONS.md) | Separate verified observations, assumptions, residual risks and blocked production requirements |
| [Protocol](PROTOCOL.md) | Exact message grammar, binding encoding, future transport mapping and local-clock rules |
| [Failures and recovery](FAILURES_AND_RECOVERY.md) | Uncertain delivery, repeated callbacks, restart and journal/lock handling |
| [Acceptance plan](ACCEPTANCE_PLAN.md) | Concrete offline, fake-peer, connection-only and supervised disposable gates |
| [Platform source review](PLATFORM_SOURCE_REVIEW.md) | Official Roblox sources, retrieved facts and explicitly labeled design inferences |
| [Machine contract](protocol_contract.json) | Exact 12 frame shapes and fixed limits; semantic reference is the Python validator |
| [Golden vectors](golden_frames.json) | Public synthetic examples and deterministic cross-language binding expectations |

## Files and compatibility

- `server/offline_checks/v2_live_protocol_design.py`: strict flat proposal parser, length-prefixed binding digest, metadata correlation, synthetic callback timing and uncertainty ledger.
- `server/try_v2_live_protocol_design.py`: fixed-example JSON diagnostic, no live or input-file options.
- `server/tests/test_v2_live_protocol_design.py` and `test_v2_live_protocol_design_cli.py`: parser, confusion/replay, result correlation, timing boundaries, terminal uncertainty and CLI regressions.

The proposal literal is `robloxai-scoped-cas-lab-v2-proposal-1`. Every example requires `design_only: true` and `commands_enabled: false`. These files cannot be enabled into a live writer by a flag. A later reviewed transport must select its own live version and reject proposal, shadow, I3A-design and v1 packets; no automatic conversion exists.

All existing application, Lua and I acceptance-check source files are preserved. No credentials, user source, backups, journals or machine-specific incident telemetry are included. The example source consists only of public lab fixtures and is never executed by these tools.

## Validate on Windows

From the repository's `server` directory:

```powershell
rpy -m pytest -q tests/test_v2_live_protocol_design.py tests/test_v2_live_protocol_design_cli.py
rpy -m pytest -q
rpy .\try_v2_live_protocol_design.py --pretty
rpy .\try_step18_5i_acceptance.py --pretty
```

A design report with `design_checks_passed: true` means only that the fixed offline checks passed. `live_implementation_ready`, command delivery, mutation permission, independent identity and atomic crash-fence flags remain false. The prior I acceptance digest should remain unchanged. This stage requires no Studio setup, listener, queued write, process interruption or private journal modification.

## Local candidate validation

- New focused suites: **120 passed in 0.58s**.
- Complete reconstructed repository: **4,099 passed, 2 skipped in 63.29s** (4,101 total cases), Linux / Python 3.12.14 / pytest 9.2.0.
- The total grows by 120 new cases plus one existing dynamic isolation guard that now also checks the new offline module.
- Original I acceptance report remains `a3b5fb8511afa3c7f86386b775430d340ad0c1580ec46e45dc0d9563a0e094ca`.
- New design report content digest: `42f22f7071a2fb85520e3eb495173d04df7c0dab59bd026c6cbc0feea955c191`.
- Compileall, Python 3.11 syntax parsing and new-document local links passed. No existing application/Luau source was modified.
- These are local offline checks, not Windows candidate acceptance, Luau compilation, real HTTP integration or Studio execution. The candidate Windows run remains pending.

## Next implementation scope

After this design's Windows validation and review, implement a dedicated **command-free v2 session/receipt prototype against synthetic peers**, including concurrent request serialization and durable offer-intent fault injection. It should not contain editor mutation APIs. That prototype can establish actual HTTP/journal semantics against this contract before a separately reviewed plugin and disposable mutation exercise. The production identity and atomic-fence gates remain unresolved regardless of its test count.
