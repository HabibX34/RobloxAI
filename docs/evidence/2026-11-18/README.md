# Native Studio connection smoke — 18 November 2026

Used the installed RobloxAI Bridge and V2 connection peer in a new, unsaved
local **Place1**, Studio **0.748.0.7481526**. The existing cloud game was not
edited or published. Computer-use observations and real plugin HTTP requests
are distinct from the earlier Python-peer simulations.

| Check | Actual result |
| --- | --- |
| Installed Bridge | Paired with loopback Python; one bounded `Workspace` hierarchy read returned `ok`; disconnect observed by host; listener closed |
| Installed V2 connection peer | Read prerequisite paired; V2 PAIRED and IDLE displayed; UI sequence 15 observed, host maximum 23 |
| V2 closure | Existing 20-second host window expired; local disconnect clicked afterward; listeners closed |
| Durable diagnostic state | One correlation row remained unknown; offline audit reported no journal changes; same-directory restart refused before listeners |
| Final UI state | Both plugins disconnected, setup inputs clear |
| Release authority | No commands, leases, editor writes, independent identity or atomic crash-fence acceptance |

The Bridge's installed source has Studio's indentation conversion; all lines
match after removing leading spaces/tabs. Its exact hash differs from the
reviewed source. The installed V2 lab copy exactly matches the reviewed
enabled copy. All ten repository connection source pins passed unchanged.

## Evidence and limits

- [Bridge host result](native-bridge-smoke.json)
- [V2 host result](native-v2-smoke.json)
- [Source hashes, version and UI observations](native-smoke-provenance.json)
- Exact one-off [Bridge harness](bridge-smoke-harness.py.txt) and
  [V2 harness](v2-smoke-harness.py.txt), retained as text for review.

These smoke tests intentionally use **public setup fixtures** in an empty
place so private credentials need not enter screenshots. The V2 harness
substitutes only initial token/challenge generation; the plugin, host
protocol validation, read binding, timers and journals remain unchanged.
This is not the canonical native-gate evidence workflow, and no canonical
host receipt/operator declaration was manufactured from it. It establishes
native UI/HTTP compatibility under those test conditions.

The V2 disconnect click followed expiry, so early host revocation is not
claimed. Other installed lab plugins were not activated; their unload state
was not verified. No localhost permission prompt appeared in this run.
The private diagnostic journal is retained outside Git; its path and runtime
context/session bearers are excluded here. No script source was requested.

The first attempted harness launch used an isolated temporary path that was
not visible to the network-enabled process; it exited before listening.
The successful harnesses were run from the ignored workspace buffer, and
the V2 process created its retained journal in the host's actual temp folder.

Steps 18–20 and the [release trust decision](../../STEP18/RELEASE_TRUST_DECISION.md)
remain open. No full regression rerun is needed for these evidence-only
files; implementation changes have the separate checks below.

## Conversation memory validation

- Focused storage/chat/CLI/configuration acceptance: **109 passed** with
  ResourceWarning and pytest unraisable-exception warnings treated as errors.
- [Live local-model smoke](local-summary-smoke.json): installed
  `ministral-3:14b`, synthetic messages only; four older sources summarized,
  eight recent turns verbatim, estimated total 2,156 tokens, raw history
  unchanged until explicit deletion, and deletion invalidated the summary.
- [Exact live-model fixture harness](local-summary-smoke-harness.py.txt).
- [Full Windows regression](windows-full-suite.txt): **4,660 passed,
  20 skipped, 214 subtests passed in 201.98s** on CPython 3.14.4.
- [Validation manifest](conversation-memory-validation.json) records the
  implementation/test source hashes associated with that full run.

An initial negative test caught an oversized integer ID reaching SQLite;
the store now rejects IDs outside its signed 64-bit positive range. Warning
checks exposed existing project-memory connection leaks; both chat stores
now close file handles on all transaction paths. A first attempt to set the
pytest warning class through Python's startup `-W` was ignored by Python;
the recorded 109-test acceptance correctly applies both filters through
pytest's own `-W` options and completed without warnings.
