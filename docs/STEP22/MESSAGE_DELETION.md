# Step 22 — Delete one conversation message

Implemented 18 November 2026. This control permanently removes one selected
SQLite message record. Context omission and summarization do not delete raw
messages; this command does.

```text
/messages
/messages 19
/delete-message 19
```

Use the stable **message ID**, not its position in a displayed list. The
command previews the conversation, role, project, character count and text,
then requires the exact phrase `DELETE 19`. Blank input, `y`, `yes` or a
different ID cancels. Automatic action approval never bypasses this prompt.
The existing `/delete N` command still selects an entire conversation.

The store binds deletion to both conversation ID and message ID. Its write
transaction also checks the preview fingerprint; if text changed after the
preview, nothing is deleted. Unknown IDs and IDs in another conversation are
rejected without changing any messages.

Deleting or editing a message invalidates conversation summaries in the same
transaction. The next prompt refreshes message records from SQLite instead
of trusting a cached history. A model response that finishes after its source
history changed is refused before either half of the new turn is saved.
This prevents an in-flight response or stale summary from restoring deleted
content. Text independently retained in another message or confirmed project
memory is a separate source; project memory is not overwritten by deletion.

Other messages keep their IDs, roles, timestamps, project tags and exact text.
Other conversations and confirmed project memories are unchanged. Message
listing, preview and deletion do not call Ollama. Restart retains the result.

The focused acceptance group passed **109 tests**, including exact deletion,
restart, wrong-scope IDs, changed previews, cancellation, cache refresh,
summary invalidation, concurrent generation and real CLI wiring. Resource
warnings are errors in that run. Full Windows regression passed **4,660
tests**, **20 skips** and **214 subtests** in **201.98 seconds**. See the
[development log](../DEVELOPMENT_LOG.md) and
[summary guide](../STEP21/CONVERSATION_SUMMARIES.md) for derived-memory behavior.
