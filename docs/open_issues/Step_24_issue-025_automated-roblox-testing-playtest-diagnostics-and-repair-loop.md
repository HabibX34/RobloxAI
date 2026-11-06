# [Step 24] Automated Roblox testing, playtest diagnostics, and repair loop

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#25](https://github.com/HabibX34/RobloxAI/issues/25) |
| Roadmap step | 24 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:34:16 +0300 |
| Last updated | 2026-10-26 02:34:16 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status and foundation

The repository contains Python tests for the assistant and its transports. This issue adds trusted execution of game tests and playtest diagnostics. It depends on Steps 18 and 19.

## Implementation requirements

1. Define the supported Studio test operations, approved disposable scopes and typed start/status/result/cancel messages. Tie each result to an exact test, run and environment.
2. Capture bounded output, failure details and relevant diagnostics. Keep failure, timeout, cancellation, disconnect and missing results distinct from verified success.
3. Integrate test reservations, deadlines and cancellation with the autonomous run. Use allowlisted test capabilities and preserve the editor and place scope.
4. Feed observed failures to the repair planner. Send any proposed change through the trusted write path, revalidate target state and rerun the relevant test. Stop at the retry limit or any unresolved outcome.

## Acceptance

Exercise a passing test, failing test, timeout, cancellation, stale result and unavailable Studio session. Verify that the controller cannot mark a test complete from model text or unauthenticated output. Demonstrate a bounded repair against an observed failure and a verified rerun in the supported test scope.

## Source code and evidence

- [server/app/tools/test_tools.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/test_tools.py) (empty scaffold)
- [studio_plugin/src/Studio/TestRunner.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/src/Studio/TestRunner.lua) (empty scaffold)
- [studio_plugin/src/Studio/OutputReader.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/src/Studio/OutputReader.lua) (empty scaffold)

## Related issues

- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#26 Step 25 Roblox Studio plugin UI and user decision controls](Step_25_issue-026_roblox-studio-plugin-ui-and-user-decision-controls.md)
- [#29 Step 28 End-to-end acceptance suite and first integrated RobloxAI release](Step_28_issue-029_end-to-end-acceptance-suite-and-first-integrated-robloxai-release.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Run trusted, bounded Studio-side unit/integration/play tests where the platform permits. Collect output, errors, and pass/fail evidence; safely iterate repairs under autonomous budgets.

### Dependencies
Steps 18, 19.

### Acceptance criteria
A failing test never looks successful. Tests/Studio sessions can be stopped; sandbox/test scope must be distinct from production game data.

### Standard completion checklist
- Detailed explanatory code comments and required RobloxAI banner in every new Python file.
- Deterministic tests plus live demonstration where relevant.
- Full local regression suite passes; GitHub code is pushed **only afterward**.
- Update issue with actual results and close once verified.

### Roadmap
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). New discoveries can be inserted using dotted step numbers, e.g., `Step 24.1`.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
