# [Step 22] Delete individual conversation messages safely

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#1](https://github.com/HabibX34/RobloxAI/issues/1) |
| Roadmap step | 22 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-25 01:31:46 +0300 |
| Last updated | 2026-10-26 02:34:47 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status and foundation

SQLite assigns a stable message ID to each row. Current history reads expose message content and roles. The chat CLI can clear history or delete an entire conversation. This issue adds exact single-message deletion and depends on Step 21 summary invalidation.

## Implementation requirements

1. Expose the stable message ID in conversation history. Use it in selection and confirmation so insertion or ordering changes cannot move deletion to another row.
2. Add a scoped store operation that checks both conversation and message ID and deletes exactly one matching message. Return a clear outcome for unknown or mismatched IDs.
3. Coordinate deletion and invalidation of covering summaries in the same durable boundary. Update cached conversation history after commit and recover consistency after restart.
4. Add an explicit message list, exact deletion preview and confirmation to the CLI. Preserve the existing whole-conversation command.
5. Keep deletion deterministic and local. Confirmation and cancellation belong to the trusted application flow, independent of model generation and discretionary autonomy settings.

## Acceptance

Verify exact deletion, restart persistence, cancellation, cross-conversation refusal and preservation of unrelated messages and project memory. Include a regression test where a summary covers the deleted message and a later prompt build excludes that invalidated summary.

## Source code and evidence

- [server/app/storage/conversation_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/storage/conversation_store.py)
- [server/app/assistant/chat_service.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/assistant/chat_service.py)
- [server/test_chat_service.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/test_chat_service.py)

## Related issues

- [#2 Step 21 Persistent conversation summarization with optional local model](Step_21_issue-002_persistent-conversation-summarization-with-optional-local-model.md)
- [#5 Step 2 ChatService ↔ Context Manager integration](../closed_issues/Step_02_issue-005_chatservice-context-manager-integration.md)
- [#24 Step 23 Source-aware project retrieval and memory grounding](Step_23_issue-024_source-aware-project-retrieval-and-memory-grounding.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

**Status: PLANNED** · Depends on Step 21 conversation summary provenance/invalidation and existing SQLite message IDs. Preserve existing issue discussion. 

**Important:** deletion is permanent; summaries must be invalidated and cannot resurrect deleted content. The normal auto-approval setting must not turn a vague user command into silent message deletion.

See [master numbered roadmap](https://github.com/HabibX34/RobloxAI/issues/3).

---

## Goal
Allow users to delete one selected message without clearing an entire conversation.

## Design
- Add a stable `message_id` to message-list/read APIs; existing SQLite messages already have a primary key but `get_history()` currently returns only role and content.
- Add a scoped `delete_message(conversation_id, message_id)` store operation and a `ChatService` wrapper that keeps its in-memory history consistent.
- Add CLI commands such as `/messages` and `/delete-message N` with a preview and explicit confirmation; avoid changing `/delete N` semantics.
- Make deletion clearly distinct from *context omission* and *summarization*: deletion changes persisted data, omission changes only the prompt.
- Invalidate/rebuild any conversation summaries that refer to the deleted message before they can be reused. A deleted message must never be reintroduced from a stale summary.
- Do not overwrite project-memory summaries or change other conversations.
- Do not call Ollama to implement deletion.

## Acceptance criteria
- Deletes exactly the intended message and survives restart; all other message records remain unchanged.
- Unknown/wrong-conversation IDs are rejected safely; cancellation leaves storage untouched.
- Subsequent prompts and summaries cannot contain deliberately deleted message contents unless they still occur independently in retained messages.
- Unit and integration tests include deletion, persistence, cache synchronization, stale summary invalidation, confirmation, and error paths.
- Preserve the user's local-first workflow: no code pushed until the full local suite passes.

## Status
Backlog only. No implementation or code changes yet.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
