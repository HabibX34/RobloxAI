# [Step 1] Context Manager v0.1

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#4](https://github.com/HabibX34/RobloxAI/issues/4) |
| Roadmap step | 1 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:31:59 +0300 |
| Last updated | 2026-10-26 02:34:57 +0300 |
| Closed | 2026-10-26 02:34:57 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`ContextManager` reserves capacity for the answer and a safety margin before selecting prompt input. Its default 8,192-token window, 4,096-token output allowance and 384-token margin leave 3,712 estimated input tokens. The estimator uses three characters per token by default. It checks that the system prompt and current user request fit, then considers project memory, recent conversation and supplied Studio context.

History selection walks backward from the newest turns and renders retained turns chronologically. Optional context can be omitted, and the returned diagnostics identify omitted sections and estimated usage. An oversized mandatory request raises `ContextBudgetError`. Prompt selection leaves stored conversation records intact.

## Acceptance and follow-on work

The issue records nine dedicated tests. Steps 2 and 3 connect the manager to chat and the CLI. Exact model tokenization and persistent summaries are separate enhancements. Step 21 must keep summary provenance alongside the original messages.

## Source code and evidence

- [server/app/assistant/context_manager.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/assistant/context_manager.py)
- [server/tests/test_context_manager.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/tests/test_context_manager.py)

## Related issues

- [#5 Step 2 ChatService ↔ Context Manager integration](Step_02_issue-005_chatservice-context-manager-integration.md)
- [#6 Step 3 Activate Context Manager in the CLI](Step_03_issue-006_activate-context-manager-in-the-cli.md)
- [#2 Step 21 Persistent conversation summarization with optional local model](../open_issues/Step_21_issue-002_persistent-conversation-summarization-with-optional-local-model.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: COMPLETED — locally verified

### Goal
Bounded prompt assembly, mandatory system/user content, history selection, estimated input/output budget and omission diagnostics.

### Verification
9 ContextManager tests passed locally; baseline integrated into the later suite.

### Completion guard
- All existing and new tests passed in the developer's local environment.
- The developer reports GitHub was pushed after successful local checks.
- This step does **not** imply that Roblox Studio execution has been enabled.
- File-header and detailed code comments are project requirements.

### Relationships
See the [master numbered roadmap](https://github.com/HabibX34/RobloxAI/issues/3). Future insertion uses dotted numbers such as Step 1.1 without renumbering existing steps.

**Acceptance:** working local implementation, green full suite, and an explicitly recorded checkpoint.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
