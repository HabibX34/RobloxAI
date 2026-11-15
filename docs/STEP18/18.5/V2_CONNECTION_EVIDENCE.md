# Step 18 connection-only evidence v0.17

## Windows pytest success reported for v0.18 — 12 November 2026

The developer reports completion and all pytest checks passing for v0.18. Exact test totals and elapsed time were not supplied, so this checkpoint records the reported success without assigning counts. The separate rehearsal, closed-journal audit and same-journal restart-refusal outputs have not yet been captured in the conversation. Those source-free results are the remaining validation evidence for this increment. The rehearsal continues to use its synthetic peer and public fixture. Overall Step 18 acceptance remains pending.

## Durable offer/result rehearsal v0.18 prepared — 11 November 2026

Following the validated v0.17 connection evidence and Windows regression, the next bounded increment is prepared as `RobloxAI_Step18_Exchange_Rehearsal_v0.18.zip`. SHA-256 `124bb08710890c3ec230eb06171485785df357b49480b5dfd5b8a14f994693c8`. It contains seven new source/test files and zero replacements.

The operational helpers are isolated under `server/lab_checks`. They exercise an actual loopback HTTP exchange with a synthetic peer and the fixed public proposal fixture. The existing design validator and binding algorithm are reused. The outer rehearsal protocol has separate routes, fresh context/transaction labels, one contiguous sequence counter, private header credentials, bounded input and four concurrent handlers.

The new source-free journal commits offer intent before returning offer bytes and commits receipt/result observations before returning acknowledgements. Context and fingerprint mismatches, sequence replay/gaps, contradictory result digests, timeouts and lost replies terminate the exchange conservatively. Closing retains `unknown` and quarantine. Any prior event blocks a new exchange before a listener starts. The closed-journal audit preserves bytes and refuses active owners, sidecars, unsupported schemas and invalid histories.

The package adds 38 tests, including real HTTP and CLI subprocess tests, commit failures, lost acknowledgements, concurrent requests, redaction and workers killed after offer/receipt/result commits. Linux validation passed with **4,603 passed, 2 skipped and 214 passing subtests in 156.90 seconds**. The focused compatibility subset passed **262 tests and 102 subtests**. Warning-strict unittest passed all **38 new tests**. Package compatibility, conflicting-target refusal and patch reconstruction passed.

The application isolation and pure-offline import guards are retained and passing. All existing v0.17 source/test files and the ten native connection pins retain their accepted bytes. The rehearsal labels for `read_binding` and capability are synthetic. Binding them to current authenticated read evidence and trusted policy/approval records is the next integration step. Native offer delivery and editor callbacks require subsequent implementation and review. The five-scenario connection report remains ready for manual gate review, with overall Step 18 acceptance pending.

Windows v0.18 validation is pending. The new default CLI is disabled. Its explicit self-test pairs its own synthetic peer on an OS-assigned loopback port and creates only the dedicated private rehearsal journal. It requires no Studio pairing or model. A normal run returns four audited events, `peer_reported_outcome: proposed_observed`, `state: unknown` and `quarantined: true`. Reusing the same journal must refuse.

The installation and diagnostic commands are in [V2_EXCHANGE_REHEARSAL.md](V2_EXCHANGE_REHEARSAL.md).

## Windows v0.17 full regression passed — 11 November 2026

The developer reports the full Windows project suite completed with **4,547 passed, 20 skipped and 149 passing subtests in 180.29 seconds**. This follows the targeted v0.17 result of 12 tests and 3 subtests passing. The totals add the expected 12 tests and 3 subtests to the accepted v0.16 Windows baseline.

The five native connection scenarios already have eligible host/operator evidence, including the controlled pending-expiry run and the supplied `Reply arrived after expiry.` widget screenshot. The aggregate has no missing scenarios and is `ready_for_manual_gate_review`. Windows v0.17 regression validation and connection evidence collection are now complete.

The existing report still has `native_gate_accepted: false`. Overall Step 18 acceptance remains pending. The next development scope is a bounded command/result transport foundation with explicit target/source binding, policy and approval integration, durable uncertainty handling and mutation-time failure decisions. Its implementation and native acceptance require their own validation.

## All five native connection scenarios covered — 11 November 2026

The developer saved the `pending_expiry` Studio operator record for experiment `fe0b3b39-4696-4ed6-b921-7d5dfaa8e670` on Studio `0.747.0.7471481`. It binds to host receipt digest `822afc65a5dc0f708ea87a42f53ac92d075f026ec6ab747da226f520b08bb886`, matching the earlier host capture and delay diagnostic. The record declares an observed pending request and no late-reply revival. The supplied screenshot shows the widget message `Reply arrived after expiry.`.

The refreshed aggregate confirms all five required scenarios eligible, `missing_scenarios: []`, `disabled_peer_observation_present: true`, `coverage_complete_for_manual_review: true` and `status: ready_for_manual_gate_review`.

| Scenario | Eligible experiment | Host IDLE sequence |
| --- | --- | --- |
| `idle_timeout` | `50aecada-2b90-4464-a495-ff2d44f55c04` | 13 |
| `v2_disconnect` | `a3d08cd4-686d-4e8e-afaa-a7b5a2ffc1b1` | 4 |
| `read_disconnect` | `7cb1c46e-ebf9-44bf-b2c0-88a05a8db3b1` | 5 |
| `peer_unload` | `3bd8223a-619e-43b2-a860-25c63a841293` | 25 |
| `pending_expiry` | `fe0b3b39-4696-4ed6-b921-7d5dfaa8e670` | 2 |

Three earlier incomplete attempts remain in the report. Each required scenario has a separate eligible experiment, so those historical attempts do not prevent complete coverage.

