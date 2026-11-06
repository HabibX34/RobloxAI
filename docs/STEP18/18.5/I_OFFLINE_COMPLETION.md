# Step 18.5I — Complete offline workstream candidate v0.2

**Prepared:** 5 November 2026, Asia/Riyadh.
**GitHub baseline:** [`f4803b3708eb5174becbc2be88eccffc15b5b6f3`](https://github.com/HabibX34/RobloxAI/commit/f4803b3708eb5174becbc2be88eccffc15b5b6f3), `main`, I3G.
**Delivery:** one combined package containing I1–I3G source/tests, new offline completion tools and refreshed Step 18.5 documentation.
**Status:** offline workstream accepted on the subsequently supplied Windows full regression: **3,962 passed / 18 skipped in 103.54s**, exact acceptance report matched, all 54 files verified in GitHub `8c47784`. See [acceptance record](I_WINDOWS_ACCEPTANCE.md). Historical candidate instructions/evidence below are retained. No assistant source push, issue update, plugin installation, Studio connection or journal access occurred.

## Completion boundary

This completes the implementation of the **offline Step 18.5I workstream candidate**. The subsequently supplied Windows full regression has been accepted in this offline scope; a separate focused Windows summary was not supplied. The original candidate details below remain useful for reproduction. It does not complete the larger live write-dispatch stage. Step 18 issue #21 stays open, and live v2 delivery is not implemented by this package.

| Work item | State | Evidence / remaining gate |
| --- | --- | --- |
| I1 session/callback boundary model | Existing accepted offline; included unchanged | Reviewed source/test inventory |
| I2 epoch-bound envelope | Existing accepted offline; included unchanged | Reviewed source/test inventory |
| I3A strict wire design | Existing accepted offline; included unchanged | Design-only, no live command |
| I3B independent idle shadow and dual-role continuity | Existing accepted offline; included unchanged | Separate protocol, hard-disabled plugin by default |
| I3C frame/shadow binding pilot | Existing accepted offline; included unchanged | Synthetic read epoch |
| I3D Bridge session snapshot | Existing accepted offline; included unchanged | Host session observation, not independent place identity |
| I3E host-role correlation | Existing accepted offline; included unchanged | Sequential observations, no command authority |
| I3F fault oracle and actual-class tests | Existing accepted offline; included unchanged | Deterministic models and fake-peer execution |
| I3G symbolic coverage | Windows evidence accepted from this conversation | 70 focused; 3,854 full; 17 skipped; exact report hashes reproduced |
| Actual-class fault evidence aggregation | Implemented in this package | 61 faults + 15 baselines, 685 checked decisions |
| One combined source/evidence check | Implemented in this package | 48 pinned source/test files; fixed root binding; missing/drifted/symlinked files block |
| Combined Windows regression | Accepted from developer report | 3,962 passed / 18 skipped in 103.54s; exact report and 54 GitHub files matched |
| Live v2 protocol, Studio identity, mutation-time crash fence | Open | Separate design, implementation and supervised Studio acceptance |

## What changed

Application services and reviewed plugins retain their baseline bytes. New synthetic tools are isolated in `server/offline_checks`; no application module imports them. Four existing documentation files were refreshed, including the formerly stale I3G status and contradictory I3F source-sync wording.

| New file | Responsibility |
| --- | --- |
| `server/offline_checks/__init__.py` | Marks the test-only package; no startup effects |
| `server/offline_checks/scoped_v2_execution.py` | Constructs fresh artificial peers and executes real Bridge, snapshot, idle shadow and correlation classes; emits only fixed aggregate evidence |
| `server/offline_checks/step18_5i_manifest.py` | LF-normalized SHA-256 inventory of 48 source/test files at the reviewed baseline/candidate |
| `server/offline_checks/step18_5i_acceptance.py` | Checks exact repository files and execution root, runs separate symbolic and actual-class checks, preserves explicit live blockers |
| `server/try_step18_5i_acceptance.py` | Read-only JSON CLI; exit 0 for the fixed offline checks, exit 1 for blocked checks, exit 2 for invalid arguments |
| `server/tests/test_scoped_v2_execution_evidence.py` | Fault cases, temporal quarantine, broken-quarantine negative control, authority refusal, redaction and no-external-effect checks |
| `server/tests/test_step18_5i_offline_acceptance.py` | Missing/drifted/CRLF/symlinked source, root mismatch, incomplete/false evidence and deterministic aggregation checks |
| `server/tests/test_step18_5i_offline_cli.py` | Real process CLI checks for JSON/exit status, unrelated cwd, missing install and rejected operational arguments |
| `server/tests/test_step18_5i_offline_static_guard.py` | AST guards against application imports of synthetic tools and operational imports in offline modules |

The package also includes all 40 baseline files named in the source inventory, the new completion document, the four refreshed documents, read-only package compatibility checking, a per-file manifest, review patch and generated validation evidence. It requires the current complete GitHub checkout; it is not a standalone replacement repository. Unrelated project files are not distributed.

## Executed cases versus symbolic coverage

The 76 executed-memory scenarios are not renamed symbolic schedules. Each creates fresh real application objects, injects a synthetic condition, verifies the resulting decisions and closes its owned objects.

| Executed group | Cases | What is checked |
| --- | --- | --- |
| 12 faults before a probe in paired/correlated/repeated-idle phases | 36 | Read/shadow disconnect, replacement, independent expiry, malformed reply, consumed next sequence, poll exception, reverse/nonfinite clock, simulated worker loss |
| Five read faults during the shadow probe, at three active phases | 15 | The second read check catches changes after the idle reply |
| Five read faults before shadow pairing | 5 | Stale captured reads cannot pair |
| Five read faults during shadow pairing | 5 | Read state is rechecked after pairing |
| Normal, duplicate/invalid ordering, explicit closure and terminal calls | 15 | Includes 126 repeated idle observations, incorrect token and attempts after revoke/close |
| **Total** | **76** | **685 decision checks**, all authority flags false |

For every fault, the harness observes terminal quarantine, a closed shadow and repeated denied observation/capture/pair calls. It never calls `revoke()` to manufacture a successful fault result. A negative-control test deliberately breaks the real correlator's quarantine and confirms evidence generation fails.

Nineteen symbolic pairs do not have identical runtime semantics: 12 events before capture, and seven shadow-only events before pairing. They are explicitly listed as excluded runtime interpretations. The harness does not invent a live session or forcibly revoke it to claim these pairs passed. The existing symbolic phase matrix remains responsible for the oracle's abstract 60 phase/fault pairs.

The 4,096 length-three symbolic schedules have 48 missing phase/fault pairs because three events cannot reach every phase and then inject a fault. The separate canonical 71-case symbolic matrix covers all 60 pairs. These two reports retain `execution_test_results_included: false`; the new executed-memory report uses `executed_real_classes_with_synthetic_peers`.

Private-field changes occur only on fresh synthetic objects owned by the harness. No network server constructor, Studio source request, real process termination or journal method is invoked. Random tokens/session IDs, source contents, private paths and exception payloads are excluded from the evidence.

## Exact local validation

| Check | Observed result |
| --- | --- |
| Baseline reconstruction | 329 text/empty files matched Git blob hashes; caches/databases/IDE internals omitted |
| Baseline full suite | **3,869 passed, 2 skipped**, 62.95 seconds |
| New package focused suite | **109 passed**, 1.74 seconds |
| Combined full suite | **3,978 passed, 2 skipped**, 62.40 seconds |
| Runtime | Linux; Python **3.12.14**; pytest **9.2.0** |
| Combined offline command | Exit 0; 48 source pins matched; 71 + 4,096 symbolic cases and 76 executed-memory cases passed |
| Combined report content SHA-256 | `a3b5fb8511afa3c7f86386b775430d340ad0c1580ec46e45dc0d9563a0e094ca` |
| Executed-memory trace SHA-256 | `b0c0a8e9ead0fbc23b9292fa0ed39b21efd508f1cebcbff3739535617fdd6752` |
| Existing I3G report digests | Both matched the user's supplied console results |
| Reviewed application/Lua source | No modifications |

The Linux baseline has the same 3,871 cases as the reported Windows baseline. Platform-specific skips differ; do not predict a Windows passed count or silently count skips as passes. The combined candidate has 3,980 total cases locally. Windows and live Studio were not executed here. Dependencies used to run the local suite were installed only in the test environment; repository dependency files were not changed.

## Install and validate on Windows

1. Expand the ZIP into a temporary folder. Keep the repository at the pinned baseline or an identical source state.
2. From that temporary folder, run the included read-only compatibility checker against the actual repository:

```powershell
rpy .\check_step18_5i_package.py --repo-root "C:\Users\Admin\Documents\RobloxAI"
```

Exit 0 means the distributed payload matches its manifest and existing destination files match the known baseline or candidate bytes. New files may be absent. A drift/missing-baseline/symlink error means stop and inspect; the checker does not copy files or change anything.

3. Copy the package's `server` and `docs` directories into the repository root, merging directories. The package manifest identifies every replaced, unchanged and new path. Root-level checker/evidence/patch files are review aids and need not be copied into the repository.
4. In the repository's `server` directory run:

```powershell
rpy -m pytest -q tests/test_scoped_v2_execution_evidence.py tests/test_step18_5i_offline_acceptance.py tests/test_step18_5i_offline_cli.py tests/test_step18_5i_offline_static_guard.py
rpy -m pytest -q
rpy .\try_step18_5i_acceptance.py --pretty
rpy .\try_scoped_v2_shadow.py
.\RobloxAI-Python.ps1 -Action audit
```

The new acceptance command has only `--pretty` and help options. No `--run-tests`, file input/output, journal path or server option exists. It derives the checkout from its own location and never executes another checkout's files while claiming their integrity.

Expected behavior: pytest succeeds with actual platform-appropriate skips; acceptance prints `offline_checks_passed: true` and exits 0; default shadow prints disabled; the separate existing private audit has zero unresolved entries. The acceptance tool itself neither runs pytest nor audits a private journal, so `pytest_results_included` stays false and Windows candidate status stays pending until the reported evidence is reviewed and documented.

The manifest is a review inventory, not a signed attestation or sandbox. Its own file cannot self-authenticate. Do not update reviewed hashes merely to make a check green. Diagnostics and content hashes cannot grant write permissions.

## Recorded Windows acceptance

The supplied full run and matching report have now been accepted; see [I Windows acceptance](I_WINDOWS_ACCEPTANCE.md). The following guidance applies to reproductions or later candidate revisions.

Record the exact focused/full results, skipped reasons as relevant, candidate report digest and separate journal/default-shadow observations. With successful Windows regression, accept the **offline** workstream in this stated scope. No source push or stage issue mutation has been performed by this delivery.

The next live implementation must resolve or explicitly bound the identity and mutation-time crash assumptions, define a separate reviewed command protocol, prepare its plugin and validate it in a supervised disposable place. An `unknown` or quarantined transaction stays uncertain; a later baseline hash is not proof a command was never delivered. See [Handoff](ROADMAP_AND_HANDOFF.md) and [Security](SECURITY_AND_ARCHITECTURE.md).
