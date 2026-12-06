Privacy note (6 December 2026): home-directory prefixes were replaced with
<USER_HOME>. Results below describe the original dated run, not a new run.

# [Step 14] Live read-only hierarchy and script inspection

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#17](https://github.com/HabibX34/RobloxAI/issues/17) |
| Roadmap step | 14 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:27 +0300 |
| Last updated | 2026-10-30 06:51:58 +0300 |
| Closed | 2026-10-30 06:51:58 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`StudioInspector` reads a bounded hierarchy subtree or exact script through the authenticated Bridge. The plugin resolves the target and reads editor source. The server correlates the response with the request, checks the target and class and recomputes the returned source digest. The inspection receipt carries validated evidence and failure information.

## Acceptance and follow-on work

The issue records 58 focused tests and 1,070 full-suite passes. The developer's paired ModuleScript read returned a locally validated digest. Downstream code uses plugin-reported evidence with the documented identity limits. Step 15 consumes the receipts for trusted completion and Step 23 uses them as the basis for future retrieval.

## Source code and evidence

- [server/app/tools/studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/studio_inspection.py)
- [studio_plugin/RobloxAI_Bridge.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/RobloxAI_Bridge.lua)
- [server/tests/test_studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/tests/test_studio_inspection.py)

## Related issues

- [#16 Step 13 Roblox Studio plugin ↔ local server bridge](Step_13_issue-016_roblox-studio-plugin-local-server-bridge.md)
- [#18 Step 15 Read-only executor and step prerequisite verification](Step_15_issue-018_read-only-executor-and-step-prerequisite-verification.md)
- [#24 Step 23 Source-aware project retrieval and memory grounding](../open_issues/Step_23_issue-024_source-aware-project-retrieval-and-memory-grounding.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Implement `studio.inspect_hierarchy` and `studio.read_script` through the trusted bridge. Resolve canonical instance paths, bounded depth/size and stable snapshots, and return only verified observed data.

### Implementation boundaries
- Depends on: Step 13.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
Read-only Studio inspections work end-to-end; nonexistent targets and access errors are accurately reported. No edits, no false claims of inspection.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 14.1]` or a corresponding dotted number without renumbering existing issues.

## Step 14 v0.1 implementation prepared — pending local tests and Studio demonstration

**Status: IN PROGRESS.** No GitHub source files were pushed, and this issue is intentionally left OPEN until developer verification.

### New files and plugin update
- New `server/app/tools/studio_inspection.py`: trusted-developer read-only facade returning immutable, strictly validated plugin-reported receipts.
- New `server/try_studio_inspection.py`: local CLI with `status`, `inspect SERVICE[/CHILD...] [depth]`, `read SERVICE/SCRIPT`, and `exit`.
- **Replacement** `roblox_plugin/RobloxAI_Bridge.lua` version `0.2.0-step14` must be reinstalled into Roblox Studio; the existing Step 13 plugin will not update automatically.
- Luau plugin supports bounded hierarchy nodes (max 500, depth max 6, canonical paths) and edit-time source via `ScriptEditorService:GetEditorSource` (max 64KiB UTF-8). Uses pure-Luau SHA-256, known self-test vectors and strict error packets. No Studio edits/execution.
- Two new suites `test_studio_inspection.py` and `test_studio_inspection_http.py`, plus `PROTOCOL_STEP_14.md` and `README_STEP_14.txt`.

### Tests performed in the available reconstructed environment
- **58 new tests passed**, including paired loopback HTTP success/error simulations.
- **841 component-regression tests passed**, including new tests. The user-local complete suite remains to be checked.
- Last confirmed local baseline **1,012 tests**. Expected local total **1,070** if baseline unchanged.
- **NOT yet verified in actual Roblox Studio**; Python tests only used fake plugins. Need verify Luau syntax/hash self-tests and plugin-specific API behavior in the user's real Studio process.

### Acceptance criteria
1. Local new tests and full pytest suite pass.
2. Replace/reinstall the old Studio plugin (and restart Studio).
3. Fresh pairing token (private) successfully pairs new plugin.
4. `py .\\try_studio_inspection.py` → `inspect ServerScriptService 2` returns `status: ok` and a bounded list of real Studio nodes.
5. Reading a real ModuleScript returns edit-time source with locally validated SHA-256; missing/non-script targets return honest errors.
6. No Studio edits, data writes, approvals, or arbitrary code execution occur.

### Provenance
A successful paired/hashed response is authenticated to the temporary local token, **not** independent attestation of Roblox Studio identity. Exact source content may be sensitive—do not post it publicly.


### Developer live-check checkpoint — October 28, 2026 (still open)
- **Authenticated plugin connected:** `Studio plugin paired: YES`.
- `inspect ServerScriptService 2` returned **`Protocol result: ok`**, one root node and zero children; this is consistent with an empty service, not a failed connection.
- `read ServerScriptService/CheckpointManager` returned honest **`target_not_found`**; the named script was not present.
- `test_studio_inspection_http.py`: **5 passed**. `test_studio_inspection.py`: **52 passed, 1 failed** because `<USER_HOME>\Documents\RobloxAI\roblox_plugin\RobloxAI_Bridge.lua` was missing. The shipped Step 14 ZIP contains that source under `roblox_plugin/`; extract to **repository root**, not `server/`, and rerun.
- Expected remaining verification: 53 inspection tests, full 1,070 suite, and a read of an existing/temporary ModuleScript with source hash verification. No code changes needed for this path-only failure.


### Verified folder-name fix and complete local regression — October 30, 2026
- Root cause of prior test failure: plugin source folder on disk was **`studio-plugin`**, while the new test and intended project path use **`studio_plugin`**. Developer renamed the folder and verified `Test-Path .\studio_plugin\RobloxAI_Bridge.lua` → **True**.
- `py -m pytest -v tests/test_studio_inspection.py`: **53 passed in 0.16 s**.
- `py -m pytest -v`: **1,070 passed in 7.66 s**.
- Prior real Studio check already showed authenticated pairing and a successful `inspect ServerScriptService 2` read (one reported node, empty service).
- **Still pending for full Step 14 acceptance:** a successful read of a real existing ModuleScript and verified returned source SHA-256. The earlier `CheckpointManager` target was absent and returned the correct `target_not_found` error. GitHub source push of the renamed folder not confirmed in this turn; keep the issue open until verified.
- **Canonical source folder: `studio_plugin/`**. Keep packages, tests, docs, and future roadmap steps consistent with this name.


## Final live verification — October 30, 2026
- Developer ran full project suite: **1,070 tests passed in 7.66s**; Step 14 inspection suite **53 passed**.
- Source folder issue resolved: rename `studio-plugin/` to canonical `studio_plugin/` and verify the Lua source file is present.
- **Actual Roblox Studio plugin paired:** `Studio plugin paired: YES`.
- **Actual ModuleScript read succeeded:** `read ServerScriptService/CheckpointTest` returned `Protocol result: ok`, `ModuleScript`, editor source (`local module = {}\n\nreturn module`), and **Source digest validated locally: True**; plugin reported SHA-256 `1e7c916241ea1e7d014e0a272fc7b3b6ceea6493bf6dc5b806d11634334e4fb2`.
- Authenticated plugin-reported read, not independent Roblox process attestation. No Studio or project modifications.
- All planned Step 14 acceptance checks met; close issue. The next step is **[Step 15 — Trusted Read-Only Executor](https://github.com/HabibX34/RobloxAI/issues/18)**.


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
