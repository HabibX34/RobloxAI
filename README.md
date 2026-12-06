# RobloxAI

RobloxAI is a local AI development assistant for Roblox projects. This checkout
supports persistent chat, bounded context, structured planning, authenticated
Studio inspection and an opt-in selected-ModuleScript edit, test and repair
workflow. **All 28 roadmap steps are complete for the accepted v0.1.0 scope.**
[Download v0.1.0](https://github.com/HabibX34/RobloxAI/releases/tag/v0.1.0),
read the [release acceptance](docs/STEP28/RELEASE_ACCEPTANCE.md), and follow the
[reproducible setup/demo](docs/STEP28/RELEASE_CANDIDATE.md). The repository and
release assets are publicly available on GitHub.

See [security and private reporting](SECURITY.md),
[contribution guidelines](CONTRIBUTING.md), and the [changelog](CHANGELOG.md).
No software license has been selected; public availability does not establish
a license grant for reuse or redistribution.

Start with the [current status](docs/IMPLEMENTATION_STATUS.md) and
[development log](docs/DEVELOPMENT_LOG.md). The [documentation index](docs/README.md)
also contains the numbered issue archive and historical acceptance evidence.

## Windows setup

Use Python 3.11 or newer and run these commands from the repository root.
Select the actual Python executable explicitly; launcher registration and MSYS
installations can select a different environment.

```powershell
.\scripts\setup.ps1 -PythonExe 'C:\Path\To\Python\python.exe'
.\scripts\start.ps1 -Check
.\scripts\test.ps1
```

Setup creates `server/.venv`, installs pinned runtime/test dependencies, runs
`pip check` and checks configuration. `-RuntimeOnly` installs runtime dependencies
without pytest. Checks and automated tests need no running Ollama model or
Studio session. Synthetic HTTP tests use loopback sockets and temporary journals.

## Chat and planning

For model requests, install and run Ollama. Use `ollama list` to check that the
model selected by `llm.active_profile` in `config/settings.toml` exists locally.
Model names and output/context limits are defined in `config/models.toml`.

```powershell
.\scripts\start.ps1
```

Use `/help`, `/context`, `/plan <request>` and `/exit`. Plans are proposals;
this chat entrypoint does not dispatch Studio changes. Ctrl+C also closes the
foreground chat and its provider session.

Use `/summary regenerate` to summarize older messages with the configured
local summary model; `/summary` reports source coverage and status. Recent
turns remain verbatim and original history is preserved. Use `/messages [ID]`
to inspect stable message IDs and `/delete-message ID` to preview and explicitly
confirm one permanent deletion. Deletion invalidates derived summaries.
See [summaries](docs/STEP21/CONVERSATION_SUMMARIES.md) and
[message deletion](docs/STEP22/MESSAGE_DELETION.md) for project scope,
configuration and recovery behavior.

New history defaults to `%LOCALAPPDATA%\RobloxAI\chat\robloxai.db` on Windows.
Set `ROBLOXAI_DATA_DIR` or choose an absolute directory explicitly:

```powershell
.\scripts\start.ps1 -DataDir 'C:\PrivateData\RobloxAI\chat'
```

The launcher refuses data directories inside Git checkouts. It does not move
or replace existing databases. The older `server/test_chat_service.py` developer
entrypoint retains its historical `server/data/robloxai.db` default; use the
new launcher for private user storage.

## Other platforms and direct commands

The checkout is the current runtime layout; there is no supported wheel
distribution. Configuration and reviewed source inventories remain relative
to that layout.

```sh
cd server
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python robloxai.py --check
.venv/bin/python -m pytest -q
.venv/bin/python robloxai.py
```

Linux history defaults to `$XDG_DATA_HOME/robloxai/chat/robloxai.db`, or
`~/.local/share/robloxai/chat/robloxai.db` when that variable is absent.

## Studio development

Follow each diagnostic's documented setup and acceptance boundaries:

- [Read-only inspection and durable restart](docs/STEP19/STEP19_INSPECTION_RUN.md)
- [Connection-only v2 evidence](docs/STEP18/18.5/V2_CONNECTION_EVIDENCE.md)
- [Durable offer/result rehearsal](docs/STEP18/18.5/V2_EXCHANGE_REHEARSAL.md)
- [Steps 18–20 integration plan](docs/STEPS18_20_COMPLETION_PLAN.md)

Standalone lab plugins and their permissions are separate from the chat CLI.
The CLI now supports explicit read-only source retrieval: use `/knowledge`
to register local references, `/studio start` to pair the installed Bridge,
`/studio hierarchy` or `/studio script` to select read targets, and `/retrieve`
to inspect actual source pointers. See the
[project retrieval guide](docs/STEP23/PROJECT_RETRIEVAL.md).
The [trusted local editor](docs/STEP18/TRUSTED_LOCAL_EDITOR.md),
[module workflow](docs/STEP19/MODULE_WORKFLOW.md),
[Studio panel](docs/STEP25/WORKFLOW_PANEL.md) and
[audit/privacy tools](docs/STEP26/AUDIT_AND_PRIVACY.md) use separate explicit
launchers and scopes. They do not expose arbitrary tools, bulk scene edits or
production save/publish. `server/app/main.py` and the API route scaffolds do not
serve a generic `/api/chat` or port-8000 documentation page.

The GitHub workflow runs synthetic regression on Windows/Ubuntu with Python
3.11/3.14. Native Studio acceptance is a separate evidence gate.
