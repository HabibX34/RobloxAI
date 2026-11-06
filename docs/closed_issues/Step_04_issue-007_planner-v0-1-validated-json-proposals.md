# [Step 4] Planner v0.1 — validated JSON proposals

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#7](https://github.com/HabibX34/RobloxAI/issues/7) |
| Roadmap step | 4 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:32:05 +0300 |
| Last updated | 2026-10-26 02:35:04 +0300 |
| Closed | 2026-10-26 02:35:04 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`Planner` requests structured JSON from the configured local model. The schema carries a goal, assumptions, open questions and ordered steps. Each step has a sequential ID, kind, description and dependencies on earlier IDs. Supported kinds are inspect, design, implement, test and review.

The parser validates the schema version, exact fields, step limits and dependency graph. It rejects duplicate keys, invalid kinds, forward references and other malformed input. A valid response produces an immutable proposal. Later controllers own review and dispatch.

## Acceptance and follow-on work

The issue records 36 new tests, 97 full-suite tests and a developer-reported Ollama demonstration using `gpt-oss:20b`. Step 5 adds project-aware context. Step 19 uses proposals in the grounded inspection workflow and still needs the complete autonomous loop.

## Source code and evidence

- [server/app/assistant/planner.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/assistant/planner.py)

## Related issues

- [#8 Step 5 Planner v0.2 — project-aware /plan CLI](Step_05_issue-008_planner-v0-2-project-aware-plan-cli.md)
- [#9 Step 6 Orchestrator v0.1 — proposals and read-only reviews](Step_06_issue-009_orchestrator-v0-1-proposals-and-read-only-reviews.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](../open_issues/Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: COMPLETED — locally verified

### Goal
Use local Ollama for structured plans with strict schema/step dependency validation and no execution.

### Verification
36 new tests passed; 97 total local tests. Live gpt-oss:20b planner demonstrated.

### Completion guard
- All existing and new tests passed in the developer's local environment.
- The developer reports GitHub was pushed after successful local checks.
- This step does **not** imply that Roblox Studio execution has been enabled.
- File-header and detailed code comments are project requirements.

### Relationships
See the [master numbered roadmap](https://github.com/HabibX34/RobloxAI/issues/3). Future insertion uses dotted numbers such as Step 4.1 without renumbering existing steps.

**Acceptance:** working local implementation, green full suite, and an explicitly recorded checkpoint.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
