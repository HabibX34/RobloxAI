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

## Initial hosted follow-up and cleanup synchronization

[Run 44321221161](https://github.com/HabibX34/RobloxAI/actions/runs/44321221161)
tested implementation commit `8728245`:

| Job | Actual result |
| --- | --- |
| Ubuntu Python 3.11 | 4,678 passed, 2 skipped, 214 subtests; 119.18s |
| Ubuntu Python 3.14 | 4,678 passed, 2 skipped, 214 subtests; 157.12s |
| Windows Python 3.11 | 4,680 passed, 214 subtests; 509.71s |
| Windows Python 3.14 | 4,679 passed, one failed, 214 subtests; 286.76s |

The failure was the existing pending-expiry cleanup test's one-second
handler-entry wait. Its cleanup-only case used a one-second active host
window too. Setup expiry before the barrier is an inference from the test
design, not a recorded per-request timing trace. The follow-up uses the
supported 20-second window for this non-expiry case, checks a live held
response, and retains the original under-one-second cleanup assertion.
Actual expiry cases and frozen runtime sources are unchanged. All nine
pending-expiry tests then passed; combined network checks passed 44 tests.

[Structured initial CI result](github-memory-initial-ci.json) ·
[Retained failed assertion](github-windows314-initial-failure.txt).

## Retrieval implementation and native demonstration

Combined warning-strict acceptance passed **175 tests**. New port-conflict
tests exposed Windows shared binding in the default HTTP server. A separate
exclusive socket adapter now refuses occupied ports while retaining the
unchanged handler and its authentication/routes. Real Windows ownership,
authenticated route, stop/restart and source-pointer tests passed.

[Native retrieval/model result](native-retrieval-smoke.json) ·
[Exact demonstration harness](native-retrieval-smoke-harness.py.txt).
In the disposable Place1, the installed Bridge supplied Workspace hierarchy
data and local `ministral-3:14b` cited the actual full source ID and lines
3–6 containing SpawnLocation. Estimated total context was 2,145 tokens.
File-change detection and registration removal passed. Public setup fixtures
were used; no canonical gate, independent identity or write authority was
accepted. The listener closed and no game content was edited/published.

## Retrieval regression follow-up and reviewed offline inventory

The first full run returned **4,695 passed, one failed, 20 skipped and
214 subtests in 224.42s**. The existing shadow HTTP route test encountered
a Windows early-close/reset race when urllib sent headers and body
separately. Its bounded client fixture now sends the complete frame at once.
All nine original test-function ASTs and exact error/status assertions are
unchanged. Related real network/retrieval checks then passed **79 tests**.
[Initial failure](windows-retrieval-full-suite-initial.txt).

The next run returned **4,683 passed, 13 failed, 20 skipped and 214 subtests
in 220.66s**. The older Step 18.5I offline inventory correctly rejected the
changed fixture fingerprint before executing evidence. Those failures are
retained in the [integrity refusal log](windows-retrieval-full-suite-integrity-failure.txt).

The [explicit review record](reviewed-offline-inventory.json) identifies
the previous/current LF hashes of the test fixture and report assembler.
The assembler now includes the inventory revision and reviewed deltas in
its digest, so the revised report cannot be mistaken for the historical
baseline. No runtime/protocol source or authority flag changed. All ten
connection pins match. Three new checks verify the visible revision and
continued refusal of later drift in either revised file. The combined
warning-strict offline/CLI/static/HTTP acceptance passed **47 tests**, with
one unavailable Windows-symlink-privilege skip, in **11.03s**. Historical
reports and their recorded digests remain historical.

A subsequent full run returned **4,697 passed, two failed, 20 skipped and
214 subtests in 224.35s**. Both failures were the same early-close/reset
behavior in the older Bridge HTTP test client, on rejected authentication
and a blocked write route. Its fixture now sends each bounded complete
request once too. All 20 test-function ASTs and exact assertions are
unchanged; runtime sources were not edited. These complete-frame checks
do not promise JSON responses to split invalid requests.
[Failure log](windows-retrieval-full-suite-bridge-client-failure.txt) ·
[Fixture review](bridge-test-client-review.json). Combined warning-strict
Bridge/shadow/retrieval/pending-expiry acceptance passed **64 tests** in
**12.59s** before the final full rerun.

The [final complete Windows run](windows-retrieval-full-suite.txt) passed
**4,699 tests, 20 skips and 214 subtests in 223.84s** on CPython 3.14.4.
The [retrieval validation manifest](retrieval-validation.json) identifies
the source bytes and exact evidence files associated with that run. It is
separate from the historical memory-commit manifest. All ten connection
pins and the original manifest's 13 committed source hashes were verified.

## Hosted retrieval implementation acceptance

All four jobs in [run 44335582456](https://github.com/HabibX34/RobloxAI/actions/runs/44335582456)
passed on implementation commit `1de7b4e67363fc6f6fd230ff53c3dc947cc29c1f`.
The [retained CI record](github-retrieval-ci-success.json) contains job IDs,
exact pytest summary lines and timings:

| Job | Result |
| --- | --- |
| Windows Python 3.11 | 4,719 passed; 214 subtests; 252.81s |
| Windows Python 3.14 | 4,719 passed; 214 subtests; 352.36s |
| Ubuntu Python 3.11 | 4,717 passed; 2 skipped; 214 subtests; 122.86s |
| Ubuntu Python 3.14 | 4,717 passed; 2 skipped; 214 subtests; 124.36s |

This full matrix also covers the summary/deletion implementation and the
pending-expiry/test-client follow-up fixes. The subsequent evidence/status
update changes documentation only. Runtime/test source bytes remain those
in the retrieval manifest. Integration state is tracked by
[PR #30](https://github.com/HabibX34/RobloxAI/pull/30); the independent
production-writing decision remains pending.

## Linux restart follow-up

The documentation follow-up at `6b7306a` retained identical implementation
source but its repeat CI run exposed an intermittent real Linux restart
failure. Ubuntu Python 3.14 could not rebind the reader port after a completed
HTTP request: **4,716 passed, one failed, 2 skipped, 214 subtests in 152.64s**.
[Exact failure](github-ubuntu314-restart-failure.txt),
[run 44337280253](https://github.com/HabibX34/RobloxAI/actions/runs/44337280253).
The earlier successful matrix remains an actual dated result; this later
failure requires a fix rather than treating that earlier pass as sufficient.

The socket adapter now uses Windows exclusive binding with address reuse
off, and Linux address reuse with port sharing off. This permits Linux
restart across closed-connection state while still refusing a live listener,
consistent with the [Linux socket reference](https://man7.org/linux/man-pages/man7/socket.7.html).
Existing live-port and restart assertions are retained. A new real-kernel
socket-option test verifies the platform policy, including disabled port
sharing. Focused warning-strict retrieval integration passed **37 tests in
2.39s** on Windows before the full rerun. The ten reviewed connection pins
are unchanged. The Windows native smoke exercised the unchanged Windows
binding behavior; no new Studio game operation is needed for this Linux fix.

The [corrected complete local suite](windows-retrieval-port-policy-full-suite.txt)
passed **4,700 tests, 20 skips and 214 subtests in 224.08s** on Windows
CPython 3.14.4. The [follow-up source manifest](retrieval-port-policy-validation.json)
identifies this corrected snapshot without rewriting earlier source hashes.
The [structured failed repeat run](github-retrieval-repeat-ci-failure.json)
records all four job conclusions. The fix is pushed only after this local pass.

## Corrected hosted acceptance and integration

All four jobs in [run 44339318115](https://github.com/HabibX34/RobloxAI/actions/runs/44339318115)
passed on corrected implementation `6eec9e2`:

| Job | Result |
| --- | --- |
| Windows Python 3.11 | 4,720 passed; 214 subtests; 361.09s |
| Windows Python 3.14 | 4,720 passed; 214 subtests; 317.47s |
| Ubuntu Python 3.11 | 4,718 passed; 2 skipped; 214 subtests; 151.24s |
| Ubuntu Python 3.14 | 4,718 passed; 2 skipped; 214 subtests; 150.59s |

[Exact corrected CI record](github-retrieval-port-policy-ci-success.json).
PR #30 merged at `8eff3ca3fb026535e9f25cca4a697c8ab9a0673d`; issues #1,
#2 and #24 closed. The [fresh integration snapshot](integration-checkpoint.json)
records all 28 numbered issues: **20 closed**, **8 open**. The final
documentation follow-up changes no implementation bytes. The release trust
choice remains pending; no general writer, native-gate acceptance or release
tag is implied by this component integration.

## Final-record CI recovery fixture follow-up

Documentation PR #31's [run 44341712256](https://github.com/HabibX34/RobloxAI/actions/runs/44341712256)
passed three jobs but Windows Python 3.14 exposed an older synthetic-peer
fixture timeout during eight-step read recovery: **4,719 passed, one failed,
214 subtests in 380.88s**. Its fixed eight-second peer loop could end before
the bounded controller completed; the trace then showed a future timeout.
This diagnosis is an inference, not a per-request timing measurement.
[Retained failure](github-windows314-recovery-fixture-failure.txt).

The test now gives its controller a 30-second policy and services the peer
through that budget plus five seconds, with explicit cancellation/Bridge
stop and failure if exceeded. All original assertions remain. Runtime
policies, source hashes and connection pins are unchanged. The six recovery
cases passed warning-strict in **4.35s** before the full regression rerun.

The [first local follow-up run](windows-recovery-fixture-initial-failure.txt)
passed recovery but returned **4,699 passed, one failed, 20 skipped and
214 subtests in 227.48s** because an older CAS HTTP test split its headers
and 4 KiB+1 body before an early rejection. Its bounded client now sends one
complete frame. All 26 original test-function ASTs and strict
`400 invalid_content_length` checks are retained. Runtime/drain limits are
unchanged; split malformed traffic still has no guaranteed JSON response.
Combined warning-strict CAS/recovery checks passed **38 tests in 20.97s**.
The [structured failed hosted run](github-final-record-recovery-ci-failure.json)
records the earlier three successful jobs and Windows recovery failure.

The [final complete Windows run](windows-recovery-fixture-full-suite.txt)
passed **4,700 tests, 20 skips and 214 subtests in 224.39s**.
[Final source/fixture/evidence manifest](final-fixture-validation.json)
records 23 preserved recovery assertions, 26 unchanged CAS test-function
ASTs, the two revised fixture fingerprints, all 21 unchanged implementation
hashes and exact artifact hashes. Final hosted acceptance is at
[PR #31 checks](https://github.com/HabibX34/RobloxAI/pull/31/checks); that
PR requires four passing Windows/Ubuntu Python 3.11/3.14 full-suite jobs
before merge. No runtime policy, writer permission or native gate changes
come from these test-fixture corrections.

The final Bridge widget observation was “Disconnected; temporary secret
cleared.” An initial disconnect attempt while the host was closing did not
visibly clear it; the later double-click did. The
[desktop observation record](native-retrieval-ui-observation.json) preserves
that limitation without inferring its cause or claiming quiescence.
