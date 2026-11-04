# Step 18.5 — Test evidence and experiment history

**Updated through:** 2026-11-04. These are **user-reported Windows results** from separate, sequential checkpoints. They are not GitHub CI results. Test counts can change as files are added. Skips are not passes.

## Accepted stage checkpoints

| Stage / observation | Focused suite | Full suite | Offline journal result | Interpretation |
| --- | --- | --- | --- | --- |
| Early pre-H2 lab checkpoints | 91, 23 and 2,591 passed / 11 skipped | Multiple separate suite reports | Not a single continuous baseline | Historical checkpoints; do not combine as one run |
| H2 baseline candidate | 51 passed / 2 skipped; 13 passed separately | 3,041 passed / 13 skipped | See later audits | Plugin candidate created, never equate generation with installation |
| H2.1 offline deadline-fence | 115 passed / 4 skipped | 3,101 passed / 15 skipped | Prior records settled | Source-only candidate, not live attestation |
| H2.2 watchdog timing candidate | 61 passed / 2 skipped | 3,162 passed / 17 skipped | Later 15/0 | Candidate and offline tests; a subsequent human-controlled live timing observation exists |
| I1 offline session boundary | **37 passed** | **3,199 passed / 17 skipped** | 15 / 0 reported subsequently | Accepted offline |
| I2 epoch envelope | **62 passed** | **3,261 passed / 17 skipped** | **15 / 0** | Accepted offline |
| I3A strict v2 wire design | **75 passed** | **3,336 passed / 17 skipped** | **15 / 0** | Accepted offline |
| I3B Phase 1 initial v2 shadow run | **55 passed** | **3,391 passed / 17 skipped** | **15 / 0** | Accepted offline; disabled CLI printed no listener/queue/Studio/writes |
| I3B Phase 1 later confirmation | **75 passed** | **3,466 passed / 17 skipped** | **15 / 0** | Follow-up full-suite checkpoint; shadow still disabled |
| I3B Phase 2 dual-role continuity | **72 passed** | **3,538 passed / 17 skipped** | **15 / 0** | Accepted offline, 2026-11-03 |
| I3C in-process shadow binding | **75 passed** | **3,538 passed / 17 skipped** | **15 / 0** | Accepted offline after dedicated Windows validation |
| I3D host-bound read-only Bridge snapshot | **53 passed** | **3,591 passed / 17 skipped** | **15 / 0** | Accepted offline, 2026-11-03 |
| I3E host-bound cross-role correlation | **70 passed** | **3,661 passed / 17 skipped** | **15 / 0** | Accepted offline, 2026-11-03 |
| **I3F read-only lifecycle fault testing** | **123 passed** | **3,784 passed / 17 skipped** | **15 / 0** | Latest user-reported Windows validation, 2026-11-04; 4 source/test files subsequently synced to `main` in `9254d3f` |

**Latest exact console summary (user-reported):**
```text
123 passed in 0.44s
3784 passed, 17 skipped in 91.25s (0:01:31)
Transactions: 15 | unresolved: 0
ROBLOXAI I3B: DISABLED. No listening socket, queue, Studio or writes.
```

**Repository source sync (2026-11-04):** The user-authorized code commit [`9254d3f`](https://github.com/HabibX34/RobloxAI/commit/9254d3fdc99b926aa2061c17ee79b3f2fde75ce1) adds the **four exact I3F Python module/test files** from the validated candidate ZIP to `main`. Each resulting Git blob SHA matched the expected hash computed from those source bytes. The 123 focused and 3,784 full-suite results remain **user-run Windows evidence**, not GitHub CI. Studio and journal remain untouched.

## Earlier interruption and recovery lessons

### F2 / G1 / G2 — supervised, disposable only

- Scope was limited to `ServerStorage/RobloxAI_Scoped_Test_A` or B in a disposable place; no generalized writer, no model-controlled writes.
- `prepare` saved a private backup and durable journal; `queue` sent one one-shot request. A queued event is **not** proof the plugin received or did not receive the command.
- A confirmed Python worker termination leaves ambiguity; never treat a process stop, target lock or journal event as source verification. Do not remove locks or automatically requeue.
- Fresh read-only observations repeatedly reported `observed_expected` and original baseline source digest. Those observations describe current plugin-reported source, **not** command non-delivery or place attestation.
- The *offline* journal audit eventually reported **15 transactions, 0 unresolved**. Several historical entries were `observed_expected` rather than `verified`; do not rename or silently upgrade their provenance.
- The Windows `py.exe` launcher and `python.exe` worker PID ambiguity led to `RobloxAI-Python.ps1`: use the managed launcher, verify the exact worker, and require exact human confirmation for a deliberate negative-test stop. Never stop an unrelated Studio/Ollama/Python process.

### H1 / H2 / H2.1 / H2.2 — stale-command and watchdog work

- H1 offline scenarios (disconnect, restart, replay, expiration, wrong plugin-reported place) rejected stale pending commands. **No real plugin patch was established by those simulations.**
- H2 provided an idle/approval lease watchdog candidate. H2.1 added a hard original delivery deadline enforced at approval and inside the `UpdateSourceAsync` callback.
- H2.2 added **source-free timing evidence**, without recording source text. It cannot prove an atomic server-crash fence.
- In the documented H2.2 disposable test, Studio Output recorded:
  - pending received at **2026-11-02 19:13:05 UTC** (`remaining_ms=149999`);
  - watchdog probe failure at **2026-11-02 19:13:25 UTC** (`pending_age_ms=19786`, `remaining_ms=130213`);
  - offline evidence classifier reported `correlated_early_probe_failure` with **2,020 ms** from confirmed stop to failure.
- That is a time-bounded correlation, **not proof** of crash-safe `UpdateSourceAsync`, command non-delivery, or independent Studio identity.
- Earlier mistakes worth preserving: a blank timing trace must be reported inconclusive; a Studio Output line with timestamps/labels must be sanitized to the strict source-free event format before the offline evidence checker; PowerShell `else` must be included in the same syntactic statement as its preceding `if`.

## Verified candidate fingerprints (LF-normalized Lua where stated)

| Candidate | SHA-256 |
| --- | --- |
| H2 | `6344c9dcfe5ce6cb2e58b96bf715f7d166d25747a0c2fe8633f18cd7cc7bb30a` |
| H2.1 | `6028ddd6002f61499af6b2b3b2dcd1cab11e444752edaaa1b7965817fb41a7ca` |
| **H2.2** | `40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6` |

The H2.2 SHA-256 is the reviewed pin used by static tests. A SHA match is a file-integrity observation, not proof of a correct live plugin state.

## How to add a new evidence entry

Always record: date/timezone; exact stage, commit SHA and relevant file digests; targeted test command and passed/skipped/failed counts; full test command and result; offline journal count/unresolved; `GitHub up to date` only if checked; whether Studio connected and whether writes were permitted; remaining uncertainty. Never include private pairing secrets, authentication headers, local source backups, full source payloads, or raw device-specific telemetry.
