# RobloxAI real-connection test: making a car racing game, A–Z

Written for the released **v0.1.0** workflow on **20 November 2026**.
This is a ready-to-run guide; creating this document does **not** record a new
successful live test. Fill in the results at the end after running it.

Follow A–V for the real Studio edit/test connection. W covers ordinary chat and
a full-game planning prompt. X–Z cover troubleshooting, results and cleanup.
Commands use Windows PowerShell and this PC's paths; replace `C:\Users\Admin`
and the checkout path if running on another computer.

## A — Know what you are testing

The practical first milestone for **making a car racing game** is a working lap
and checkpoint rules module. You will create one unfinished `RaceRules`
ModuleScript, connect the real installed Studio plugins to the Python host,
send a request to the local model, review its proposed change, and run seven
registered tests in real Roblox Studio.

The connection is:

```text
Studio Workflow panel → local Python workflow host → local Ollama model
                                  ↓
                  paired, armed Local Editor → RaceRules source
                                  ↓
                  owned Studio test session → seven case results
```

| Component | Address/port | Purpose |
| --- | --- | --- |
| Ollama | `http://127.0.0.1:11434` | Actual local model requests |
| Local Editor read connection | `127.0.0.1:8765` | Scoped Studio observations |
| Local Editor edit connection | `127.0.0.1:8767` | Reviewed source changes |
| Workflow panel connection | `127.0.0.1:8769` | Requests, progress, reviews and Stop |

This release develops **one selected existing ModuleScript** through the
Workflow panel. A passing run proves this racing logic and the connection used
to edit/test it. Cars, track geometry, vehicle physics, UI, multiplayer and
player/visual gameplay testing are later game-development milestones. The
full-game prompt in W asks for a plan for those milestones.

## B — Prepare the required applications

Have these available:

- This RobloxAI checkout, including `server`, `scripts`, `config` and
  `studio_plugin`.
- A working Python 3.11+ environment; the existing `server\.venv` is suitable.
- Ollama with the configured `ministral-3:14b` model available locally.
- Roblox Studio, with permission to load local plugins and to communicate with
  the localhost host when Studio requests the plugin's network permission.
- A new local test place you can edit. Use the disposable place below.

Keep the approval setting enabled for this walkthrough. It uses the accepted
local-PC/local-Studio trust model described in
[the release trust decision](STEP18/RELEASE_TRUST_DECISION.md).

## C — Open PowerShell in the project

Open one PowerShell window for setup and the foreground workflow host. Keep
this window open: later commands reuse these variables.

```powershell
$ErrorActionPreference = 'Stop'
$RobloxAiRepo = 'C:\Users\Admin\Documents\ChatGPT\ROBLOX AI'
Set-Location -LiteralPath $RobloxAiRepo
$RobloxAiPython = Join-Path $RobloxAiRepo 'server\.venv\Scripts\python.exe'
```

Run code blocks labelled `powershell` in PowerShell. Paste the Luau block in J
into Studio's script editor. Paste the prompt in Q into the **Workflow panel**.
Paste the chat commands/prompts in W into the **RobloxAI chat console**.

## D — Create a separate folder for this run

The host requires an existing absolute data folder outside every Git checkout.
Use a new folder for this disposable experiment:

```powershell
$RobloxAiData = Join-Path 'C:\Users\Admin\AppData\Local\RobloxAI' ('CarRaceConnectionTest-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $RobloxAiData -ErrorAction Stop | Out-Null
Write-Output $RobloxAiData
```

Keep that printed path. It holds the local place, operator test file, backups,
workflow history and native test records. Use an ordinary local directory;
symlink/junction paths and directories inside Git are refused by the host.

## E — Check the Python environment

If the checkout's environment already exists, run:

```powershell
if (-not (Test-Path -LiteralPath $RobloxAiPython -PathType Leaf)) {
    throw 'Create the environment with the setup command below, then repeat this check.'
}
& $RobloxAiPython --version
.\scripts\start.ps1 -Check
if ($LASTEXITCODE -ne 0) { throw 'Resolve the environment/configuration error before continuing.' }
```

