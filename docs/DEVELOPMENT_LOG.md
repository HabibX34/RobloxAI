# Development log

## 19 November 2026 — Step 18 merged and closed

The final editor/reconciliation head `cf9d1070df68931ba94aeb3f8539cbd83965f028`
passed all four hosted jobs in run 44504587656. Windows 3.14: 4,798 passes /
214 subtests (292.59s); Windows 3.11: 4,798 / 214 (487.04s); Ubuntu 3.14:
4,796 / 2 skips / 214 (168.24s); Ubuntu 3.11: 4,796 / 2 skips / 214
(131.88s). PR #32 merged at `efd57c3685a45ce998691a1e686769b8b9b46fa9`.
Issue #21 closed as completed; the live all-28 snapshot confirms **21 closed**
and seven open. Updated the master roadmap and current issue bodies.

Continued on `codex/autonomous-workflow`. Native test runtime research used
a separate empty unsaved Place1, not the accepted source-edit fixtures or the
cloud game. Three-second finite probes found that an MCP tool thread returned
normally despite a one-second ScriptContext timeout; a real server Script
configured in its Server DataModel timed out; an Edit timeout did not carry
into a new Play server in this experiment. The test Script is disabled and
the place is back in Edit. These findings do not accept a generic hard stop.
The next test worker must use owned disposable execution with enforceable
process limits, rather than infer a guarantee from a method's presence.

## 19 November 2026 — Trusted local Studio choice A accepted

The user explicitly selected “A — Trust local Studio (recommended)”.
Recorded the revised supported release contract and exact initial A/B
disposable scope in the Step 18 docs. Approval, backup, source/policy/scope
checks, expiry and uncertainty controls remain mandatory. An authorized
in-flight edit may finish after disconnect; no independent attestation or
atomic external revocation is promised. Historical strict gate records stay
unchanged; the answer does not itself accept an implementation or enable
general writes.

The first branch-creation attempt failed because automatic approval review
hit a usage limit. On continuation it succeeded; development is isolated on
`codex/trusted-local-editor`. Reuse the existing trusted registries and add
a separately versioned editor peer. Native tests will target the fresh
unsaved Place1, not the open cloud game.

Delivered a separate opt-in editor console and plugin, strict loopback
command/result transport, pinned Instance selection, existing trusted
policy/plan/action/review integration, private backup-first durable intent,
one-shot source CAS and fresh readback. The ten historical connection pins
are unchanged. Focused warning-strict checks passed 56 tests; full Windows
regression passed 4,756 tests, 20 skips and 214 subtests in 236.49s.

Native Studio 0.748.0.7481526 accepted the exact installed candidate. Both
approval modes passed real apply and conditional restore; unarmed, stale
baseline, unselected target, replaced Instance and explicit pending/rejected
review cases refused. A controlled result-loss fault left B changed but the
backend unknown, disarmed the plugin and preserved one unresolved intent.
Same-journal restart refused before listeners with identical journal bytes
and all eight backups verified. No cloud game, gameplay, save or publication
was involved. The test harness's premature authority check and narrow error
catch were corrected; their original records are retained. Supported
reconciliation and broader Steps 18–20 integration follow. See the
[native evidence](evidence/2026-11-19/README.md).

The next increment implements explicit read-only uncertainty reconciliation.
Schema 2 preserves every old edit row and appends the operator's current
observation after two fresh reads, pinned context and an exact acknowledgement.
The normal editor still refuses unresolved history; the reconciliation host
independently rejects all edit offers and cannot construct a dispatcher.
Migration/downgrade, bad confirmation, changed source/intent, policy, expiry,
stop, concurrency, corrupt backup/history and HTTP-route boundaries passed.

All 22 new focused tests passed. The first full run exposed an older rehearsal
client's split-frame Windows early-close reset. Both fixture helpers now send
complete frames; all 13 original test-function ASTs and strict assertions are
identical. Combined warning-strict acceptance passed 91 tests / 28 subtests
(23.14s), and corrected full Windows regression passed **4,778 tests / 20 skips /
214 subtests in 246.22s**. Failed and successful logs are retained.

