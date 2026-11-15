# Windows evidence â€” 15 November 2026

Captured from this checkout with isolated CPython 3.14.4 and pinned
dependencies. The rehearsal peer is synthetic; diagnostic commands started
no model or Studio connection.

| File | Meaning |
| --- | --- |
| [source-sync.json](source-sync.json) | Baseline comparison and seven restored package fingerprints |
| [exchange-disabled-default.json](exchange-disabled-default.json) | Default has no listener or journal effects |
| [exchange-self-test.json](exchange-self-test.json) | Actual loopback HTTP exchange with its own synthetic peer |
| [exchange-audit.json](exchange-audit.json) | Separate-process read-only audit of the closed journal |
| [exchange-restart-refusal.txt](exchange-restart-refusal.txt) | Same-directory launch refused, exit code 1 |
| [exchange-validation.json](exchange-validation.json) | Matching reports and unchanged journal hashes |
| [chat-smoke.json](chat-smoke.json) | Real CLI startup/context/exit; private SQLite data; historical database unchanged |
| [windows-full-suite-initial.txt](windows-full-suite-initial.txt) | First regression; two Windows Lua line-ending failures identified |
| [windows-full-suite-before-ci.txt](windows-full-suite-before-ci.txt) | Passing local regression after LF correction, before CI follow-up |
| [github-ci-initial.json](github-ci-initial.json) | Initial matrix results, including the two Windows failures and their diagnoses |
| [github-ci-http-followup.json](github-ci-http-followup.json) | Runtime fixes passed three jobs; the incomplete-request test needed a Windows reset expectation |
| [github-ci-v2-header-followup.json](github-ci-v2-header-followup.json) | Windows 3.11 passed; the older V2 malformed-header helper needed complete-request writes |
| [github-ci-marker-followup.json](github-ci-marker-followup.json) | Three jobs passed; Windows 3.11 exposed incomplete synthetic readiness publication |
| [github-ci-success.json](github-ci-success.json) | All four full-suite jobs passed on the final implementation revision |
| [windows-full-suite-before-marker.txt](windows-full-suite-before-marker.txt) | Passing runtime suite before atomic readiness publication |
| [windows-full-suite.txt](windows-full-suite.txt) | Full local regression after HTTP, deterministic test and atomic readiness fixes |

Final result: **4,601 passed, 20 skipped, 214 subtests passed in 197.64s**.
Hosted Windows Python 3.11/3.14 each passed 4,621 tests; Ubuntu Python 3.11/3.14
each passed 4,619 with 2 skips. All four jobs passed 214 subtests.

Commands run from `server` using `.venv/Scripts/python.exe`:

```powershell
.\.venv\Scripts\python.exe -B .\try_v2_exchange_rehearsal.py
.\.venv\Scripts\python.exe -B .\try_v2_exchange_rehearsal.py --self-test --journal-dir '<new private off-Git directory>'
.\.venv\Scripts\python.exe -B .\try_v2_exchange_rehearsal.py --audit '<same directory>'
.\.venv\Scripts\python.exe -B .\try_v2_exchange_rehearsal.py --self-test --journal-dir '<same directory>'
```

The final command refuses. The retained journal remains quarantined after its
peer-reported outcome. Hash equality checks byte preservation; it does not
attest native Studio state. Historical native connection evidence and manual
acceptance remain separate from these Windows synthetic results.
