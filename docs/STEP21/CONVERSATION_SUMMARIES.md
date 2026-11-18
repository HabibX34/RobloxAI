# Step 21 — Conversation summaries

Implemented 18 November 2026. Summary generation is explicit, local and
separate from confirmed project memory. A generated summary is an unreviewed
derived view; all original messages remain available.

## Use the CLI

```text
/summary
/summary regenerate
/summary show
/messages
/messages 19
/summary clear
```

`regenerate` makes at most one bounded model request. It extends the exact
older-message prefix by at most 64 complete messages that fit the selected
model's estimated input budget. Repeat it when status reports older messages
not yet summarized. Existing complete coverage returns the saved version
without another model call. Nothing runs automatically at startup or on chat.

Eight recent messages remain verbatim candidates for the chat prompt. The
context manager admits the summary whole after selecting recent messages;
an oversized summary is omitted and reported by `/context`. The current
request and system instructions are never truncated to fit it. Token counts
remain character-based estimates, as in the existing ContextManager.

`/summary show` displays version, covered stable message IDs, model,
timestamp and unreviewed provenance. Use `/messages ID` to review the original
source. `/summary clear` requires `CLEAR SUMMARY`; it removes only this
derived view. Raw history and confirmed project memory remain separate.

## Model configuration

`config/settings.toml` selects `summaries.profile = "conversation-summary"`.
That profile in `config/models.toml` uses the already selected local
`ministral-3:14b` model with separate generation/output settings. It does not
download models. An unavailable model produces a visible error and preserves
the previous valid summary.

To use another installed local model, select its configured profile. To use
the main model's settings, explicitly select `profile = ""` and
`fallback_to_main = true`. Unknown profiles or impossible budgets fail
configuration validation. Setting `enabled = false` disables generation and
summary inclusion in chat; stored views remain available for review/clearing.

## Storage and scope

The existing SQLite database gains `messages.project_key` and a
`conversation_summaries` table. Existing message IDs, content, roles and
timestamps are preserved. Historical messages receive unassigned scope;
the application does not guess which project they belonged to.

New messages are tagged with the selected project, using a normalized key.
Chat and summary context use only that project in that conversation. Select
`/project off` to use unassigned history. `/history` and `/messages` still let
you inspect all original records in the conversation. Selecting another
project does not move or relabel messages.

A summary records its exact source ID prefix, SHA-256 consistency digest,
monotonic stored version, local model, creation time and
`model_generated_unreviewed` provenance. Every generated note must cite IDs
from that prefix. Requirements/decisions require a user-message citation;
assistant suggestions remain unapproved proposals and reported work remains
unverified. This validates source membership and structure, not semantic
truth. Review the cited messages before relying on a model's interpretation.
No summary can grant tool authority or update confirmed project memory.

## Failure and deletion behavior

Generation runs outside a database transaction. Saving reserves a write
transaction and rechecks exact source bytes/IDs and the previous summary
version. Source edits/deletions or a competing summary change reject a late
candidate. SQLite triggers invalidate derived summaries atomically with
message edits/deletions, including changes through another connection.

Incomplete output (`done_reason=length`), model failures, invalid JSON,
fabricated source IDs, invalid note categories and oversized summaries do
not replace a valid saved view. A complete message that cannot fit is refused
without truncating it or claiming it was summarized. See
[individual deletion](../STEP22/MESSAGE_DELETION.md) for the complementary
permanent-record control.

## Validation

The focused storage/chat/CLI/configuration group passed **109 tests** with
ResourceWarning and unraisable-exception warnings treated as errors. The
[live local-model fixture](../evidence/2026-11-18/local-summary-smoke.json)
summarized four older messages, preserved eight recent messages, used an
estimated 2,156 total tokens, and invalidated the view after source deletion.
Full Windows regression passed **4,660 tests**, with **20 skips** and **214
passing subtests** in **201.98 seconds**. See the
[retained output](../evidence/2026-11-18/windows-full-suite.txt).