The pending-expiry chain now includes the authenticated held reply, expiry at 20,020 ms, the 20,250 ms delay diagnostic, closed-journal quarantine and restart refusal, the operator declaration, and the late-expiry widget screenshot. This completes the connection evidence collection milestone. The next gate is manual review of the actual retained evidence and its stated limits. Host receipt hashes establish consistency, while Studio peer identity and the no-revival interval remain operator observations.

The aggregate continues to report `native_gate_accepted: false`, `independently_attested: false` and `atomic_crash_fence_proven: false`. Overall Step 18 acceptance remains pending. Subsequent command/result transport requires its own scope and review, with target/source binding, policy and approval integration, durable uncertainty handling and mutation-time failure decisions. The latest Windows v0.17 test result is 12 tests and 3 subtests passing. A v0.17 full project result has not yet been supplied.

## Native pending expiry host capture passed — 11 November 2026

The developer ran v0.17 on Windows and reported `12 passed, 3 subtests passed in 5.88s`, with GitHub up to date. The diagnostic's helper and CLI source digests match the delivered v0.17 package.

Experiment `fe0b3b39-4696-4ed6-b921-7d5dfaa8e670` paired both channels and held authenticated IDLE sequence 2. The host expired after 20,020 ms with the read Bridge still paired, finalized one unresolved `unknown` correlation row and refused same-directory restart before a listener. The separate diagnostic binds to host receipt digest `822afc65a5dc0f708ea87a42f53ac92d075f026ec6ab747da226f520b08bb886`, records a 20,250 ms hold across host expiry and reports `socket_result: write_completed`.

This satisfies the pending-expiry host and delay checks. The widget outcome has not yet been supplied. The remaining review must record the actual native pending request, the late reply's effect on the widget and continued disconnection. A completed socket write alone cannot establish the native UI outcome. Save the separate operator record for this exact experiment, then refresh the aggregate report. Four scenarios are currently confirmed eligible. A qualifying operator record can complete the five-scenario coverage for manual gate review.

The full project suite has not been reported for v0.17. Overall native gate acceptance remains pending.

## Four native scenarios confirmed; pending expiry harness prepared — 11 November 2026

The developer's refreshed report confirms `idle_timeout`, `v2_disconnect`, `read_disconnect` and `peer_unload` as eligible for manual review. `pending_expiry` is the sole missing scenario. The successful unload experiment is `3bd8223a-619e-43b2-a860-25c63a841293`, IDLE sequence 25, on Studio `0.747.0.7471481`. Earlier incomplete attempts remain in the evidence directory.

Prepared `RobloxAI_Step18_Pending_Expiry_v0.17.zip` with three new files and one replacement. SHA-256 `003707309c64c6866f8b525cb4922846643fc53e80a2dae603318752a84dc07d`.

- New `server/app/services/v2_pending_expiry.py` wraps a single server instance's response handler after its normal authentication and frame checks. The first IDLE reply takes its normal path. The second is held for 20.25 seconds from interception so it crosses both the host timer and the reviewed peer's local window.
- Replaced `server/try_v2_connection_evidence.py` adds the explicit `--delay-pending-reply` option, restricted to serving `pending_expiry`. The existing timer closes the host and finalizes its receipt, audit and restart refusal while the response is held. The process remains alive briefly to complete that accepted socket, then saves a separate `.pending.json` diagnostic bound to the host receipt.
- Two new test modules cover the actual HTTP lifecycle and CLI entry point, cancellation, socket reset, authentication, redaction and instance isolation. Twelve new test cases were added.

Local validation passed with 40 warning-strict unittest tests and a focused pytest run of 93 tests plus 37 subtests. A separate synthetic run used the full 20-second window, closed at 20,019 ms and completed the delayed socket write after the 20,250 ms hold. Package compatibility, conflict refusal and patch reconstruction passed.

The ten reviewed connection source pins and previous host/operator receipt schemas retain their existing values. The additional diagnostic records the helper and CLI source digests. A completed socket write needs separate Studio observations of the late reply and continued disconnection. The aggregate consumes the existing host and operator records, while the delay diagnostic assists the operator review.

Windows validation and native `pending_expiry` testing are pending. Run the package's installation checker and targeted tests, then serve a fresh private journal with `--scenario pending_expiry --delay-pending-reply`. Observe IDLE sequence 1, the held sequence 2, host expiry and the widget's `Reply arrived after expiry.` result. Record uncertain outcomes as inconclusive. Overall Step 18 acceptance remains pending.

An earlier receipt lookup used `174d8eef-abd4-44bf-82d9-7f982fbc6e9c` instead of the report's `174d8eef-abd4-44cf-82d9-7f982fbc6e9c`. This explains the failed lookup for that first unload receipt. The successful second receipt supplies the accepted unload case.

The native report confirms four eligible scenarios. This package adds a repeatable
fault for the remaining `pending_expiry` case. It contains three new files and
one replacement, `server/try_v2_connection_evidence.py`.

## Install and test

Expand the ZIP outside the repository. Set `$package` to its extracted folder.

```powershell
$repo = 'C:\Users\Admin\Documents\RobloxAI'
$package = Read-Host 'Full path of the extracted RobloxAI_Step18_Pending_Expiry_v0.17 folder'
rpy "$package\check_pending_expiry_package.py" --repo-root "$repo"
if ($LASTEXITCODE -ne 0) { throw 'Package compatibility check failed.' }
$manifest = Get-Content -LiteralPath (Join-Path $package 'PACKAGE_MANIFEST.json') -Raw | ConvertFrom-Json
foreach ($entry in $manifest.files) {
    Copy-Item -LiteralPath (Join-Path $package $entry.path) -Destination (Join-Path $repo $entry.path) -Force -ErrorAction Stop
}
Set-Location (Join-Path $repo 'server')
rpy -W error::ResourceWarning -m unittest -q tests.test_v2_pending_expiry tests.test_v2_pending_expiry_cli tests.test_v2_connection_evidence tests.test_v2_connection_evidence_http tests.test_v2_connection_evidence_cli
rpy -m pytest -q tests/test_v2_pending_expiry.py tests/test_v2_pending_expiry_cli.py tests/test_v2_connection_evidence.py tests/test_v2_connection_evidence_http.py tests/test_v2_connection_evidence_cli.py tests/test_v2_connection_lab.py tests/test_v2_connection_peer_source.py
```

