# Contributing

Discuss substantial changes in an issue before implementing them. For security
reports, follow [SECURITY.md](SECURITY.md) and keep sensitive details private.

## License status

The owner has not selected a software license. No contribution license or
copyright assignment is established by this document. Resolve licensing with the
owner before submitting code intended for reuse or redistribution.

## Set up and verify a checkout

Use Python 3.11 or newer. Keep the repository layout intact: configuration,
reviewed source inventories and Studio packages are loaded from this checkout.
Use the pinned dependency files without silently upgrading them.

On Windows, from the repository root:

```powershell
.\scripts\setup.ps1 -PythonExe 'C:\Path\To\Python\python.exe'
.\scripts\start.ps1 -Check
.\scripts\test.ps1
```

On Linux, from the repository root:

```sh
cd server
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python robloxai.py --check
.venv/bin/python -m pytest -q -ra
```

The synthetic suite does not require Ollama or Roblox Studio. Native Studio
acceptance is Windows-only and must be recorded separately. The C++ tree and
unfinished API scaffolds are not the supported Python installation workflow.

## Changes and review

Keep changes focused. Explain the user-visible problem, the resulting behavior,
validation results and platform limitations in your pull request. Preserve
approval gates, exact source/scope checks, backup-first editing, durable budgets,
Stop behavior and uncertain-result quarantine. Do not remove tests or regenerate
reviewed manifests merely to conceal a failure.

Use synthetic fixtures for tests and examples. Keep runtime databases, personal
paths, private game data, local AI sessions and unredacted logs out of commits.
Inspect `git diff --cached` and `git status --ignored` before submitting. Shared
source, configuration, test fixtures and deterministic Studio packages belong in
Git; generated caches and private runtime records do not.

Dated evidence describes its original run. If publishing a sanitized transcript,
label the redaction and preserve the result and provenance; do not present it as
a new execution. Update the changelog for a user-facing change.
