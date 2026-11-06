# [Step 9] Trusted Action System v0.1 — validated drafts

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#12](https://github.com/HabibX34/RobloxAI/issues/12) |
| Roadmap step | 9 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:32:15 +0300 |
| Last updated | 2026-10-26 02:35:16 +0300 |
| Closed | 2026-10-26 02:35:16 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`ActionService` validates proposed hierarchy reads, script reads and script-source replacements. It binds each batch to an existing proposal, step and project. It checks supported operations, exact fields and target paths. A source replacement draft must carry bounded replacement text and the expected source SHA-256.

Each batch records the action and plan fingerprints. This makes target, parameters and replacement text part of the material later review and dispatch must revalidate.

## Acceptance and follow-on work

The issue records 134 new tests, 413 total and a dry-run demonstration. Step 10 adds exact action review. Steps 11–15 implement the read path. Step 18 tracks general write dispatch.

## Source code and evidence

- [server/app/services/action_service.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/action_service.py)

## Related issues

- [#13 Step 10 Action-Level Authorization v0.1](Step_10_issue-013_action-level-authorization-v0-1.md)
- [#14 Step 11 Trusted Studio tool interface and versioned contracts](Step_11_issue-014_trusted-studio-tool-interface-and-versioned-contracts.md)
- [#18 Step 15 Read-only executor and step prerequisite verification](Step_15_issue-018_read-only-executor-and-step-prerequisite-verification.md)
- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](../open_issues/Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: COMPLETED — locally verified

### Goal
Define inert schema-validated Studio action drafts for hierarchy inspection, reading scripts and proposed source replacement.

### Verification
134 new tests passed; 413 total local tests. Live dry run verified.

### Completion guard
- All existing and new tests passed in the developer's local environment.
- The developer reports GitHub was pushed after successful local checks.
- This step does **not** imply that Roblox Studio execution has been enabled.
- File-header and detailed code comments are project requirements.

### Relationships
See the [master numbered roadmap](https://github.com/HabibX34/RobloxAI/issues/3). Future insertion uses dotted numbers such as Step 9.1 without renumbering existing steps.

**Acceptance:** working local implementation, green full suite, and an explicitly recorded checkpoint.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