The checker accepts the exact v0.16 files or an identical installed v0.17
payload. Review conflicts before copying. All ten existing connection source
pins and the existing plugin files retain their previous digests. The new
session uses a handler subclass on that one server instance, after the normal
authentication and protocol checks have produced an IDLE reply.

## Run the native case

Reload the installed verified V2 lab peer to its READY state. Keep the read
Bridge ready to pair. The host's 20-second window starts at ARM, so prepare
both widgets before arming and keep credentials local.

From the `server` directory run the following block.

```powershell
$gateRoot = Join-Path $env:LOCALAPPDATA 'RobloxAI\ConnectionGate-Native'
$gateEvidence = Join-Path $gateRoot 'evidence'
$pendingJournal = Join-Path $gateRoot ('pending-expiry-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $gateEvidence | Out-Null
New-Item -ItemType Directory -Path $pendingJournal -ErrorAction Stop | Out-Null
rpy .\try_v2_connection_evidence.py --serve --journal-dir "$pendingJournal" --evidence-dir "$gateEvidence" --scenario pending_expiry --delay-pending-reply
```

1. Pair the read Bridge with the private read token and enter the ARM phrase.
2. Enter the fresh private V2 token and host challenge in the verified widget,
   then click Pair. Observe PAIRED followed by IDLE sequence 1.
3. The console prints `PENDING: authenticated IDLE sequence 2 held.` The
   native poll/probe is waiting for the reply. Leave both peers paired.
4. The host expires on its original timer, closes its listeners, audits the
   closed journals and exercises the existing restart refusal. It saves the
   ordinary `.host.json` receipt while the response remains held.
5. The second IDLE reply is held for 20.25 seconds from interception. That
   interval also crosses the peer's own 20-second clock, which began at its
   Pair click. The process remains alive briefly after host closure to let the
   held request finish. Observe the widget through completion. The reviewed
   peer should display `Reply arrived after expiry.` and stay disconnected.
6. The console saves a separate `.pending.json` diagnostic with the same
   experiment ID. This records the helper and CLI source hashes, its binding
   to the host receipt, delay trigger, hold interval and socket outcome.

`held_across_host_expiry: true` means the reply was held across the host timer.
`socket_result: write_completed` records completion of the local socket write.
Native receipt and UI rejection require operator observation. If the socket
closed, the delay never triggered, or the UI result was uncertain, preserve the
case and record the applicable inconclusive observations. An ordinary timeout
alone does not establish the pending-request case.

## Review and report

Use the ID from this run to bind the review to its actual receipt.

```powershell
$pendingId = Read-Host 'Experiment ID from the NEW pending_expiry run'
$pendingReceipt = Join-Path $gateEvidence ($pendingId + '.host.json')
$pendingDiagnostic = Join-Path $gateEvidence ($pendingId + '.pending.json')
Get-Content -LiteralPath $pendingDiagnostic -Raw
rpy .\try_v2_connection_evidence.py --audit "$pendingJournal"
rpy .\try_v2_connection_evidence.py --review "$pendingReceipt" --evidence-dir "$gateEvidence"
rpy .\try_v2_connection_evidence.py --report "$gateEvidence"
```

Choose each numbered observation from what you actually saw. The diagnostic
assists the review and is not consumed as a native declaration by the coverage
report. The host receipt and separate operator record keep the existing v1
schemas, so the four earlier eligible cases remain reviewable together.

With a qualifying fifth case, expect `missing_scenarios: []`,
`coverage_complete_for_manual_review: true`, and
`status: ready_for_manual_gate_review`. Native acceptance remains a separate
manual gate decision. Windows and real Studio validation of v0.17 are pending.

## Local verification

- Warning-strict unittest regression completed with 40 tests passing.
- Focused pytest regression completed with 93 tests and 37 subtests passing.
- A separate synthetic HTTP run used the full 20-second production window.
  The host closed after 20,019 ms, sequence 2 stayed pending across expiry,
  and the socket write completed after the 20,250 ms delay.
- Cancellation drops the held reply. Invalid authentication cannot trigger the
  delay. A reset client socket is reported separately from a completed write.
- The full project suite and native Studio behavior require developer testing.


## Earlier v0.16 validation history

## Native peer unload operator review saved — 11 November 2026

The developer saved the Studio operator record for `peer_unload` experiment `3bd8223a-619e-43b2-a860-25c63a841293` on Studio `0.747.0.7471481`. The prior report recorded IDLE sequence 25 and listed `operator_observations_missing` as its only incomplete reason. The new declaration records the unload and no late-reply revival. Re-run the local coverage report to confirm four eligible scenarios and `pending_expiry` as the sole missing case.

The current `--scenario pending_expiry` option labels the capture. The final case needs a native poll or probe that is observably in flight when the window expires, plus a no-revival observation after the pending request resolves. A controlled response delay would make the timing reproducible.

## Native peer unload host checks passed — 11 November 2026

Experiment `174d8eef-abd4-44cf-82d9-7f982fbc6e9c` recorded both peers paired and IDLE through sequence 5. The read Bridge remained paired and the host expired at 20,022 ms. The correlation journal retained one unresolved `unknown` row and the same-directory restart probe refused before a listener. This meets the host checks for `peer_unload`. The operator record must supply the observed unload while the host window was active and whether the old paired state returned. If the widget behavior was uncertain, record an inconclusive observation. Pending expiry remains a separate scenario.

