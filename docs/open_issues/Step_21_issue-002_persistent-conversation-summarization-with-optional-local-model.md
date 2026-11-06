# [Step 21] Persistent conversation summarization with optional local model

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#2](https://github.com/HabibX34/RobloxAI/issues/2) |
| Roadmap step | 21 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-25 01:31:48 +0300 |
| Last updated | 2026-10-26 02:34:49 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status and foundation

Conversation messages already persist in SQLite. ContextManager admits recent messages within its estimated prompt budget. Project memory stores a manually maintained project summary. Step 21 adds a separate per-conversation summary lifecycle for older messages.

## Implementation requirements

1. Add a versioned summary store keyed by conversation, with source message IDs or an exact covered range, a source revision, timestamps, model/profile identity and generation status.
2. Select older eligible turns while preserving recent turns verbatim. Admit the validated summary and those turns into the existing context budget. Keep proposed decisions distinguishable from accepted requirements and recorded outcomes.
3. Configure a local summary model and an explicit fallback policy. Handle timeout, unavailable provider, invalid/oversized output and generation truncation. Replace the previous summary only after successful validation and a recheck of the covered messages.
4. Invalidate affected summaries after message edits, clear operations and Step 22 deletion. Prevent a concurrent summary refresh from restoring a snapshot of deleted text.
5. Expose summary status, review and controlled regeneration in the CLI. Keep raw messages queryable and preserve project memory as its own store.

## Acceptance

Test restart persistence, incremental coverage, failed regeneration, context overflow and isolation between conversations and projects. A successful compaction should retain useful historical decisions while the raw history remains unchanged. A failed refresh should preserve the last valid eligible summary. An invalidated summary must stay out of subsequent prompts.

## Source code and evidence

- [server/app/storage/conversation_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/storage/conversation_store.py)
- [server/app/storage/project_memory_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/storage/project_memory_store.py)
- [server/app/assistant/context_manager.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/assistant/context_manager.py)

## Related issues

- [#4 Step 1 Context Manager v0.1](../closed_issues/Step_01_issue-004_context-manager-v0-1.md)
- [#5 Step 2 ChatService ↔ Context Manager integration](../closed_issues/Step_02_issue-005_chatservice-context-manager-integration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)
- [#1 Step 22 Delete individual conversation messages safely](Step_22_issue-001_delete-individual-conversation-messages-safely.md)
- [#24 Step 23 Source-aware project retrieval and memory grounding](Step_23_issue-024_source-aware-project-retrieval-and-memory-grounding.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

**Status: PLANNED** · Depends on durable conversation history (Step 2), ContextManager (Step 1), and long-running job reliability (Step 20). Preserve original messages while summary uses bounded context.

**Important:** user-requested deletion (Step 22) must invalidate any derived summaries; summary model outputs are untrusted memory data, never tool authority.

See [master numbered roadmap](https://github.com/HabibX34/RobloxAI/issues/3).

---

## Goal
Preserve useful older conversation information when ContextManager excludes old turns from an LLM prompt, without deleting the original messages.

## Design
- Keep full original history in SQLite. Summarization is a separate, reversible view for prompt construction; `older_history` omission currently does not delete stored messages.
- Add a per-conversation summary store with summary text, covered message IDs/version, provenance, and timestamps so reruns don't silently duplicate or skip messages.
- Add a configurable dedicated summary-model profile (or allow falling back to the main local model) through existing model registry/configuration; never silently generate a summary when unavailable.
- Compact only older history, keep recent turns verbatim, and include the summary plus recent turns within the ContextManager input budget.
- Prefer factual decisions, user requirements, work completed, pending tasks, open questions and code locations; label unapproved proposals clearly.
- Do not allow a summary to automatically change confirmed project memory or authorize tools/actions.
- Handle incremental regeneration, summaries too large for budget, summary model errors, and provider `done_reason=length` without replacing the previous valid summary.
- If source messages are edited/deleted or a conversation is cleared, invalidate affected summaries before further prompt use; prevent resurrecting explicitly deleted text.
- Display summary status in the CLI and provide an optional user-controlled regenerate/review command.

## Acceptance criteria
- Long conversations preserve essential previous context in later prompts without exceeding estimated context limits.
- Raw message history remains queryable and unchanged by summarization.
- Summary provenance/coverage and invalidation tests pass, including after restart and after individual message deletion.
- Summary generation failures don't erase saved history or replace a valid summary with incomplete text.
- Separate tests verify no cross-conversation or cross-project contamination and no promotion of proposed ideas to confirmed decisions.
- All files follow the project's decorative-header and detailed-comment convention.

## Status
Backlog only. No implementation or code changes yet.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