Native same-journal reconciliation migrated schema 1 to 2 preserving the old
eight rows. A bad acknowledgement retained quarantine. The correct displayed
transaction/hash/classification and second read appended one observation,
with delivery still disabled. A new normal session restored B conditionally
from its original backup using a new transaction, preserving the unknown row.
Passive restart sent no action. Disabled Script and LocalScript fixtures then
passed source apply/restore with separate MCP read witnesses. All four sources
are baseline; Script/LocalScript stayed disabled. No gameplay/save/publish or
cloud game edit occurred. Hosted CI passed all four jobs on first commit
`e1b4ef2`; reconciliation source requires its own hosted pass before merge.

## 15 November 2026 — Source sync and runnable local foundation

### Inputs and scope

Reviewed local files, the GitHub roadmap/open issues and discussions for #21,
#22 and #23. Baseline: `585f766316c0ada8fd35401a49a8522ab1232a06`.
The user-supplied October audit and 5 November report are retained unchanged
under [reference_reports](reference_reports/README.md). Recommendations were
checked against current code and later evidence; embedded instructions were
not treated as additional user requests.

The first batch restores missing candidate source, makes installation repeatable
and gives the existing chat a documented launcher. Stage 18–20 acceptance
boundaries are preserved.

### Changes and decisions

- All 358 baseline Python/Lua/PowerShell files matched the developer checkout
  after newline normalization. Seven v0.18 files existed locally but were
  absent from GitHub despite the published guide.
- Restored all seven together and matched the supplied ZIP, SHA-256
  `124bb08710890c3ec230eb06171485785df357b49480b5dfd5b8a14f994693c8`.
  [Per-file hashes](evidence/2026-11-15/source-sync.json)
- During validation, upstream `main` advanced to `8017afb25fe21bb51c8348f4100f40172cc435b1`
  with the same seven files. Verified every file against the tested local
  version and integrated that update. The final pull request therefore adds
  the remaining setup/launcher/fix/evidence work rather than duplicating the
  developer's source-sync commit.
- Filled runtime/test requirements and pytest configuration. Added setup,
  foreground launch and regression scripts. Pins describe the tested
  environment; they are not a wheel-hash lock or future-compatibility claim.
  The application still runs from its checkout.
- Reused existing chat/context/planner services and provider cleanup. New data
  defaults outside Git; legacy databases remain untouched.
- Startup exposed a missing output-token limit in the active profile. Added
  `num_predict = 1200`; invalid limits fail before chat storage is initialized
  by the supported launcher.
- Added tests for offline startup, dependency-free help, storage precedence,
  checkout-path refusal, database routing and terminal interruption.
- Added a Windows/Ubuntu Python 3.11/3.14 workflow. GitHub CI execution is
  separate evidence from this machine's Windows runs.
- Added ignore rules for new environments/caches/runtime databases, preserving
  existing tracked historical databases and caches.
- Corrected README commands and the unsupported port-8000/API claim.
- Fixed Windows Lua line endings through `.gitattributes`. Existing H2.1/H2.2
  generator checks compare output bytes with LF; Git's CRLF checkout caused
  two failures. Working Lua copies were normalized without changing reviewed
  canonical hashes or installed plugins.

### Validation

| Check | Observed result |
| --- | --- |
| Restored v0.18 warning-strict unittest, existing CPython 3.15 | 38 passed, 5.230s |
| Clean setup, CPython 3.14 | Pinned dependencies installed; `pip check` and configuration check passed |
| `scripts/start.ps1 -Check` | Passed; no database, model or Studio connection |
| Real chat startup, `/context`, `/exit` | Passed; one private conversation, zero messages, tracked database unchanged |
| New launcher, existing CLI and v0.18 subset | 61 passed, 65 subtests passed, 8.27s |
| Disabled rehearsal default | No listeners or journal modification |
| Synthetic rehearsal and separate audit | Four events; unknown/quarantined; matching reports |
| Same-directory restart | Refused with exit 1; journal hash unchanged |
| First full Windows suite | 4,593 passed, 2 failed, 20 skipped, 214 subtests; 215.70s. Both failures were the Lua CRLF issue |
| Plugin checks after LF correction | 68 passed, 4 skipped, 0.46s |
| Full Windows suite before CI follow-up | **4,595 passed, 20 skipped, 214 subtests passed, 197.71s** |

The PATH `python` was MSYS Python without pip/pytest. Setup uses explicit
CPython and an isolated environment. Sandboxed socket tests received WinError
10013; valid HTTP runs were repeated with permitted loopback access. Initial
startup failed on missing `num_predict`; that defect is fixed and covered.

