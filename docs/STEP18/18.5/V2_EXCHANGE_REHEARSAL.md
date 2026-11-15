# Step 18 offer and result rehearsal v0.18

## Source sync and diagnostic evidence â€” 15 November 2026

Seven v0.18 source/test files existed in the developer checkout but were absent
from GitHub `main` at `585f766`. During validation, the developer synced all
seven to `main` at `8017afb`. They match the tested local files and supplied
ZIP after newline normalization. Its SHA-256 matches the recorded value below.

The explicit Windows diagnostic now has retained output: offer/receipt/result
succeeded, the separate audit matched, four events remained `unknown` and
quarantined, and same-directory restart refused with exit 1. Journal bytes
were unchanged by audit and refusal. All 38 rehearsal tests passed with
resource warnings treated as errors. Combined launcher/existing CLI/rehearsal
checks passed 61 tests and 65 subtests on isolated CPython 3.14.
Final Windows regression passed **4,601 tests and 214 subtests**, with 20 skips
in 197.64s, after correcting Lua checkout line endings.
[Evidence and commands](../../evidence/2026-11-15/README.md) and
[development record](../../DEVELOPMENT_LOG.md).

This supplies the previously missing synthetic diagnostic capture. The native
gate decision and trusted current read/policy/approval integration remain
separate work. The 12 November note below is retained as history.

## Windows pytest success reported for v0.18 â€” 12 November 2026

The developer reports completion and all pytest checks passing for v0.18. Exact test totals and elapsed time were not supplied, so this checkpoint records the reported success without assigning counts. The separate rehearsal, closed-journal audit and same-journal restart-refusal outputs have not yet been captured in the conversation. Those source-free results are the remaining validation evidence for this increment. The rehearsal continues to use its synthetic peer and public fixture. Overall Step 18 acceptance remains pending.

This increment implements durable exchange semantics beneath the future native
command transport. It uses actual HTTP with a synthetic peer and the public
fixture already defined by the existing design reference. Windows v0.17 and
the five native connection scenarios are the preceding accepted validation
baseline. The connection report remains ready for manual gate review.

The operational helpers live under `server/lab_checks`. Application modules
retain their existing isolation from fixture harnesses, and pure
`offline_checks` retain their existing restriction on operational imports.

## What the rehearsal exercises

The host issues fresh context and transaction labels, returns one inert offer,
records its receipt, and records a result claim. Every route shares one lock
and a contiguous request counter. The journal commits before the offer or an
acknowledgement is returned. A second poll, replay, context mismatch, result
contradiction, timeout or lost acknowledgement terminates the exchange and
preserves uncertainty.

The `read_binding` and capability labels are synthetic in this rehearsal.
Mapping them to the current authenticated read snapshot and trusted
policy/approval records is the next integration step. The public fixture is
serialized data throughout this diagnostic. It is never evaluated or sent to
a Studio editor.

| Request | Reply | Durable requirement |
| --- | --- | --- |
| Pair | Fresh context and private response-header session | One use of the local token and challenge |
| Poll, sequence 1 | Inert public fixture proposal | `offer_intent` committed first |
| Receipt, sequence 2 | Receipt acknowledgement | Exact context and offer fingerprint committed first |
| Result, sequence 3 | Result acknowledgement | Outcome and digest correlate with the offer and commit first |
| Disconnect, sequence 4 | Closed acknowledgement | `unknown` committed and retained |

The inner proposal uses the existing `design_only: true` grammar and binding
digest. The outer HTTP exchange uses the separate
`robloxai-v2-exchange-rehearsal-1` protocol. Existing native/design/shadow
protocols cannot pair through the rehearsal routes.

The transport binds IPv4 loopback on an OS-assigned test port. It reuses the
existing four-handler server bound, enforces a one-second socket timeout,
requires exact Host/Content-Type/auth headers, and rejects Origin, Referer,
duplicate framing/auth headers, encodings, query strings, duplicate JSON keys,
oversized or nested input and unknown fields. Pairing and session credentials
stay in private memory and headers. The CLI prints only the final source-free
report.

## Durable journal semantics

The new journal is `v2_exchange_rehearsal.sqlite` in an explicitly supplied
private directory outside Git. It has its own schema and never migrates earlier
journals. It stores the exact fixture binding, hashes, context labels and a
bounded hash-linked event history. Source bodies and credentials are excluded.
SQLite exclusive ownership and FULL synchronization protect cooperating
processes and commit order.

