# [Step 25] Roblox Studio plugin UI and user decision controls

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#26](https://github.com/HabibX34/RobloxAI/issues/26) |
| Roadmap step | 25 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:34:17 +0300 |
| Last updated | 2026-10-26 02:34:17 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status and foundation

Standalone Lua Bridge and lab widgets provide pairing and specific engineering workflows. The planned modular Studio product UI remains scaffolded. The issue depends on the autonomy policy, trusted write boundary and durable jobs in Steps 12, 18 and 20.

## Implementation requirements

1. Wire the plugin lifecycle and backend client, including pairing, session status, disconnect handling and reconnect behavior.
2. Build chat, plan and context views with the current project and operation scope visible. Show step dependencies, questions and actual progress evidence.
3. Show exact action targets, reviewed source diffs, expiry and human confirmation in the approval UI. Keep proposed, reviewed, queued, reported, verified and uncertain states distinct.
4. Connect cancellation, escalation and per-project autonomy settings to trusted backend controls. Display durable jobs and pending decisions after restart.
5. Keep routine policy-approved operations unobtrusive. Surface human review when a decision or action requires it.

## Acceptance

Demonstrate chat through reviewed action and verified outcome, plus refused action, stale approval, cancellation and reconnect. Validate progress after restart and keep incomplete or uncertain work visible.

## Source code and evidence

- [studio_plugin/RobloxAI_Bridge.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/RobloxAI_Bridge.lua)
- [studio_plugin/src/UI/MainPanel.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/src/UI/MainPanel.lua) (empty scaffold)
- [studio_plugin/src/UI/ChatPanel.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/src/UI/ChatPanel.lua) (empty scaffold)
- [studio_plugin/src/UI/ProposalPanel.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/src/UI/ProposalPanel.lua) (empty scaffold)
- [studio_plugin/src/Client/BackendClient.lua](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/studio_plugin/src/Client/BackendClient.lua) (empty scaffold)

## Related issues

- [#15 Step 12 Autonomy and risk policy from settings.toml](../closed_issues/Step_12_issue-015_autonomy-and-risk-policy-from-settings-toml.md)
- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)
- [#25 Step 24 Automated Roblox testing, playtest diagnostics, and repair loop](Step_24_issue-025_automated-roblox-testing-playtest-diagnostics-and-repair-loop.md)
- [#29 Step 28 End-to-end acceptance suite and first integrated RobloxAI release](Step_28_issue-029_end-to-end-acceptance-suite-and-first-integrated-robloxai-release.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Create the in-Studio panel for chat, plans, grounded action previews, live diffs, progress, cancellation, review escalation, and per-project autonomy settings.

### Dependencies
Steps 12, 18, 20.

### Acceptance criteria
Major-decision prompts appear only when policy requires them. Trust indicators distinguish proposed/verified/executed, permissions are never embedded in model responses.

### Standard completion checklist
- Detailed explanatory code comments and required RobloxAI banner in every new Python file.
- Deterministic tests plus live demonstration where relevant.
- Full local regression suite passes; GitHub code is pushed **only afterward**.
- Update issue with actual results and close once verified.

### Roadmap
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). New discoveries can be inserted using dotted step numbers, e.g., `Step 25.1`.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