Only if setup is needed, this PC's recorded base Python is:

```powershell
.\scripts\setup.ps1 -PythonExe 'C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe'
```

If that executable is absent, substitute the absolute path of your installed
Python 3.11+ executable. Then repeat the check. Setup installs the checkout's
dependencies; it does not install Studio plugins or start the connection.

## F — Confirm the real local model is ready

In PowerShell:

```powershell
ollama --version
ollama list
```

Confirm `ministral-3:14b` appears. If it is missing, fetch the configured model:

```powershell
ollama pull ministral-3:14b
```

If Ollama is not already running, open a **second PowerShell window** and run:

```powershell
ollama serve
```

Keep an existing Ollama service running if it already owns port 11434. Return
to the first PowerShell window for the remaining setup. No API key is needed
for the configured local Ollama provider.

## G — Confirm the profile and approvals

Review [settings.toml](../config/settings.toml) and
[models.toml](../config/models.toml). The relevant existing settings are:

```toml
# config/settings.toml — confirm these existing sections/keys
[llm]
provider = "ollama"
active_profile = "step20-validation"
timeout_seconds = 300
base_url = "http://127.0.0.1:11434"

[assistant]
default_mode = "auto"
require_approval = true
max_actions_per_response = 10
```

```toml
# config/models.toml — confirm this existing profile
[profiles.step20-validation]
provider = "ollama"
model = "ministral-3:14b"
num_ctx = 8192
num_predict = 1200
```

Edit existing keys only if necessary; do not append duplicate TOML sections.
The workflow requests bounded JSON drafts and applies its own per-job/model
limits. It may stop for a review, failure or exhausted budget. Those states
are not a successful completion.

## H — Check/install the two packaged Studio plugins

The ready packages are in [studio_plugin](../studio_plugin). For v0.1.0:

| Package | SHA-256 |
| --- | --- |
| `RobloxAI_Trusted_Local_Editor.rbxmx` | `9ecebc2a087b462623a8587c527e66a0f747362c90ea2bafe9b9abb863a4ab8d` |
| `RobloxAI_Workflow_Panel.rbxmx` | `e932cc7d284a94f4c1134c65344777bf2f98c339e2f8291ded6f94f47d9b4019` |

Use this to verify the packages and install any missing/different copies into
this PC's actual Roblox plugin directory. Different existing copies are backed
up in your private run folder, outside the directory Studio loads:

```powershell
$RobloxAiPluginDir = 'C:\Users\Admin\AppData\Local\Roblox\Plugins'
$RobloxAiPluginBackups = Join-Path $RobloxAiData 'plugin-backups'
$RobloxAiPackages = @(
    @{ Name = 'RobloxAI_Trusted_Local_Editor.rbxmx'; Sha256 = '9ecebc2a087b462623a8587c527e66a0f747362c90ea2bafe9b9abb863a4ab8d' }
    @{ Name = 'RobloxAI_Workflow_Panel.rbxmx'; Sha256 = 'e932cc7d284a94f4c1134c65344777bf2f98c339e2f8291ded6f94f47d9b4019' }
)
New-Item -ItemType Directory -Path $RobloxAiPluginDir -Force | Out-Null
foreach ($RobloxAiPackage in $RobloxAiPackages) {
    $RobloxAiPackageSource = Join-Path (Join-Path $RobloxAiRepo 'studio_plugin') $RobloxAiPackage.Name
    $RobloxAiSourceHash = (Get-FileHash -LiteralPath $RobloxAiPackageSource -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($RobloxAiSourceHash -ne $RobloxAiPackage.Sha256) {
        throw ('Unexpected release package hash: ' + $RobloxAiPackage.Name)
    }
    $RobloxAiInstalledPackage = Join-Path $RobloxAiPluginDir $RobloxAiPackage.Name
    if (Test-Path -LiteralPath $RobloxAiInstalledPackage -PathType Leaf) {
        $RobloxAiInstalledHash = (Get-FileHash -LiteralPath $RobloxAiInstalledPackage -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($RobloxAiInstalledHash -eq $RobloxAiSourceHash) { continue }
        New-Item -ItemType Directory -Path $RobloxAiPluginBackups -Force | Out-Null
        Copy-Item -LiteralPath $RobloxAiInstalledPackage -Destination (Join-Path $RobloxAiPluginBackups $RobloxAiPackage.Name)
    }
    Copy-Item -LiteralPath $RobloxAiPackageSource -Destination $RobloxAiInstalledPackage -Force
    if ((Get-FileHash -LiteralPath $RobloxAiInstalledPackage -Algorithm SHA256).Hash.ToLowerInvariant() -ne $RobloxAiSourceHash) {
        throw ('Installed package verification failed: ' + $RobloxAiPackage.Name)
    }
}
```