## Three native scenarios eligible for manual review — 10 November 2026

The latest report counts `idle_timeout`, `v2_disconnect` and `read_disconnect`. The read-disconnect case has IDLE sequence 5, a saved Studio operator declaration and no incomplete reasons. The disabled-peer observation is present. `peer_unload` and `pending_expiry` remain.

For `peer_unload`, enable **Plugin Debugging Enabled** in the Studio settings and locate the verified V2 peer under `PluginDebugService` before arming. Use a fresh journal and the shared native evidence directory. Pair both peers and wait for positive IDLE, then right-click the verified V2 peer and select **Reload Plugin** to unload that instance while keeping the read Bridge paired. Reopen the V2 widget if it closes and observe whether the prior PAIRED/IDLE state returns. Let the host finish its own window and retain the receipt. The operator review records actual unload and no-revival observations. The host can expire normally in this case. [Roblox local plugin reload documentation](https://create.roblox.com/docs/studio/plugins).

## Native read disconnect host checks passed — 10 November 2026

Experiment `7cb1c46e-ebf9-44bf-b2c0-88a05a8db3b1` paired both peers and reached IDLE sequence 5. The host recorded `read_connection_lost: true` and closed at 10,895 ms with `read_binding_lost`. The host window had time remaining. The correlation journal retained one unresolved `unknown` row and restart refused before a listener. This satisfies the host checks for `read_disconnect`. Save the operator review for this receipt and run the coverage report. The following cases are `peer_unload` and `pending_expiry`.

## Two native scenarios eligible for manual review — 10 November 2026

The latest coverage report lists `idle_timeout` (sequence 13) and `v2_disconnect` (sequence 4) as eligible with operator records and no incomplete reasons. It includes the disabled-peer observation. The two incomplete V2 disconnect attempts remain in the report alongside the eligible experiment. The remaining scenarios are `read_disconnect`, `peer_unload`, and `pending_expiry`.

For `read_disconnect`, reload the one-shot V2 widget and use a fresh journal with the same native evidence directory. Pair the read Bridge, arm, and pair V2. After positive IDLE, click **Disconnect** in the **read-only Bridge** before the host deadline. The expected host evidence includes `read_connection_lost: true`, `end_reason: read_binding_lost`, positive IDLE, and restart refusal before listener. Save a separate operator record for that receipt. Native gate acceptance remains pending.

## Native V2 disconnect host checks passed — 10 November 2026

Experiment `a3d08cd4-686d-4e8e-afaa-a7b5a2ffc1b1` recorded both peers paired and IDLE through sequence 4. The host closed at 16,850 ms with `peer_or_protocol_closed`, `window_expired_observed: false` and `read_connection_lost: false`. The widget showed `Disconnected locally. Reload for a separately armed new session.` The correlation journal retained one unresolved `unknown` row and the restart probe refused before a listener. This meets the host-side V2 disconnect checks. Save the separate operator record and run the report. The next fault after review is `read_disconnect` using the read Bridge's Disconnect button with V2 already paired and IDLE.

## Native timeout is eligible for manual review — 9 November 2026

The developer saved a Studio operator record for experiment `50aecada-2b90-4464-a495-ff2d44f55c04` on Studio `0.746.0.7461269`. The coverage report now lists `idle_timeout` as eligible with no incomplete reasons and includes the disabled-peer observation. The four missing scenarios are `v2_disconnect`, `read_disconnect`, `peer_unload`, and `pending_expiry`. The pending-request and late-reply fields in this operator record are declarations attached to the timeout case. Each fault has its own host receipt and operator observations.

Next exercise `v2_disconnect`. Reload Studio to reset the one-shot peer, use a fresh journal and the same native evidence directory, then pair both channels and wait for positive IDLE. Click the V2 widget's Disconnect button before the host deadline with the read Bridge still paired. The host receipt should show `end_reason: peer_or_protocol_closed`, `window_expired_observed: false`, a positive IDLE sequence and restart refusal before the listener. Complete a separate operator review for that receipt. Native gate acceptance is pending.

## First successful native timeout host receipt — 9 November 2026

The developer supplied `idle_timeout` experiment `50aecada-2b90-4464-a495-ff2d44f55c04`. The read Bridge and V2 peer both paired. The host observed IDLE through sequence 13 and expired at 20,029 ms. The correlation journal retained one unresolved `unknown` row with sequence 13, the prototype journal was empty, and the same-directory restart probe refused before opening a listener. These fields satisfy the host-side timeout and quarantine checks. The operator record is the next step before the scenario can count toward coverage for manual review.

The live plugin setup used the single verified enabled `.lua` peer. The `.lua` is plain Luau source. The `.rbxmx` reviewed earlier wraps the same Luau in Roblox XML with Script properties and formatting differences. This run establishes successful pairing with the verified Lua copy. The earlier disabled status and the duplicate archive entries remain separate observations.

Review the exact `50aecada-2b90-4464-a495-ff2d44f55c04.host.json` receipt in the native evidence directory. Enter actual Studio UI, permission and timeout observations, then run `--report`. The four additional scenarios are `v2_disconnect`, `read_disconnect`, `peer_unload`, and `pending_expiry`. Native gate acceptance remains pending.

## Fresh PowerShell install correction — 9 November 2026

The install attempt stopped because `$gatePeer` had no value in the current PowerShell session. Both the hash check and copy failed before installation. The guide now contains a complete block that creates a fresh staging directory, generates and verifies the enabled source, and installs it in the local Plugins folder. It accepts an identical installed file and stops on a conflicting file. The lab generator produced the expected SHA-256 in a fresh temporary directory. Confirm READY in Studio after installation.

Close Studio and paste the entire block from the repository's `server` directory.

```powershell
& {
    $ErrorActionPreference = 'Stop'

    $pluginDir = Join-Path $env:LOCALAPPDATA 'Roblox\Plugins'
    if (-not (Test-Path -LiteralPath $pluginDir -PathType Container)) {
        $pluginDir = Read-Host 'Enter the local Plugins folder Studio uses'
    }
    if (-not (Test-Path -LiteralPath $pluginDir -PathType Container)) {
        throw 'Studio Plugins folder does not exist.'
    }

    $stageDir = Join-Path $env:LOCALAPPDATA ('RobloxAI\PeerInstall-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stageDir -Force | Out-Null
    $gatePeer = Join-Path $stageDir 'RobloxAI_V2_Connection_Peer_Lab.lua'

    rpy .\try_v2_connection_peer_source.py --make-lab-copy "$gatePeer"
    if ($LASTEXITCODE -ne 0) { throw 'Could not generate the enabled peer.' }

    $expected = '38201b9a0886aa22e82475f2908730f1fd7660bdfb25c28ae953f0829f0af90d'
    if ((Get-FileHash -LiteralPath $gatePeer -Algorithm SHA256).Hash -ne $expected) {
        throw 'Generated peer hash does not match the reviewed lab copy.'
    }

    $installedPeer = Join-Path $pluginDir 'RobloxAI_V2_Connection_Peer_Lab_Verified.lua'
    if (Test-Path -LiteralPath $installedPeer) {
        if ((Get-FileHash -LiteralPath $installedPeer -Algorithm SHA256).Hash -ne $expected) {
            throw "Move the conflicting file out of the Plugins folder, then rerun: $installedPeer"
        }
    } else {
        [System.IO.File]::Copy($gatePeer, $installedPeer, $false)
    }

    Write-Host "Verified peer: $installedPeer"
}
```

Reopen Studio with the verified V2 peer enabled. Confirm READY and click Pair once with both fields empty. The enabled handler displays `Enter the private token and canonical challenge.`

## Fourth native attempt and field correction — 9 November 2026

Experiment `937a46fe-c114-4d7b-9b6c-a2203c24972f` recorded a read pair, host expiry at 20,026 ms, zero V2 IDLE events and empty journals. The accompanying widget screenshot shows `DISABLED. No request made.` The running handler took its disabled branch before HTTP dispatch. The earlier saved plugin export contains enabled source. The screenshot establishes the current runtime branch, while the file comparison establishes the saved bytes.

Use the textbox placeholders to identify the credentials. The screenshot shows **Host pair challenge** above **Private local v2 token**. Enter the fresh V2 PAIR CHALLENGE in the challenge field and the fresh PRIVATE V2 TOKEN in the token field. Port 8769 is fixed in the peer.

Resolve the loaded copy before arming another host window. Disable or set aside the older local V2 peer copies, close Studio, and place the verified enabled `.lua` lab copy in the local Plugins folder. Use a distinct filename and reload Studio with only that V2 peer enabled. Check for READY, then click Pair once with both fields empty. The expected local response is `Enter the private token and canonical challenge.` Retain the four host receipts. Native acceptance remains pending.

## Studio plugin file comparison — 9 November 2026

The developer supplied the saved Studio plugin file. Its Roblox XML contains one Script with `Disabled = false`. The embedded Luau sets `ENABLE_CONNECTION_PEER = true` and matches the reviewed enabled lab source after ignoring indentation and blank lines. The saved Script name still ends in `_Disabled`. The enable flag in its source controls the widget's pairing branch.

The earlier screenshot captured the disabled branch. Confirm the current loaded instance in Studio with the host stopped. Reload the local V2 peer, open **V2 Connection Only**, and check for READY. Clicking **Pair once** with both fields empty should display `Enter the private token and canonical challenge.` This verifies the enabled handler before starting a new timed experiment. If the widget displays `DISABLED. No request made.`, inspect which installed V2 copy supplied the toolbar button. Keep the read-only Bridge separate. Native pairing and IDLE evidence remain pending.

## Third native attempt — 9 November 2026

Experiment `c5f49f50-7123-44df-a39e-97cf3d44b4ab` recorded read pairing and host expiry at 20,034 ms. V2 pairing stayed false, IDLE sequence stayed at zero, both journals were empty, and the restart probe was skipped. Native acceptance remains pending. This receipt contains no widget status for the third run, so the earlier disabled-widget finding cannot establish which copy was loaded this time.

Check the widget with the host stopped. Reload the local V2 peer, clear both fields, and click **Pair once**. The disabled copy displays `DISABLED. No request made.` The enabled copy displays `Enter the private token and canonical challenge.` with empty inputs. Both checks stop locally before a request or one-shot pairing is consumed. Record the exact status and, if observed, the status from the third timed attempt. Preserve all three receipts.

## Confirmed setup finding — 9 November 2026: disabled installed peer

The developer supplied a V2 widget screenshot showing **`DISABLED. No request made.`** after the pairing action. The reviewed peer emits this exact status when `ENABLE_CONNECTION_PEER` is false, before credential validation or HTTP dispatch. This identifies a concrete blocker in the installed peer for the observed attempts, rather than demonstrating a broken V2 transport. Generating an enabled `.lua` lab copy does not replace/reload an already installed disabled plugin. The native gate is still incomplete.

Use the textbox placeholders to identify the credentials. The screenshot shows **Host pair challenge** above **Private local v2 token**. Enter the fresh V2 PAIR CHALLENGE in the challenge field and the fresh PRIVATE V2 TOKEN in the token field. Port 8769 is fixed in the peer.

**Concrete fix:** leave the repository's disabled source unchanged. Install the exact generated enabled lab copy (not the disabled repository file), disable the old installed V2 copy, and reload/open the single intended V2 widget. It must show READY before another host window is armed. The existing read-only Bridge remains separate. Roblox's documented local-plugin workflow is to paste the reviewed plugin source into a temporary Script in ServerStorage, select it and use Plugins → Save as Local Plugin, then remove the authoring Script; use the local plugin thereafter. Do not publish the lab plugin or press Play to run the authoring Script. Reference: https://create.roblox.com/docs/studio/plugins .

Then use a fresh empty journal directory and fresh host credentials, put the correct V2 token/challenge in the two fields, pair within the unchanged 20-second window and require positive IDLE evidence. Keep both earlier incomplete receipts. No runtime source or pin change is required, and no new native test acceptance is claimed. The screenshot and any credential/challenge values are not uploaded to GitHub.

## Second native attempt — 9 November 2026: diagnostic status required

Experiment `b91f21cd-b856-4868-9c06-aee7617b3180`, receipt SHA256 `3ec5121307cc3d10057512d12ebbd3f2f9a669980b5f88bd63572b16bb6875dd`, again paired the read Bridge and reached the configured host-window expiry (20,042 ms), with no committed V2 pair, IDLE sequence 0 and both journals empty. The source-free audit agrees; restart probing was not attempted, and neither experiment has an operator record. All five native scenarios correctly remain missing. This is a second retained incomplete attempt, not a passing native case. Accepted Windows/source-sync results remain unchanged.

**Next diagnostic:** obtain the exact status displayed by the separate `RobloxAI | CONNECTION ONLY` V2 widget when Pair once was clicked, or establish that the widget is absent. READY/DISABLED, local credential validation, a pairing refusal/expiry and no installed widget require different follow-ups. Do not prescribe another identical retry, extend the window or alter the protocol based solely on this receipt. Credentials, headers and private script source must be excluded from the diagnostic text. No runtime source change is justified yet.

## Native attempt — 9 November 2026: read peer paired, V2 unpaired

Developer supplied source-free receipt for experiment `c0aec742-b4c8-4d6f-98d3-70932f35fbd1` (receipt SHA256 `32f1c432eeaef77c4f28441e09895a1ae0fd5eb23010217e946232e2a25fc3ea`). Reviewed disabled/enabled copy hashes matched. The read-only Bridge paired and the configured 20-second host window expired (20,039 ms), but **no V2 pairing was committed**: `v2_pair_observed: false`, `max_idle_sequence: 0`, empty journals and `unresolved: 0`. Restart probing was correctly not attempted on empty journals. This is retained **incomplete setup/connection evidence**, not native IDLE/timeout acceptance. The receipt does not establish why pairing was absent; the generated file alone does not install a Studio plugin, and an uninstalled/disabled/spent peer, late pairing or an unsuccessful request are possibilities to distinguish using the actual widget status.

The operator review received a blank numeric answer and refused before saving an operator record. The report correctly remains incomplete with all five scenarios missing. Do not invent observations or delete this experiment. Windows offline acceptance and verified v0.15/v0.16 source sync remain unchanged. No credential or private transcript is retained in this update.

**Next action:** verify the generated enabled lab copy is installed/reloaded as a separate local Studio plugin and its V2 widget shows READY before starting a new experiment. Keep the read Bridge widget distinct, pair it first, prepare both V2 fields before arming, then enter the fresh V2 token/challenge and click Pair once within the existing 20-second window. Use a new empty journal directory, retain this receipt and require positive host IDLE sequences before considering the native case exercised. Record only actual numbered operator observations. If it still fails, collect the source-free V2 widget status/permission or error text with credentials removed; do not infer a protocol change from this receipt alone.

## Windows offline acceptance and source sync — 9 November 2026

Developer-supplied Windows results are accepted: warning-strict unittest **28 passed in 5.546s**; focused pytest **28 passed and 34 subtests in 5.68s**; full regression **4,535 passed, 20 skipped and 146 subtests in 171.27s**. The default launcher reported `DISABLED. No listeners, files or Studio connection.` The full collected count is 4,555 on both platforms (Linux 4,553 + 2 skips; Windows 4,535 + 20 skips), with the same 146 passing subtests. No failing test is reported; this does not independently explain each platform skip.

GitHub source sync for **both v0.15 and v0.16 is verified** at commit [`b6d5940`](https://github.com/HabibX34/RobloxAI/commit/b6d5940fc80d5829cc29f1bde8fe525f0439718d): all **356 relevant server/plugin source blobs** match the locally tested candidate after LF normalization, including the eleven v0.15 payload paths, six v0.16 payload paths and ten unchanged connection dependencies. This comparison makes no claim that developer-specific configuration files match the assistant's test configuration.

**Native V2 connection acceptance is still pending.** Next run the paired IDLE/timeout experiment below, then separately retained disconnect/unload/pending-expiry fault evidence. Previous accepted read/review recovery remains accepted. No command delivery, Studio mutation or independent Studio identity attestation is enabled, and Steps 18–20 remain open.

Prepared 8 November 2026 (Asia/Riyadh). This adds **six new source/test files** around the existing connection-only lab. It records source-free host facts, performs a closed-journal read-only audit and tests the existing same-directory restart refusal before listener construction. A separate offline operator record captures native observations. A coverage report lists what is still missing; it never accepts a native gate automatically.

## Position and compatibility

The accepted v0.15 Step 19/20 native review/recovery demonstration remains accepted. This is the next Step 18 prerequisite for later command/result transport and edit/verify/repair development, not a new writer. Current GitHub reference is `850113d56f0173e938c4a59191c933b2cb6f1de9`. At preparation, it lacked v0.15 source; both source packages are now synced as verified above. Integration is tested over the developer-accepted local v0.15 package, SHA256 `0876648b977b9b0de46286d8e61f40475fd14aac458bc60a3e8d7475f4c43d95`. Ten unchanged connection-lab dependencies match GitHub and are checked before serving/probing. The six new files have no v0.15 controller dependency, and the installer accepts either baseline when those ten pins match. It does not claim to verify every other repository file.

No existing file is replaced. No schema migration, protocol change, peer modification, new read operation, command delivery, lease, Lua execution or Studio mutation is added. The lab's existing diagnostic SQLite journals are written during the explicit experiment. The recorder adds private metadata JSON outside Git. **`--audit` only reads closed existing journals** and refuses missing, busy, hot, linked or malformed files. It never creates, migrates or recovers a journal. The restart probe opens the existing lab only after validating a nonempty closed journal; it checks the existing refusal path and does not resolve history. The tests verify database bytes remain identical across the audit/probe.

## Files

| New file | Responsibility |
| --- | --- |
| `server/app/services/v2_connection_evidence.py` | Pinned existing-lab observer, private source-free receipt, read-only journal audit and restart-refusal probe |
| `server/app/services/v2_connection_gate_report.py` | Strict bounded receipt schemas, separate hash-bound operator declarations, exclusive JSON creation and coverage for manual review |
| `server/try_v2_connection_evidence.py` | Default-disabled launcher; explicit serve, audit, review and report modes |
| `server/tests/test_v2_connection_evidence.py` | Metadata, redaction boundaries, source pins, malformed records and incomplete/synthetic/manual coverage |
| `server/tests/test_v2_connection_evidence_http.py` | Real Python loopback disconnect/expiry, busy-owner refusal, cleanup, restart and unchanged audit bytes |
| `server/tests/test_v2_connection_evidence_cli.py` | Real subprocess serve/review/audit/report, disabled defaults and refusal paths |

## Install and offline checks

Use `README_INSTALL.md` and the package checker before copying all six new files. Stop active RobloxAI hosts normally first. From `server`:

```powershell
rpy -W error::ResourceWarning -m unittest -q tests.test_v2_connection_evidence tests.test_v2_connection_evidence_http tests.test_v2_connection_evidence_cli
rpy -m pytest -q tests/test_v2_connection_evidence.py tests/test_v2_connection_evidence_http.py tests/test_v2_connection_evidence_cli.py
rpy -m pytest -q
rpy .\try_v2_connection_evidence.py
rpy .\try_v2_connection_peer_source.py
```

The default recorder must say DISABLED and create no files/listeners. The source checker must report `source_matches: true`, `copy_created: false` and all execution/write flags false. Python tests use synthetic peers and temporary journals, never Studio or Luau.

## First native experiment: paired IDLE and timeout

Use the disposable Studio setup in [V2_CONNECTION_PEER.md](https://github.com/HabibX34/RobloxAI/blob/main/docs/STEP18/18.5/V2_CONNECTION_PEER.md). Stop existing RobloxAI hosts normally; ports 8765/8769 must be free. Disable CAS/scoped writers, old shadow plugins and duplicate Bridge plugins. Keep only the reviewed read-only Bridge and one reviewed connection-only lab peer. Do not publish the lab plugin or run the application/model host alongside this experiment.

Create a new private folder **outside the repository**. Retain all experiment directories. No deletion, replay, migration or quarantine bypass is part of this procedure. These commands define every variable they use and can be rerun after a PowerShell restart to create an entirely new experiment:

```powershell
$gateRoot = Join-Path $env:LOCALAPPDATA ("RobloxAI\ConnectionGate-" + [guid]::NewGuid().ToString("N"))
$gateEvidence = Join-Path $gateRoot "evidence"
$gateJournal = Join-Path $gateRoot "idle-timeout"
New-Item -ItemType Directory -Path $gateEvidence, $gateJournal | Out-Null
$gatePeer = Join-Path $gateRoot "RobloxAI_V2_Connection_Peer_Lab.lua"
rpy .\try_v2_connection_peer_source.py --make-lab-copy "$gatePeer"
```

The enabled copy must differ solely by the reviewed enable boolean. Its LF SHA256 is `38201b9a0886aa22e82475f2908730f1fd7660bdfb25c28ae953f0829f0af90d`; the unchanged disabled source is `acb4292339962772fa1a972ac568462672cf093340c4e509deeb136ea514025c`. The copy tool does not install it. Review and save this copy manually as a local Studio plugin following the existing guide; remove any temporary authoring game Script. Have the V2 widget ready before arming. Record your Studio version from About Studio locally. Separately observe the original disabled peer load: DISABLED and no HTTP. If that was not checked, record `not_checked` later.

```powershell
rpy .\try_v2_connection_evidence.py --serve --journal-dir "$gateJournal" --evidence-dir "$gateEvidence" --scenario idle_timeout
```

1. The serving console prints a private read token. Paste it **only locally** into the existing read-only Bridge, port 8765. Keep its heartbeat running. Observe expected localhost permission prompts if any.
2. After read pairing, type the existing local arm phrase when prompted. The unchanged host opens port 8769 for at most **20 seconds**, starting at arming. Paste the new private V2 token and challenge into the V2 widget promptly and pair once. Do not share credentials, authentication headers or credential screenshots.
3. Observe PAIRED then IDLE with increasing sequence. For `idle_timeout`, leave both widgets running until host closure. A positive host sequence, unknown unresolved correlation and same-directory refusal are required. A slow setup or empty/no-pair journal is incomplete evidence.
4. The recorder closes its listeners and journal owners, audits the closed files, then checks the existing same-directory restart refusal. It writes one new `UUID.host.json` into the evidence folder. Its summary and receipt contain no bearer/context values or script source. Do not edit that file.

Audit and review after the serving process has ended:

```powershell
rpy .\try_v2_connection_evidence.py --audit "$gateJournal"
$hostReceipt = Get-ChildItem -LiteralPath $gateEvidence -Filter "*.host.json" | Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $hostReceipt) { throw "No host receipt was saved; keep the journal and review locally." }
rpy .\try_v2_connection_evidence.py --review "$($hostReceipt.FullName)" --evidence-dir "$gateEvidence"
rpy .\try_v2_connection_evidence.py --report "$gateEvidence"
```

At each `Number:` prompt, enter the displayed number for your answer. For the first `peer_kind` prompt, enter `1` for a real Studio run. The later `ui` prompt offers `1` for `paired_then_idle` if you personally saw both states. A blank answer or a typed label ends the review before saving the operator record. Rerun `--review` on the same receipt to try again. Record only what was actually observed, using `inconclusive` for uncertainty. Select `operator_declared_studio` only for a real Studio run, `reviewed_lab_copy` only for the exact reviewed enabled copy, and enter the numeric Studio version. Choose the actual UI, fault, permissions and disabled-load observations. For this first normal timeout case, pending-request and late-reply observations will ordinarily be `not_observed` / `not_exercised`. This writes a separate exclusive `UUID.operator.json`, bound to the host receipt hash, and cannot overwrite a previous declaration. Incorrect declarations are not amended in place: keep the record and perform a new separately recorded experiment.

After only this first case, the report should remain **incomplete**, with four scenarios missing. This is expected. An incomplete report is not a tool failure.

## Remaining native scenarios

Use a **new empty journal directory**, the same evidence directory and a reloaded one-shot V2 lab peer for every experiment. Do not renew or replay an old mapping.

| `--scenario` | Action and required evidence |
| --- | --- |
| `idle_timeout` | Pair, observe increasing IDLE and wait for the existing maximum host window to close. Host must observe window expiry. |
| `v2_disconnect` | After positive IDLE, use the V2 widget Disconnect button within the window. Host must close before window expiry. |
| `read_disconnect` | After positive IDLE, disconnect the existing read Bridge. Host must observe loss and revoke the V2 mapping. Reconnecting the read Bridge must not restore that old mapping. |
| `peer_unload` | After positive IDLE, disable/unload the V2 lab peer while retaining the read Bridge. No late result may restore its local paired state. Host may close at the window; immediate unload notification is not assumed. |
| `pending_expiry` | Only call this exercised if an in-flight native request and expiry/cancellation were actually observed, followed by no late-result revival. Ordinary timeout alone does not establish this fault. If native timing cannot be observed reliably with the stock peer, record inconclusive and leave the gate open; this package adds no request-delay proxy or peer instrumentation. |

Example for the next retained directory:

```powershell
$nextJournal = Join-Path $gateRoot ("v2-disconnect-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $nextJournal | Out-Null
rpy .\try_v2_connection_evidence.py --serve --journal-dir "$nextJournal" --evidence-dir "$gateEvidence" --scenario v2_disconnect
```

Repeat offline review for the newly saved receipt. Every eligible case needs valid host closure/quarantine evidence, positive IDLE, a full configured 20-second window, real-Studio declaration, reviewed source, paired/idle UI and the actual fault observation. Unload/pending-expiry require a separate no-revival declaration; pending-expiry also requires a genuinely observed pending request. At least one eligible record must include the disabled-source/no-HTTP observation. Interrupted or prematurely forced host closure is incomplete.

## Interpret evidence honestly

Host JSON records what this Python host observed. Operator JSON records a human declaration. Both are editable local files; hashes provide consistency checks, **not signatures or independent attestation**. The source pins are local reviewed-byte checks, not proof of a native process identity. A synthetic peer can mimic localhost traffic. The report cannot independently prove UI behavior, Studio identity, a place/user, actual plugin code execution or remote quiescence. Complete declared coverage yields only `ready_for_manual_gate_review`, with `native_gate_accepted: false`; final acceptance requires reviewing the actual evidence and residual limitations. No report permits Studio writes.

Offline audits refuse active owners or sidecars instead of attempting SQLite recovery. A missing/invalid/partial record is never replaced automatically. A crash may leave only unresolved journals or a partial JSON record; retain it for review. Private directories/files are assumed to be controlled by the local operator. The 20-second timer is best effort, not a real-time or mutation-time crash fence. No journal-resolution API is added.

## Validation and next development

Final Linux / Python 3.12 / pytest 9.2.0 verification: **4,553 passed, 2 skipped and 146 passing subtests in 88.00s**. The combined new/connection-lab/peer/host/session focused subset passed **192 tests and 34 subtests in 8.12s**. Warning-strict unittest passed all **28 new tests in 2.883s**. Real synthetic HTTP and serving-process tests exercised increasing IDLE, V2/read disconnect, watchdog expiry and late-request refusal, active-owner audit refusal, pre-listener restart quarantine, secret/context exclusion and byte-identical closed journals across audit/probe. Existing source dependencies and peer bytes remain unchanged. No Studio, Luau execution or native gate acceptance was performed here.

Windows offline v0.16 acceptance and v0.15/v0.16 source sync are verified above. Native V2 acceptance remains pending; earlier accepted Windows/native read/review evidence is retained. The next work after native connection acceptance is a separately reviewed command/result transport with explicit target/source binding, policy/approval integration, durable uncertainty, mutation-time failure decisions and test/repair adapters. Steps 18–20 remain open. Later Steps 21–28 have not been declared complete by this evidence tool.

Package reconstruction and compatibility/drift checks passed: all six payload files reconstruct exactly from the review patch, identical installs pass, conflicting targets fail, and the ten unchanged connection dependencies remain pinned. Package ZIP SHA256: `1ec49566e8a8ff7859899275c6848d7156948bb832a84383938c7a21cb76e55e` (46,948 bytes). Source files are supplied in `RobloxAI_Step18_Connection_Evidence_v0.16.zip`; source code has not been pushed by the assistant. Documentation is updated directly here.
