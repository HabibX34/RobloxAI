# Development log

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
| Final full Windows suite | **4,595 passed, 20 skipped, 214 subtests passed, 197.71s** |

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