After installing/replacing a package, save your other work and open a fresh
Studio session so it loads the installed version. Keep only one loaded copy
of each of these plugins; a renamed duplicate in the Plugins folder may load
as another plugin. Do not put backup `.rbxmx` files there.

The older read-only **Bridge** is separate and is optional in W. It is not
needed for the main edit/test walkthrough.

## I — Create the disposable local place

In Roblox Studio:

1. Create a new Baseplate/local place. Keep Studio in **Edit** mode.
2. Save it **to a local file**, using the XML place format and filename
   `CarRaceConnectionTest.rbxlx`. You can save it in the folder printed in D.
3. Keep this place open for pairing. Its `PlaceId` and `GameId` must both be 0.
4. In View → Command Bar, run this read-only check if you need the exact claims:

```lua
print(game.Name, game.PlaceId, game.GameId)
```

Use the exact printed `game.Name` in the host variable below. A saved local
place may report its filename including `.rbxlx`; check rather than guessing.
If either ID is nonzero, create a fresh unpublished local test place.

Back in the first PowerShell window, set the exact name:

```powershell
$RobloxAiPlaceName = 'CarRaceConnectionTest.rbxlx'
```

If Studio printed a different name, replace the string above with that value.
The logical project label will remain `CarRaceConnectionTest`.

## J — Create the existing module the AI may edit

In Explorer, insert a **ModuleScript** directly under **ServerStorage**. Name
it **RaceRules**. Replace its source with this unfinished starter:

```lua
-- Car racing MVP: RaceRules, pure lap/checkpoint logic.
-- Public API: advance(completedLaps, nextCheckpoint, hitCheckpoint)
-- Return exactly: newCompletedLaps, newNextCheckpoint, finished.
-- A race has 3 laps. Each lap requires checkpoints 1, 2, 3, 4 in order.
-- Valid input state: completedLaps is an integer 0..3;
-- nextCheckpoint is an integer 1..4 (the finished state is 3, 1).
-- Before finishing, an incorrect/out-of-order/duplicate hit, or a hit
-- outside 1..4, leaves the state unchanged and returns finished=false.
-- A correct hit at 1..3 advances nextCheckpoint by one.
-- A correct hit at 4 completes one lap and resets nextCheckpoint to 1.
-- The final correct checkpoint of lap 3 returns 3, 1, true.
-- Once finished, later hits keep returning 3, 1, true.
-- No instance creation, network calls or changes to other scripts are needed.
local RaceRules = {}

function RaceRules.advance(completedLaps, nextCheckpoint, hitCheckpoint)
    -- Deliberately unfinished. RobloxAI will implement the contract above.
    return completedLaps, nextCheckpoint, completedLaps >= 3
end

return RaceRules
```

Save the local place. Confirm the exact Explorer path is
**`ServerStorage/RaceRules`** and that there is only one child with that name.
The starter intentionally fails some cases. It gives the AI real work to do.

## K — Register the seven operator-owned racing tests

Run this complete PowerShell block in the first window. It creates a **BOM-free
UTF-8** JSON file; this matters on Windows PowerShell 5.1.