The normal diagnostic ends with four events and `state: unknown`. Its result
is a peer claim, so it stays quarantined. A closed-journal audit is read-only.
Every retained event blocks another exchange in that directory. An interrupted
worker's lock becoming free does not clear its recorded intent. Active owners,
hot journals, unsupported schemas and malformed histories are refused.

The 20-second watchdog is a best-effort process bound. A result acknowledgement
does not verify a Studio change. Production/native authority, independent
attestation and an atomic crash fence remain outside this rehearsal.

## Install

Expand the ZIP outside the repository, then use its read-only compatibility
checker before copying the seven new files. Existing source files are preserved.

```powershell
$repo = 'C:\Users\Admin\Documents\RobloxAI'
$package = Read-Host 'Full path of the extracted RobloxAI_Step18_Exchange_Rehearsal_v0.18 folder'
rpy "$package\check_exchange_rehearsal_package.py" --repo-root "$repo"
if ($LASTEXITCODE -ne 0) { throw 'Package compatibility check failed.' }
$manifest = Get-Content -LiteralPath (Join-Path $package 'PACKAGE_MANIFEST.json') -Raw | ConvertFrom-Json
foreach ($entry in $manifest.files) {
    $destination = Join-Path $repo $entry.path
    if (-not (Test-Path -LiteralPath $destination)) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
        Copy-Item -LiteralPath (Join-Path $package $entry.path) -Destination $destination -ErrorAction Stop
    }
}
Set-Location (Join-Path $repo 'server')
```

The package checks the reviewed connection dependencies, evidence helpers and
existing design reference. Identical files from an earlier installation pass.
Conflicting existing target files require review before installation.

## Run the Windows tests

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_v2_exchange_rehearsal tests.test_v2_exchange_rehearsal_http tests.test_v2_exchange_rehearsal_cli
rpy -m pytest -q tests/test_v2_exchange_rehearsal.py tests/test_v2_exchange_rehearsal_http.py tests/test_v2_exchange_rehearsal_cli.py
rpy -m pytest -q
```

## Run the exchange diagnostic

The default command creates no files and starts no listeners.

```powershell
rpy .\try_v2_exchange_rehearsal.py
$exchangeFolder = Join-Path $env:LOCALAPPDATA 'RobloxAI\ExchangeRehearsal'
New-Item -ItemType Directory -Force -Path $exchangeFolder | Out-Null
$exchangeJournal = Join-Path $exchangeFolder ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $exchangeJournal -ErrorAction Stop | Out-Null
rpy .\try_v2_exchange_rehearsal.py --self-test --journal-dir "$exchangeJournal"
rpy .\try_v2_exchange_rehearsal.py --audit "$exchangeJournal"
```

The self-test pairs its own synthetic peer. It needs no Studio pairing or model.
Expect `offer_returned`, `receipt_recorded` and `result_recorded` to be true.
The audit should contain four events, `state: unknown`,
`peer_reported_outcome: proposed_observed` and `quarantined: true`. The report
retains `simulation_only: true`, `studio_connected: false` and false authority
flags.

Run the same command again to check restart refusal.

```powershell
rpy .\try_v2_exchange_rehearsal.py --self-test --journal-dir "$exchangeJournal"
```

Expect `REFUSED` and a nonzero exit code. The prior journal is retained.
Use a new directory for a separate experiment. An audit of a worker killed
during an active SQLite transaction can also refuse until a separate recovery
review. This package supplies no journal recovery or resolution command.

## Connection to the next increment

The existing frame validator and binding algorithm are reused from
`server/offline_checks/v2_live_protocol_design.py`. The native connection
dependencies and installed peer bytes retain their v0.17 hashes. This
rehearsal is the durable exchange foundation for later trusted capability and
read-session integration. Native offer delivery, approval handling, editor
callbacks and independent readback require subsequent implementation and review.


## Local validation

Linux verification completed with 4,603 passed, 2 skipped and 214 passing subtests in 156.90 seconds. The focused compatibility run completed with 262 tests and 102 subtests passing. Warning-strict unittest passed all 38 new tests. Commit faults, lost acknowledgements, concurrent requests, malformed input, killed workers and restart quarantine are covered. Package compatibility, patch reconstruction and conflicting-target refusal passed. Windows pytest success is reported above. Rehearsal, audit and restart-refusal evidence remains to be captured.

Package SHA-256 `124bb08710890c3ec230eb06171485785df357b49480b5dfd5b8a14f994693c8`.
