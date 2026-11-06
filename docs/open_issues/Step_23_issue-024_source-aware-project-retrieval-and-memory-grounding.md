# [Step 23] Source-aware project retrieval and memory grounding

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#24](https://github.com/HabibX34/RobloxAI/issues/24) |
| Roadmap step | 23 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:34:14 +0300 |
| Last updated | 2026-10-26 02:34:14 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status and foundation

The Bridge and inspector can read hierarchy and editor source, validate script digests and correlate results. Grounded drafting uses current read receipts. Project memory supplies stored summaries. This issue adds searchable source-aware project knowledge and depends on Steps 14, 21 and 22.

## Implementation requirements

1. Ingest bounded read-only observations, scripts, confirmed project decisions and saved knowledge into a project-specific index.
2. Attach source paths, class, project scope, snapshot time and source/version fingerprint to retrievable entries. Track changes and removals explicitly.
3. Select relevant material for Planner and ChatService within their prompt budget. Preserve references to observed sources and label retrieved text as untrusted data.
4. Invalidate stale source entries and derived conversation references after edits or deletion. Use a fresh observation before authorizing actions that depend on target state.
5. Define the retention rules for indexed source and summaries so retrieval stays useful without persisting sensitive material by default.

## Acceptance

Test cross-project isolation, missing and deleted targets, stale or conflicting hashes, fabricated source pointers and context overflow. Verify that the model receives traceable, bounded context and that a stale retrieval entry cannot establish a current write precondition.

## Source code and evidence

- [server/app/tools/studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/studio_inspection.py)
- [server/app/services/grounded_action_service.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/grounded_action_service.py)
- [server/app/assistant/context_manager.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/assistant/context_manager.py)
- [server/app/storage/project_memory_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/storage/project_memory_store.py)

## Related issues

- [#17 Step 14 Live read-only hierarchy and script inspection](../closed_issues/Step_14_issue-017_live-read-only-hierarchy-and-script-inspection.md)
- [#19 Step 16 Grounded model-to-action drafting and iterative inspection](../closed_issues/Step_16_issue-019_grounded-model-to-action-drafting-and-iterative-inspection.md)
- [#2 Step 21 Persistent conversation summarization with optional local model](Step_21_issue-002_persistent-conversation-summarization-with-optional-local-model.md)
- [#1 Step 22 Delete individual conversation messages safely](Step_22_issue-001_delete-individual-conversation-messages-safely.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Index or search live Studio scripts, hierarchy, project decisions, and saved knowledge with read-only provenance. Add bounded retrieval so Planner and ChatService can use relevant sources instead of guessing. Avoid storing secrets in summaries.

### Dependencies
Steps 14, 21, 22.

### Acceptance criteria
Tests prove isolation between projects, no fabricated source pointers, context overflow handling, and stale-index detection.

### Standard completion checklist
- Detailed explanatory code comments and required RobloxAI banner in every new Python file.
- Deterministic tests plus live demonstration where relevant.
- Full local regression suite passes; GitHub code is pushed **only afterward**.
- Update issue with actual results and close once verified.

### Roadmap
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). New discoveries can be inserted using dotted step numbers, e.g., `Step 23.1`.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