```powershell
$RobloxAiTestFile = Join-Path $RobloxAiData 'car-race-module-tests.json'
$RobloxAiSuiteJson = @'
{
  "schema": "robloxai-operator-module-tests-v1",
  "suites": [
    {
      "id": "CarRaceRules",
      "cases": [
        {
          "id": "OrderedCheckpoint",
          "body": "local laps, nextCheckpoint, finished = module.advance(0, 1, 1)\ncheck(laps == 0 and nextCheckpoint == 2 and finished == false)"
        },
        {
          "id": "WrongCheckpoint",
          "body": "local laps, nextCheckpoint, finished = module.advance(0, 1, 3)\ncheck(laps == 0 and nextCheckpoint == 1 and finished == false)"
        },
        {
          "id": "DuplicateCheckpoint",
          "body": "local laps, nextCheckpoint, finished = module.advance(0, 2, 1)\ncheck(laps == 0 and nextCheckpoint == 2 and finished == false)"
        },
        {
          "id": "LapBoundary",
          "body": "local laps, nextCheckpoint, finished = module.advance(0, 4, 4)\ncheck(laps == 1 and nextCheckpoint == 1 and finished == false)"
        },
        {
          "id": "FullRace",
          "body": "local laps, nextCheckpoint, finished = 0, 1, false\nfor lap = 1, 3 do\n    for checkpoint = 1, 4 do\n        laps, nextCheckpoint, finished = module.advance(laps, nextCheckpoint, checkpoint)\n        local expectedLaps = checkpoint == 4 and lap or lap - 1\n        local expectedNext = checkpoint == 4 and 1 or checkpoint + 1\n        check(laps == expectedLaps and nextCheckpoint == expectedNext and finished == (lap == 3 and checkpoint == 4))\n    end\nend"
        },
        {
          "id": "FinishedFrozen",
          "body": "local laps, nextCheckpoint, finished = module.advance(3, 1, 2)\ncheck(laps == 3 and nextCheckpoint == 1 and finished == true)\nlaps, nextCheckpoint, finished = module.advance(3, 1, 1)\ncheck(laps == 3 and nextCheckpoint == 1 and finished == true)"
        },
        {
          "id": "OutOfRange",
          "body": "local laps, nextCheckpoint, finished = module.advance(1, 2, 0)\ncheck(laps == 1 and nextCheckpoint == 2 and finished == false)\nlaps, nextCheckpoint, finished = module.advance(1, 2, 5)\ncheck(laps == 1 and nextCheckpoint == 2 and finished == false)"
        }
      ]
    }
  ]
}
'@
[System.IO.File]::WriteAllText($RobloxAiTestFile, $RobloxAiSuiteJson, [System.Text.UTF8Encoding]::new($false))
Get-Item -LiteralPath $RobloxAiTestFile | Select-Object FullName, Length
```

These test bodies receive `module` and `check(condition)` from the trusted
runner. The operator registers the cases before the job; the model does not
choose or rewrite the test registry through its reply.

## L — Pin the actual running Studio executable

With your fresh test place open, run:

```powershell
$RobloxAiStudioPaths = @(
    Get-Process -Name RobloxStudioBeta -ErrorAction Stop |
        ForEach-Object { $_.Path } |
        Where-Object { $_ } |
        Sort-Object -Unique
)
if ($RobloxAiStudioPaths.Count -ne 1) {
    throw 'Choose the executable of the Studio version running the disposable place; do not guess from an old version folder.'
}
$RobloxAiStudioExe = $RobloxAiStudioPaths[0]
$RobloxAiStudioHash = (Get-FileHash -LiteralPath $RobloxAiStudioExe -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Output $RobloxAiStudioExe
Write-Output $RobloxAiStudioHash
```

If multiple versions are running, inspect the processes and explicitly set
`$RobloxAiStudioExe` to the full path of the version hosting your test place;
then compute its hash with the last three lines. Studio updates can change
both path and hash, so discover them for this run.

## M — Start the foreground workflow host

First check that an older owned workflow/chat Bridge host is not still using
the ports:

```powershell
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in 8765, 8767, 8769 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

No rows means these ports are free. If an old RobloxAI host owns one, stop it
through its own console before proceeding. Port 8765 is also used by the
optional chat Bridge, so those two hosts run at separate times.

Start the real host with this complete argument array:

```powershell
$RobloxAiWorkflowArgs = @(
    '-B'
    (Join-Path $RobloxAiRepo 'server\try_module_workflow.py')
    '--run'
    '--panel'
    '--data-dir'
    $RobloxAiData
    '--project'
    'CarRaceConnectionTest'
    '--target'
    'ServerStorage/RaceRules'
    '--place-name'
    $RobloxAiPlaceName
    '--allow-unpublished'
    '--studio-exe'
    $RobloxAiStudioExe
    '--studio-sha256'
    $RobloxAiStudioHash
    '--suite-file'
    $RobloxAiTestFile
    '--suite-id'
    'CarRaceRules'
    '--read-port'
    '8765'
    '--editor-port'
    '8767'
    '--panel-port'
    '8769'
)
& $RobloxAiPython @RobloxAiWorkflowArgs
```

The console should print read/editor ports, a **Local Editor temporary pairing
code**, panel port, a separate **Workflow Panel temporary pairing code**, and
`panel host>`. Leave it there. **Pressing Enter at that prompt stops the host.**
Keep the temporary codes in your local session. Every new host has new codes.
The `--run` flag enables the real workflow; omitting it only prints a disabled
message. Panel requests are sent in Studio, so do not add `--request` or
`--resume` to this panel command.

## N — Pair the Local Editor

In your disposable Studio place, open **Plugins → Local Editor**:

1. Set **Read port** to `8765`.
2. Set **Editor port** to `8767`.
3. Paste the host's **Local Editor temporary pairing code** into its code
   field. It is a combined `read-token|editor-token` string: copy the whole
   value, including the separator.
4. Click **Connect**. Grant the local plugin's HTTP permission if Studio asks.

A paired connection initially has edits **disarmed**. Check the widget's
displayed place/scope before arming it.

## O — Review and arm the exact scope

Verify the Local Editor shows the expected scope:

- Project: `CarRaceConnectionTest`.
- Place name: the exact value from I.
- Place/universe IDs: `0` / `0`.
- Allowed target: `ServerStorage/RaceRules`, class `ModuleScript`.

Click **Arm selected scope**. The button should become **Disarm selected
scope**, with the armed status visible. Merely selecting an object in Explorer
does not change the host's allowed target. If the displayed scope is wrong,
disconnect and correct the host arguments before continuing.

## P — Pair the separate Workflow panel

Open **Plugins → Workflow**. Its window is **RobloxAI · Module workspace**.

1. Enter panel port **`8769`**.
2. Paste the separate **Workflow Panel temporary pairing code** from M.
3. Click **Connect workflow panel**.
4. Confirm the panel shows `CarRaceConnectionTest`,
   `ServerStorage/RaceRules` and **Tests: `CarRaceRules`**.

The Workflow code and Local Editor code are different. A connected Workflow
panel still needs the Local Editor to be paired and armed.

## Q — Copy this ready-to-send car-racing development prompt

Paste this **single message** into the Workflow panel's request field. It fits
the field's 400-character limit:

```text
Build the lap/checkpoint rules for a car racing game in RaceRules. Keep advance(completedLaps,nextCheckpoint,hitCheckpoint). Follow the contract comments: 3 laps, 4 ordered checkpoints, ignore incorrect hits, freeze after finishing, and return the three values. Preserve the API.
```

The detailed API contract is already in the source from J. The registered
`CarRaceRules` suite from K supplies the executable acceptance cases.

## R — Send the message through the real connection

Click **Develop and test** once. Keep the host and Ollama running, and keep
your disposable place in Edit mode.

Watch the panel's plan, progress and usage. The workflow inspects the existing
module and asks the configured local model for the proposed source. Its fixed
stages are inspect, propose/implement, test and repair, then verify. Model usage
and the current proposal provide evidence that a job has actually started;
pairing by itself does not exercise generation or editing.

Wait for the **current decision** UI when a review is required. Do not paste
terminal approval phrases, `/plan` commands or a long full-game specification
into the Workflow request field.

## S — Review the plan, source and test decisions

For each current review:

1. Read its subject and exact scope. Use **Show original and proposed source**
   and the diff to inspect the full proposed module before approving a write.
2. Confirm the proposal implements the contract without touching other targets
   or adding unrelated operations.
3. For a test review, confirm it refers to the registered `CarRaceRules` suite
   and current module source.
4. Click **Approve current decision** to continue, or **Reject current
   decision** to refuse that proposal. Review each new repair proposal too.

If a necessary question is displayed, type a plain-language answer into
**Answer a necessary question here**, then submit that current decision. This
panel accepts plain text for the answer; the console-only JSON answer syntax
does not apply here.

The review body scrolls; the **Stop job** control stays available above it.
Reviews expire after 120 seconds. If a review expires or the connection changes,
use the displayed stopped/expired state and a fresh current review/job as
appropriate; an old decision or code does not authorize later work.

## T — Check the actual edit and seven native results

An approved write should show a source edit verified by fresh readback. That
source status is separate from test results. The native tester copies the
module into an owned fresh offline XML test place and starts the pinned Studio
executable to run the registered server cases. It does not require pressing
Play in your original test place.

Require a current **passed** result for all seven IDs:

| Case | Checks |
| --- | --- |
| `OrderedCheckpoint` | Correct checkpoint advances the expected checkpoint |
| `WrongCheckpoint` | Out-of-order hit leaves state unchanged |
| `DuplicateCheckpoint` | Repeated prior hit leaves state unchanged |
| `LapBoundary` | Checkpoint 4 completes a lap and resets the checkpoint |
| `FullRace` | All 12 hits progress correctly; finish occurs only at the end |
| `FinishedFrozen` | Finished race stays finished for subsequent hits |
| `OutOfRange` | Hits 0 and 5 leave an unfinished race unchanged |

Require the final **Job completed · workflow_verified** state, current source
verification, current case results and successful test cleanup. Open
`ServerStorage/RaceRules` yourself and confirm the implementation replaced the
placeholder. Save the local test place if you want to keep it.

If tests fail, the bounded workflow may propose a repair and another registered
test run, with fresh reviews as required. If the first draft passes, record
that repair was **not exercised**. A model message saying “done”, a connection
badge, a previous job's pass badge or a source-only success does not establish
this end-to-end result.

## U — Capture evidence of this run

Before disconnecting, record:

- Date/time, checkout revision (`git rev-parse HEAD`), model/profile and the
  Studio executable hash from L.
- Project, place claims, target, registered suite and submitted Q prompt.
- Current final outcome, seven case results, displayed usage and whether a
  failed-case repair actually happened.
- The final module source and any error/recovery state, in your private run
  folder. Take screenshots with temporary pairing codes hidden.
- The private folder path from D, so the durable `jobs`, `editor` and `tests`
  records can be inspected later.

The panel does not display a copyable job UUID. Preserve its private history
rather than guessing an ID. If a job ID is already known from a separate
console run, the supported history command is
`try_module_workflow.py --data-dir ABSOLUTE_RUN_FOLDER --show-job JOB_UUID`;
it does not start a workflow. This walkthrough does not require that command.

Use Y for a sanitized result in `docs/evidence/<run-date>/`. Keep temporary
codes, private source dumps, backups and raw private databases outside Git.

## V — Test Stop on a second job, then free the ports

After recording the completed first job:

1. Send the same Q prompt again as a **second** job.
2. Wait for a current plan/write/test review, and click **Stop job before
   approving that pending decision**. The exact review can differ if the
   source already satisfies the task.
3. Confirm the second job becomes cancelled/stopped. Its old completion/test
   badges should not appear as proof for this second job. Record this result
   separately from the first job's success.
4. Disconnect the Workflow panel and disarm/disconnect the Local Editor.
5. Return to the foreground PowerShell host at `panel host>` and press Enter
   once to close it. Wait for the PowerShell prompt to return.

Stopping at a pending review makes this check predictable. Under the accepted
local-Studio trust model, an already-authorized callback can finish after
disconnect; disconnect is not an atomic revocation guarantee.

## W — Send ordinary messages and the full car-racing-game prompt

The Workflow panel is the module-development/review UI. Use the persistent
**chat console** for ordinary messages and the larger game plan.

After V has closed the workflow host, start chat in a separate history folder:

```powershell
$RobloxAiChatData = Join-Path $RobloxAiData 'chat'
New-Item -ItemType Directory -Path $RobloxAiChatData -Force | Out-Null
.\scripts\start.ps1 -DataDir $RobloxAiChatData
```

At the RobloxAI chat prompt, send this command first:

```text
/project CarRaceConnectionTest
```

Then paste this ready prompt as **one line / one message**:

```text
Help me make a Roblox car racing game for four players. Plan a lobby and countdown, driveable cars, four ordered checkpoints, three laps, lap and race timing, finish ranking, respawn, and keyboard/mobile controls. The first milestone is ServerStorage/RaceRules.advance(completedLaps,nextCheckpoint,hitCheckpoint), returning completed laps, next checkpoint and finished. If current Studio source is connected, inspect the retrieved RaceRules reference before describing its implementation; otherwise ask me to provide it and treat its status as unverified. Start with a phased MVP plan, list the Studio objects and scripts for each phase, and give acceptance checks. Distinguish implemented/tested work from proposed or manual scene work. Keep v0.1.0's selected-module and registered-server-test limits. Do not claim that the track, cars or full game have already been created.
```

Useful follow-up messages, sent one at a time:

```text
Explain how a future server RaceService should call RaceRules when a car reaches a checkpoint, and how it should validate the driver and ordered checkpoint before updating that player's race state. Give a proposed integration design and manual Studio steps.
```

```text
/plan Plan the next car-racing MVP milestone: one server-owned race state per player and validated checkpoint integration with RaceRules. Include required Studio objects, dependencies and acceptance checks. Keep scene creation and unregistered runtime work as proposed operator tasks.
```

`/plan` creates a structured proposal. It does not itself build the scene or
dispatch arbitrary script edits.

### Optional: attach live read-only Studio context to chat

Use this only if the separate **RobloxAI Bridge** plugin is already installed.
The two `.rbxmx` packages in H do not provide that chat Bridge UI. See
[the read-only retrieval setup](STEP23/PROJECT_RETRIEVAL.md#read-only-studio-connection)
for the separate Bridge connection.

After selecting the project in chat, send:

```text
/studio start
```

Use the **new** port/token printed by the chat console in the Bridge widget,
then connect it in the same disposable place. The Workflow host must already
be stopped because this read-only host also uses port 8765. Next send each
line as a separate command:

```text
/studio hierarchy Workspace 1
/studio script ServerStorage/RaceRules
/studio status
/retrieve race
```

Confirm fresh retrieved references are available. Then send the full prompt
above. Chat retrieval is bounded and read-only; its answer should identify the
supplied current references rather than invent a game inspection. Without the
Bridge, chat still works, but has no automatic live view of this place.

When finished with chat:

```text
/studio stop
/exit
```

If you never started the Bridge, `/exit` alone is sufficient.

## X — Troubleshoot the connection and messaging

| Symptom | Check/action |
| --- | --- |
| Python executable missing | Complete E with a real Python 3.11+ path; repeat the configuration check. |
| Model connection refused or unavailable model | Confirm Ollama is running at the configured loopback URL and `ollama list` includes `ministral-3:14b`. |
| Host says workflow is disabled | Use the M command including `--run --panel`. |
| Port bind error | Stop your previous workflow or `/studio` host through its own console; repeat the port check in M. |
| Private-directory refusal | Use the new ordinary absolute folder from D, outside Git and without junction/symlink ancestors. |
| Suite JSON parse error | Re-run the complete K block. Its BOM-free writer avoids PowerShell 5.1's UTF-8 BOM issue. |
| Plugin buttons missing or old UI | Check the package hashes, duplicate local plugin copies and whether the current Studio session loaded the newly installed packages. |
| Local Editor will not pair | Check 8765/8767, the whole current combined code, Studio's plugin HTTP permission and the correct local host session. |
| Wrong place/identity/target | Compare `game.Name`, `PlaceId`, `GameId`, Edit mode and the exact existing ModuleScript path against I/J/M. Recreate the host with corrected claims. |
| Panel cannot connect | Arm the paired Local Editor, then use 8769 and the separate current Workflow code. |
| Develop and test does nothing | Confirm the panel is connected, no job is active, a new job is allowed, and the request is 1–400 characters. Use Q exactly. |
| Job waits without changing source | Read the current decision/question; review and submit it. Check whether the review expired. |
| Source changed but tests are not passed | Source verification and native case verification are separate. Review the current test decision and inspect the actual native outcome. |
| Native launch/hash failure | Recompute the executable path/hash from the Studio version actually running. Preserve the failed run's history. |
| Test failure/repair/budget exhaustion | Record the actual outcome and proposed diagnostics. A bounded failed/stopped job is not a completed game or a passing test. |
| Unknown outcome, pending intent or incomplete cleanup | Stop further jobs and preserve the same journal/backups for diagnosis; resolve the existing state before retrying edits. |
| A long game prompt does not fit | Use Q in Workflow. Use W's one-line full-game prompt in the chat console. |
| Chat cannot see RaceRules | Stop the Workflow host, connect the optional read-only Bridge, explicitly select the script target and check `/studio status` and `/retrieve race`. |

## Y — Record your actual result in docs

After the run, copy this template into
`docs/evidence/YYYY-MM-DD/car-race-connection-test.md`, using the actual run
date. Fill it with observed results. This guide's creation leaves every live
result **not run**.

```markdown
# Car-racing real-connection test

