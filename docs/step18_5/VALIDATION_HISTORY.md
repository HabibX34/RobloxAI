# Step 18.5 — Test evidence and experiment history

**Updated through:** 2026-11-05. These are **user-reported Windows results** from separate, sequential checkpoints. They are not GitHub CI results. Test counts can change as files are added. Skips are not passes.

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
| **I3F read-only lifecycle fault testing** | **123 passed** | **3,784 passed / 17 skipped** | **15 / 0** | Earlier user-reported Windows validation, 2026-11-04; 4 source/test files subsequently synced to `main` in `9254d3f` |

| **I3G symbolic fault coverage** | **70 passed** | **3,854 passed / 17 skipped** | **15 / 0** | Current user-reported Windows checkpoint, supplied 2026-11-05; source at `f4803b3` |

**Latest exact console summary (user-reported):**
```text
70 passed in 0.41s
3854 passed, 17 skipped in 93.60s (0:01:33)
Transactions: 15 | unresolved: 0
ROBLOXAI I3B: DISABLED. No listening socket, queue, Studio or writes.
```

**Repository source sync (2026-11-04):** The user-authorized code commit [`9254d3f`](https://github.com/HabibX34/RobloxAI/commit/9254d3fdc99b926aa2061c17ee79b3f2fde75ce1) adds the **four exact I3F Python module/test files** from the validated candidate ZIP to `main`. Each resulting Git blob SHA matched the expected hash computed from those source bytes. The 123 focused and 3,784 full-suite results remain **user-run Windows evidence**, not GitHub CI. Studio and journal remain untouched.

## I3G source-bound evidence supplied with this work

The user states GitHub is up to date. The connected `main` head was independently checked as `f4803b3708eb5174becbc2be88eccffc15b5b6f3`. The 329 reconstructed text/empty files used for local validation matched their Git blob SHA-1 values. Compiled caches, IDE contents and databases were omitted, not synthesized as runtime evidence.

| Report | Canonical 71 cases | Exhaustive 4,096 length-three cases |
| --- | --- | --- |
| Oracle LF SHA-256 | `36ae5194cafa1105ff51eaee696fbe1a67b44123e926bd659558a4b4b4a2df75` | Same |
| Report content SHA-256 | `8c980f6e579ec5ee267213f415ac9cf0423a3ad0fc2ead6cdd7555259e8f0a04` | `6a476bc348499f983ace4e8007bd5fc82f6aa4c91b6028751d591531817b17fe` |
| Trace SHA-256 | `bd7b85b200ea9aac7327292e87e40a678d96d890f2339e4023e6c4e7dd690428` | `3d30ca35ba5eeb06760079caa5c9291f2aecbf0d5cbb658d03d282ab84000547` |
| Missing symbolic fault/phase pairs | 0 | 48 (expected for length three) |

Both reports were regenerated locally from the pinned source and matched these user-supplied digests. They remain `offline_symbolic_oracle_only`, with `execution_test_results_included: false`. The supplied private journal audit and disabled-shadow output are user-reported; no current local journal/Studio check is claimed by the assistant.

## Combined Step 18.5I offline candidate

The candidate adds a test-only actual-class execution harness, source inventory and acceptance CLI. It executes **76 scenarios (61 faults, 15 baselines)** and checks **685 decisions**. Execution is synthetic and in process; no listener or Studio connection is opened. Runtime evidence deliberately lists **19 symbolic pairs with no identical runtime interpretation**.

Local reconstructed baseline: **3,869 passed / 2 skipped**, 62.95 seconds, Linux/Python 3.12. This has the same **3,871 cases** as the user's Windows baseline; platform support determines which cases skip. Combined candidate: **109 new focused tests passed (1.74s)**; **3,978 full-suite passed / 2 skipped (62.40s)** on Linux/Python 3.12.14/pytest 9.2.0. This is assistant-run local evidence, not Windows or CI. Details are recorded in [Offline completion](I_OFFLINE_COMPLETION.md). Windows validation of the combined candidate is pending. No GitHub Actions run, live Studio acceptance, atomic crash fence or independent identity attestation is claimed.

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

## Combined I Windows acceptance — evidence received 5 November 2026

Developer reports GitHub up to date and **3,962 passed, 18 skipped in 103.54s**. This is the same **3,980 total cases** as the prior local candidate (3,978 passed / 2 skipped). Individual Windows skip reasons were not supplied. All 54 package files were verified byte-for-byte against GitHub `8c47784d96c1aeaf95d2e1d33bd6ae321497897c`. The attached acceptance JSON exactly equals the delivered report, including its digest, 48 matched pins, 76 executed-memory scenarios and 685 decisions.

**Offline Step 18.5I accepted.** Focused Windows results were not separately supplied; no new private audit, real Studio run or atomic-fence proof is claimed. See [full acceptance record](I_WINDOWS_ACCEPTANCE.md). The next [v2 design/reference stage](v2_live_design/README.md) is a separate candidate with its own validation; it does not add command delivery.

## Next-stage live v2 design/reference candidate — 5 November 2026

Baseline `8c47784d96c1aeaf95d2e1d33bd6ae321497897c`; all 339 reconstructed text/empty baseline files matched their Git blobs before changes. New reference covers 12 inert frame kinds, host/plugin pairing and offer correlation, send-based local lease timing and sticky uncertainty. **120 focused tests passed in 0.58s**; complete local suite **4,099 passed / 2 skipped in 63.29s**, Linux/Python 3.12.14/pytest 9.2.0. This is 4,101 total cases, including one additional parametrization in an existing dynamic source-isolation guard.

Design report SHA-256 `42f22f7071a2fb85520e3eb495173d04df7c0dab59bd026c6cbc0feea955c191`; original I report digest unchanged. No existing application/Lua source changes, live transport, plugin install, Studio connection, journal access or source mutation. Windows verification of this candidate is pending. [Design package](v2_live_design/README.md) documents the remaining identity and atomic-fence assumptions and the next command-free prototype gate.

## Command-free prototype candidate — 5 November 2026

Baseline `37d40c1d7967bee0d5ca4c46206769408c6efa35`; 352 reconstructed baseline files verified against Git blobs. New command-free coordinator, bounded loopback HTTP and dedicated SQLite diagnostic intent journal. Local **66 focused passed in 2.88s**, **4,166 full passed / 2 skipped in 66.96s**, Linux/Python 3.12.14/pytest 9.2.0. Synthetic cross-process ownership and abrupt child-exit quarantine were exercised. No managed worker/Studio process was terminated, no existing private journal was accessed, and no command delivery was added. Both accepted report digests stayed unchanged. Windows candidate validation remains pending; see [prototype scope](V2_SESSION_PROTOTYPE.md).

## Host-owned binding/correlation candidate — 5 November 2026

Baseline `b7cb5a434dcaede69468f6506d9194a79707233d`, 358 source files verified against Git blobs. Prior command-free prototype accepted on user-reported Windows 65 passed / 1 skipped focused, 4,149 passed / 19 skipped full, and successful synthetic HTTP/quarantine self-test. New candidate: **45 focused passed in 5.94s** and **4,211 full passed / 2 skipped in 126.30s**, Linux/Python 3.12.14/pytest 9.2.0. I and design report hashes unchanged. Host continuity checks surround pairing and authenticated idle observations; dedicated durable context/sequence correlation remains unresolved on restart. No command/source/lease grant, live Studio connection or atomic fence. New candidate Windows acceptance pending; see [host binding](V2_HOST_BINDING.md).

## Host binding Windows acceptance and connection peer candidate — 5 November 2026

Developer reports 110 passed / 1 skipped focused, 4,194 passed / 19 skipped full, and the successful synthetic host-binding self-test. GitHub verified at `0d3253e006c577f5d732f78515d2d48b4c4327b6`. See [acceptance record](V2_HOST_BINDING_WINDOWS_ACCEPTANCE.md). The next [connection-only peer](V2_CONNECTION_PEER.md) adds a separate disabled Lua candidate and explicitly armed lab, with no writer. Its exact local regression evidence is distributed in the package's VALIDATION_EVIDENCE.json. New Windows and native Studio acceptance are pending; static source checks do not execute Luau.
