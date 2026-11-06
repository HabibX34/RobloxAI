# [Step 13] Roblox Studio plugin ↔ local server bridge

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#16](https://github.com/HabibX34/RobloxAI/issues/16) |
| Roadmap step | 13 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:26 +0300 |
| Last updated | 2026-10-27 03:26:14 +0300 |
| Closed | 2026-10-27 03:26:14 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

The Python Bridge and Lua plugin establish a localhost session using an ephemeral pairing secret. They negotiate protocol capabilities, correlate requests and responses, enforce message limits and sequence freshness, and handle timeout, disconnect and shutdown. Trusted Python code queues validated reads and the plugin polls for work.

## Acceptance and follow-on work

The issue records 142 focused tests and 1,012 full-suite tests after fixing a Windows test import. A live pairing and correlated response established transport behavior. The initial permission-denied response preceded the live read handlers delivered in Step 14.

## Source code and evidence

- [server/app/tools/studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/studio_bridge.py)
- [studio_plugin/RobloxAI_Bridge.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/RobloxAI_Bridge.lua)
- [server/try_studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/try_studio_bridge.py)

## Related issues

- [#14 Step 11 Trusted Studio tool interface and versioned contracts](Step_11_issue-014_trusted-studio-tool-interface-and-versioned-contracts.md)
- [#17 Step 14 Live read-only hierarchy and script inspection](Step_14_issue-017_live-read-only-hierarchy-and-script-inspection.md)
- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](../open_issues/Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Implement authenticated loopback-only Studio plugin connection and protocol handshake; do not use external LLM APIs. Include reconnection, request IDs, replay protection, message-size limits and version checks.

### Implementation boundaries
- Depends on: Step 11, Step 12.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
A local Studio plugin can connect to RobloxAI without enabling edits. Unauthenticated requests and unsupported versions rejected. Tests use a fake Studio bridge first.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 13.1]` or a corresponding dotted number without renumbering existing issues.

## Step 13 v0.1 prepared — awaiting developer's local Studio verification

**Current status: IN PROGRESS.** Do not close this issue before the real Roblox Studio plugin pairs successfully.

### Implemented in the ZIP (not committed by the assistant)
- Standard-library Python `server/app/tools/studio_bridge.py`, IPv4 loopback HTTP, temporary pairing secret, fresh nonce + replay-resistant session sequence, read-only request queue, strict response matching and timeouts.
- Local Studio plugin `roblox_plugin/RobloxAI_Bridge.lua` with temporary-token pairing GUI and outbound localhost polling. **Studio read handlers are intentionally disabled** until Step 14: it returns a correlated `permission_denied` result, not a fabricated hierarchy/source value.
- Console preview script and transport protocol/installation documentation.
- Only new files; no existing CLI, SQLite, TOML, Studio project files or working service modules replaced.

### Test evidence from the development environment
- New deterministic bridge/session/security tests: **103 passed**.
- New real HTTP loopback tests (fake plugin): **34 passed**.
- New existing-service pipeline tests: **5 passed**.
- **142 new tests passed**. Reconstructed component snapshot: **952 passed** (includes 142 new), omitting three legacy integration suites requiring non-mounted modules.
- Developer's prior full-project baseline: **870 passed**. Expected complete local total: **1012** with the 142 new tests and unchanged discovery.
- Python console bridge startup/stop tested successfully.
- **Not verified inside actual Roblox Studio yet**; only the developer can confirm plugin loading, HTTP permission and pairing on their machine.

### Acceptance checks still needed
1. Run all three new suites and `py -m pytest -v` locally.
2. Start `py .\\try_studio_bridge.py`, install local plugin, pair using the **temporary secret shown only locally**.
3. Confirm `status` reports paired; a queued read returns a strict, correlated `permission_denied` error reserved for Step 14 (not a false success).
4. Push only after local verification; then close issue #16.

**Separation:** a paired plugin does not make a plan approved, grant an action capability, or prove live Studio state. No writes or arbitrary Lua execution are available. See the [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3).


### Step 13 v0.1.1 test-collection hotfix (October 27, 2026)
The developer's local unit and HTTP suites passed (**103 + 34**), but `test_studio_bridge_pipeline.py` could not collect on Python 3.15 / pytest 9 because it used a top-level sibling import (`from test_studio_bridge import ...`). **Hotfix v0.1.1** changes only that test module to define five deterministic fake-plugin helpers locally. Verified **5/5 pipeline tests** and **142/142 Step 13 tests** in a reconstructed component environment; full **1012** local-suite run remains pending. `try_studio_bridge.py` started successfully but Studio plugin was not yet paired; exit invalidated that session token. Do not close issue until user confirms complete tests and actual Studio pairing.


### Local regression verified — October 27, 2026
- Hotfixed pipeline tests: **5 passed in 0.10s**.
- Step 13 tests combined: **142 passed in 2.38s**.
- Full project suite: **1012 passed in 4.06s**.
- Developer reports GitHub up to date.
- Python bridge started in prior test; **live Studio plugin pairing still pending**, so this issue remains open.


## Step 13 FINAL verification — October 27, 2026
- Developer reported all **1,012 project tests passed** (142 new Step 13, including hotfixed pipeline test).
- **Real Roblox Studio plugin pairing verified:** `status` returned `Studio plugin paired: YES`.
- **Authenticated request/response verified:** `inspect ServerScriptService 2` returned a correlated `permission_denied` with the expected message that Step 14 read handlers are not yet implemented; `Live target verified: False`.
- Bridge closed without persistent changes. The token printed during the session should be treated as exposed and discarded; start a fresh session for further testing.
- The output confirms a working authenticated transport, NOT a successful hierarchy/source inspection.


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