- Run date/time and timezone:
- Operator:
- Checkout revision:
- RobloxAI version:
- Model/profile:
- Studio executable SHA-256:
- Local test place name / PlaceId / GameId:
- Target: ServerStorage/RaceRules (ModuleScript)
- Suite: CarRaceRules
- Private run data location: retained locally; do not upload raw history
- Prompt: Q in docs/REAL_CONNECTION_CAR_RACE_TEST.md

| Observation | Actual result |
| --- | --- |
| Local Editor paired and exact scope armed | Not run |
| Workflow panel paired | Not run |
| Real local model request/draft | Not run |
| Current source proposal reviewed | Not run |
| Source edit verified and independently read back | Not run |
| OrderedCheckpoint | Not run |
| WrongCheckpoint | Not run |
| DuplicateCheckpoint | Not run |
| LapBoundary | Not run |
| FullRace | Not run |
| FinishedFrozen | Not run |
| OutOfRange | Not run |
| Native test cleanup | Not run |
| Final workflow outcome/reason | Not run |
| Failed-case repair | Not run / not exercised / observed (describe) |
| Second-job Stop before approval | Not run |
| Chat prompt/response | Not run |
| Optional live chat retrieval | Not run / not installed / observed (describe) |
| Owned workflow/Bridge listeners closed | Not run |