The synthetic journal was retained outside Git at
`%LOCALAPPDATA%\Temp\robloxai-v018-evidence-l4r786yx`. Public reports contain
no credentials, private source or raw journal database. Byte-preservation hashes
are in [exchange-validation.json](evidence/2026-11-15/exchange-validation.json).

### Remaining work

See [current status](IMPLEMENTATION_STATUS.md) for concrete next batches.
Steps 18–20 remain open. Five native connection scenarios were reported
eligible on 11 November; this batch provides no new native gate decision or
Studio mutation experiment. Live Ollama generation is outside this automated
validation scope.

### CI follow-up — Windows rejection and deadline checks

[PR #30](https://github.com/HabibX34/RobloxAI/pull/30) was opened after local
validation. The [first CI run](https://github.com/HabibX34/RobloxAI/actions/runs/43736222401)
passed both Ubuntu jobs (4,613 tests, 2 skips, 214 subtests each). Each Windows
job had one failure, with 4,614 other tests and 214 subtests passing. Hosted
Windows supports the symlink cases skipped on the local workstation, so its
total is higher. [Initial job evidence](evidence/2026-11-15/github-ci-initial.json)

- Python 3.11 encountered WinError 10053 on the existing `/queue` rejection
  check. The legacy sandbox server replied and closed before consuming a
  small POST body. A split-headers/body regression reproduced the early close.
  Added rejection-only cleanup for valid, singly framed bodies up to 4 KiB,
  with an absolute 250 ms deadline. It never parses the body or calls the
  coordinator. Oversized/duplicate/chunked framing is not drained; all
  existing route, origin, content-type and authorization checks remain.
- Python 3.14's deadline test spent its one-second budget in setup, correctly
  reserving zero actions. The test now uses the existing clock seam and
  expires immediately after one real ticket is enqueued. It still requires
  one charged action and complete ticket withdrawal. Production deadline
  behavior is unchanged.
- Four new HTTP cases verify split bodies, missing input, oversized input and
  slow input against the absolute drain deadline. Focused sandbox/connection
  compatibility: **206 passed, 1 skipped, 25 subtests** (25.91s). Deadline/runtime
  HTTP checks: **14 passed, 8 subtests** (2.29s).
- Refreshed the Step 18.5 index/handoff so their current checkpoint links lead
  to the new evidence rather than the earlier 4,246-pass milestone.

The earlier local suite is preserved as
[windows-full-suite-before-ci.txt](evidence/2026-11-15/windows-full-suite-before-ci.txt).
The final post-fix regression is retained separately in
[windows-full-suite.txt](evidence/2026-11-15/windows-full-suite.txt).

**Post-fix local full regression:** 4,599 passed, 20 skipped, 214 subtests
passed in 196.70s. All ten reviewed connection source pins still match.
The changes are additional fixes on PR #30; the first CI run is not reported
as green. Fresh matrix validation is tracked on the pull request.

The [next CI run](https://github.com/HabibX34/RobloxAI/actions/runs/43737683471)
passed Windows Python 3.14 (4,619 tests, 214 subtests) and both Ubuntu jobs
(4,617 tests, 2 skips, 214 subtests each). Windows Python 3.11 passed 4,618
tests and failed the new incomplete drip-fed request test: after the cleanup
deadline Windows reset that intentionally unfinished request. The test had
incorrectly demanded a delivered 404. It now accepts bounded disconnection
only before any HTTP status is received; a 200 response still fails. Ordinary
complete-body rejection continues to require a 404. The runtime source did
not need another change. [Retained matrix](evidence/2026-11-15/github-ci-http-followup.json)

The following [matrix run](https://github.com/HabibX34/RobloxAI/actions/runs/43738453930)
passed Windows 3.11 (4,619 tests, 214 subtests) and both Ubuntu jobs. Windows
3.14 passed 4,618 tests and hit the same early-close/reset race in the older
V2 malformed-header test helper. It sent headers and body separately while
the reviewed V2 server could reject framing before the second send.
The helper now sends each complete fixture in one write and retains exact
400/403/404 assertions. Separate incomplete-socket timeout/overload tests remain.
The V2 runtime and all ten connection pins are unchanged. Focused V2 HTTP,
session, binding and evidence checks: **116 passed, 1 skipped, 25 subtests**
(6.39s). [Retained matrix](evidence/2026-11-15/github-ci-v2-header-followup.json)

The [next matrix](https://github.com/HabibX34/RobloxAI/actions/runs/43739365582)
passed both Ubuntu jobs and Windows 3.14. Windows 3.11 exposed a genuine
synthetic crash-drill readiness race: the parent polled the ready filename,
which became visible before the worker finished writing/flushing its marker.
Killing at that instant preserved the journal but left an incomplete marker.
Readiness now uses an exclusive staging file, complete write, flush/fsync and
atomic same-directory publication. Partial staging is retained rather than
published or cleared. Journal state, lifetime lock, forced child termination
and reentry-quarantine checks are unchanged. Two new tests guard publication
order and retained staging conflicts. Focused real process-kill/OS-lock/audit/
recovery checks: **167 passed, 2 skipped** (7.98s).
[Retained matrix](evidence/2026-11-15/github-ci-marker-followup.json)

**Full local regression after atomic readiness:** 4,601 passed, 20 skipped,
214 subtests passed in 197.64s. This includes the completed V2 HTTP helper
correction and all new crash-marker tests. The current evidence file replaces
no historical result; the earlier passing runtime suite remains under
`windows-full-suite-before-marker.txt`.

### Successful four-environment matrix and handoff

[CI run 43740636481](https://github.com/HabibX34/RobloxAI/actions/runs/43740636481)
passed all four jobs on implementation commit
`1858538b091e25abe466de91fa1cf3fa68c12963`:

| Environment | Passed | Skipped | Passing subtests | Elapsed |
| --- | ---: | ---: | ---: | ---: |
| Windows / Python 3.11 | 4,621 | 0 | 214 | 292.73s |
| Windows / Python 3.14 | 4,621 | 0 | 214 | 264.02s |
| Ubuntu / Python 3.11 | 4,619 | 2 | 214 | 121.86s |
| Ubuntu / Python 3.14 | 4,619 | 2 | 214 | 148.11s |

[Machine-readable result and job links](evidence/2026-11-15/github-ci-success.json).
Later validation-record edits change documentation only. Earlier failures are
retained above; no failing matrix was relabelled as successful or tests skipped
to obtain this result. The local full suite passed 4,601 tests with 20 platform
skips and 214 subtests; hosted Windows could execute those additional cases.

Delivery is [PR #30](https://github.com/HabibX34/RobloxAI/pull/30), based on
the developer's `8017afb` upstream sync. Current status, next implementation
sequence, both supplied reports, source manifests, local outputs and CI
outcomes are all under `docs`. The readiness publication fix concerns
synthetic instrumentation; it does not establish a native Studio authority
fence. Steps 18–20 and the later roadmap remain open as described in
[implementation status](IMPLEMENTATION_STATUS.md).

## 16 November 2026 — Continued roadmap review and required user decision

The user requested sustained development until all 28 steps are complete or
a question is necessary. Rechecked the clean checkout, current GitHub issues,
PR #30 and `main`. PR #30 remains open and mergeable; `main` is still
`8017afb25fe21bb51c8348f4100f40172cc435b1`. Steps 1–17 are closed; Steps 18–28
remain open in the existing issue mapping.

Reviewed the Step 18 trust model, acceptance gates, shared completion plan,
read-session binding and trusted scoped dispatcher. The existing release
contract explicitly blocks production/model-controlled writing until stronger
identity and mutation-time requirements are met or explicitly revised.
Rechecked the official ScriptEditorService/StudioService documentation: the
reviewed methods do not establish that external atomic guarantee. This is a
design inference and not a universal impossibility claim.

The Studio MCP inventory returned zero instances, and the process inventory
found no running Studio process. No game, plugin installation, private
journal, permission or runtime source was modified. More Python simulations
cannot replace the required trust choice or native evidence.

Prepared the concrete [release decision](STEP18/RELEASE_TRUST_DECISION.md):
trusted local Studio with existing permission/conflict/backup/uncertainty
controls and a new disposable test place, versus retaining the existing strict
release requirements. The explicit residual risk is that one previously
authorized edit may finish after a backend disconnect.

No full regression rerun was needed for this documentation-only review.
The previously recorded implementation validation remains applicable. Work
that depends on this release choice awaits the user's answer; no stage has
been closed to bypass its acceptance criteria.

## 18 November 2026 — Native plugin connection smoke

Resumed the requested Studio test after the interrupted desktop session.
Created a new unsaved local Place1 rather than editing the open cloud game.
The installed Bridge paired, answered one bounded Workspace hierarchy read,
and disconnected. The installed V2 lab peer paired and displayed IDLE;
the host recorded sequence 23, then its existing 20-second window expired.
The subsequent local disconnect is not evidence of pre-expiry revocation.
Both plugins were left disconnected and both listeners closed.

Preserved source-free host results, exact one-off harnesses, installed source
hashes, Studio version and UI observations in the
[dated evidence folder](evidence/2026-11-18/README.md). Public setup fixtures
were deliberately used to avoid displaying private credentials. These are
native UI/HTTP smoke results, not canonical native-gate receipts. All ten
repository source pins still match; the installed Bridge differs only in
leading indentation and the installed V2 copy matches exactly.

The retained private V2 journal has unknown diagnostic state; offline audit
did not modify it and same-directory restart refused before listeners. No
game content was edited, saved or published. General AI writes and the
release trust decision remain unchanged. Continued into the independent
conversation-summary and message-control backlog after this connection test.

## 18 November 2026 — Steps 21 and 22 implementation

Added additive SQLite message-project metadata and derived summary storage.
Original IDs, roles, content and timestamps survive migration. Summaries
record exact prefix IDs, source digest, monotonic stored version, local model,
timestamp and unreviewed provenance. Explicit bounded generation preserves
recent turns, never silently truncates a source message, and validates note
categories/citations before replacing a saved view. Failed, incomplete or
oversized output preserves the previous valid view.

Chat context now scopes actual SQLite messages to the selected project;
historical messages remain unassigned rather than being guessed into a
project. The legacy raw role/content history API remains compatible. New
stable-ID APIs and `/messages [ID]` support exact source review. The
`/delete-message ID` CLI previews one scoped record and requires `DELETE ID`,
independently of automatic action approval. A changed preview is refused.
Message edits/deletions invalidate derived summaries in the same transaction.
Chat turn persistence is atomic and rejects a late response when source
history changed during generation.

Added `/summary [show|regenerate|clear]`, explicit dedicated model-profile
resolution and per-client cleanup. No background generation or model calls
are used for listing/deletion. Confirmed project memory is never overwritten.
Source review and remaining summary coverage are visible in the CLI.

The new negative tests caught a signed-integer range error before deletion;
the guard was corrected. Resource-warning checks exposed existing
project-memory SQLite connection leaks; file connections in both stores now
close on all transaction paths. In-memory stores retain an explicit owned
connection until close. Focused warning-strict acceptance passed **109 tests**.
The first Python-startup pytest warning-class option was ignored; the
successful acceptance applied both filters through pytest's parser.

The live installed `ministral-3:14b` model summarized four synthetic older
messages, kept eight recent messages verbatim, and produced a follow-up
prompt within the estimated budget (2,156 total tokens). Raw messages stayed
unchanged until explicit deletion; the next prompt had no deleted unique
text and the old derived view was invalidated.

Full Windows regression: **4,660 passed, 20 skipped, 214 subtests passed in
201.98 seconds** on CPython 3.14.4. No new skips were introduced. Retained
logs, live-model output, harnesses and source hashes are in the
[dated evidence](evidence/2026-11-18/README.md). All ten reviewed connection
pins remain unchanged. Hosted checks and GitHub integration follow this
local pass; the production write-release decision remains open.

## 18 November 2026 — Step 23 retrieval and native model demonstration

Added explicit project-bound local file registrations and fresh read-only
Studio target selection. No source files, directories or Studio targets are
selected by a model; startup opens no listener. Chat and planning use actual
source IDs, original-text hashes, line ranges and labelled origins under
their context budget. Saved project memory and recent scoped messages use
bounded database queries. The index retains hashes only and detects changed,
missing and unavailable sources on every search. Removed registrations and
deleted messages are not reused. Recognized credential forms are redacted
before retrieval excerpts or new summaries retain them.

Added `/retrieve`, `/knowledge` and `/studio` controls. The owned Studio
reader uses existing authenticated Bridge requests and validates correlation,
operation, target, result type and script-source digest. It has at most three
explicit targets and one bounded total deadline; a failed source is never
replaced with stale text. Project changes do not expand an existing session.
Stop/exit closes its listener. Planning now uses scoped history and the valid
summary instead of mixing projects through the raw history compatibility API.

Real Windows port-conflict tests exposed default HTTP socket reuse. Added a
separate exclusive socket adapter around the unchanged handler, tested with
occupied ports, authenticated routing and stop/restart. All ten canonical
connection-source pins remain unchanged. Combined warning-strict acceptance
passed **175 tests**. A sandboxed hard-link fixture was initially denied by
Windows; it passed with native filesystem test permissions, without a skip.

In fresh unsaved Place1, the installed Bridge answered a selected Workspace
hierarchy query. The actual local `ministral-3:14b` identified SpawnLocation
and cited the supplied full source ID and lines 3–6, with estimated total
context 2,145 tokens. File changes and registration removal were detected.
The listener closed; final widget observation showed the temporary secret
cleared. An earlier disconnect attempt did not visibly clear it, so the
desktop observation records the extra click and does not claim its cause.
Public setup fixtures mean this is native smoke, not canonical gate
acceptance or independent identity. No game was edited or published.

## 18 November 2026 — Regression failures retained and fixture review

Hosted run 44321221161 on memory commit `8728245` passed Ubuntu 3.11/3.14
and Windows 3.11; Windows 3.14 failed the existing pending-expiry cleanup
test before its held-handler barrier. That cleanup-only test used a
one-second session window, so setup expiry is a plausible cause, not a
measured timing trace. Its test now uses the supported 20-second window,
checks successful setup and an active held response, and retains the
original under-one-second cleanup bound. Runtime/expiry tests are unchanged.
All nine focused pending-expiry checks passed.

The first full retrieval run returned **4,695 passed, one failed, 20 skipped
and 214 subtests in 224.42s**. The old shadow-HTTP route fixture hit a Windows
early-close/reset race while sending headers/body separately. The bounded
test client now coalesces the complete frame. All nine test-function ASTs
and strict status assertions remain identical. Related real network and
retrieval checks passed **79 tests**.

The next full run correctly refused source drift in the older Step 18.5I
offline inventory: **4,683 passed, 13 failed, 20 skipped and 214 subtests in
220.66s**. Reviewed the two-file delta explicitly rather than weakening the
guard. The test fixture has a new fingerprint; the report assembler exposes
the revision and old/current hashes in its digest. The historical baseline
is retained, runtime/protocol files and authority flags are unchanged, and
new tests prove later drift in either revised file still blocks execution.
Combined warning-strict offline/CLI/static/HTTP checks passed **47 tests**
with one unavailable Windows-symlink-privilege skip in **11.03s**.
Full failure logs, source review and native harnesses are retained in the
[dated evidence folder](evidence/2026-11-18/README.md).

The subsequent full run returned **4,697 passed, two failed, 20 skipped and
214 subtests in 224.35s**. Both failures were Windows early-close/reset
responses from the older Bridge HTTP client fixture, on invalid
authentication and a blocked write route. Updated that fixture to send a
bounded complete request frame. All 20 test-function ASTs and their exact
assertions are unchanged. Runtime sources remain pinned, and the review
explicitly does not promise JSON for split invalid requests. Combined
warning-strict Bridge/shadow/retrieval/pending-expiry checks passed **64
tests in 12.59s** before the next full rerun. The failed run and exact
old/current fixture hashes are retained alongside the earlier failures.

The final complete local Windows CPython 3.14.4 run passed **4,699 tests,
20 skips and 214 subtests in 223.84s**. All ten canonical connection pins
still match, all seven new Python files have the required banners, and
the original memory manifest's 13 source hashes were verified against its
exact committed version rather than rewritten for the newer checkout.
Documentation links and the patch whitespace check passed. This complete
local pass precedes the retrieval code push and hosted matrix validation.

## 18 November 2026 — Four-platform hosted acceptance

Published implementation commit `1de7b4e67363fc6f6fd230ff53c3dc947cc29c1f`
after the complete local pass. [Run 44335582456](https://github.com/HabibX34/RobloxAI/actions/runs/44335582456)
passed every Windows/Ubuntu Python 3.11/3.14 job. Windows passed **4,719 tests
and 214 subtests** in each job (252.81s / 352.36s); Ubuntu passed **4,717
tests, 2 skips and 214 subtests** in each job (122.86s / 124.36s).
Exact job IDs and pytest summaries are preserved in
[hosted evidence](evidence/2026-11-18/github-retrieval-ci-success.json).
This validates Steps 21–23 and all retained runtime/test follow-ups together.

Updated PR #30 around the final memory/retrieval behavior, linked its three
closing issues and documented the remaining eight workstreams explicitly.
The follow-up containing this hosted record and status table is documentation
only; it preserves the tested source bytes. Integration is tracked in
[PR #30](https://github.com/HabibX34/RobloxAI/pull/30). General Studio writing
is still disabled pending the concrete trust-model choice. The native
public-fixture smoke remains separate from canonical gate acceptance.

## 18 November 2026 — Linux reader restart correction

The documentation-only follow-up `6b7306a` triggered another full matrix.
Although its implementation bytes were identical to the earlier four-job
pass, Ubuntu Python 3.14 exposed a real restart failure: **4,716 passed,
one failed, 2 skipped and 214 subtests in 152.64s**. The same-port restart
after a completed HTTP exchange was refused with `EADDRINUSE`. The exact
[hosted failure](evidence/2026-11-18/github-ubuntu314-restart-failure.txt)
is retained. Closed TCP connection state is the diagnosis inferred from the
socket policy and platform documentation; no kernel-state trace was captured.

Corrected the separate reader adapter to use Linux `SO_REUSEADDR` while
keeping `SO_REUSEPORT` off. On Linux this permits closed-address reuse and
continues to reject an active listener. Windows keeps address reuse off
and retains `SO_EXCLUSIVEADDRUSE`. The official platform references are
linked in the retrieval guide. All previous ownership and restart assertions
remain; a new test reads the actual kernel socket options to enforce the
platform policy deterministically. Focused warning-strict retrieval checks
passed **37 tests in 2.39s** on Windows. All ten pinned connection sources
remain unchanged; the Windows native smoke's binding behavior is preserved.
The corrected full local suite must pass before this runtime change is pushed.

The corrected full local Windows CPython 3.14.4 suite passed **4,700 tests,
20 skips and 214 subtests in 224.08s**. The new source/evidence manifest
preserves the original retrieval manifest unchanged and identifies the two
changed source files explicitly. This local pass precedes the fix's code
push and corrected hosted matrix validation.

## 18 November 2026 — Corrected hosted acceptance and merged integration

[Run 44339318115](https://github.com/HabibX34/RobloxAI/actions/runs/44339318115)
passed all four jobs on corrected implementation
`6eec9e2572288012ee9bb7acaa25c2b2fb1f325f`. Windows Python 3.11/3.14 each
passed **4,720 tests and 214 subtests** (361.09s / 317.47s). Ubuntu Python
3.11/3.14 each passed **4,718 tests, 2 skips and 214 subtests** (151.24s /
150.59s). Exact job IDs and summary lines are in the
[corrected hosted record](evidence/2026-11-18/github-retrieval-port-policy-ci-success.json).
The real Linux restart/live-port/kernel-option checks and unchanged Windows
exclusive policy passed with the complete regression suite.

Rechecked the clean checkout, unchanged `main` base, expected PR head,
mergeable/clean status and passing matrix. Merged
[PR #30](https://github.com/HabibX34/RobloxAI/pull/30) with an expected-head
guard, preserving the tested commit history. Merge commit:
`8eff3ca3fb026535e9f25cca4a697c8ab9a0673d`. GitHub closed issues #1, #2
and #24. A fresh all-issue snapshot confirms **20 of 28 numbered steps
closed**, with Steps **18, 19, 20, 24, 25, 26, 27 and 28** still open.
[Integration/step snapshot](evidence/2026-11-18/integration-checkpoint.json).

Fast-forwarded the clean local checkout to the merged result. This final
documentation record preserves the corrected implementation's source bytes;
all earlier source manifests, failures and native public-fixture limitations
remain intact. No release tag or game change was made. Further AI-editing
development awaits the required trust-model choice; “continue” has not been
treated as an answer to that product decision.

Publishing note: automatic approval review rejected a separate direct push
of the final documentation record to `main`, because that default-branch
update lacked explicit authorization outside the merged PR path. No direct
push occurred. The safer publication route is a separate documentation PR
with the same source hashes and ordinary CI/review checks. The implementation
merge and closed component issues are unaffected.

## 18 November 2026 — Recovery peer fixture budget follow-up

Final-record PR #31 ran the unchanged implementation through CI again.
Windows Python 3.14 failed the existing eight-step inspection recovery
fixture: **4,719 passed, one failed and 214 subtests in 380.88s** in
[run 44341712256](https://github.com/HabibX34/RobloxAI/actions/runs/44341712256).
The other three jobs passed. The fixture stopped polling its synthetic
Studio peer after eight seconds, then the still-active recovery future
timed out. Premature peer shutdown is the diagnosis from the fixture and
trace; the run did not capture per-request scheduling/SQLite timing.
[Exact failure](evidence/2026-11-18/github-windows314-recovery-fixture-failure.txt).

The recovery fixture now has an explicit 30-second test-only controller
policy; its peer pumps through that budget plus bounded completion time.
If the peer deadline is exceeded it cancels its controller, stops its own
Bridge and fails explicitly. All original checkpoint, source, action/count,
tamper and changed-read assertions are retained. Runtime policy defaults,
leases and the 21 implementation hashes are unchanged. All six recovery
cases passed with resource/unraisable warnings as errors in **4.35s**.
The full local suite follows before this fixture change is pushed.

That full run passed recovery but found the same split-request early-close
race in the older CAS HTTP test's 4 KiB+1 oversized-body case: **4,699 passed,
one failed, 20 skipped and 214 subtests in 227.48s**. Preserved its
[failed local output](evidence/2026-11-18/windows-recovery-fixture-initial-failure.txt).
Updated only that client's framing to send the complete bounded request
once. All 26 original CAS test-function ASTs and its strict
`400 invalid_content_length` assertion are unchanged. This fixture does not
promise JSON responses for split malformed traffic. Runtime parsing/drain
limits and transport source are unchanged. Combined warning-strict CAS HTTP
and recovery acceptance passed **38 tests in 20.97s** before the full rerun.

The final complete Windows CPython 3.14.4 suite passed **4,700 tests,
20 skips and 214 subtests in 224.39s**. All 21 implementation-snapshot hashes
and ten connection pins still match the corrected implementation. The
[final fixture manifest](evidence/2026-11-18/final-fixture-validation.json)
records both changed test hashes, preserved AST/assertion checks and exact
artifact hashes. Final hosted acceptance is linked directly through
[PR #31 checks](https://github.com/HabibX34/RobloxAI/pull/31/checks), keeping
the verified source and full job results traceable without rewriting
historical CI records. Four passing full-suite OS/Python jobs are required
before that PR is merged. The fixture code is pushed only after this full
local pass; the production trust decision remains pending.

## 19 November 2026 — bounded native module workflow candidate

The local candidate now runs inspect -> proposed source -> authorized conditional
edit -> owned native tests -> bounded diagnosis/repair -> final verification.
The real ministral-3:14b/native-plugin loop passed with approvals enabled and
reviewed exact scopes: 2 model calls, 4,096 reserved output tokens, 13 actions,
one repair and three passing cases. Independent MCP source readback matched.
An actual os._exit(77) after a verified edit then passed same-job, same-journal
fresh-session recovery without replay: original rows/deadline retained, charges
1 -> 2 model calls and 5 -> 16 actions, one new repair and three passing cases.

Owned Windows job tests and repeated native non-yielding timeout/cancellation
passed. CLI suffix/echo parsing, nil test arguments, an unchanged-source proposal
and early Studio launch failures are retained with their corrections. Missing
native evidence never passed; one earlier job reached its retry limit. Default
module console is disabled. Focused warning-strict batch: 77 passed / 1 skipped
(12.98s). Full local regression and hosted CI remain pending; no stage closes
from this checkpoint. See STEP19/MODULE_WORKFLOW.md, STEP20/WORKFLOW_RECOVERY.md
and STEP24/OWNED_NATIVE_TESTS.md.

Automatic approval review rejected the additional real full workflow test with
discretionary approval disabled. It was not executed; an explicit user question
is pending. Development continues on the approvals-enabled path. The earlier
dated editor mode-false evidence and simulated regression keep their own scope.

Full owned-workflow Windows regression passed: **4,855 passed / 21 skipped /
214 subtests in 258.08s**. All 16 candidate source files and ten historical
connection pins matched the recorded freeze after the suite. Hosted CI and
integration remain pending; no new numbered stage is closed at this checkpoint.