## Evidence

- Sanitized screenshots or receipts:
- Displayed model/action usage:
- Summary of final RaceRules implementation:
- Failures, repair attempts and unresolved questions:

## Scope of the result

This result covers the selected racing rules module and the observed local
connection/test path. Track construction, cars/physics, multiplayer integration,
player/visual QA and publication are separate game-development work.
```

## Z — Finish cleanly and choose the next milestone

Confirm the workflow host has returned to PowerShell and any chat `/studio`
listener was stopped. You can repeat the port check in M. Save the disposable
local place if retaining the edited module. Keep your private workflow history,
backups and recovery files; do not delete them to make a blocked/unknown run
appear fresh. Leave an Ollama service or other Studio windows you were already
using available for your other work.

A passing result makes `RaceRules` the first tested component of the car racing
game. Use the plan from W to choose the next small implementation milestone,
register suitable tests, and review its exact scope before editing it.

Source references: [workflow launcher](../server/try_module_workflow.py),
[Local Editor](../studio_plugin/RobloxAI_Trusted_Local_Editor.lua),
[Workflow panel](../studio_plugin/RobloxAI_Workflow_Panel.lua),
[native test runner](../server/app/services/native_studio_tests.py),
[chat launcher](../scripts/start.ps1),
[release acceptance](STEP28/RELEASE_ACCEPTANCE.md).
