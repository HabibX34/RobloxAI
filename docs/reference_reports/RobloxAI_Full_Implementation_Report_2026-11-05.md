# ROBLOXAI — Full Implementation and Remaining Work Report

**Prepared:** 5 November 2026, Asia/Riyadh  
**Repository inspected:** [HabibX34/RobloxAI](https://github.com/HabibX34/RobloxAI)  
**Branch:** `main`  
**Pinned source commit:** [`f4803b3708eb5174becbc2be88eccffc15b5b6f3`](https://github.com/HabibX34/RobloxAI/commit/f4803b3708eb5174becbc2be88eccffc15b5b6f3) — `I3G Fault Coverage & Evidence — v0.1`  
**Commit time:** 4 November 2026, 22:55:14 Asia/Riyadh / 19:55:14 UTC.

This report describes the code, issue stages, issue discussion, and documentation actually available on GitHub at the pinned commit. It separates working implementation, accepted laboratory work, offline models, planned features, and empty scaffolding. Recommendations below are identified as remaining design or implementation work; they are not claims that those features already exist.

## Contents

1. [Current project position](#1-current-project-position)
2. [Scope, evidence, and interpretation](#2-scope-evidence-and-interpretation)
3. [Complete roadmap status](#3-complete-roadmap-status)
4. [Existing foundations and configuration](#4-existing-foundations-and-configuration)
5. [Completed Steps 1–17](#5-completed-steps-117)
6. [Step 18: complete implementation breakdown](#6-step-18-complete-implementation-breakdown)
7. [What is still required to finish Step 18](#7-what-is-still-required-to-finish-step-18)
8. [Planned Steps 19–28](#8-planned-steps-1928)
9. [Unfinished scaffolding and engineering gaps](#9-unfinished-scaffolding-and-engineering-gaps)
10. [Validation record and checks for this report](#10-validation-record-and-checks-for-this-report)
11. [Documentation discrepancies](#11-documentation-discrepancies)
12. [Recommended implementation sequence](#12-recommended-implementation-sequence)
13. [Source and CLI inventory](#13-source-and-cli-inventory)
14. [Empty-file inventory](#14-empty-file-inventory)
15. [Test-file inventory](#15-test-file-inventory)
16. [Primary references](#16-primary-references)

## 1. Current project position

ROBLOXAI currently has a substantial Python implementation for local-model chat, persistent conversations, manually maintained project memory, bounded context construction, structured planning, proposal review, exact-action authorization, policy evaluation, authenticated read-only Studio communication, grounded read-action drafting, change previews, backups, and carefully isolated write experiments.

It is **not yet the complete autonomous Roblox development system described by the roadmap**. The central unfinished boundary is Step 18: taking an authorized action all the way through a sufficiently trustworthy, bounded Studio mutation and recovery path suitable for general use. Later stages for autonomous iteration, durable jobs, conversation summaries, individual-message deletion, source retrieval, automated Studio tests, the full Studio UI, integrated observability, broad hardening, and release acceptance remain open.

| Area | Current implementation | Important limit |
| --- | --- | --- |
| Local assistant | Ollama-backed chat and structured planning | No completed autonomous development run loop |
| Persistence | SQLite conversation/message history and project-memory summaries | No durable orchestration jobs or provenance-aware conversation summaries |
| Context | Conservative character-based admission and omission diagnostics | No exact model tokenizer; omission does not summarize old history |
| Reviews | Plan/step approval and exact-action human authorization | Review records alone do not execute tools |
| Policy | Operation classification, trusted scopes, cancellation and action/retry/time budgets | Policy classification does not create a general Studio writer |
| Studio reads | Authenticated localhost Bridge, hierarchy inspection, editor-source reads and local hash validation | Results remain authenticated plugin reports, not independent platform identity attestation |
| Grounding | Model drafts bounded reads from current trusted read receipts | No model-controlled write path |
| Change preparation | Exact source previews, diffs, fresh-read conflict checks and opt-in backups | Preview verification is not an atomic mutation fence |
| Restricted writes | Human-operated sandbox and two-target scoped CAS laboratories | Disposable targets only; general/model/production writing remains disabled |
| Recovery | Durable journals, lock/quarantine handling, read-only audit and supervised recovery evidence | No automatic retry, automatic rollback, or proven atomic crash fence |
| Current v2 work | Offline session/epoch/wire models, disabled idle-only shadow transport, snapshots, role correlation, lifecycle faults and I3G coverage reports | No live v2 command delivery |
| General backend API | Empty entrypoint and route files | README examples do not establish working `/api/chat` endpoints |
| C++ engine | Directory and file placeholders | All 12 tracked C++ engine/build files are empty |
| Full Studio product UI | Planned modular controllers/readers/panels | Existing standalone lab widgets are not the finished chat/development panel |

At the issue level, **17 of 28 numbered stages are closed, Step 18 is open and partially implemented, and Steps 19–28 are planned**. This is a stage count, not a percentage of engineering effort: Step 18 has accumulated many substantial sub-stages and later stages vary greatly in size.

The newest code is **I3G**, while the checked-in Step 18.5 documentation still describes **I3F** as its latest accepted Windows checkpoint. I3G must therefore be reported as code present, with its validation status distinguished from the earlier documented Windows acceptance.

## 2. Scope, evidence, and interpretation

### 2.1 What was inspected

The connected GitHub repository search for ROBLOX/ROBLOXAI returned one matching repository: `HabibX34/RobloxAI`. One branch, `main`, was returned. This report covers that repository, including its backend and Studio-plugin directories; it does not invent additional repositories.

The inspection covered:

- The complete, non-truncated repository tree: **364 tracked files**.
- **239 nonempty text files**, including application code, developer CLIs, tests, Lua candidates, configuration, and documentation. Their reconstructed bytes were checked against the repository's Git blob hashes.
- **219 nonempty Python files** parsed for definitions and source inventory; **62** are under `server/app/`, totaling **16,690 source lines** at this snapshot.
- **114** Python test modules under `server/tests/`.
- **90 zero-byte files**, distinguished from working code.
- All **29 issues**, including the master roadmap and all 28 numbered stages.
- All **33 comments** on the active Step 18 issue.
- All four files in `docs/step18_5/`.
- Current commit metadata, branch listing, release listing, and GitHub Actions run listing. The Actions listing returned **0 runs** and the release listing was empty.

Compiled Python caches, IDE metadata contents, and database contents were not used as implementation evidence. Existing database files establish that tracked database artifacts exist; they do not substitute for reading the store implementation or running acceptance tests.

### 2.2 How status was assigned

| Label used in this report | Meaning |
| --- | --- |
| Complete / accepted | The roadmap stage is closed or a later issue update explicitly records acceptance, with supporting implementation present |
| Accepted laboratory milestone | A narrowly scoped experiment or controlled lab path was reported verified; this does not complete the broader production stage |
| Accepted offline | Models or in-process/fake-plugin checks were accepted; live Studio behavior is a separate question |
| Code present | Implementation is checked into the inspected commit, without assuming unrecorded acceptance |
| Planned | An open roadmap issue defines future work; the full intended capability is not implemented |
| Scaffold | A file/path exists but contains no implementation |

Several closed issues still start with an old `Status: PLANNED` or `IN PROGRESS` heading. Their later final-verification sections, actual GitHub closed state, and present source are the appropriate evidence for completed Steps 11–17. Conversely, a prepared ZIP or an expected future test count is not a successful full-suite result.

### 2.3 Evidence boundaries

Repository code, recorded Windows pytest results, fake-plugin HTTP tests, actual plugin-reported observations, and independent identity/atomicity guarantees are different evidence categories. For example:

- A successful fake-plugin HTTP test exercises the Python HTTP implementation, not Roblox Studio's editor.
- A source hash returned by an authenticated Studio plugin is a consistency observation; it does not independently attest the actual Studio process/place.
- A journal ending in `observed_expected` records a later observation of baseline source. It does not prove that a previously queued command was never delivered.
- `queued` means neither definitely delivered nor definitely undelivered.
- A short liveness lease narrows stale-command exposure but does not prove atomic revocation if the Python process dies after the last successful probe.

These distinctions determine the remaining work; they are not merely wording preferences.

## 3. Complete roadmap status

The **step number** and **GitHub issue number** are separate identifiers. In particular, Step 21 is issue #2 and Step 22 is issue #1.

| Step | GitHub issue | Stage | Current status | Present capability / remaining boundary |
| --- | --- | --- | --- | --- |
| 1 | [#4](https://github.com/HabibX34/RobloxAI/issues/4) | Context Manager v0.1 | Complete, closed | Estimated bounded prompt construction |
| 2 | [#5](https://github.com/HabibX34/RobloxAI/issues/5) | ChatService/context integration | Complete, closed | Optional context budgeting preserves existing persistence |
| 3 | [#6](https://github.com/HabibX34/RobloxAI/issues/6) | CLI context activation | Complete, closed | Model-configured context manager and `/context` |
| 4 | [#7](https://github.com/HabibX34/RobloxAI/issues/7) | Validated JSON Planner | Complete, closed | Structured, non-executing development plans |
| 5 | [#8](https://github.com/HabibX34/RobloxAI/issues/8) | Project-aware Planner/CLI | Complete, closed | Context/history/project memory and `/plan` |
| 6 | [#9](https://github.com/HabibX34/RobloxAI/issues/9) | Proposal Orchestrator | Complete, closed | Temporary proposal registry and dependency review |
| 7 | [#10](https://github.com/HabibX34/RobloxAI/issues/10) | Plan Approval System | Complete, closed | Explicit fingerprinted human decisions |
| 8 | [#11](https://github.com/HabibX34/RobloxAI/issues/11) | Orchestrator review integration | Complete, closed | Approval lifecycle attached to proposals |
| 9 | [#12](https://github.com/HabibX34/RobloxAI/issues/12) | Trusted action drafts | Complete, closed | Strict inert hierarchy/read/source-replacement descriptions |
| 10 | [#13](https://github.com/HabibX34/RobloxAI/issues/13) | Action-level authorization | Complete, closed | Separate review of exact registered action |
| 11 | [#14](https://github.com/HabibX34/RobloxAI/issues/14) | Versioned Studio contracts | Complete, closed | Strict read request/result schema and correlation |
| 12 | [#15](https://github.com/HabibX34/RobloxAI/issues/15) | Autonomy/risk policy | Complete, closed | Routine/review/blocked classification and bounded accounting |
| 13 | [#16](https://github.com/HabibX34/RobloxAI/issues/16) | Studio/local Bridge | Complete, closed | Authenticated loopback pairing and transport |
| 14 | [#17](https://github.com/HabibX34/RobloxAI/issues/17) | Live read-only inspection | Complete, closed | Hierarchy and editor-source reads with digest validation |
| 15 | [#18](https://github.com/HabibX34/RobloxAI/issues/18) | Trusted read-only executor | Complete, closed | Exact read dispatch and evidence-based inspect completion |
| 16 | [#19](https://github.com/HabibX34/RobloxAI/issues/19) | Grounded action drafting | Complete, closed | Model proposes only observed/allowed read targets |
| 17 | [#20](https://github.com/HabibX34/RobloxAI/issues/20) | Previews, hashes, backups | Complete, closed | Immutable source diffs, conflict checks and inert rollback design |
| 18 | [#21](https://github.com/HabibX34/RobloxAI/issues/21) | Trusted write dispatch | **Open, partial** | Extensive simulation, scoped labs and recovery; no general production/model writer |
| 19 | [#22](https://github.com/HabibX34/RobloxAI/issues/22) | Autonomous run loop | Planned, open | Integrate inspect → plan → bounded action → test → diagnose |
| 20 | [#23](https://github.com/HabibX34/RobloxAI/issues/23) | Durable jobs/checkpoints | Planned, open | Persist orchestration state and resume without replay |
| 21 | [#2](https://github.com/HabibX34/RobloxAI/issues/2) | Conversation summaries | Planned, open | Provenance-aware persistent summaries and optional local summary model |
| 22 | [#1](https://github.com/HabibX34/RobloxAI/issues/1) | Delete individual messages | Planned, open | Stable exposed IDs, exact deletion, cache/summary invalidation |
| 23 | [#24](https://github.com/HabibX34/RobloxAI/issues/24) | Project retrieval/grounding | Planned, open | Search/index Studio source and knowledge with freshness/provenance |
| 24 | [#25](https://github.com/HabibX34/RobloxAI/issues/25) | Studio tests/repair loop | Planned, open | Trusted test execution, diagnostics and bounded repair iteration |
| 25 | [#26](https://github.com/HabibX34/RobloxAI/issues/26) | Full Studio plugin UI | Planned, open | Chat, plans, diffs, progress, decisions and stop controls |
| 26 | [#27](https://github.com/HabibX34/RobloxAI/issues/27) | Observability/privacy/limits | Planned, open | End-to-end provenance, retention/redaction and resource accounting |
| 27 | [#28](https://github.com/HabibX34/RobloxAI/issues/28) | Broad security hardening | Planned, open | Integrated adversarial, race, replay and recovery testing |
| 28 | [#29](https://github.com/HabibX34/RobloxAI/issues/29) | Integrated release acceptance | Planned, open | Reproducible complete workflow, documented limits and validated release |

The roadmap issue is [#3](https://github.com/HabibX34/RobloxAI/issues/3). Its checkbox state usefully identifies the completed numbered stages, but its headline test count and description of writing predate much of Step 18.5.

## 4. Existing foundations and configuration

### 4.1 Configuration resolution

[server/app/core/config.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/config.py) reads [config/settings.toml](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/settings.toml) and [config/models.toml](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/models.toml) using Python's `tomllib`. It rejects missing TOML files, invalid TOML, missing model profiles, an absent active profile, an unknown active-profile name, and a selected profile without a model identifier. It copies the chosen profile so resolution does not modify the parsed original. Model-profile generation values override global generation defaults.

The resolved configuration separates app, LLM, assistant, context, generation, hardware and storage settings. For Ollama, the configured base URL is used when present; the environment fallback is considered when that key is absent. `_merge_dicts` exists but is described as unused. `get_config_value` supplies simple section/key lookup with a default.

At this commit the selected profile is **`gpt-oss-20b`**, whose model identifier is **`gpt-oss:20b`**. The settings specify Ollama at `http://127.0.0.1:11434`, a 300-second request timeout, `require_approval = true`, default mode `auto`, and a maximum of 10 actions per response. This is repository configuration, not proof that a specific model is installed or running on the developer's PC.

| Profile | Configured model | Context (`num_ctx`) | Output limit (`num_predict`) |
| --- | --- | --- | --- |
| `gpt-oss-20b` — active | `gpt-oss:20b` | 8,192 | 4,096 |
| `ornith-35b` | `ornith-1.5:35b` | 4,096 | 1,200 |
| `gemma4-31b` | `gemma4:31b` | 4,096 | 1,200 |
| `qwen` | `qwen3.8` | 4,096 | 1,200 |

All four profiles specify temperature 0.2, top-p 0.9, and seed -1. Configuration includes hardware preferences such as `gpu_mode` and `num_threads`; their presence does not establish an implemented custom GPU scheduler, C++ inference engine, or CPU/GPU optimization layer.

### 4.2 Ollama provider

[server/app/llm/ollama_provider.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/ollama_provider.py) implements a reusable `requests.Session` client. `health_check()` calls `/api/tags`; generation calls `/api/generate` with a prompt, optional separate system prompt, supported generation options, and `stream: False`.

The provider validates a nonblank prompt, reports request timeouts and HTTP/connection failures through `OllamaProviderError`, rejects malformed/non-object JSON, surfaces explicit Ollama errors, and rejects empty/non-string responses. A `done_reason` of `length` is rejected as potentially incomplete instead of silently treating truncated output as complete. `close()` releases the HTTP session.

This is a working local HTTP inference adapter. Streaming generation, a functioning alternate C++ provider, an extensible implemented model registry, and provider-level benchmark orchestration are not established by the empty companion files in `server/app/llm/`.

### 4.3 Conversation storage and chat lifecycle

[server/app/storage/conversation_store.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/conversation_store.py) implements SQLite `conversations` and `messages` tables. Conversations have an ID, title and creation timestamp; messages have an autoincrementing `message_id`, owning conversation ID, constrained user/assistant role, content and timestamp. Store operations create conversations, add messages, return ordered history, list conversations, clear history, and delete an entire conversation. The deletion path enables SQLite foreign-key cascade behavior.

[server/app/assistant/chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/chat_service.py) wraps the store and model provider, maintains loaded conversations and an active conversation, supports switching, and retains at least one conversation when using its conversation-deletion workflow. It can select an active project and read that project's saved memory. It supports both legacy prompt assembly and the optional ContextManager path.

On a successful turn, ChatService generates a nonblank assistant response, persists the user and assistant messages, and updates cached history. Provider failures or empty responses do not count as successful assistant turns. The current code performs the two message inserts through separate store calls; a single atomic persistence operation for a complete turn would be a useful later reliability improvement if crash consistency between those inserts is required.

Whole-history clear and whole-conversation deletion already exist. **Deleting one selected message does not**: the history API currently exposes role/content rather than stable message IDs, which is why Step 22 remains necessary.

### 4.4 Project memory

[server/app/storage/project_memory_store.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/project_memory_store.py) implements the SQLite `project_memories` table, with a case-insensitive project-name primary key, summary text and update timestamp. It saves, retrieves, lists and deletes project-memory entries. ChatService can inject the selected project's summary into its prompt.

This is persistent, manually maintained project-summary memory. It is not the future per-conversation summarizer, automatic source index, retrieval engine, job database, or a source of tool permissions. Keeping these roles separate is essential for Steps 20–23.

### 4.5 Existing interactive CLI

The principal chat CLI is currently in the unusually named [server/test_chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/test_chat_service.py). Its implemented commands include `/help`, `/context`, `/plan`, `/new`, `/conversations`, `/switch`, `/history`, `/clear`, `/delete`, `/projects`, `/project`, `/memory`, and `/memory-save`. It constructs the configured model provider, context manager and planner; displays context diagnostics; and exposes conversation/project-memory workflows.

Additional `server/try_*.py` CLIs demonstrate individual services and restricted lab flows. They are valuable engineering entrypoints, but they do not amount to one integrated production application or a finished API. Moving the chat entrypoint to a clearly named application module is a packaging/documentation task, not a missing core chat implementation.

## 5. Completed Steps 1–17

### Step 1 — Context Manager v0.1

**Issue:** [#4](https://github.com/HabibX34/RobloxAI/issues/4). **Source:** [server/app/assistant/context_manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/context_manager.py).

Implemented behavior:

- Validates positive integer context/output settings and a nonnegative margin; rejects booleans masquerading as integer settings.
- Reserves output capacity and a safety margin before admitting input. Defaults are 8,192 total tokens, 4,096 output tokens, 384 safety tokens, and 3 characters per estimated token; the default input allowance is consequently 3,712 estimated tokens.
- Always preserves the mandatory system prompt and current user request. If they cannot fit, it raises `ContextBudgetError` instead of silently removing them.
- Considers selected project, saved memory, recent history, hierarchy and script context as optional data. Whole optional sections are omitted when they cannot fit.
- Selects recent messages from newest backward, then renders retained history in chronological order. When the next older message cannot fit, it records `older_history` and stops extending that history window.
- Marks supplied context as data and labels Studio source/hierarchy as untrusted data.
- Returns `ContextResult` with the assembled prompt, estimated input/total tokens and omitted-section diagnostics. The system prompt is counted while still supplied separately to the provider.

**Recorded acceptance:** 9 ContextManager tests. **Remaining limitation:** the estimate is character-based, not a tokenizer guarantee. Context omission preserves raw stored messages and creates no summary. Exact tokenization and persistent historical summaries are distinct later enhancements.

### Step 2 — ChatService ↔ Context Manager integration

**Issue:** [#5](https://github.com/HabibX34/RobloxAI/issues/5). **Sources:** [server/app/assistant/chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/chat_service.py), [server/tests/test_chat_service_context_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_chat_service_context_integration.py).

ChatService accepts an optional ContextManager, uses it with the system prompt, current message, bounded recent history, selected project and saved project memory, and exposes its last context diagnostics. Omitting the manager retains the legacy prompt path. Storage responsibilities remain in the existing store rather than being moved into prompt construction.

**Recorded acceptance:** 5 new integration tests; 56 full-suite tests at that historical checkpoint. **Remaining limitation:** this integration does not automatically retrieve Studio source or summarize old messages. It also applies a recent-history-turn bound before ContextManager makes its own budget selection.

### Step 3 — Activate Context Manager in the CLI

**Issue:** [#6](https://github.com/HabibX34/RobloxAI/issues/6). **Sources:** [server/test_chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/test_chat_service.py), [server/tests/test_cli_context_manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_cli_context_manager.py).

The CLI constructs the manager from the resolved model context/output configuration, injects it into chat, and provides `/context` to inspect configured capacity and the most recent selection diagnostics. This makes the tested library feature part of the actual local chat workflow.

**Recorded acceptance:** 5 new CLI tests; 61 total. **Remaining limitation:** diagnostic output is local CLI functionality, not a full Studio context-management panel or a model-aware token counter.

### Step 4 — Planner v0.1: validated JSON proposals

**Issue:** [#7](https://github.com/HabibX34/RobloxAI/issues/7). **Source:** [server/app/assistant/planner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py).

The Planner requests one structured response through the local provider and parses a strict schema containing `schema_version`, `goal`, `assumptions`, `open_questions`, and `steps`. Each step has `id`, `title`, `description`, `kind`, and `depends_on`. Supported kinds are `inspect`, `design`, `implement`, `test`, and `review`.

Validation rejects unknown/missing fields, duplicate JSON keys, nonfinite JSON constants, malformed content, invalid sizes, unsupported schema versions, invalid kinds, duplicate dependencies, and dependencies that do not refer to earlier steps. Sequential IDs must be `S1`, `S2`, and so on. This ordered-dependency rule prevents cycles and forward references. The default maximum is 8 steps, with a constructor upper bound of 30.

Plans and steps are immutable data structures. A validated plan's status remains `proposed`. Generation does not run scripts, execute plan steps, approve the plan, or dispatch Studio actions.

**Recorded acceptance:** 36 new tests; 97 total; a local `gpt-oss:20b` demonstration. **Remaining limitation:** the Planner is a structured proposal generator, not Step 19's autonomous executor.

### Step 5 — Planner v0.2: project-aware `/plan`

**Issue:** [#8](https://github.com/HabibX34/RobloxAI/issues/8). **Sources:** Planner and CLI, with [server/tests/test_planner_context_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_planner_context_integration.py) and [server/tests/test_cli_planner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_cli_planner.py).

Planning can use the bounded context builder, active project, saved project memory and recent conversation. The CLI exposes `/plan` and displays the resulting validated proposal. Prompt budgeting and persistence remain separate: making a plan does not overwrite project memory or alter raw conversation history.

**Recorded acceptance:** 16 new tests; 113 total; a live `/plan` check. **Remaining limitation:** project-aware planning uses supplied memory/context; it does not yet search an indexed project knowledge base or automatically inspect Studio.

### Step 6 — Orchestrator v0.1: proposals and read-only reviews

**Issue:** [#9](https://github.com/HabibX34/RobloxAI/issues/9). **Source:** [server/app/assistant/orchestrator.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py).

`Orchestrator` generates and stores session-local proposals, lists and retrieves them, creates immutable plan/step review snapshots, explains dependency blockers and discards proposals without altering conversations. Proposal status and `can_execute` properties deliberately do not turn model output into executable authority.

**Recorded acceptance:** 50 new tests; 163 total; live proposal-preview verification. **Remaining limitation:** proposals are temporary in-memory records. There is no durable multi-step job, autonomous scheduling loop, or general completion engine here.

### Step 7 — Approval System v0.1: explicit plan review

**Issue:** [#10](https://github.com/HabibX34/RobloxAI/issues/10). **Source:** [server/app/services/approval_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py).

The service creates human-review requests for an entire proposal or an exact step, fingerprints the complete plan, returns the exact preview/confirmation material, records approve/reject decisions and tracks pending, approved, rejected, expired and stale states. Request identity, expiry and source-registry consistency are checked; changed or discarded proposals cannot reuse an old review as if it were current.

The review workflow distinguishes creating a request from presenting its material and recording a decision. A model cannot grant approval by including an approval claim in its plan.

**Recorded acceptance:** 78 new tests; 241 total. **Remaining limitation:** approval records capture review provenance; the independent trusted executor still determines whether an operation can run.

### Step 8 — Orchestrator v0.2: review lifecycle integration

**Issue:** [#11](https://github.com/HabibX34/RobloxAI/issues/11). **Sources:** Orchestrator and ApprovalService.

The Orchestrator can attach the matching approval registry, request plan/step review, expose previews and statuses, and record explicit approve/reject decisions. Registry attachment checks prevent accidentally using an approval service bound to a different proposal source. Review remains separate from execution.

**Recorded acceptance:** 38 new tests; 279 total; a live `APPROVE` interaction. **Remaining limitation:** this is review integration, not a background worker or a Studio mutation grant.

### Step 9 — Trusted Action System v0.1: validated drafts

**Issue:** [#12](https://github.com/HabibX34/RobloxAI/issues/12). **Source:** [server/app/services/action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py).

The action system parses strict model-proposed action descriptions and binds a batch to an existing proposal and step. The implemented action kinds are `studio.inspect_hierarchy`, `studio.read_script`, and `studio.replace_script_source`. Source replacement descriptions require nonblank bounded source and an expected lowercase SHA-256 digest. Path segments and allowed Studio roots are validated.

Each batch records its proposal ID, step ID, project, plan fingerprint, action fingerprint, immutable action list and creation time. The action digest includes exact targets, depth, source text and expected hashes, so changed actions are not equivalent to reviewed ones. Batches can be listed, reviewed and discarded. Their presence does not dispatch anything.

**Recorded acceptance:** 134 new tests; 413 total; dry-run verification. **Remaining limitation:** supporting a source-replacement schema is not the same as supporting source replacement in the trusted read-only Bridge.

### Step 10 — Action-Level Authorization v0.1

**Issue:** [#13](https://github.com/HabibX34/RobloxAI/issues/13). **Source:** [server/app/services/action_authorization_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py).

This is a second review layer for one exact stored action. It creates requests, exposes complete action material, marks that material as shown, accepts matching human authorization or denial, and tracks pending, authorized, denied, expired and stale states. Exact action/plan identity, expiry and confirmation prevent treating an approval for one action as consent for another.

**Recorded acceptance:** 116 new tests; 529 total; a two-stage review demonstration. **Remaining limitation:** `authorized` in this registry is a human decision record, not a standalone reusable execution token. Later trusted controllers recheck it.

### Step 11 — Trusted Studio interface and versioned contracts

**Issue:** [#14](https://github.com/HabibX34/RobloxAI/issues/14). **Source:** [server/app/tools/studio_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py).

Implemented protocol version 1 defines typed hello/negotiation, read requests, structured errors, hierarchy nodes/results, script results, and correlated responses. Only hierarchy inspection and script reading are allowed. Strict parsers/encoders reject unsupported versions, invalid fields/paths, malformed payloads and mismatched responses. `draft_request_from_action` adapts an inert validated action into an inert read request.

Important bounds include 8,192-byte requests, 4,096-byte hello messages, 262,144-byte responses, 65,536-byte script source, 500 hierarchy nodes, depth 6, 12 path segments, and 100 characters per segment. These are protocol limits; they do not by themselves authenticate a peer.

**Recorded acceptance:** 146 contract tests plus 20 action-integration tests; 695 total. The original demonstration explicitly labeled itself simulated and unauthenticated. **Remaining limitation:** contract correctness alone provides neither transport authentication nor Studio identity.

### Step 12 — Autonomy and risk policy

**Issue:** [#15](https://github.com/HabibX34/RobloxAI/issues/15). **Source:** [server/app/services/autonomy_policy.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py).

`PolicySettings`, `PolicyRequest`, `TrustedWorkScope` and `AutonomyPolicy` classify routine operations, bounded source replacements, major decisions, prohibited operations and unknown operations. Routine planning/reads can be unattended. Major architecture/gameplay/release decisions require review when configured. Source replacement requires explicitly enabled capability and writable-project configuration; under approval mode, a matching trusted reviewed scope can avoid repeated discretionary prompts.

Hard-blocked operations include instance deletion, arbitrary Luau execution, project deletion and project upload. `require_approval=false` changes discretionary human prompting within enabled capabilities; it does not make blocked operations available or remove path, project, fingerprint or budget checks.

`AutonomyRunBudget` implements action reservations, per-step retries, elapsed-time checks and cancellation. Default policy limits, when not overridden, include 40 actions per run, 2 retries per step and 900 seconds. Current accounting is a reusable foundation; it is not yet the complete token/resource accounting and integrated autonomous execution required later.

**Recorded acceptance:** 163 unit plus 12 integration tests; 870 total; manual checks of both approval settings, default-blocked writes and cancellation/action limits. **Remaining limitation:** a policy decision is non-executing. Classifying a future static-check operation also does not mean a test runner has been built.

### Step 13 — Studio plugin ↔ local server Bridge

**Issue:** [#16](https://github.com/HabibX34/RobloxAI/issues/16). **Sources:** [server/app/tools/studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py), [studio_plugin/RobloxAI_Bridge.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Bridge.lua), [server/try_studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_bridge.py).

The Bridge implements a localhost HTTP server, ephemeral pairing secret, version/capability negotiation, nonce/request/session correlation, monotonic sequencing, replay rejection, bounded pending reads, timeouts, disconnect and clean shutdown. Its default port is 8765. Current constants include 16 pending requests, a 30-second session-idle window and 600 ms polling guidance.

The host queues only validated read requests. The plugin polls and returns correlated results. Unknown write/execute routes are not a way to enqueue arbitrary Studio work. Source and credentials are kept distinct from public status output.

**Recorded acceptance:** 142 new tests; 1,012 total. The initial real pairing returned an authenticated `permission_denied` because Step 14's handlers were not yet implemented. That proved transport pairing/error correlation, not successful source inspection. **Remaining limitation:** live reads were a separate next stage; pairing itself is not independent Roblox process/place attestation.

### Step 14 — Live read-only hierarchy and script inspection

**Issue:** [#17](https://github.com/HabibX34/RobloxAI/issues/17). **Sources:** [server/app/tools/studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_inspection.py) and the Bridge plugin.

`StudioInspector` provides bounded subtree inspection and script reads. `InspectionReceipt` retains exact request/response provenance and exposes only validated hierarchy/script/error data. Python recomputes a returned script's SHA-256 and rejects mismatched source evidence. The Lua implementation reads editor-aware source and resolves canonical hierarchy targets without making source modifications.

**Recorded acceptance:** 58 new tests; 1,070 total. A real paired ModuleScript read of `ServerScriptService/CheckpointTest` returned `ok`, the correct class, and locally validated source digest. The canonical plugin directory was corrected to `studio_plugin/`.

**Remaining limitation:** this is authenticated plugin-reported inspection. No property-value/version inspection contract or independent platform attestation follows from it.

### Step 15 — Trusted read-only executor and prerequisites

**Issue:** [#18](https://github.com/HabibX34/RobloxAI/issues/18). **Source:** [server/app/services/read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py).

`TrustedReadOnlyExecutor` connects actual registered proposals/action batches, current review state, autonomy policy, run budget and StudioInspector. It dispatches only the two supported read operations, records exact correlated outcomes and refuses invalid/replayed/cancelled/stale reads. A current pending/rejected/stale/expired human review can block a read rather than being silently ignored.

An inspect step becomes complete only when all its registered read actions have valid current successful evidence. Replacing/discarding action drafts invalidates prior completion and dependent evidence. Cancellation is checked around dispatch, including after a read returns. Model assertions cannot mark a step complete.

**Recorded acceptance:** 54 unit plus 6 HTTP integration tests; 1,130 total. The real demo completed S1 after hierarchy inspection and S2 only after its dependent script read, with both progress entries true. **Remaining limitation:** completion logic is specialized to trusted inspect steps, not a general autonomous implementation/test loop.

### Step 16 — Grounded model-to-action drafting

**Issue:** [#19](https://github.com/HabibX34/RobloxAI/issues/19). **Source:** [server/app/services/grounded_action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py).

The grounding service takes actual successful read-executor receipts, validates their project/plan/action identity and freshness, and constructs bounded model observations. The current prompt includes path/class/truncation/hash metadata rather than raw Luau source by default. A proposed next read must refer to an observed suitable target or a known service root for bounded exploration.

The model produces an inert ActionService batch. The separate trusted read-only executor performs any actual read after its own checks. Invalid model JSON, invented paths, wrong classes, prompt-injection attempts, stale receipts and changes during generation are covered by the stage's tests.

**Recorded acceptance:** 88 service plus 6 HTTP tests; 1,224 total. The real Ollama/Studio demonstration recovered from a transient generation failure, proposed a valid `CheckpointTest` read, and completed it only through Step 15. A Windows oversized pytest-ID issue was fixed without reducing the oversized-input coverage.

**Remaining limitation:** current grounded drafting proposes reads, not arbitrary Studio edits, and it does not provide a complete source-retrieval index.

### Step 17 — Write previews, source hashes, backups and rollback design

**Issue:** [#20](https://github.com/HabibX34/RobloxAI/issues/20). **Sources:** [server/app/services/change_preview_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py), [server/app/services/backup_vault.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/backup_vault.py).

`ChangePreviewService` binds a registered source-replacement draft to an authenticated script-read receipt and creates an immutable preview containing exact baseline/proposed hashes and a bounded diff. It validates target path/class, source and request digests, plan/action fingerprints, UTF-8/size limits and staleness. A fresh `dry_run_check` rejects a changed source. `rollback_proposal` describes the inverse change only when a fresh read still matches the proposed state; it remains inert.

`BackupVault` provides explicit opt-in persistence of original source and metadata outside Git. It uses strict bounded JSON, integrity hashes and staged/fsynced atomic writing; validates archives on load; and can propose conditional recovery after restart. Backup source is plaintext and is not treated as a permission.

Bounded object-property changes exist only as schema/design objects. They are blocked because the implemented read contract does not provide the property values/version evidence required to verify them.

**Recorded acceptance:** 81 preview tests, 42 vault tests passed with 2 Windows symlink skips, and 6 HTTP tests; **1,353 passed, 2 skipped** overall. A real paired preview and independent fresh read matched; Studio source stayed unchanged. The optional manual backup-persistence demo was not run, although the applicable automated vault tests passed.

**Remaining limitation:** preview freshness is not atomic Studio-side compare-and-swap. A rollback draft is not a rollback executor, and a backup archive is not a durable job/transaction record.

## 6. Step 18: complete implementation breakdown

**Parent issue:** [#21](https://github.com/HabibX34/RobloxAI/issues/21), still open. This section includes the parent issue body, its later comments and the newer checked-in Step 18.5 docs/source. Names such as C1/C2 and G1/G2 are sub-stage shorthand, not separate numbered GitHub issues in the inspected issue list.

### 6.1 Stage 1 — Trusted write gate and in-memory CAS

**Source:** [server/app/services/trusted_write_dispatcher.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py); CLI: [server/try_trusted_write_gate.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_trusted_write_gate.py).

`TrustedWriteDispatcher` rechecks exact preview, parent plan, batch/action identity, current reviews, policy fingerprint, source-replacement operation and verified inspect prerequisites. `preflight()` returns blocked, review-required or eligible. Even eligible decisions report no ability to execute Studio operations.

`SimulatedCASStore` and `simulate_commit()` exercise expected-hash conflict detection against an in-memory source representation, backup requirements and simulated outcome receipts. The simulator can model an external edit before commit. It does not call a Studio write API.

**Accepted evidence:** 59 new tests; full Windows **1,412 passed / 2 skipped**. A paired Studio session plus simulation verified that the actual Studio source stayed unchanged. **Still missing at this point:** any real policy-bound writer. The newer scoped adapter described below supplements the laboratory path; it does not turn this simulator class into a general production writer.

### 6.2 Step 18.1 — Native Studio CAS laboratory

**Sources:** [studio_plugin/RobloxAI_CAS_Lab.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_CAS_Lab.lua), [server/app/tools/studio_cas_lab_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py).

A separate local plugin can manually Apply/Restore between two exact fixed source fixtures on `ServerStorage/RobloxAI_CAS_Sandbox`, an exact `ModuleScript` in a disposable place. It uses editor-aware source reads, SHA-256 checks, exact object checks, edit-mode checks, typed confirmation and an in-flight action lock.

The `ScriptEditorService:UpdateSourceAsync` callback recomputes current source/hash and returns no replacement on conflict, including when Roblox retries the callback. Read-after-write classification distinguishes expected results from uncertainty. The Python contract/CLI is an inert model/instruction tool.

**Evidence:** 58 new Python/static tests; recorded full Windows **1,470 passed / 2 skipped**. A high-contrast UI hotfix was prepared without changing the CAS business logic. The original standalone issue text did not independently record a complete final standalone Apply/Restore acceptance; later journaled/policy-bound lab milestones do explicitly record their own Apply/Restore results. **Limit:** fixed manual sandbox only, no production action transport.

### 6.3 Step 18.2 — Authenticated fixed-sandbox CAS transport

**Sources:** [server/app/tools/studio_sandbox_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py), [studio_plugin/RobloxAI_CAS_Transport_Lab.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_CAS_Transport_Lab.lua).

This separate localhost channel uses **8766**, leaving the read Bridge on 8765. Its coordinator supports ephemeral pairing/session credentials, strict sequence numbers, bounded JSON, a single fixed request, conservative unknown outcomes, and `/pair`, `/poll`, `/result` transport routes. Queueing is a local trusted CLI operation, not a general HTTP execution endpoint.

The source and target remain fixed fixtures. Human confirmation is required locally and independently in Studio. Callback source/hash/object checks refuse conflicts. A 150-second Studio confirmation deadline precedes the older 180-second server delivery deadline; unknown acknowledgements are not treated as safe permission to retry.

**Evidence:** final package had 95 unit/static plus 28 loopback tests; later issue text uses **1,593 passed / 2 skipped** as the Windows baseline. The transport is subsequently exercised by accepted Step 18.3/18.4 flows. **Limit:** no arbitrary target/source, general model dispatch, durable backup or journal by itself.

### 6.4 Step 18.3 — Journaled sandbox transactions and readback

**Sources:** [server/app/services/sandbox_transaction_journal.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_transaction_journal.py), [server/app/services/sandbox_write_session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_write_session.py); CLI: [server/try_sandbox_write_transaction.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_sandbox_write_transaction.py).

Implemented transaction behavior:

1. Validate exact fixed-sandbox read receipt and baseline source/class.
2. Save and reload the original through BackupVault before queueing.
3. Create a durable, source-free journal with strict legal transitions and SHA-256-linked events.
4. Recheck source before queue and persist `queue_intent` before attempting delivery.
5. Queue one reviewed transport operation.
6. Track delivery/plugin result.
7. Perform a separate correlated read through the read-only Bridge before marking the transaction `verified`.

The journal rejects corrupt, torn, gapped and illegal histories. Recovery waits for the configured prior-session safety window, requires explicit shutdown acknowledgement and records a fresh observation rather than automatically retrying or restoring. A hotfix separated CAS disconnection from the plugin poll loop and added offline journal audit/repair assistance for stale transaction uncertainty.

**Accepted evidence:** Windows **1,703 passed / 3 skipped** after the hotfix; journaled Apply and Restore reached `verified`. An earlier stale Restore entry was reconciled read-only before a fresh Restore succeeded. **Limit:** two plugin reports remain reports; journal hashes are not signatures, and local malicious modification is outside the integrity model. This stage did not yet provide transaction-lifetime cross-process exclusion or general policy dispatch.

### 6.5 Step 18.4 — Policy-bound fixed-sandbox transactions

**Sources:** [server/app/services/policy_bound_sandbox.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_sandbox.py), [server/app/services/sandbox_policy_receipts.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_policy_receipts.py).

`PolicyBoundSandboxSession` binds actual trusted plan approval, exact action authorization, current dispatcher preflight, the registered preview and the sandbox transaction. A separate durable source-free policy receipt binds transaction/backup/preview/target/hashes and review/policy fingerprints. Revocation or identity changes before queue prevent delivery.

The CLI defaults to deny unless explicitly enabled for this sandbox. A preview-expiry correction allows renewal only for an expired, not-yet-prepared preview after a fresh authenticated read proves the same reviewed action/source/target/fingerprints. It does not simply extend an old deadline or renew an already prepared/queued transaction.

**Accepted evidence:** Windows **1,803 passed / 5 skipped**; explicitly reviewed Apply and fresh Restore both reached `verified` with separate readback. **Limit:** fixed sandbox policy integration, not a general production source writer.

### 6.6 Step 18.5A — Exact-scope boundary foundation and OS locks

**Sources:** `write_boundary_scope.py`, `write_target_lock.py`, `write_boundary_audit.py`, `write_boundary_preflight.py`, and `write_boundary_recovery.py` under `server/app/services/`.

This adds exact project/target/class/size evidence compilation from real registries and a fresh read, immutable source-free preflight receipts, and non-executing conditional-rollback assessment. `StudioTargetLock` uses Windows `msvcrt.locking` or POSIX `flock` plus an in-process registry, persistent lock inode and guards against unsuitable roots/links.

The preflight workflow holds a target lock while reading, compiling evidence and persisting its receipt. It then releases the lock; that workflow is explicitly not a transaction-lifetime writer lock.

**Accepted evidence:** Windows **1,882 passed / 8 skipped** and an actual two-console contention check: the second cooperating process was denied while the first held the exact lock and acquired it after release. **Limit:** only cooperating processes using the same lock root participate; Studio editors or unrelated plugins are not locked by this mechanism.

### 6.7 Step 18.5B — Transaction-lifetime sandbox lock

**Source:** [server/app/services/locked_sandbox_transaction.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/locked_sandbox_transaction.py).

`LockedSandboxTransaction` wraps the existing policy-bound sandbox session, acquires the exact OS lock before private backup/journal preparation, scans prior journal states under lock, and holds it across source rechecks, queue, CAS result and separate readback. Durable uncertain/nonfinal states block future preparation even after a process crash releases the kernel lock. Orderly close conservatively records uncertainty for unfinished work.

**Accepted evidence:** [live acceptance comment](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6531182671), Windows **1,908 passed / 8 skipped**, live Apply/Restore, contention while held, reacquisition after release. **Limit:** lifetime lock integration is accepted only for this controlled sandbox path; it is not independently attested place identity or protection against uncooperative Studio-side changes.

### 6.8 Step 18.5C1 — Two-target scoped CAS transport laboratory

**Sources:** [server/app/tools/scoped_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_cas_transport.py), [server/app/services/scoped_cas_lab_session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_session.py), [server/app/services/scoped_cas_lab_journal.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_journal.py), [studio_plugin/RobloxAI_Scoped_CAS_Lab.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab.lua).

The new scoped lab uses **8767** and protocol `robloxai-scoped-cas-lab-v1`. It accepts human-reviewed bounded custom source within a rigid disposable scope:

- Project `DISPOSABLE_SCOPED_LAB_ONLY`.
- Exact ModuleScript target `ServerStorage/RobloxAI_Scoped_Test_A` or `ServerStorage/RobloxAI_Scoped_Test_B`.
- Valid UTF-8, at most **4,096 source bytes**, and required `-- ROBLOXAI SCOPED LAB TEST ONLY` header.
- A locally reviewed source file, private backup/journal roots, exact target lock and fresh read evidence.
- One-shot authenticated queue/report, full proposed-source display in Studio, and typed proposed-hash confirmation.
- Callback checks on exact target identity, current source and expected digest.

The session holds the OS lock through the bounded transaction/readback and quarantines unknown results. Read-only recovery is provided; no automatic replay/rollback is added.

**Accepted evidence:** Windows **2,003 passed / 9 skipped**. Both Target A and Target B Apply/Restore were reported verified, with the full journal chain and released target locks. See [Target A](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6532888765) and [Target B acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6533112297). **Limit:** C1 does not by itself bind the production proposal/action authorization registries.

### 6.9 Step 18.5C2 — Policy-bound scoped CAS laboratory

**Sources:** [server/app/services/policy_bound_scoped_cas.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_scoped_cas.py), [server/app/services/scoped_policy_receipts.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_policy_receipts.py).

This binds the two-target scoped session to real plan review, exact ActionAuthorizationService review, current trusted preflight and the exact Step 17 preview. Durable policy receipts connect the transaction and backup to reviewed hashes and fingerprints. Review/policy revocation is checked again before queue. Identical-source expired-preview renewal remains narrowly constrained.

**Accepted evidence:** [C2 final acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6543184783), Windows **2,097 passed / 11 skipped**, human-reviewed Target A Apply and Restore. An earlier Windows socket-abort failure on a legacy unknown-route test was recorded and later did not recur; the final accepted run had no failures.

**Limit:** dynamic source is now policy-bound inside the exact disposable scope. It is still not an independently attested or generally enabled production path.

### 6.10 Step 18.5D — Registered-action trusted scoped dispatch adapter

**Source:** [server/app/services/trusted_scoped_dispatch_adapter.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_scoped_dispatch_adapter.py); CLI: [server/try_trusted_scoped_dispatch.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_trusted_scoped_dispatch.py).

`TrustedScopedDispatchAdapter` binds exact registered preview/batch/action IDs and the unique live action authorization to the gate, policy fingerprint, expiry, target and source hashes. It requires the real matching component graph, the fixed disposable project, ModuleScript class, one of the two allowlisted targets, an actual change and an untruncated diff.

An additional exact local `DISPATCH` confirmation precedes preparation. The adapter constructs the existing policy-bound scoped session with BackupVault, journal, policy receipts and target lock. A binding is single-use; queue rechecks review/policy and is attempted once. General-write capability remains false.

**Accepted evidence:** [D acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6545305669), Windows **2,174 passed / 11 skipped**, developer-reported live Apply and Restore. **Limit:** this is a trusted-process adapter into the disposable laboratory, not a new model/HTTP source-execution interface.

### 6.11 Step 18.5E1 — Production identity boundary and evidence audit

**Sources:** [server/app/services/studio_identity_boundary.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_identity_boundary.py), [server/app/services/scoped_transaction_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py); CLI: [server/try_production_boundary_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_production_boundary_audit.py).

The identity boundary treats plugin-provided place/universe/session IDs as claims. Even matching claims from two plugins do not establish independent platform attestation; the production decision stays blocked.

`ScopedTransactionAuditor` cross-checks source-free journal, original BackupVault record and durable policy receipt; classifies evidence consistency and unfinished/unknown/quarantined states; assesses prior-session expiry; and returns inert recovery/rollback candidates. The offline audit acquires both exact-target cooperating locks before inspecting history. It has no Studio connection or mutation interface.

**Accepted evidence:** [E1 acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6545724137), Windows **2,274 passed / 11 skipped**. Eight historical verified transactions were audited; four older C1 records lacked policy evidence, and the audit preserved that difference rather than inventing it. **Limit:** a complete-looking local archive is not current source truth or a production permission.

### 6.12 Step 18.5E2 — Failure matrix and fresh recovery readback

**Sources:** [server/app/services/scoped_failure_matrix.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_failure_matrix.py), [server/app/services/scoped_recovery_readback.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_recovery_readback.py).

The failure matrix classifies simulated interruptions at prepare, queue intent, queued, delivered, plugin success/failure, readback and disconnect without creating retries or editing the journal. `ScopedRecoveryReadback` requires an actual held exact-target lock, explicit old-session shutdown, a new correlated authenticated read and re-audited evidence. It protects against request replay and classifies `observed_expected`, `observed_desired`, or `observed_other`.

Rollback assessment is candidate-only: a fresh source mismatch blocks it. The default-deny CLI runs only a read Bridge when explicitly observing; it does not start a CAS writer or finalize recovery automatically.

**Accepted evidence:** [E2 acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6546898622), Windows **2,398 passed / 11 skipped**, including a live read-only assessment correctly refusing a stale rollback after the target had already been restored. A test-only sibling-import issue was fixed. **Limit:** no actual Studio crash or automatic rollback was established.

### 6.13 Step 18.5F1 — Isolated child-process crash drill and continuity model

**Sources:** [server/app/services/scoped_crash_drill.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py), [server/app/services/studio_session_continuity.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_session_continuity.py).

The opt-in crash drill uses private synthetic drill subdirectories, writes a legal synthetic journal prefix in a child process under the actual target lock, confirms competing lock denial, kills that synthetic child, then verifies OS-lock reacquisition while durable unresolved history still blocks reentry. Synthetic backup IDs do not refer to real source archives and are not recoverable Studio transactions.

The continuity model adds challenge/role/expiry/replay checking for proposed plugin session claims. Existing plugin agreement still grants no independent identity or write authority.

**Accepted evidence:** [F1 acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6547512045), Windows **2,477 passed / 11 skipped**, real synthetic-child termination, lock reacquired and durable reentry denied. **Limit:** real process death was tested in an isolated synthetic journal scenario, not by crashing Roblox Studio or proving a Studio write fence.

### 6.14 Step 18.5F2 — Supervised prepared-stage interruption and recovery

**Source:** [server/app/services/live_interruption_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/live_interruption_guard.py); CLI: [server/try_live_interruption_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_live_interruption_audit.py).

This guard reviews a preexisting real scoped transaction after human-acknowledged writer shutdown, actual exact-target lock reacquisition and matching journal/backup/policy evidence. It checks durable reentry quarantine and confirmation grace, then can permit a separate explicitly requested fresh read observation. The guard itself cannot mutate, requeue, reconcile or terminate processes.

The accepted live drill stopped the exact Python worker **after prepare but before queue**. A fresh read observed baseline source. A separate human-initiated existing recovery path settled the journal as `observed_expected`; a subsequent offline audit confirmed nine transactions and zero unresolved.

**Accepted evidence:** [F2 final journal acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548298757), Windows **2,591 passed / 11 skipped**. **Limit:** this tests an unqueued prepared transaction. It does not settle the distinct queued/delivered acknowledgement-loss case. Windows launcher/worker ambiguity was a real operational issue: stopping `py.exe` alone can leave `python.exe` holding the lock.

### 6.15 Step 18.5G1 — Queued interruption guard

**Source:** [server/app/services/queued_interruption_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_interruption_guard.py); CLI: [server/try_queued_interruption_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_queued_interruption_audit.py).

The guard expands incident assessment to queue-intent/queued/delivered/plugin-result/unknown histories. It requires actual held lock ownership, matching durable evidence and consistent request ID, and requires explicit claims that the old writer is stopped and old scoped CAS plugin/pending UI are disabled. The minimum grace is 190 seconds; the passage of that time is not treated as independent proof that old Studio UI cannot run.

Optional fresh read observation occurs only after read-only readiness. Baseline source observation is explicitly not proof of non-delivery. `observed_other` retains quarantine. No queue/retry/write/rollback/reconciliation capability is introduced.

**Accepted evidence:** [G1 acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6548646064), Windows **2,724 passed / 11 skipped**, guide/default-deny checks and blocked prohibited flags. **Limit:** G1 acceptance alone was the assessment tool, not yet the live queued incident exercise.

### 6.16 Step 18.5G2 — Supervised queued interruption

**Source:** [server/app/services/queued_live_supervision.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_live_supervision.py); CLI: [server/try_supervised_queued_drill.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_supervised_queued_drill.py).

`QueuedLiveSupervisor` performs a read-only preflight against the real journal and exact held lock, reports `manual_setup_only` or a blocked state, and interprets actual guard observations without granting action permissions. It does not start a writer, append a transaction or kill workers.

The later human-led exercise queued one reviewed disposable transaction without Studio approval, interrupted the verified worker, preserved durable uncertainty, and obtained a separate baseline source read after prior CAS activity was disabled. A separate human read-only reconciliation settled the record. The final audit reported **10 transactions: 8 verified, 2 observed_expected, 0 unresolved**.

**Accepted evidence:** [G2 final acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6559252092), Windows **2,833 passed / 11 skipped**. **Limit:** successful recovery of this controlled scenario does not prove the command was never delivered, independently attest identity, or justify replaying ambiguous writes.

### 6.17 Step 18.5H1 — Session epoch and pending-command contract

**Source:** [server/app/services/studio_pending_epoch.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py).

`PendingEpochGuard` models a per-process session epoch, claimed place IDs, exact A/B target, hashes and one request UUID. It refuses expired/disconnected/replaced sessions, mismatches, stale epochs and replay. Every assessment remains non-executing.

**Accepted evidence:** [H1 Windows acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6561996356), 127 contract plus 17 CLI tests, Windows **2,977 passed / 11 skipped**. **Limit:** this was an offline Python contract. It did not patch the installed Lua plugin or invalidate real pending Studio approval UI.

### 6.18 Step 18.5H2 — Scoped Lua liveness watchdog candidate

**Sources:** [server/app/services/scoped_plugin_h2_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h2_upgrade.py), [studio_plugin/RobloxAI_Scoped_CAS_Lab_H2.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab_H2.lua).

The generator verifies reviewed source anchors and creates a separate H2 candidate rather than overwriting v1. H2 uses authenticated sequenced polls while an approval is pending, binds the pending command to the paired session, probes again before approval and checks a short **2-second** local lease inside the editor callback. Disconnect invalidates stale UI.

Windows tests required corrections for excessive pytest parameter IDs, raw-byte versus CRLF fixture handling, and a repository-root parent index. These were test reliability fixes; they did not establish new runtime guarantees.

**Evidence:** [automated H2 acceptance](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6562994306), Windows **3,041 passed / 13 skipped**. Later [interrupted-queue evidence](https://github.com/HabibX34/RobloxAI/issues/21#issuecomment-6563855198) reported baseline readback but explicitly left live watchdog acceptance pending. **Limit:** a process can die after its last successful lease probe and before mutation; a lease is not an atomic crash fence.

### 6.19 Step 18.5H2.1 — Original pending deadline

**Sources:** [server/app/services/scoped_plugin_h21_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h21_upgrade.py), [studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua).

H2.1 adds a hard original **150-second** delivery/approval deadline and enforces it again within each `UpdateSourceAsync` callback invocation, together with session, lease, object and source preconditions. A later successful probe cannot silently create a fresh original deadline.

**Documented evidence:** 115 focused passes / 4 skips, full Windows **3,101 passed / 15 skipped**. **Limit:** this is source/candidate and offline-test evidence; it does not remove the last-probe-to-mutation race.

### 6.20 Step 18.5H2.2 — Source-free watchdog timing evidence

**Sources:** [server/app/services/scoped_plugin_h22_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h22_upgrade.py), [server/app/services/watchdog_timing_evidence.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py), [studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua).

H2.2 preserves the deadline/lease checks and adds source-free timing events. The parser/classifier correlates sanitized pending/probe events with an explicitly observed stop interval and can report insufficient/inconclusive evidence rather than manufacture timing proof.

**Documented evidence:** 61 focused passes / 2 skips, full Windows **3,162 passed / 17 skipped**. A human-controlled disposable experiment recorded pending at 19:13:05 UTC on 2 November, probe failure at 19:13:25 UTC, and an offline classifier result `correlated_early_probe_failure` with **2,020 ms** between confirmed stop and failure. The reviewed H2.2 LF-normalized SHA-256 is `40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6`.

**Limit:** correlation is not atomic revocation, causality proof, identity attestation, or evidence that no delivered command could ever run. This is the legacy Lua baseline pinned by later static guards, not a completed v2 writer.

### 6.21 Managed Windows process runner

**Source:** [server/RobloxAI-Python.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/RobloxAI-Python.ps1); tests: [server/tests/test_robloxai_python_process_runner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_robloxai_python_process_runner.py).

The managed PowerShell launcher addresses the observed `py.exe` launcher versus `python.exe` worker ambiguity. It supplies managed-process status/audit controls and an exact-worker confirmation path for deliberate human-controlled negative tests. It is an operational aid to make process identity and shutdown evidence explicit, not an automatic recovery engine or permission to kill arbitrary Python/Studio/Ollama processes.

The docs use its status/audit commands for read-only checks. No live process status or local journal state was queried while preparing this report.

### 6.22 Step 18.5I1 — Offline callback/session-boundary model

**Source:** [server/app/services/scoped_session_boundary_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_session_boundary_model.py).

This single-command reviewer-only state machine models approval and repeated callback attempts across disconnect/reconnect and uncertainty. `LocalBoundaryTicket` is hypothetical input, not an authenticated credential. Ambiguous interruptions conservatively revoke/quarantine rather than enable a callback or retry.

**Documented acceptance:** 37 focused passes; full Windows **3,199 passed / 17 skipped**. **Limit:** no network, Studio mutation or real plugin callback is exercised by this model alone.

### 6.23 Step 18.5I2 — Epoch-bound envelope model

**Source:** [server/app/services/scoped_epoch_envelope_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_epoch_envelope_model.py).

The offline envelope binds synthetic read/scoped role generations, transaction UUID, request UUID, exact allowlisted target, source hashes and original deadline. Probe and approval consumption reject wrong/missing/stale generations, mismatches, replay and expired lease. Constants preserve the 2-second lease and 150-second pending window.

**Documented acceptance:** 62 focused passes; full Windows **3,261 passed / 17 skipped**; reported journal snapshot 15/0. **Limit:** synthetic generation binding is not a live dual-plugin identity proof or command transport.

### 6.24 Step 18.5I3A — Strict v2 wire design

**Source:** [server/app/services/scoped_v2_wire_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py).

The parser defines `robloxai-scoped-cas-lab-v2-design-only`, `review_command` frames and `scoped_cas` operation, exact targets, hashes, reviewed sources, identifiers, generations, deadline and typed human-review phrase. It rejects unknown versions/fields, duplicate keys, malformed UTF-8/source/hash values and invalid review data. Source is capped at 4,096 bytes and a complete frame at 12,288 bytes.

`OfflineV2ReviewHarness` simulates receipt, probe, human approval and callback checks, including session replacement/disconnect. It does not authenticate a live sender or deliver frames.

**Documented acceptance:** 75 focused passes; full Windows **3,336 passed / 17 skipped**. **Limit:** a design-only wire contract must not be silently used as the live v1 or shadow protocol.

### 6.25 Step 18.5I3B Phase 1 — Default-disabled idle-only v2 shadow

**Sources:** [server/app/tools/scoped_v2_shadow_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py), [server/try_scoped_v2_shadow.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_v2_shadow.py), [studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua).

The separate `robloxai-scoped-cas-lab-v2-shadow` coordinator defaults to `shadow_enabled=False`. An explicitly enabled connection-only test can pair, rotate session/generation, enforce contiguous sequence numbers, return strict idle responses and disconnect. Optional HTTP listens on **127.0.0.1:8768** and exposes only `/pair`, `/poll`, `/disconnect`. Strict flat JSON is capped at 1,024 bytes.

There are no command targets, source payloads, queues or editor callbacks in this channel. The Lua candidate also has its enable constant false by default. Ordinary CLI invocation reports no listener, queue, Studio or writes.

**Documented acceptance:** an initial 55 focused / 3,391 full-suite passes, followed by a later 75 focused / 3,466 full-suite checkpoint; 17 skips in each full result. These are separate checkpoints, not numbers to add blindly. **Limit:** transport connection/idle behavior is not v2 command delivery.

### 6.26 Step 18.5I3B Phase 2 — Offline dual-role continuity

**Source:** [server/app/services/scoped_v2_shadow_continuity.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_continuity.py).

`OfflineDualRoleContinuity` issues one host challenge and compares hypothetical plugin-reported read/scoped role claims with bounded receipt skew, expiry and revocation. It rejects malformed, replayed or inconsistent claims. Even successful comparison keeps independent attestation, command delivery and Studio mutation false.

**Documented acceptance:** 72 focused passes; full Windows **3,538 passed / 17 skipped**. **Limit:** echoing one challenge or agreeing on labels does not independently prove the same actual Studio place/process.

### 6.27 Step 18.5I3C — In-process shadow binding pilot

**Source:** [server/app/services/scoped_v2_shadow_binding.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_binding.py).

`ScopedV2ShadowBindingPilot` combines a design-only frame with an in-process shadow coordinator, synthetic read generation and actual in-process generation rotation. It can consume one frame, probe idle continuity, simulate human review and repeated callback checks, and revoke on disconnect/read-generation change. It never posts the frame to Studio or the shadow listener.

**Documented acceptance:** 75 dedicated focused passes and a reported full Windows **3,538 passed / 17 skipped**. The shared full-suite count with B2 reflects the recorded checkpoints; it is not evidence that C added no work or that both counts should be summed.

**Limit:** read epoch remains hypothetical here; no actual Bridge snapshot was yet used by this pilot.

### 6.28 Step 18.5I3D — Host-bound read-only Bridge snapshot

**Source:** [server/app/services/readonly_bridge_snapshot.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/readonly_bridge_snapshot.py).

`ReadonlyBridgeSnapshotAdapter` captures the actual host-held in-memory `StudioBridge` session under its lock, converts it into an opaque HMAC-tagged observation, enforces bounded freshness, and invalidates on expiry, disconnect or replacement. It exposes fixed sanitized failure reasons and revocation/close behavior without exporting session credentials.

**Documented acceptance:** 53 focused passes; full Windows **3,591 passed / 17 skipped**. **Limit:** host-session continuity is stronger grounding than a synthetic read epoch, but it remains a host observation of a paired plugin session. It does not independently attest Roblox identity or bind a live shadow peer to the same Studio.

### 6.29 Step 18.5I3E — Host-bound cross-role correlation

**Source:** [server/app/services/scoped_v2_host_role_correlation.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_host_role_correlation.py).

`ScopedV2HostRoleCorrelation` combines the I3D read snapshot with an independently paired in-process shadow peer. It checks Bridge continuity before and after strict idle-only shadow polling, quarantines mismatches and prevents reusing a revoked/closed one-shot observation session.

**Documented acceptance:** 70 focused passes; full Windows **3,661 passed / 17 skipped**. **Limit:** sequential continuity checks are not an atomic two-role observation and do not establish one independently authenticated Studio identity. The shadow remains idle-only and in-process in these tests.

### 6.30 Step 18.5I3F — Read-only lifecycle fault testing

**Sources:** [server/app/services/scoped_v2_lifecycle_fault_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_lifecycle_fault_model.py), [server/tests/test_scoped_v2_lifecycle_fault_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_lifecycle_fault_model.py), [server/tests/test_scoped_v2_lifecycle_fault_injection.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_lifecycle_fault_injection.py), [server/tests/test_step18_5i3f_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3f_static_guard.py).

`OfflineLifecycleFaultOracle` models a source-free event lifecycle: new, read observed, paired, correlated, revoked or closed. Faults cover read/shadow disconnect, replacement, expiry, malformed idle responses, replay, poll exception, clock reversal/nonfinite clock and simulated worker stop. Integration tests exercise synthetic faults around the in-process I3E behavior; static guards preserve the legacy Lua/shadow boundaries.

**Documented acceptance:** **123 focused tests passed; 3,784 full-suite passed, 17 skipped; 15 offline-audited journal entries and 0 unresolved**, reported from the developer's Windows environment. The four exact source/test files were synchronized in commit [`9254d3f`](https://github.com/HabibX34/RobloxAI/commit/9254d3fdc99b926aa2061c17ee79b3f2fde75ce1).

**Limit:** the oracle's worker-stop event is symbolic. It does not terminate an actual writer or establish an atomic editor crash fence. These are the latest Windows acceptance counts in the inspected docs, not a current host test result.

### 6.31 Step 18.5I3G — Symbolic fault coverage/evidence report

**Sources:** [server/app/services/scoped_v2_fault_coverage_report.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py), [server/try_scoped_v2_fault_coverage.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_v2_fault_coverage.py), and three I3G test modules. **Commit:** the inspected head `f4803b3`.

This is newer than the docs' accepted I3F checkpoint. It adds a deterministic, source-free aggregate report over the I3F symbolic oracle:

- Fixed schema `robloxai-step18.5-i3g-symbolic-fault-coverage-v1` and evidence kind `offline_symbolic_oracle_only`.
- At most 4,096 scenarios, each containing at most 128 exact `FaultAction` enum values.
- Strict rejection of arbitrary caller metadata, unknown event types and duplicate schedules, so repeated scenarios cannot inflate coverage.
- Validation that each oracle result has a known state/reason, consistent counters/quarantine and every execution/identity/source/journal authority flag false.
- Aggregate action counts, terminal-state counts, phase/fault hits, missing phase/fault pairs, canonical trace digest and report-content digest.
- Sorting of canonical symbolic traces so the same scenario set produces identical evidence regardless of caller ordering.
- A canonical **71-scenario** set: 5 lifecycle phases × 12 faults = 60 phase/fault cases, plus 11 baseline/invalid-order/close/long-idle scenarios.
- An exhaustive length-three event set: **16³ = 4,096 symbolic schedules**. This number is not a pytest pass count or a count of live integration tests.

**Checks performed for this report:** direct standard-library execution produced the 71-scenario report with **0 missing phase/fault pairs**, and the 4,096-scenario report with stable content when scenario order was reversed. All seven authority/change flags remained false. The length-three set reported **48 missing phase/fault pairs**, which is expected from its limited trace length and exact phase/fault matching: it cannot replace the canonical matrix's coverage of later phases.

**Validation status:** code is present, and those direct smoke assertions passed here. The inspected docs/issues do not record a later Windows I3G acceptance. Pytest was unavailable in this report environment; no I3G pytest/full-suite success is claimed here. **Limit:** coverage of a symbolic oracle is not execution evidence for Studio, I3E integration, command delivery, identity or crash fencing.

## 7. What is still required to finish Step 18

These are the remaining technical boundaries inferred from the open parent issue, current code and explicit documentation limitations. The proposed implementation details below are engineering requirements/recommendations, not already implemented features or authorization to run a live writer.

### 7.1 Resolve the identity model

Current paired tokens, request IDs, host snapshot tags, matching `PlaceId`/`UniverseId`, role challenges and source hashes establish useful consistency and continuity. They do not independently establish the actual Roblox Studio instance/place that a production write would affect.

Remaining work is to define the supported trust model precisely, determine whether an independent platform-backed identity facility is available, and make the final capability boundary enforce that model. If the platform cannot provide the desired guarantee, document the narrower guarantee and keep unsupported production scopes blocked rather than relabel plugin agreement as attestation. Two plugins repeating the same claim are not an independent authority.

### 7.2 Define crash behavior at the actual mutation point

The important unresolved race is **a writer process stopping after a successful probe but before `UpdateSourceAsync` commits its replacement**. Deadline and two-second lease checks reduce the window but are not an atomic condition on a live server authority.

Remaining work is to establish what the editor API can guarantee at the exact callback/commit boundary, including repeated callbacks and yields. Any design must either provide a justified mutation-time fence or retain explicit uncertain/quarantined outcomes for races that cannot be eliminated. A synchronous probe immediately before a callback must not be advertised as stronger than it is.

### 7.3 Implement any live v2 command protocol as a separate reviewed stage

The present v2 shadow is idle-only and cannot carry commands. A future delivery design needs explicit version negotiation, authenticated role/session/generation binding, bounded source/target envelope, original deadline, one-time request/transaction identity, exact human/policy provenance, stale/replay rejection, callback preconditions and well-defined uncertain delivery semantics.

It must not quietly add commands to the shadow protocol, silently fall back to v1, renew an old deadline through reconnect, or reuse stale authorization. Required tests include malformed frames, expiry at each transition, duplicate delivery/result, reconnect/role turnover, callback retry and crash around the final mutation boundary. A real disposable-place connection-only test is a distinct evidence gate before any delivery experiment.

### 7.4 Complete the general trusted execution boundary

The simulator gate and disposable adapter are useful components, but a general production dispatcher still needs a coherent capability object or equivalent trusted binding covering exact project/place/target, operation, expected/proposed state, reviewed scope, policy version, expiry, budget reservation and one-use execution identity.

At dispatch it must revalidate current registries, target identity, current source and applicable human decisions, obtain the correct cross-process lock, persist required evidence before delivery, and verify the actual outcome through fresh trusted reads. Object creation/deletion/property mutation cannot be assumed supported just because source replacement is described in the action schema. Property writes need their own read/version/conflict contracts.

### 7.5 Keep uncertain recovery distinct from retry

Recovery must preserve the distinction between known failure, delivered-but-unacknowledged work, plugin success without readback, observed desired state, observed expected state and unrelated source divergence. No state should become safe-to-retry merely because a process exited, a lock became free, a timeout elapsed, or a current source happens to match an old baseline.

A completed design needs documented crash-state transitions, durable restart behavior, exactly scoped read-only reconciliation, expiry/revocation of pending Studio UI, audit of outstanding sessions and explicit rules for when human intervention is required. Existing local archives are integrity-checked records, not tamper-proof attestations.

### 7.6 Conditional rollback is still design/assessment, not automatic execution

The code can propose rollback and assess fresh state. A future actual rollback operation needs its own exact authorization, current target/source precondition, backup integrity check, conflict-aware editor callback, journal, lock and verified readback. If the target has changed independently, rollback must refuse rather than erase newer work. Automatically restoring a backup after an uncertain result is not a valid substitute for reconciliation.

### 7.7 Broaden validation without overstating it

Required evidence includes the complete Windows regression on the actual checkout, real Luau/editor behavior, both A/B disposable target cases where applicable, callback retry, concurrent edits, timeout/disconnect/session replacement, unknown outcomes and carefully supervised crash scenarios. Tests must distinguish fake plugin, in-process oracle and actual Studio.

The old H2.2 plugin remains a reviewed legacy candidate. I3G does not upgrade it into a live v2 writer. A future release decision must state the exact accepted scope and residual limitations rather than infer production readiness from aggregate test volume.

## 8. Planned Steps 19–28

Each stage below is still open. The issue defines the goal and acceptance criteria; the implementation breakdown expands those into concrete work using the existing architecture.

### Step 19 — Autonomous orchestrator run loop

**Issue:** [#22](https://github.com/HabibX34/RobloxAI/issues/22). **Declared dependency:** Step 18.

**What already helps:** Planner, proposal registry, review/authorization services, autonomy policy/budget, trusted read executor, grounded drafts, previews and restricted write experiments. None is itself the promised integrated loop.

**Implementation still needed:**

- A run controller with explicit state and current objective, plan/step progress, outstanding user decisions and stop reason.
- Scheduling that chooses ready steps from dependencies and dispatches only through trusted executors.
- A bounded inspect → ground → plan → execute permitted action → observe/test → diagnose/replan cycle.
- Evidence-based completion for implementation/test/review steps, extending the existing inspect-only completion rules.
- Safe bounded retries for operations whose semantics permit retry, with no automatic replay of ambiguous writes.
- Time, token, action and retry budgets integrated across model calls and tool actions; current action/retry/time accounting is only part of this.
- Cancellation/hard-stop propagation through model waits, reads, delivery and subsequent scheduling.
- Escalation for major design/gameplay choices, scope expansion, surprising source changes, unresolved uncertainty or exhausted budgets.

**Acceptance:** no infinite loop, no self-approval, no invented progress; deterministic tests of successful and failed multi-step runs, cancellation at boundaries, both approval modes and budget exhaustion. A real bounded demonstration must show actual tool evidence rather than generated claims. Autonomous routine work is the roadmap goal, but it must operate inside the trusted capability boundary completed in Step 18.

### Step 20 — Durable jobs, checkpoints and restart recovery

**Issue:** [#23](https://github.com/HabibX34/RobloxAI/issues/23). **Declared dependency:** Step 19.

**Existing partial foundation:** conversations are durable and scoped write journals exist. They do not store the complete orchestrator job or make proposals/review registries safely resumable.

**Implementation still needed:** job/run/step schemas; plan version and dependency manifests; evidence references; decision provenance; outstanding questions; budgets/counters; checkpoint generation/version; terminal and uncertain states; schema migration strategy; ownership/concurrency handling; and a resume controller.

On restart, restore records as historical evidence, revalidate current project/target/policy and expiry, and refuse to reuse stale source hashes or approvals as active grants. Non-idempotent actions must not be replayed because their checkpoint was incomplete. A completed action must not disappear from progress merely because the application stopped after observing it.

**Acceptance:** crash/restart scenarios around every durable boundary, no duplicate write, no silently lost completion, reversible/tested SQLite migrations, recovery of outstanding human decisions, and clear user-visible reasons when automatic resume is unsafe. Conversation text should remain a conversation, not an informal job-state database.

### Step 21 — Persistent conversation summarization

**Issue:** [#2](https://github.com/HabibX34/RobloxAI/issues/2). **Declared dependencies:** existing durable conversation history, Step 1 ContextManager and Step 20 reliability.

**Current behavior:** ContextManager omits older history while SQLite preserves it. Project-memory summaries exist, but they are not automatically generated per-conversation summaries.

**Implementation still needed:**

- A conversation-summary store containing summary text, exact covered message IDs/version, timestamps and generation/provenance metadata.
- A configurable dedicated local summary-model profile, with explicit fallback to the primary local model if configured; unavailable models must not trigger silent fabricated summaries.
- Incremental coverage selection that avoids duplicate or skipped source messages and keeps recent turns verbatim.
- Prompt integration that fits summary plus recent turns within the existing estimated budget.
- A summarization contract preserving factual decisions, requirements, completed work, pending tasks, open questions and code locations, while labeling proposals as proposals.
- Invalidation after edit/delete/clear, including Step 22 individual deletion; stale derived text must not restore intentionally removed content.
- Failure handling for model errors, oversized summaries and `done_reason=length`, preserving the prior valid summary and all raw messages.
- CLI status and optional review/regeneration controls.

**Acceptance:** raw history remains queryable and unchanged; summary coverage survives restart; no cross-conversation/project contamination; failures preserve valid prior data; summaries never grant tool authority or silently replace confirmed project memory. This stage requires provenance, not just an LLM call that rewrites a string.

### Step 22 — Delete individual conversation messages safely

**Issue:** [#1](https://github.com/HabibX34/RobloxAI/issues/1). **Declared dependency:** Step 21 invalidation and existing SQLite message IDs.

**Current behavior:** message rows already have a primary key, but public history output contains role/content. `/delete` is whole-conversation deletion; `/clear` clears a conversation's history.

**Implementation still needed:** expose stable message IDs in a suitable listing/read API; add `delete_message(conversation_id, message_id)` with ownership checking; add a ChatService wrapper that refreshes or updates its cache consistently; introduce distinct commands such as `/messages` and `/delete-message N`; preview the exact selected message and require explicit deletion confirmation.

Deletion must be transactionally coordinated with invalidating all summaries that covered the removed message. It must not edit unrelated conversations or overwrite project memory. It needs no Ollama call. The existing whole-conversation `/delete` command must keep its established semantics.

**Acceptance:** precisely one intended message is removed and stays removed after restart; wrong/unknown/cross-conversation IDs are rejected; cancellation changes nothing; retained rows stay unchanged; subsequent prompts cannot resurrect deleted contents from stale summaries. The ordinary autonomy setting must not turn a vague request into silent permanent deletion.

### Step 23 — Source-aware project retrieval and memory grounding

**Issue:** [#24](https://github.com/HabibX34/RobloxAI/issues/24). **Declared dependencies:** Steps 14, 21 and 22.

**Existing partial foundation:** live hierarchy/source reads, validated source hashes, project summaries, bounded context and metadata-grounded read drafting. There is no implemented indexed/searchable project knowledge system.

**Implementation still needed:** a read-only ingestion/search interface for Studio hierarchy/scripts, confirmed project decisions and saved knowledge; exact source pointers and project identity; snapshot/version/hash metadata; stale-index detection; project-isolated indexing/storage; bounded ranking/selection for Planner and ChatService; invalidation for changed/deleted source and deleted messages.

An initial implementation could use deterministic text/path search before more complex retrieval. The algorithm is a design choice; the issue does not require a vector database. Whatever search method is chosen, retrieved content stays untrusted reference data and must not manufacture permissions or source citations.

**Acceptance:** relevant context fits the budget; project isolation is tested; pointers refer to real observed sources; stale results are visibly rejected/refreshed; secret content is not casually copied into persistent summaries. A retrieved old hash cannot be reused as a current write precondition without a fresh read.

### Step 24 — Automated Roblox tests, playtest diagnostics and repair loop

**Issue:** [#25](https://github.com/HabibX34/RobloxAI/issues/25). **Declared dependencies:** Steps 18 and 19.

**Current gap:** Python tests validate the assistant components. [server/app/tools/test_tools.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/test_tools.py), the modular Studio `TestRunner.lua`, and output-reader scaffolding are empty; they do not run Roblox game tests.

**Implementation still needed:** a trusted bounded test-runner contract; an explicit inventory of test/playtest operations actually supported by Studio; run/session identity; start/status/cancel/result messages; bounded output/error capture; reliable pass/fail/timeout/cancel states; isolation between disposable test scope and production game data; and integration with the autonomous run controller.

Repair iteration must use observed failures and exact current source evidence, produce bounded changes through trusted write dispatch, rerun the relevant tests and stop on repeated failure or budget exhaustion. Arbitrary model-generated Luau execution is not an acceptable test-runner interface.

**Acceptance:** a failing/crashed/timed-out test cannot look successful; output cannot spoof authority; cancellation stops further work; environment and test scope are explicit; a real demonstration shows a controlled failing test, grounded correction and verified result where the platform permits it.

### Step 25 — Full Roblox Studio plugin UI and decision controls

**Issue:** [#26](https://github.com/HabibX34/RobloxAI/issues/26). **Declared dependencies:** Steps 12, 18 and 20.

**Existing partial UI:** standalone Bridge and CAS laboratory widgets support pairing, inspection or explicit lab review. The planned modular `studio_plugin/src/` implementation is empty.

**Implementation still needed:** application initialization and backend client; chat controller; plan/proposal/step views; bounded context visibility; exact action and source-diff previews; review/authorization controls; live progress; stop/cancel; connection/session indicators; durable job recovery view; per-project policy/autonomy settings; and robust error/reconnect presentation.

Trust states must be explicit: proposed, reviewed, authorized, queued, plugin-reported, readback-verified, failed, unknown and quarantined are not interchangeable. Major-decision prompts should appear when policy calls for them; ordinary permitted reads should not ask the user to reconfirm every substep. UI messages from the model must never become backend permissions.

**Acceptance:** complete chat-to-plan-to-reviewed-action-to-verified-outcome flow; correct cancellation and restart behavior; no approval controls silently omitted when needed; no false completion badges; decisions bound to exact current material. The empty panel filenames are planned structure, not a finished product interface.

### Step 26 — Observability, audit, resource limits and privacy

**Issue:** [#27](https://github.com/HabibX34/RobloxAI/issues/27). **Declared dependencies:** Steps 18 and 20.

**Existing partial foundation:** scoped write journals, policy receipts, source-free timing/coverage evidence, hashes and local action/retry/time budget classes. These cover particular labs, not the whole application.

**Implementation still needed:** a unified event/provenance model from user request to run, plan, exact action, policy/review decision, tool request, actual result, fresh readback and checkpoint; consistent correlation IDs; redaction of credentials/source where appropriate; bounded log retention; user-controlled diagnostics; token/model/runtime/resource accounting; and enforcement of budgets across every dispatch/generation path.

Source-free evidence must remain distinguishable from private source backups, and a local integrity hash must not be displayed as authenticated external truth. Cost/resource estimates should be labeled as measured or estimated. Central logging code is currently an empty scaffold.

**Acceptance:** an outcome can be traced to the exact action and decision that caused it; failures and uncertainty remain visible; credentials are excluded; retention/redaction works; budgets stop the run; diagnostics cannot use model-derived permission claims.

### Step 27 — Integrated security, fault, concurrency and recovery hardening

**Issue:** [#28](https://github.com/HabibX34/RobloxAI/issues/28). **Declared dependencies:** Steps 22 and 26.

**Existing partial foundation:** extensive schema/replay/fault tests and supervised scoped incident work. Those achievements do not close the broad security stage for features not yet implemented.

**Implementation still needed:** an integrated threat model and adversarial suite spanning localhost transport, local hostile processes, plugin claims, prompt injection in Luau/output/memory, stale approvals, source races, cross-project targeting, summary/deletion provenance, restart recovery, resource exhaustion and UI deception.

Tests should exercise both `require_approval` modes, concurrent runs, repeated editor callbacks, changed source between observation and commit, lost acknowledgements, corrupt durable records and emergency stop. Real platform limitations must remain explicit. Broad hardening also needs review of packaged defaults and network exposure, not only isolated class tests.

**Acceptance:** no implicit exposure, replay escalation, wrong-project action, stale-hash overwrite, permission bypass or untrusted-data execution in the supported trust model. Any unsupported guarantee remains blocked or clearly scoped rather than being hidden by a large symbolic test matrix.

### Step 28 — End-to-end acceptance and first integrated release

**Issue:** [#29](https://github.com/HabibX34/RobloxAI/issues/29). **Declared dependencies:** Steps 1–27.

**Implementation still needed:** a reproducible installation/startup path, declared dependencies and versions, first-run configuration/pairing, integrated acceptance scenarios, clean-machine Windows verification, documented supported platforms and actual capabilities, migration/recovery checks, and an explicit release checklist tied to the original project goals.

The acceptance workflow must demonstrate Studio inspection, grounded planning, permitted exact edits, conflict refusal, verified tests, autonomous bounded iteration, persistent jobs, restart behavior, summary/deletion correctness and appropriate human decisions. The release must document known limitations and omit unsupported claims such as independent identity or atomic crash fencing unless actually established.

**Acceptance:** green complete regression on the actual release candidate; reproducible local demonstration; accurate user documentation; user validation; then a deliberate first integrated release/tag. At this snapshot the release listing is empty and no GitHub Actions runs were returned.

## 9. Unfinished scaffolding and engineering gaps

### 9.1 General server application/API

[server/app/main.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/main.py) and the API route files for actions, chat, health, projects and sessions are zero bytes. The corresponding files under `server/app/schemas/` are empty. Therefore the repository does not currently provide the advertised general app API simply because README examples mention `127.0.0.1:8000/docs` or `/api/chat`.

The implemented Bridge/CAS HTTP servers are separate purpose-built transports and must not be confused with the unfinished general application API.

Remaining work includes choosing and implementing the application host/router lifecycle, dependency injection, trusted request boundaries, typed input/output/error contracts, cancellation, service ownership, authentication appropriate to the supported environment, health/readiness checks and integration tests. API design must not expose internal laboratory queue methods as unrestricted endpoints.

### 9.2 Dependency and package reproducibility

[server/requirements.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/requirements.txt) and [server/pyproject.toml](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/pyproject.toml) are empty, despite implemented code importing `requests` and tests using pytest. The README's `pip install -r requirements.txt` therefore cannot establish the actual dependency set by itself.

Remaining work includes declaring runtime and development dependencies, supported Python versions, test invocation/configuration, package/application entrypoints, reproducible installation, optional dependency groups and a clean-machine smoke workflow. The repository's Python 3.14/3.15 cache files do not replace a supported-version policy.

### 9.3 C++ engine

All **12** tracked files under `cpp-engine/` are empty: CMake configuration/presets, `Engine`, `ContextManager`, `GenerationParams`, `ModelConfig`, `IInferenceProvider`, and provider/source translation units. [server/app/llm/cpp_provider.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/cpp_provider.py) is also empty.

There is no implemented C++ engine, functioning CMake build, binding boundary or custom GPU/CPU inference optimization to describe. If this architecture remains a goal, it needs an explicit bounded milestone: responsibilities, ownership/ABI, configuration and generation contracts, provider implementation, error/cancellation/lifetime behavior, build/install strategy, and a tested Python integration. This is additional architecture work, not a hidden completed feature behind the folder names.

### 9.4 Prompt and schema files

All six role prompt files under `config/prompts/` and both JSON schema files under `config/schemas/` are empty. Current planning/action/protocol validation lives in Python modules, with prompts embedded where implemented.

Remaining work is either to implement a PromptManager and external prompt/schema loading with versioned validation, or to remove/defer misleading unused scaffolds. Loading external schemas must not weaken existing strict in-code checks. A role filename alone does not mean separate Builder/Coder/Debugger/Reviewer agents exist.

### 9.5 Project and generic tool modules

[server/app/projects/manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/projects/manager.py) and `storage.py` are empty; selected-project names and project-memory summaries do not yet constitute a full project manager. Generic hierarchy/instance/output/registry/script/test tool files are also empty, while actual read logic is implemented in the specific Bridge/Inspector contracts.

Remaining work includes a project identity/workspace model, lifecycle/storage responsibilities, supported generic tool adapters and a registry that maps only trusted capabilities. The existing specific implementations should be integrated deliberately rather than duplicated behind new generic names.

### 9.6 Modular Studio plugin

The 17 files under `studio_plugin/src/` and the plugin's `default.project.json` and README are empty. Controllers, shared types/constants/serialization, readers/editors/test runner and UI panels therefore remain planned.

The eight nonempty standalone Lua files are real implementation/candidates, but they contain several historical lab variants. Packaging must make the read Bridge, legacy CAS labs, reviewed H2.2 candidate and disabled shadow distinguishable. A future installer or product bundle must not accidentally activate multiple writers or install an old plugin alongside an upgraded candidate.

### 9.7 Operational scripts and logging

The setup/start/stop/model-benchmark PowerShell files under `scripts/` are empty. Core logging/exceptions and several benchmark/history/LLM utility files are empty. The managed [server/RobloxAI-Python.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/RobloxAI-Python.ps1) is implemented and should not be confused with those placeholders.

Remaining work includes supported launch/shutdown commands, explicit worker ownership, dependency checks, model availability diagnostics, bounded/redacted logging and repeatable benchmark definitions. A performance claim requires measured workload/model/hardware evidence; hardware settings alone are not optimization results.

### 9.8 Repository hygiene and CI

The tree includes tracked `__pycache__` files and SQLite database artifacts. The root [.gitignore](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/.gitignore) is minimal, and no workflow files or Actions runs were found in this snapshot. Future maintenance should define what data is intentionally versioned, move runtime caches/databases out of tracked source where appropriate, supply safe test fixtures and improve ignore rules without erasing useful local data.

A CI plan should at minimum exercise the platform-independent unit/static/HTTP tests and Windows-specific import/path/locking behavior where supported. CI cannot replace actual Studio acceptance. Platform skips and source/static tests should remain visible, particularly given the earlier Windows pytest-ID, CRLF, sibling-import and symlink issues.

## 10. Validation record and checks for this report

### 10.1 Historical full-suite checkpoints

The following are recorded developer Windows results, not independently rerun results from this report. They are separate snapshots; skips are not passes and the rows must not be added together.

| Checkpoint | Full suite passed | Skipped | Evidence |
| --- | ---: | ---: | --- |
| Step 10 | 529 | Not specified in issue summary | Issue #13 |
| Step 11 | 695 | Not specified | Issue #14 final verification |
| Step 12 | 870 | Not specified | Issue #15 final verification |
| Step 13 | 1,012 | Not specified | Issue #16 final verification |
| Step 14 | 1,070 | Not specified | Issue #17 final verification |
| Step 15 | 1,130 | Not specified | Issue #18 final verification |
| Step 16 | 1,224 | Not specified | Issue #19 final verification |
| Step 17 | 1,353 | 2 | Issue #20 final verification |
| Step 18 gate/simulator | 1,412 | 2 | Issue #21 body |
| Step 18.1 tests | 1,470 | 2 | Issue #21 body |
| Step 18.2 later baseline | 1,593 | 2 | Issue #21 body |
| Step 18.3 after repairs | 1,703 | 3 | Issue #21 body |
| Step 18.4 | 1,803 | 5 | Issue #21 body |
| Step 18.5A | 1,882 | 8 | Issue #21 body |
| Step 18.5B | 1,908 | 8 | Issue #21 acceptance comment |
| C1 | 2,003 | 9 | Issue #21 comments |
| C2 | 2,097 | 11 | Issue #21 final C2 comment |
| D | 2,174 | 11 | Issue #21 final D comment |
| E1 | 2,274 | 11 | Issue #21 E1 acceptance |
| E2 | 2,398 | 11 | Issue #21 E2 acceptance |
| F1 | 2,477 | 11 | Issue #21 F1 acceptance |
| F2 | 2,591 | 11 | Issue #21 F2 acceptance |
| G1 | 2,724 | 11 | Issue #21 G1 acceptance |
| G2 | 2,833 | 11 | Issue #21 G2 acceptance |
| H1 | 2,977 | 11 | Issue #21 H1 acceptance |
| H2 | 3,041 | 13 | Issue #21 H2 automated acceptance |
| H2.1 | 3,101 | 15 | [docs/step18_5/VALIDATION_HISTORY.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/docs/step18_5/VALIDATION_HISTORY.md) |
| H2.2 | 3,162 | 17 | Same validation history |
| I1 | 3,199 | 17 | Same validation history |
| I2 | 3,261 | 17 | Same validation history |
| I3A | 3,336 | 17 | Same validation history |
| I3B1 initial / later | 3,391 / 3,466 | 17 | Separate documented checkpoints |
| I3B2 / I3C | 3,538 | 17 | Dedicated focused gates also recorded |
| I3D | 3,591 | 17 | Same validation history |
| I3E | 3,661 | 17 | Same validation history |
| **I3F** | **3,784** | **17** | Latest documented Windows acceptance |
| **I3G** | **No later recorded Windows result found** | — | Source present at inspected head; direct smoke checks below |

The latest recorded **15 transactions / 0 unresolved** is a historical private-journal audit reported in the docs. This report did not inspect the developer's current private journal and does not assert that it is still clear now.

### 10.2 Checks actually performed for this report

- Retrieved the complete repository tree and pinned all source reads to one commit.
- Retrieved all issues and all Step 18 comments, and distinguished actual issue state from stale body headings.
- Read all four Step 18.5 docs and compared their checkpoint with current code.
- Verified **239** reconstructed nonempty text files against their Git blob hashes; parsed **219** Python files for the source inventory.
- Directly executed I3G's standard-library-only coverage generation for the canonical 71 schedules and all 4,096 length-three symbolic schedules.
- Asserted report equality after reversing scenario order and asserted that all independent-identity/delivery/mutation/production/source/journal flags stayed false.
- Attempted the three focused I3G pytest files. The command could not run because this environment reported **`No module named pytest`**. No pytest pass count or full-suite rerun is claimed.
- Did not connect to Studio, start a write transport, inspect private source backups/journals, install plugins, alter GitHub code/issues, or perform a live mutation.

| Direct I3G check | Canonical matrix | Length-three exhaustive matrix |
| --- | --- | --- |
| Symbolic schedules | 71 | 4,096 |
| Missing exact phase/fault pairs | 0 | 48, expected for this trace length |
| Scenario-order invariant | Yes | Yes |
| Independent identity/write/delivery flags | All false | All false |
| Report SHA-256 | `8c980f6e579ec5ee267213f415ac9cf0423a3ad0fc2ead6cdd7555259e8f0a04` | `6a476bc348499f983ace4e8007bd5fc82f6aa4c91b6028751d591531817b17fe` |

These smoke checks verify deterministic behavior of the checked-in symbolic report path only. They are not a substitute for the missing focused/full pytest rerun or for any live platform acceptance.

## 11. Documentation discrepancies

| Source | Current discrepancy | Needed documentation correction |
| --- | --- | --- |
| Master roadmap #3 | Headline stops at 1,353/2 and says writes have not been implemented | State that restricted disposable labs exist; keep general production/model writing disabled; identify latest accepted evidence separately from newest code |
| Closed Steps 11–16 | Opening heading still says planned | Replace the headline with completed status and preserve historical preparation/verification narrative |
| Closed Step 17 | Opening heading says local verification pending | Promote final accepted status while retaining vault skips and unrun optional manual backup demo |
| Step 18 headline | Says simulation-only/real transport pending | Describe simulator plus accepted restricted transport/policy/adapter/recovery labs, with the general boundary still open |
| [docs/step18_5/README.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/docs/step18_5/README.md) | Current accepted row ends at I3F | Add I3G as code-present and record its exact later Windows evidence only when available |
| `ROADMAP_AND_HANDOFF.md` | Still proposes I3G as future work | Mark report implementation as present; redefine next work without implying live delivery |
| `SECURITY_AND_ARCHITECTURE.md` | I3F wording includes a stale “source pending” phrase alongside completed sync | Use one unambiguous source-sync status and add I3G's strictly symbolic boundary |
| `VALIDATION_HISTORY.md` | No I3G checkpoint | Add focused/full results, exact commit, source fingerprint and evidence category after actual validation |
| Root README | Incomplete backend-scaffold text and unimplemented API examples | Document actual CLI entrypoints, dependencies, Bridge/lab separation, supported commands and current limits |
| Plugin README / project manifest | Empty | Explain standalone read Bridge versus historical labs/candidates and modular plugin status |
| Test/evidence wording | Some early text contains estimates or reconstructed partial runs | Preserve them as historical estimates; make the last verified actual result easy to find |

Updating these records is useful next work, but it was not performed on GitHub as part of this reporting request.

## 12. Recommended implementation sequence

This sequence is a recommendation based on the inspected dependency graph and present gaps; it does not renumber the existing issues.

1. **Reconcile the current checkpoint.** Run focused I3G and the complete Windows regression on the actual checkout, record exact results and commit, and update stale docs/issue headlines. Keep accepted I3F evidence and new I3G code clearly separate until that happens.
2. **Make local installation reproducible.** Fill dependency/package metadata, identify the real CLI entrypoint, repair the README and add appropriate automated checks. This can proceed independently of live writing research.
3. **Finish Step 18's trust/identity/crash specification.** Resolve what the platform can actually guarantee, retain quarantine for unsupported races, and define bounded capability/transaction semantics before expanding transport behavior.
4. **Continue v2 in separately bounded increments.** Connection-only evidence first; command delivery, callbacks and recovery only in explicitly reviewed later scopes. Existing shadow defaults should remain clear and deliberate.
5. **Implement and accept the supported Step 18 execution scope.** Integrate actual trusted registries, locks, durable evidence, exact-target editor conditions, readback and conservative recovery. Add object/property capabilities only after their own read/version contracts exist.
6. **Build Step 19 and then Step 20.** Start with a bounded read-only run controller if useful, but do not claim completion of the full write/test loop before its dependencies. Add durable checkpoints before relying on unattended long runs.
7. **Implement Steps 21 and 22 together at the provenance boundary.** Summary coverage and deletion invalidation should share stable message identity/version rules from their first integration.
8. **Add retrieval and Studio test execution.** Step 23 improves grounding; Step 24 supplies actual game-test evidence for repair iteration. These should integrate through trusted contracts, not bypasses.
9. **Build the full Studio UI on stable services.** Preserve exact action material, uncertainty and cancellation, and avoid exposing laboratory internals as product controls.
10. **Complete unified observability, broad hardening and release acceptance.** Reuse existing scoped evidence components, but validate the complete integrated application and its actual defaults before Step 28.

Useful parallel independent work includes packaging/documentation, summary-store design, and UI information architecture. The report's ordering reflects technical dependencies, not a requirement to postpone every non-writer task until identity research is finished.

## 13. Source and CLI inventory

The inventory below lists implemented application modules and their public responsibilities, developer CLI entrypoints, and standalone Lua files. Definitions are extracted from the pinned source; a public class/method name is not itself proof of successful runtime acceptance. Detailed stage behavior and limits are described above.

### Assistant

**[server/app/assistant/chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/chat_service.py)** — 378 lines.

Coordinates AI responses, conversation history, persistent project memory, and optional context budgeting.

- [ChatResponse](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/chat_service.py#L60): One successfully generated assistant response.
- [Conversation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/chat_service.py#L74): A loaded conversation and its message history.
- [ChatService](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/chat_service.py#L88): Coordinates conversations, the model, and optional context budgeting. Public members: `create_conversation`, `active_conversation_id`, `switch_conversation`, `get_conversation_ids`, `active_project_name`, `select_project`, `get_active_project_memory`, `last_context_result`, `chat`, `get_history`, `clear_history`, `delete_conversation`.

**[server/app/assistant/context_manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/context_manager.py)** — 294 lines.

Builds bounded LLM prompts while preserving stored history.

- [ContextBudgetError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/context_manager.py#L34): Required system instructions and user request do not fit the budget.
- [ContextResult](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/context_manager.py#L42): Immutable/data or service type defined by this module.
- [ContextManager](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/context_manager.py#L57): Assemble an Ollama prompt while reserving estimated output capacity. Public members: `input_budget`, `estimate_tokens`, `build`.

**[server/app/assistant/orchestrator.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py)** — 510 lines.

Coordinates read-only development-plan proposals, review previews, explicit human review lifecycle integration, and temporary in-memory plan tracking. Deliberately contains NO tool-execution path.

- [OrchestrationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L40): Raised when safe proposal orchestration cannot continue.
- [ProposalNotFoundError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L47): Raised when a requested proposal is not present in this session.
- [ProposalPlanner](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L57): Minimum Planner interface required by the orchestrator. Public members: `create_plan`.
- [PlanProposal](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L78): One validated but unapproved plan held in temporary memory. Public members: `status`.
- [StepReview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L100): Read-only safety preview for a proposed planning step. Public members: `can_execute`.
- [PlanReview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L128): Immutable review snapshot of a stored proposal and its steps. Public members: `requires_approval`.
- [ReviewRequestStatus](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L147): Snapshot of a human review request tied to a particular proposal.
- [Orchestrator](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/orchestrator.py#L216): Generate, track, and review plans without executing anything. Public members: `propose`, `list_proposals`, `get_proposal`, `attach_approval_service`, `request_review`, `preview_review`, `approve_review`, `reject_review`, `list_review_statuses`, `review`, `discard_proposal`.

**[server/app/assistant/planner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py)** — 468 lines.

Generates strictly validated development proposals. Optionally budgets planning context using ContextManager. Never executes tools, edits files, or approves actions.

- [TextGenerationProvider](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py#L32): Any local model provider offering generate(prompt, system). Public members: `generate`.
- [PlannerValidationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py#L44): The model's response does not satisfy the planning schema.
- [PlanStep](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py#L57): A single, unapproved activity proposed by the language model.
- [DevelopmentPlan](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py#L77): A validated proposal; validation does not constitute approval. Public members: `status`.
- [Planner](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/planner.py#L233): Produce fully validated plans using the existing local model API. Public members: `create_plan`, `parse_plan`.

### Core and inference

**[server/app/core/config.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/config.py)** — 276 lines.

Loads, validates, and resolves RobloxAI configuration from settings.toml and models.toml.

- [ConfigurationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/config.py#L49): Raised when RobloxAI configuration is invalid.
- [load_config](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/config.py#L121): Load settings and resolve the active model profile.
- [get_config_value](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/config.py#L264): Safely retrieve a configuration value.

### Local inference provider

**[server/app/llm/ollama_provider.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/ollama_provider.py)** — 222 lines.

Communicates with Ollama's local HTTP API to check availability and generate model responses.

- [OllamaProviderError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/ollama_provider.py#L23): Raised when communication with Ollama fails.
- [OllamaProvider](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/ollama_provider.py#L35): HTTP client for locally running Ollama models. Public members: `health_check`, `generate`, `close`.

### Trusted services and offline models

**[server/app/services/action_authorization_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py)** — 498 lines.

Records explicit human decisions for ONE validated Roblox Studio action at a time, bound to the exact action batch, source content, parent plan, and step. NEVER runs tools, creates execution tokens, or edits Studio.

- [ActionAuthorizationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L42): Base error for the local human-action authorization workflow.
- [ActionAuthorizationNotFoundError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L46): No authorization request exists for the supplied identifier.
- [ActionAuthorizationStateError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L50): A request cannot be decided in its current state.
- [ActionAuthorizationConfirmationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L54): A trusted human's confirmation does not match the exact review.
- [ActionAuthorizationRequest](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L63): One human-review request for exactly one stored action draft.
- [ActionAuthorizationPreview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L98): The exact information a trusted UI must display to a human. Public members: `can_execute`.
- [ActionAuthorizationDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L141): A recorded human decision; NOT a Studio permission or grant. Public members: `can_execute`.
- [ActionAuthorizationService](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_authorization_service.py#L175): Collect exact-action human decisions without executing anything. Public members: `get_status`, `get_request`, `list_requests`, `request_action`, `preview`, `authorize`, `deny`, `get_decision`, `action_status`.

**[server/app/services/action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py)** — 463 lines.

Validates and tracks proposed Roblox Studio actions. Binds inert action descriptions to real, unchanged plans. NEVER runs tools, executes Luau, or modifies Studio.

- [ActionValidationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py#L44): Raised when a model-proposed action does not match the strict schema.
- [ActionStateError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py#L48): Raised when a proposal is stale, missing, or unsuitable for a draft.
- [ProposedAction](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py#L53): Description of one operation; this object is NOT executable.
- [ActionBatch](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py#L76): An exact set of proposed actions bound to one registered plan step. Public members: `status`.
- [ActionReview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py#L111): Read-only report explaining why an action batch cannot execute. Public members: `can_execute`.
- [ActionService](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/action_service.py#L292): Validate and track inert Studio action drafts without dispatching. Public members: `propose_actions`, `get_batch`, `list_batches`, `discard_batch`, `review_batch`.

**[server/app/services/approval_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py)** — 443 lines.

Tracks explicit human review decisions for proposed RobloxAI plans and individual plan steps. Never calls a model, executes a tool, or edits Studio.

- [ApprovalError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L41): Base exception for invalid approval lifecycle operations.
- [ApprovalRequestNotFoundError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L45): An approval request does not exist in this service session.
- [ApprovalStateError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L49): An approval request is stale, expired, or already decided.
- [ApprovalConfirmationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L53): A human confirmation does not match the exact reviewed request.
- [ApprovalRequest](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L62): Exact proposal/step snapshot for which a decision is requested. Public members: `scope`.
- [ApprovalPreview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L93): Visible information the trusted UI must show before a decision.
- [ApprovalDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L119): Historical record of a decision, not permission to run tools.
- [ApprovalService](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L189): Capture explicit human review decisions without executing actions. Public members: `proposal_source`, `get_request`, `get_status`, `create_request`, `list_requests`, `review`, `approve`, `reject`, `get_decision`.
- [proposal_fingerprint](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/approval_service.py#L145): Return a reproducible hash covering the complete proposed plan.

**[server/app/services/autonomy_policy.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py)** — 579 lines.

Decides whether routine work may continue unattended, whether a significant decision needs human review, or whether an operation must be blocked outright. IMPORTANT: POLICY RESULTS ARE NOT TOOL PERMISSIONS OR EXECUTION TOKENS. This module never invokes tools, reads Studio, edits files, calls Ollama, or changes the conversation database.

- [AutonomyPolicyError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L94): Configuration or an operation request cannot be accepted safely.
- [AutonomyBudgetError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L98): An automation run has been cancelled or exceeded a hard budget.
- [PolicySettings](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L103): Validated, trusted settings read from settings.toml by the host.
- [TrustedWorkScope](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L129): A trusted controller's earlier work-scope review, NOT LLM text.
- [PolicyRequest](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L146): One proposed operation to classify; NEVER an execution request.
- [PolicyDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L157): A read-only classification that grants NO executable capability. Public members: `needs_human_review`, `may_continue_without_prompt`, `can_execute`.
- [BudgetSnapshot](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L187): Read-only counters for an autonomous run's local safety budget.
- [AutonomyPolicy](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L335): Classify trusted application requests without executing anything. Public members: `evaluate`, `evaluate_studio_read_request`.
- [AutonomyRunBudget](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L505): Reserve bounded work units without actually dispatching any tools. Public members: `reserve_actions`, `record_retry`, `cancel`, `snapshot`.
- [policy_from_config](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/autonomy_policy.py#L227): Construct policy from the existing load_config() result.

**[server/app/services/backup_vault.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/backup_vault.py)** — 313 lines.

Explicit, atomic local backups of trusted source snapshots, plus source-hash-guarded, NONEXECUTING recovery drafts.

- [BackupError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/backup_vault.py#L39): A local backup cannot be saved, validated or recovered safely.
- [BackupRecord](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/backup_vault.py#L44): Verified local archive contents; raw Luau is hidden from repr. Public members: `can_execute`.
- [BackupVault](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/backup_vault.py#L64): Persist immutable per-preview snapshots only on an EXPLICIT save call. Public members: `save`, `load`, `list_ids`, `propose_recovery`.

**[server/app/services/change_preview_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py)** — 453 lines.

Build exact, inert Luau edit previews and guarded rollback drafts.

- [PreviewError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L40): A draft or evidence source cannot produce a trustworthy preview.
- [ChangeConflictError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L44): An expected source hash or exact source target no longer matches.
- [PreviewExpiredError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L48): The preview or its original observation exceeds its allowed lifetime.
- [ScriptChangePreview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L53): Immutable local comparison, never a permission or write command. Public members: `has_change`, `can_execute`.
- [DryRunCheck](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L96): A fresh read matched this preview's baseline, but CAS is still required. Public members: `can_execute`.
- [RollbackDraft](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L112): Inert reverse edit with optimistic hash precondition. Public members: `can_execute`.
- [ObjectChangeDesign](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L134): Bounded property *design*, blocked until property-read support exists. Public members: `can_execute`.
- [ChangePreviewService](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L239): Store bounded, exact in-memory previews for ActionService write drafts. Public members: `prepare`, `get`, `discard`, `dry_run_check`, `rollback_proposal`.
- [validate_script_receipt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L176): Recheck the exact paired-session request, response and source digest.
- [design_bounded_property_change](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/change_preview_service.py#L415): Design a bounded property change without pretending to read properties.

**[server/app/services/grounded_action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py)** — 446 lines.

Let a local LLM propose the NEXT bounded read-only Studio action using current, successful, correlated Step 15 observation receipts.

- [GroundedDraftError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L55): A draft cannot be generated or registered safely in this context.
- [GroundedGenerationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L59): The model failed, returned invalid text, or proposed ungrounded actions.
- [LocalTextProvider](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L63): The minimum interface used by the existing local Ollama provider. Public members: `generate`.
- [EvidenceNode](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L72): A path and type CLAIMED by the paired read-only Studio plugin.
- [GroundedEvidence](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L82): Immutable bounded snapshot of current, successfully recorded reads. Public members: `independent_studio_attestation`, `includes_script_source`.
- [GroundedActionDraft](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L109): One VALIDATED but still inert model-proposed batch, with provenance. Public members: `can_execute`.
- [GroundedActionService](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/grounded_action_service.py#L124): Translate read evidence to model guidance, then strictly validate it. Public members: `evidence`, `build_prompt`, `propose`.

**[server/app/services/live_interruption_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/live_interruption_guard.py)** — 207 lines.

Inspect ONE already-interrupted real scoped transaction under its existing exact-target lock; optionally observe through E2 readback.

- [LiveInterruptionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/live_interruption_guard.py#L22): Fail-closed incident observation rejected; never clears a transaction.
- [LiveInterruptionAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/live_interruption_guard.py#L38): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [LiveInterruptionObservation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/live_interruption_guard.py#L62): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [LiveInterruptionGuard](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/live_interruption_guard.py#L92): Requires a *real, already-held* cooperating exact-target OS lock. Public members: `assess`, `observe`.

**[server/app/services/locked_sandbox_transaction.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/locked_sandbox_transaction.py)** — 184 lines.

Hold the exact-target OS lock for the ENTIRE human-reviewed fixed sandbox transaction: backup -> journal -> CAS -> readback -> final.

- [LockedTransactionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/locked_sandbox_transaction.py#L22): The transaction lifecycle or cross-process ownership is unsafe.
- [LockedSandboxTransaction](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/locked_sandbox_transaction.py#L35): Narrow opt-in wrapper around the *real* Step 18.4 policy-bound lab. Public members: `locked`, `can_execute_general_studio_writes`, `transaction_id`, `status`, `prepare`, `queue`, `progress`, `close`.

**[server/app/services/policy_bound_sandbox.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_sandbox.py)** — 271 lines.

Bind exact trusted Step 18 action/plan/review/policy evidence to Step 18.3's journaled, fixed-fixture CAS sandbox transaction.

- [SandboxPolicyError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_sandbox.py#L25): A trusted plan, action, policy, identity or sandbox constraint failed.
- [SandboxPolicyStatus](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_sandbox.py#L30): Immutable/data or service type defined by this module.
- [PolicyBoundSandboxSession](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_sandbox.py#L41): Single-use, explicitly reviewed bridge from trusted gate to CAS lab. Public members: `preview_id`, `ensure_fresh_preview`, `status`, `prepare`, `queue`, `progress`, `close_unfinished`, `can_execute_general_studio_writes`.

**[server/app/services/policy_bound_scoped_cas.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_scoped_cas.py)** — 236 lines.

Require current trusted plan/action approval and exact Step17 source preview before using the Step18.5C1 locked scoped CAS lab.

- [ScopedPolicyError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_scoped_cas.py#L22): Trusted approval, exact source, scope or policy is missing or stale.
- [ScopedPolicyState](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_scoped_cas.py#L27): Immutable/data or service type defined by this module.
- [PolicyBoundScopedCASSession](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/policy_bound_scoped_cas.py#L37): Single-use security wrapper around the existing disposable lab session. Public members: `general_studio_writes_enabled`, `ensure_fresh_preview`, `status`, `prepare`, `queue`, `progress`, `close`.

**[server/app/services/queued_interruption_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_interruption_guard.py)** — 216 lines.

Interpret existing scoped queued/delivered journal evidence after a stopped writer, without mistaking queue/ack state for Studio truth.

- [QueuedInterruptionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_interruption_guard.py#L23): An ambiguous incident cannot be silently settled or replayed.
- [QueuedInterruptionAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_interruption_guard.py#L45): Immutable/data or service type defined by this module.
- [QueuedInterruptionObservation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_interruption_guard.py#L71): Immutable/data or service type defined by this module.
- [QueuedInterruptionGuard](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_interruption_guard.py#L131): Exact-target, locked, source-free review of a stopped queued writer. Public members: `assess`, `observe`.

**[server/app/services/queued_live_supervision.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_live_supervision.py)** — 207 lines.

Source-free preflight for a human-led queued CAS interruption, followed by interpretation of genuine G1 read-only observations.

- [QueuedLiveSupervisionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_live_supervision.py#L36): Fail-closed, read-only supervised incident assessment.
- [QueuedLivePreflight](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_live_supervision.py#L41): Immutable/data or service type defined by this module.
- [QueuedLiveReview](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_live_supervision.py#L61): Immutable/data or service type defined by this module.
- [QueuedLiveSupervisor](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/queued_live_supervision.py#L92): No permission is generated: even 'clear' means only manual setup may begin. Public members: `preflight`, `review_observation`.

**[server/app/services/read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py)** — 416 lines.

Execute bounded READ-ONLY Studio actions from validated plans, using the already-authenticated StudioInspector and autonomy policy.

- [ReadExecutionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py#L65): The trusted controller cannot dispatch this action safely.
- [ReadPrerequisiteError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py#L69): A dependency lacks complete, still-current read-only evidence.
- [ReadExecutionRecord](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py#L74): Result of ONE validated request; NOT a write-authorization token. Public members: `success`, `can_modify_studio`.
- [ReadStepCompletion](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py#L108): Exact manifest of successful reads for one INSPECT step. Public members: `independently_verified`.
- [TrustedReadOnlyExecutor](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/read_only_executor.py#L132): Consume trusted, stored action drafts through StudioInspector only. Public members: `budget`, `cancel`, `records`, `step_completed`, `complete_inspect_step`, `execute`.

**[server/app/services/readonly_bridge_snapshot.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/readonly_bridge_snapshot.py)** — 189 lines.

Provide a bounded, source-free, locally-derived observation of the existing in-memory read-only StudioBridge session for offline tests.

- [ReadonlySnapshotError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/readonly_bridge_snapshot.py#L26): Fixed, source-free local state error; never echo session identifiers.
- [ReadonlySessionSnapshot](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/readonly_bridge_snapshot.py#L39): Opaque host-session observation; NOT a credential or identity proof.
- [SnapshotDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/readonly_bridge_snapshot.py#L61): Immutable/data or service type defined by this module.
- [ReadonlyBridgeSnapshotAdapter](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/readonly_bridge_snapshot.py#L77): One-shot, read-only adapter over a *real in-memory* StudioBridge. Public members: `state`, `capture`, `check_current`, `revoke`, `close`.

**[server/app/services/sandbox_policy_receipts.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_policy_receipts.py)** — 203 lines.

Atomically persist source-free policy + exact review fingerprints for each journaled disposable Studio CAS transaction.

- [PolicyReceiptError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_policy_receipts.py#L26): Trusted policy evidence could not be safely saved or validated.
- [PolicyReceipt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_policy_receipts.py#L66): Immutable/data or service type defined by this module. Public members: `grants_studio_execution`.
- [SandboxPolicyReceiptStore](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_policy_receipts.py#L87): Strict, off-Git, one-file-per-transaction local evidence archive. Public members: `save`, `load`.

**[server/app/services/sandbox_transaction_journal.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_transaction_journal.py)** — 362 lines.

Append-only, strictly validated local transaction events, crash recovery classification, and source-free audit evidence.

- [JournalError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_transaction_journal.py#L45): A durable record is untrusted, unavailable or cannot be safely updated.
- [JournalEvent](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_transaction_journal.py#L100): Immutable/data or service type defined by this module. Public members: `may_retry_automatically`.
- [SandboxTransactionJournal](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_transaction_journal.py#L119): Append-only local transaction ledger with no source text or Studio API. Public members: `create`, `load`, `history`, `append`, `list_ids`, `needs_human_reconciliation`, `mark_unknown_after_restart`, `record_observation`.

**[server/app/services/sandbox_write_session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_write_session.py)** — 269 lines.

Bind the existing Studio read-only inspector, source BackupVault, separate fixed-sandbox transport, and durable journal together.

- [SandboxWriteSessionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_write_session.py#L33): No automatic retry or Studio mutation should follow this error.
- [SandboxSessionResult](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_write_session.py#L38): Immutable/data or service type defined by this module.
- [SandboxWriteSession](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_write_session.py#L51): Explicit, paired, human-operated sandbox lab. Studio plugin alone writes. Public members: `prepare`, `queue`, `progress`, `close_unfinished`.
- [inspect_after_restart](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/sandbox_write_session.py#L225): READ ONLY recovery: classify fresh source; never dispatch restore/retry.

**[server/app/services/scoped_cas_lab_journal.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_journal.py)** — 209 lines.

Crash-visible write-ahead intent, immutable event chain and guarded read-only reconciliation for disposable scoped Studio edits.

- [ScopedJournalError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_journal.py#L40): An untrusted or unresolved transaction must never be silently reused.
- [ScopedLabJournal](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_journal.py#L56): Immutable/data or service type defined by this module. Public members: `history`, `audit`, `assert_clear`, `create`, `append`, `reconcile`.

**[server/app/services/scoped_cas_lab_session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_session.py)** — 197 lines.

Private backup + durable write-ahead journal + OS exact-target lock around an explicitly human-reviewed DISPOSABLE scoped CAS command.

- [ScopedLabSessionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_session.py#L25): Session cannot safely proceed or its final state is not known.
- [ScopedLabState](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_session.py#L29): Immutable/data or service type defined by this module.
- [ScopedCASLabSession](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_cas_lab_session.py#L37): Immutable/data or service type defined by this module. Public members: `prepare`, `queue`, `progress`, `status`, `close`.

**[server/app/services/scoped_crash_drill.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py)** — 249 lines.

Kill a subprocess after fsynced synthetic scoped journal transitions and verify kernel lock release WITHOUT clearing journal quarantine.

- [CrashDrillError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py#L32): Failed closed: never interpret a malformed drill as successful recovery.
- [CrashDrillResult](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py#L37): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [private_drill_root](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py#L53): A known basename outside git/symlinks, never any user's live journal.
- [child_run](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py#L91): Worker: make journal entries under lock, signal ready, await parent kill.
- [run_crash_drill](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py#L141): Actually kill a worker holding the OS lock after a durable journal step.
- [main](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_crash_drill.py#L217): Public module function; see source for exact arguments and validation.

**[server/app/services/scoped_epoch_envelope_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_epoch_envelope_model.py)** — 221 lines.

Fail-closed, deterministic model of session/command binding.

- [EpochEnvelopeError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_epoch_envelope_model.py#L16): Malformed offline contract input; never means any live session is safe.
- [EpochBoundEnvelope](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_epoch_envelope_model.py#L55): Synthetic metadata, not a session credential or independently attested ID.
- [EnvelopeDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_epoch_envelope_model.py#L91): Immutable/data or service type defined by this module.
- [ScopedEpochEnvelopeModel](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_epoch_envelope_model.py#L101): One-shot offline delivery -> probe -> consumption -> callback model. Public members: `phase`, `probe_sequence`, `callback_attempts`, `disconnect`, `replace_session`, `probe`, `consume_approval`, `callback`.

**[server/app/services/scoped_failure_matrix.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_failure_matrix.py)** — 82 lines.

Classify simulated failures and immutable post-restart journal state.

- [FailurePoint](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_failure_matrix.py#L17): Immutable/data or service type defined by this module.
- [FailureAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_failure_matrix.py#L43): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [assess_injected_failure](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_failure_matrix.py#L61): Pure offline classification; failure point MUST be a test harness input.

**[server/app/services/scoped_plugin_h21_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h21_upgrade.py)** — 243 lines.

Create a separate H2.1 Luau candidate from the known H2 plugin.

- [H21UpgradeError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h21_upgrade.py#L16): Unknown or modified source anchors are not safe to patch silently.
- [H21UpgradeReport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h21_upgrade.py#L190): Immutable/data or service type defined by this module.
- [generate_h21_plugin](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h21_upgrade.py#L35): Pure, exact-anchor transformation of the H2 Luau source.
- [run_h21_upgrade](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h21_upgrade.py#L215): Never modify V1/H2. Create only a new, exclusive H2.1 plugin file.

**[server/app/services/scoped_plugin_h22_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h22_upgrade.py)** — 189 lines.

Create a separate, auditable diagnostic Luau candidate from H2.1.

- [H22UpgradeError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h22_upgrade.py#L16): The reviewed H2.1 source or output path did not match expectations.
- [H22Report](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h22_upgrade.py#L142): Immutable/data or service type defined by this module.
- [generate_h22_plugin](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h22_upgrade.py#L67): Pure exact-anchor H2.1 -> H2.2 transformation, no mutation or I/O.
- [run_h22_upgrade](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h22_upgrade.py#L152): Read pinned H2.1 and exclusively create a separate H2.2 candidate.

**[server/app/services/scoped_plugin_h2_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h2_upgrade.py)** — 250 lines.

Produce an opt-in hardened Luau plugin from exact reviewed V1 source; never modify V1 or open a Studio/network connection.

- [PluginUpgradeError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h2_upgrade.py#L16): Reject unknown input / ambiguous patch anchors instead of guessing.
- [UpgradeReport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h2_upgrade.py#L203): Immutable/data or service type defined by this module.
- [generate_h2_plugin](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h2_upgrade.py#L31): Upgrade only known V1 structure; a different upstream version is denied.
- [run_upgrade](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_plugin_h2_upgrade.py#L213): Generate a NEW Luau file. No existing plugin is ever overwritten.

**[server/app/services/scoped_policy_receipts.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_policy_receipts.py)** — 189 lines.

Persist source-free, exact reviewed policy evidence for ONE journaled disposable scoped CAS transaction outside Git.

- [ScopedPolicyReceiptError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_policy_receipts.py#L25): Receipt missing, corrupt, redirected, or outside the fixed lab scope.
- [ScopedPolicyReceipt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_policy_receipts.py#L60): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [ScopedPolicyReceiptStore](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_policy_receipts.py#L80): Immutable/data or service type defined by this module. Public members: `save`, `load`.

**[server/app/services/scoped_recovery_readback.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_recovery_readback.py)** — 151 lines.

Bind crash/timeout recovery analysis to a NEW authenticated read-only Studio receipt; never write, replay or alter the journal.

- [RecoveryReadbackError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_recovery_readback.py#L22): A safe, correlated, fresh read-only observation could not be made.
- [RecoveryReadback](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_recovery_readback.py#L27): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [FreshRollbackCandidate](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_recovery_readback.py#L48): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [ScopedRecoveryReadback](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_recovery_readback.py#L63): Perform a single current read for an explicit, already-stopped session. Public members: `observe_uncertain`, `assess_verified_rollback`.

**[server/app/services/scoped_session_boundary_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_session_boundary_model.py)** — 172 lines.

Reproduce fail-closed boundary requirements in an INERT Python model.

- [BoundaryModelError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_session_boundary_model.py#L16): Malformed reviewer input; this model has no mutation capability.
- [LocalBoundaryTicket](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_session_boundary_model.py#L35): Reviewer-supplied hypothetical state; NOT an authenticated credential.
- [BoundaryDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_session_boundary_model.py#L72): Immutable/data or service type defined by this module.
- [ScopedSessionBoundaryModel](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_session_boundary_model.py#L83): Single-command reviewer-only state machine for race/interruption tests. Public members: `phase`, `callback_attempts`, `disconnect`, `reconnect`, `approve`, `callback`.

**[server/app/services/scoped_transaction_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py)** — 219 lines.

Cross-check existing source-free journal, private original backup, and exact Step18.5C2 policy receipt before recovery decisions.

- [BoundaryAuditError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py#L19): Corrupt/unreadable evidence must stop review, never allow a write.
- [TransactionAudit](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py#L44): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [RecoveryAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py#L64): Immutable/data or service type defined by this module.
- [RollbackAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py#L73): Immutable/data or service type defined by this module.
- [ScopedTransactionAuditor](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_transaction_audit.py#L82): No write path: injected existing journal/vault/policy read-only APIs. Public members: `audit`, `recovery_assessment`, `rollback_assessment`.

**[server/app/services/scoped_v2_fault_coverage_report.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py)** — 256 lines.

Deterministic source-free evidence of I3F symbolic schedule coverage.

- [FaultCoverageError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py#L63): Fixed, sanitized failure code; never interpolates caller material.
- [FaultCoverageReport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py#L104): Immutable, aggregate-only, source-free symbolic coverage evidence. Public members: `to_dict`, `to_json`.
- [build_fault_coverage](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py#L172): Run a bounded I3F symbolic oracle, not I3E/Studio or pytest itself.
- [canonical_fault_phase_matrix](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py#L229): Fixed I3G 5-phase x 12-fault matrix plus baseline and close checks.
- [exhaustive_three_event_matrix](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_fault_coverage_report.py#L253): Exactly 16^3 = 4096 symbolic schedules, not 4096 integration tests.

**[server/app/services/scoped_v2_host_role_correlation.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_host_role_correlation.py)** — 229 lines.

Correlate I3D's host-observed read-only Bridge session with an independently paired, in-process I3B shadow idle-only session.

- [HostRoleCorrelationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_host_role_correlation.py#L29): Invalid local configuration; never embeds secret or source data.
- [HostRoleCorrelationDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_host_role_correlation.py#L34): Source-free, nonauthorizing diagnostic with fixed reason strings.
- [ScopedV2HostRoleCorrelation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_host_role_correlation.py#L49): One-use, host-only observation of two independently managed roles. Public members: `state`, `capture_readonly`, `pair_shadow`, `observe`, `revoke`, `close`.

**[server/app/services/scoped_v2_lifecycle_fault_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_lifecycle_fault_model.py)** — 139 lines.

Deterministic, source-free state expectation model for read-only Bridge / idle-only v2 shadow lifecycle and interruption tests.

- [FaultOracleError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_lifecycle_fault_model.py#L18): Fixed validation reason only; no user payloads or session data.
- [FaultAction](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_lifecycle_fault_model.py#L22): Immutable/data or service type defined by this module.
- [FaultExpectation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_lifecycle_fault_model.py#L54): Only nonauthorizing states: new, read_observed, paired, correlated,
- [OfflineLifecycleFaultOracle](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_lifecycle_fault_model.py#L71): An event model, NOT a controller for the actual I3E implementation. Public members: `state`, `step`, `run`.

**[server/app/services/scoped_v2_shadow_binding.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_binding.py)** — 262 lines.

Check a synthetic reviewed-v2 frame against an in-process I3B shadow session and exercise I3A's non-executing callback model.

- [ShadowBindingError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_binding.py#L25): Invalid local test configuration; never include secrets in errors.
- [ShadowBindingResult](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_binding.py#L30): Redacted and non-authorizing by construction.
- [ScopedV2ShadowBindingPilot](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_binding.py#L43): Explicit *in-process* dry run, with real I3B generation rotation. Public members: `state`, `scoped_generation_for_local_test`, `pair_local_shadow`, `bind_local_draft_frame`, `probe`, `simulate_review`, `simulate_callback`, `note_read_generation_changed`, `disconnect`, `close`.

**[server/app/services/scoped_v2_shadow_continuity.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_continuity.py)** — 222 lines.

Model correlation of read-only Bridge and scoped v2 shadow peers.

- [ShadowContinuityError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_continuity.py#L22): Sanitized denial; never contains peer tokens, tags, or user input.
- [PluginReportedPeer](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_continuity.py#L39): Untrusted correlated report, NOT proof of Roblox Studio identity.
- [ContinuityAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_continuity.py#L81): Immutable/data or service type defined by this module.
- [OfflineDualRoleContinuity](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_shadow_continuity.py#L93): One challenge, two role reports, no authority and no live integration. Public members: `state`, `issue`, `compare`, `check_current`, `disconnect`.

**[server/app/services/scoped_v2_wire_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py)** — 272 lines.

Strictly parse a proposed v2 command frame and evaluate a simulated delivery, pending lease, human review, and repeated callback flow.

- [V2WireDesignError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py#L44): Sanitized offline design error; never includes source or credentials.
- [DraftReviewCommand](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py#L74): Immutable/data or service type defined by this module.
- [OfflineV2Decision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py#L143): Immutable/data or service type defined by this module.
- [OfflineV2ReviewHarness](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py#L158): One-time offline command receipt and hypothetical callback checks. Public members: `phase`, `receive`, `probe`, `approve`, `callback`, `disconnect`, `replace_session`.
- [decode_draft_command](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/scoped_v2_wire_contract.py#L91): Parse a hypothetical v2 frame; does not authenticate its sender.

**[server/app/services/studio_identity_boundary.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_identity_boundary.py)** — 94 lines.

Explicitly classify plugin-reported Roblox identities as claims, not an independent authorization to modify a production place.

- [StudioIdentityBoundaryError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_identity_boundary.py#L15): Invalid identity claim; claims never grant production permissions.
- [StudioIdentityClaim](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_identity_boundary.py#L20): An untrusted self-report from a locally paired Studio plugin. Public members: `independently_attested`, `grants_write_access`.
- [ProductionBoundaryDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_identity_boundary.py#L51): Inert, fail-closed decision record; NEVER a studio execution capability. Public members: `grants_execution`.
- [assess_production_identity](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_identity_boundary.py#L65): Make missing platform attestation visible; NEVER enable general writes.

**[server/app/services/studio_pending_epoch.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py)** — 283 lines.

Offline, fail-closed model of old-session invalidation, replay refusal, exact queued-command binding and bounded lease lifetime.

- [SessionEpochError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py#L24): Reject a missing, expired, revoked, replayed or mismatched session.
- [SessionEpoch](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py#L63): Opaque per-process session label; not a platform-authenticated identity.
- [PendingCommand](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py#L78): Immutable/data or service type defined by this module.
- [CommandGateAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py#L91): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [PendingEpochGuard](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_pending_epoch.py#L107): In-memory *simulation contract* for a future, upgraded Studio plugin. Public members: `pair`, `queue`, `delivered`, `inspect_pending`, `revoke`, `no_execution_capability`, `independently_attested`, `pending`, `evidence_fingerprint`.

**[server/app/services/studio_session_continuity.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_session_continuity.py)** — 136 lines.

Single-use challenge/claim contract for a FUTURE plugin update.

- [SessionContinuityError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_session_continuity.py#L18): Untrusted/malformed/replayed/stale plugin session claim.
- [SessionClaim](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_session_continuity.py#L26): Immutable/data or service type defined by this module. Public members: `independently_attested`.
- [SessionContinuityReport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_session_continuity.py#L57): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [SessionContinuityGuard](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/studio_session_continuity.py#L72): Inert local challenge validator, deliberately NOT wired to old plugins. Public members: `issue`, `review`.

**[server/app/services/trusted_scoped_dispatch_adapter.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_scoped_dispatch_adapter.py)** — 271 lines.

Bridge Step 17's registered, human-authorized exact action into the Step 18.5C2 policy-bound CAS transaction without a raw write API.

- [ScopedDispatchError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_scoped_dispatch_adapter.py#L31): A trusted registered action is not eligible for lab dispatch.
- [ScopedDispatchBinding](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_scoped_dispatch_adapter.py#L36): Source-free UX descriptor, NOT a token or general execution grant. Public members: `confirmation_phrase`, `grants_general_write_access`.
- [TrustedScopedDispatchAdapter](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_scoped_dispatch_adapter.py#L61): One-use *trusted-process* bridge from action registry to scoped CAS. Public members: `general_studio_writes_enabled`, `bind`, `prepare`, `queue`, `progress`, `lock_held`, `transaction_id`, `history`, `close`.

**[server/app/services/trusted_write_dispatcher.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py)** — 369 lines.

Authorize, backup, conflict-check, and audit bounded Luau changes.

- [WriteGateError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py#L35): The current trusted scope, review, or evidence forbids a write.
- [SimulatedWriteConflict](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py#L39): The exact target or expected SHA-256 differs inside the simulator.
- [WriteGateDecision](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py#L44): A trusted UX/policy classification, NEVER executable permission. Public members: `can_execute_studio`.
- [SimulatedWriteRecord](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py#L63): A durable *in-process* outcome; neither Studio proof nor permission. Public members: `studio_modified`, `can_execute_studio`.
- [SimulatedCASStore](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py#L93): Strict in-memory representation of ONE script, never a Studio writer. Public members: `digest`, `source_for_private_test`, `external_edit_for_test`.
- [TrustedWriteDispatcher](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/trusted_write_dispatcher.py#L142): Step 18 stage-1 trust gate with NO real Studio write path. Public members: `budget`, `cancel`, `records`, `preflight`, `simulate_commit`.

**[server/app/services/watchdog_timing_evidence.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py)** — 114 lines.

Assess manually copied fixed-format Studio timing events offline.

- [WatchdogTimingError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py#L25): Input is not a small, source-free timing trace with explicit stop times.
- [TimingEvent](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py#L30): Immutable/data or service type defined by this module.
- [TimingAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py#L38): Immutable/data or service type defined by this module.
- [parse_timing_lines](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py#L62): Public module function; see source for exact arguments and validation.
- [assess_timing](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/watchdog_timing_evidence.py#L81): Conservatively correlate telemetry with user-observed stop interval.

**[server/app/services/write_boundary_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_audit.py)** — 196 lines.

O_EXCL+fsync archive of policy-bound exact-source preflight data.

- [BoundaryAuditError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_audit.py#L25): A reviewed candidate could not be safely stored or loaded.
- [ArchivedPreflight](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_audit.py#L66): Immutable/data or service type defined by this module. Public members: `grants_execution`.
- [WriteBoundaryAudit](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_audit.py#L76): One immutable, source-free receipt per trusted preview (NOT a write log). Public members: `save`, `load`.

**[server/app/services/write_boundary_preflight.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_preflight.py)** — 41 lines.

Lock exact target, fetch fresh read, recheck real reviews/policy, persist a no-source preflight receipt, release lock. NO WRITES.

- [audited_write_preflight](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_preflight.py#L19): The only new workflow in Step 18.5A. Entirely non-executing.

**[server/app/services/write_boundary_recovery.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_recovery.py)** — 77 lines.

Evaluate a trusted Step 17 rollback draft against a fresh source.

- [ConditionalRollbackAssessment](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_recovery.py#L25): An independent readback comparison; NEVER an executable command. Public members: `grants_execution`.
- [assess_conditional_rollback](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_recovery.py#L41): Checks a prospective reversal; no backup load or execution is allowed.

**[server/app/services/write_boundary_scope.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_scope.py)** — 162 lines.

Bind a reviewed, trusted policy decision to one immutable script target, source pair, and fresh authenticated read receipt.

- [WriteBoundaryError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_scope.py#L23): The requested write was not supported by the trusted scope/evidence.
- [ExactWriteScope](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_scope.py#L47): Exact local administrator constraint; *not* proof of authorization. Public members: `grants_execution`.
- [ScopedWriteEvidence](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_scope.py#L70): Source-free reviewed evidence, one use in a later controller only. Public members: `grants_execution`.
- [validate_identity](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_scope.py#L34): Intentionally narrow, case-sensitive Studio path subset. No globs.
- [compile_write_evidence](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_boundary_scope.py#L103): Evaluate REAL Step 18 trusted registries + a *new* paired source read.

**[server/app/services/write_target_lock.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_target_lock.py)** — 143 lines.

Hold an OS-backed exclusive lock for one exact project/script.

- [TargetLockError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_target_lock.py#L21): Exclusive process-wide ownership of the exact target was not obtained.
- [StudioTargetLock](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/write_target_lock.py#L44): Exclusive lock across Python processes on both Windows and POSIX. Public members: `held`, `acquire`, `release`.

### Persistence

**[server/app/storage/conversation_store.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/conversation_store.py)** — 267 lines.

Stores RobloxAI conversations and messages in an SQLite database, including history retrieval, conversation management, and deletion.

- [ConversationStore](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/conversation_store.py#L25): Persists RobloxAI conversations and messages in SQLite. Public members: `create_conversation`, `add_message`, `get_history`, `get_conversation_ids`, `clear_history`, `delete_conversation`.

**[server/app/storage/project_memory_store.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/project_memory_store.py)** — 215 lines.

Persists summaries for individual RobloxAI projects in SQLite. Supports saving or updating memories, retrieving summaries, listing projects, and deleting stored memories.

- [ProjectMemoryStore](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/project_memory_store.py#L25): Stores persistent summaries for individual projects. Public members: `save_memory`, `get_memory`, `list_projects`, `delete_memory`.

### Studio contracts and transports

**[server/app/tools/scoped_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_cas_transport.py)** — 209 lines.

One-shot authenticated localhost delivery of a reviewed exact-source CAS proposal to a SEPARATE disposable Studio test plugin.

- [ScopedCASLabError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_cas_transport.py#L38): An invalid, unauthenticated, ambiguous or uncertain lab request.
- [ScopedCASIntent](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_cas_transport.py#L55): Frozen, in-memory demonstration intent, NOT trusted policy evidence. Public members: `for_disposable_test`, `validate`, `can_execute_general_studio_writes`, `studio_confirmation`, `console_confirmation`.
- [ScopedCASCoordinator](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_cas_transport.py#L108): One fixed local human-reviewed intent per ephemeral server lifetime. Public members: `pair`, `queue_reviewed_from_local_cli`, `poll`, `report`.
- [LocalScopedCASTransport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_cas_transport.py#L202): Dedicated third localhost port; never aliases normal read or CAS lab.

**[server/app/tools/scoped_v2_shadow_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py)** — 290 lines.

Exercise a distinct versioned session over a localhost-only, human-opt-in, COMMAND-FREE transport before any CAS integration.

- [V2ShadowError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py#L30): Fixed reason codes only; never include secret inputs or identifiers.
- [ShadowStatus](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py#L67): Immutable/data or service type defined by this module.
- [V2ShadowCoordinator](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py#L77): Ephemeral in-process session only, NOT a trusted policy authority. Public members: `pairing_token_for_local_console_only`, `status`, `pair`, `poll`, `disconnect`, `close`.
- [LocalV2ShadowTransport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py#L186): Optional loopback listener: /pair, /poll, /disconnect only. Public members: `start`, `close`.
- [strict_json](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/scoped_v2_shadow_transport.py#L47): Small flat JSON only; exact known shape, strict UTF-8 and no duplicates.

**[server/app/tools/studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py)** — 621 lines.

Authenticated, loopback-only, plugin-initiated HTTP transport for the already validated READ-ONLY Studio wire contract.

- [StudioBridgeError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L76): A local transport request could not be completed safely.
- [BridgeAuthenticationError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L80): Pairing secret was missing/incorrect or a session wasn't valid.
- [BridgeStateError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L84): A request is replayed, stale, out of order, or currently unavailable.
- [BridgeUnavailableError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L88): The plugin hasn't paired, or doesn't advertise the requested read.
- [BridgeTimeoutError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L92): A previously queued read did not return a matching reply in time.
- [BridgeObservation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L101): A result received over an authenticated local pairing session.
- [StudioBridge](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L223): Manages a paired plugin session; never runs Studio operations itself. Public members: `authenticate`, `connected`, `connect`, `enqueue_read`, `poll`, `submit_result`, `disconnect`, `wait_result`, `stop`.
- [LocalStudioBridgeServer](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_bridge.py#L473): Small local HTTP adapter; never accessible from network interfaces. Public members: `port`, `start`, `close`.

**[server/app/tools/studio_cas_lab_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py)** — 111 lines.

Deterministic FIXTURE hashes and offline outcome classification for an optional, human-operated Studio editor CAS experiment.

- [SandboxObservation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py#L43): Describes source content, never proves that Studio was edited. Public members: `can_execute_studio`.
- [PostUpdateObservation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py#L88): Read-after-write state; does not claim independent Studio identity.
- [sha256](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py#L28): Digest exact UTF-8 bytes, rejecting surrogate and non-string input.
- [classify_source](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py#L56): Only the two fixed fixtures are eligible for manual lab actions.
- [lab_callback_result](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py#L69): Offline model of the NO-YIELD Luau source compare callback.
- [classify_after](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_cas_lab_contract.py#L97): Never auto-retry an uncertain result of a yielding Studio API call.

**[server/app/tools/studio_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py)** — 719 lines.

Describes and validates VERSIONED, READ-ONLY messages for a future local Roblox Studio plugin bridge.

- [StudioProtocolError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L95): An encoded Studio message violates the strict v0.1 contract.
- [StudioProtocolVersionError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L99): No mutually supported or permitted protocol version exists.
- [StudioResponseMismatchError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L103): A response does not match the exact outstanding read request.
- [StudioHello](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L112): Plugin-advertised versions and capabilities, not authentication.
- [StudioNegotiation](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L126): Version/capability overlap selected by trusted Python code.
- [StudioToolRequest](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L137): One safely validated proposal for a read-only plugin operation.
- [StudioToolError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L157): Reported plugin failure, kept as ordinary untrusted data.
- [StudioHierarchyNode](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L168): One plugin-reported node, bounded by the requested root/depth.
- [StudioHierarchyResult](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L182): Read-only hierarchy snapshot reported by a future plugin.
- [StudioScriptResult](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L196): Luau script source returned as DATA, never run by this module.
- [StudioToolResponse](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L213): Correlated response; does not by itself prove live Studio execution.
- [decode_hello](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L374): Validate a peer's claimed versions/capabilities.
- [encode_hello](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L425): Serialize the same strictly limited hello format for local tests.
- [negotiate_hello](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L440): Choose a shared read-only version/capability set.
- [decode_request](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L457): Validate a complete read-only request received as JSON.
- [encode_request](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L489): Encode and revalidate a trusted Python request before any transfer.
- [make_request](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L515): Construct a safe INERT read request; do NOT dispatch it.
- [draft_request_from_action](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L545): Convert an ActionService draft into NON-EXECUTING read-only JSON.
- [decode_response](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_contract.py#L656): Parse a reported plugin reply only for an EXACT outstanding request.

**[server/app/tools/studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_inspection.py)** — 135 lines.

Coordinates strictly validated, authenticated plugin- REPORTED hierarchy and edit-time Luau source snapshots. NEVER edits, executes, authorizes, or persists Studio data.

- [InspectionReceipt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_inspection.py#L29): An immutable, observed-via-bridge read response with honest provenance. Public members: `success`, `source_sha256_validated`, `hierarchy`, `script`, `error`.
- [StudioInspector](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_inspection.py#L83): Trusted-controller read facade over an already paired StudioBridge. Public members: `inspect`, `read_script`.

**[server/app/tools/studio_sandbox_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py)** — 383 lines.

Pair an isolated Studio CAS lab on localhost and queue ONE fixed, manually confirmed sandbox-fixture action per process lifetime.

- [SandboxTransportError](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py#L45): No change is implied. For uncertainty, inspect Studio manually.
- [SandboxStatus](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py#L50): Public, sanitized diagnostic record: never contains bearer secrets.
- [SandboxCASCoordinator](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py#L78): One-shot in-memory write LAB coordinator, not a production dispatcher. Public members: `pairing_token_for_local_console_only`, `status`, `close`, `pair`, `queue`, `poll`, `report`, `abort_queued_for_local_cli`.
- [LocalSandboxCASTransport](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py#L270): Loopback HTTP server with a wholly separate, opt-in session/port. Public members: `start`, `stop`.
- [strict_json](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/studio_sandbox_cas_transport.py#L259): Small JSON objects only; reject duplicate keys, NaN and arrays.

### Interactive chat and developer CLI entrypoints

These tools have different defaults and scopes. A filename in this list is not a recommendation to start a live writer; use the specific stage and its acceptance conditions.

| Entrypoint | Responsibility |
| --- | --- |
| [server/test_chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/test_chat_service.py) | Interactive CLI for bounded conversations and safe, read-only structured planning proposals. |
| [server/test_config.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/test_config.py) | Developer entrypoint for the subsystem named by this file; behavior and scope are described in the matching stage above. |
| [server/test_ollama.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/test_ollama.py) | Developer entrypoint for the subsystem named by this file; behavior and scope are described in the matching stage above. |
| [server/test_ollama_raw.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/test_ollama_raw.py) | Developer entrypoint for the subsystem named by this file; behavior and scope are described in the matching stage above. |
| [server/try_action_authorization.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_action_authorization.py) | Demonstrates two separate human decisions: first a PLAN review, then an EXACT ACTION authorization. NO Studio tools, SQLite writes, or file modifications. |
| [server/try_action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_action_service.py) | Tests the local Planner → Orchestrator → ApprovalService → ActionService pipeline with inert sample Studio actions. Studio access, SQLite writes, and tool dispatch are DISABLED. |
| [server/try_approval_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_approval_service.py) | Demonstrates plan review, explicit human approval, and rejection without executing any Roblox Studio action. |
| [server/try_autonomy_policy.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_autonomy_policy.py) | Shows trusted approval-mode decisions and run budgets without invoking Ollama, Roblox Studio, or any executor. This script DOES NOT change settings.toml, project files, or SQLite. |
| [server/try_change_preview.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_change_preview.py) | Read a real Studio script and preview one inert source edit. |
| [server/try_grounded_action_drafting.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_grounded_action_drafting.py) | Observe REAL Studio hierarchy, pass bounded provenance (NOT source) to local Ollama, validate a proposed next read, then use the existing Step 15 executor for a separately initiated safe read. |
| [server/try_live_interruption_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_live_interruption_audit.py) | Print supervised live interruption procedure; inspect ONE durable scoped incident after its writer has stopped. Optional fresh read. |
| [server/try_locked_policy_sandbox.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_locked_policy_sandbox.py) | Explicit plan/action review plus real Step 18 policy and Step 18.3 durable private backup + one-shot fixed Studio CAS laboratory. Step 18.5B holds an exact-target kernel lock through readback. |
| [server/try_orchestrator.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_orchestrator.py) | Manually previews an unapproved RobloxAI development plan using the real local Ollama model and ContextManager. Does not modify conversation history, project memory, local files, or Roblox Studio objects. |
| [server/try_orchestrator_review.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_orchestrator_review.py) | Manually previews the Orchestrator v0.2 review lifecycle using a local model and explicit human confirmation. NEVER executes Studio tools or changes persistent data. |
| [server/try_planner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_planner.py) | Manually tests Planner v0.1 with the configured local Ollama model without executing, storing, or approving work. |
| [server/try_policy_bound_sandbox.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_policy_bound_sandbox.py) | Explicit plan/action review plus real Step 18 policy and Step 18.3 durable private backup + one-shot fixed Studio CAS laboratory. |
| [server/try_policy_scoped_cas.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_policy_scoped_cas.py) | Human-approved dynamic-source CAS of TWO disposable ModuleScripts via real Step 18 plan/action reviews and durable scoped lab lock. |
| [server/try_production_boundary_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_production_boundary_audit.py) | Read-only, exact-target locked review of past scoped transactions. |
| [server/try_queued_interruption_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_queued_interruption_audit.py) | Human-supervised source-free queued-incident inspection, with an OPTIONAL one-shot read-only Bridge under the existing target lock. |
| [server/try_read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_read_only_executor.py) | Show complete validated plan → action draft → autonomy policy → authenticated Studio bridge → receipt → inspect-step completion. Important: NO LLM, arbitrary code execution, Studio modifications, SQLite, project memory writes or automatic retry are performed. |
| [server/try_sandbox_write_transaction.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_sandbox_write_transaction.py) | Dual-pair fixed sandbox lab demo with source backup, immutable write-ahead journal, correlated result and independent readback. |
| [server/try_scoped_cas_lab.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_cas_lab.py) | Human-only exact two-target source review, off-Git backup, durable journal, OS lock and separate localhost Studio CAS/readonly readback. |
| [server/try_scoped_cas_lock.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_cas_lock.py) | A second PowerShell console can verify a scoped transaction holds its own exact-target lock. No network, Studio or write capabilities. |
| [server/try_scoped_plugin_h21_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_plugin_h21_upgrade.py) | Validate/generate distinct H2.1 scoped candidate without Studio. |
| [server/try_scoped_plugin_h22_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_plugin_h22_upgrade.py) | Validate and generate a separate source-free H2.2 plugin candidate. |
| [server/try_scoped_plugin_h2_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_plugin_h2_upgrade.py) | Generate opt-in disposable Studio plugin lease watchdog from V1. |
| [server/try_scoped_recovery_readback.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_recovery_readback.py) | Locked, freshly authenticated Studio read; NO journal mutation. |
| [server/try_scoped_v2_fault_coverage.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_v2_fault_coverage.py) | Print reproducible, source-free I3F symbolic coverage to stdout. |
| [server/try_scoped_v2_shadow.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_scoped_v2_shadow.py) | Offline status by default; manually opted-in connection-only lab. |
| [server/try_studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_bridge.py) | Starts a LOCAL-ONLY plugin pairing endpoint and lets a human request read-only bridge transport demonstrations. |
| [server/try_studio_cas_lab.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_cas_lab.py) | Print exact disposable sandbox content and hashes for a human test. |
| [server/try_studio_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_contract.py) | Simulates a future Roblox Studio plugin handshake and read-only responses using in-memory JSON fixtures. Does NOT use Ollama, Studio, HTTP, SQLite, or the filesystem. |
| [server/try_studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_inspection.py) | Interactive developer-only local inspection of a paired Roblox Studio plugin with NO edits, code execution or writes. |
| [server/try_studio_pending_epoch.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_pending_epoch.py) | Simulate a new local Studio session invalidating old queued claims. |
| [server/try_studio_sandbox_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_studio_sandbox_cas_transport.py) | Locally queue one human-confirmed networked CAS fixture action. |
| [server/try_supervised_queued_drill.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_supervised_queued_drill.py) | Default-deny read-only offline readiness check + human runbook. |
| [server/try_trusted_scoped_dispatch.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_trusted_scoped_dispatch.py) | Demonstrate a registry-bound write dispatch in disposable Studio. |
| [server/try_trusted_write_gate.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_trusted_write_gate.py) | Preview a real Studio read and test guarded IN-MEMORY CAS only. |
| [server/try_watchdog_timing_evidence.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_watchdog_timing_evidence.py) | Assess only source-free H2.2 Studio Output timing lines offline. |
| [server/try_write_boundary_lock.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/try_write_boundary_lock.py) | Exercise OS-backed exact-target exclusion; NEVER connects to Studio. |

The implemented managed Windows process helper is [server/RobloxAI-Python.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/RobloxAI-Python.ps1). It is separate from the empty scripts under `scripts/`.

### Standalone Studio Lua implementations and candidates

| File | Implemented role / scope |
| --- | --- |
| [studio_plugin/RobloxAI_Bridge.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Bridge.lua) | Authenticated read-only pairing, hierarchy inspection and editor-source reads; no general mutation channel. |
| [studio_plugin/RobloxAI_CAS_Lab.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_CAS_Lab.lua) | Manual fixed-fixture sandbox Apply/Restore experiment. |
| [studio_plugin/RobloxAI_CAS_Transport_Lab.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_CAS_Transport_Lab.lua) | Separate authenticated fixed-sandbox transport widget for the 8766 laboratory. |
| [studio_plugin/RobloxAI_Scoped_CAS_Lab.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab.lua) | Legacy v1 two-target, human-reviewed source-CAS laboratory on 8767. |
| [studio_plugin/RobloxAI_Scoped_CAS_Lab_H2.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab_H2.lua) | Separate H2 candidate adding pending-session liveness probes and short callback lease. |
| [studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua) | Separate H2.1 candidate adding the original delivery-deadline fence. |
| [studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua) | Reviewed legacy H2.2 baseline with source-free watchdog timing events; residual crash race remains. |
| [studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua) | Hard-disabled-by-default v2 connection-only shadow candidate, with no editor writer. |

## 14. Empty-file inventory

Zero-byte files are scaffolding or intentional package/data-directory markers. Empty `__init__.py` and `.gitkeep` files are not defects by themselves. Empty route, provider, C++ build/source and UI controller files must not be counted as implemented features.

| Empty file | Interpretation |
| --- | --- |
| [config/prompts/builder.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/prompts/builder.txt) | External role prompt scaffold. |
| [config/prompts/coder.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/prompts/coder.txt) | External role prompt scaffold. |
| [config/prompts/debugger.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/prompts/debugger.txt) | External role prompt scaffold. |
| [config/prompts/planner.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/prompts/planner.txt) | External role prompt scaffold. |
| [config/prompts/reviewer.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/prompts/reviewer.txt) | External role prompt scaffold. |
| [config/prompts/system.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/prompts/system.txt) | External role prompt scaffold. |
| [config/schemas/action.schema.json](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/schemas/action.schema.json) | External JSON schema scaffold; current strict validation is in Python. |
| [config/schemas/response.schema.json](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/config/schemas/response.schema.json) | External JSON schema scaffold; current strict validation is in Python. |
| [cpp-engine/CMakeLists.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/CMakeLists.txt) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/CMakePresets.json](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/CMakePresets.json) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/include/robloxai/ContextManager.hpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/include/robloxai/ContextManager.hpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/include/robloxai/Engine.hpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/include/robloxai/Engine.hpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/include/robloxai/GenerationParams.hpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/include/robloxai/GenerationParams.hpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/include/robloxai/IInferenceProvider.hpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/include/robloxai/IInferenceProvider.hpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/include/robloxai/ModelConfig.hpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/include/robloxai/ModelConfig.hpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/src/ContextManager.cpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/src/ContextManager.cpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/src/Engine.cpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/src/Engine.cpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/src/ModelConfig.cpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/src/ModelConfig.cpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/src/providers/LlamaCppProvider.cpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/src/providers/LlamaCppProvider.cpp) | C++ engine/build scaffold; not implemented. |
| [cpp-engine/src/providers/OllamaProvider.cpp](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/cpp-engine/src/providers/OllamaProvider.cpp) | C++ engine/build scaffold; not implemented. |
| [logs/.gitkeep](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/logs/.gitkeep) | Intentional directory-retention marker. |
| [projects/.gitkeep](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/projects/.gitkeep) | Intentional directory-retention marker. |
| [scripts/benchmark-models.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/scripts/benchmark-models.ps1) | Operational script scaffold. |
| [scripts/setup.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/scripts/setup.ps1) | Operational script scaffold. |
| [scripts/start.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/scripts/start.ps1) | Operational script scaffold. |
| [scripts/stop.ps1](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/scripts/stop.ps1) | Operational script scaffold. |
| [server/.env](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/.env) | Empty environment/template file; no content inspected or disclosed. |
| [server/.env.example](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/.env.example) | Empty environment/template file; no content inspected or disclosed. |
| [server/app/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/api/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/api/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/api/routes_actions.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/api/routes_actions.py) | General backend API route scaffold; distinct from implemented Bridge HTTP. |
| [server/app/api/routes_chat.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/api/routes_chat.py) | General backend API route scaffold; distinct from implemented Bridge HTTP. |
| [server/app/api/routes_health.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/api/routes_health.py) | General backend API route scaffold; distinct from implemented Bridge HTTP. |
| [server/app/api/routes_projects.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/api/routes_projects.py) | General backend API route scaffold; distinct from implemented Bridge HTTP. |
| [server/app/api/routes_sessions.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/api/routes_sessions.py) | General backend API route scaffold; distinct from implemented Bridge HTTP. |
| [server/app/assistant/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/assistant/action_validator.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/action_validator.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/assistant/conversation.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/conversation.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/assistant/prompt_manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/assistant/prompt_manager.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/core/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/core/exceptions.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/exceptions.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/core/logging.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/core/logging.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/llm/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/llm/base.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/base.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/llm/benchmarks.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/benchmarks.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/llm/cpp_provider.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/cpp_provider.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/llm/generation.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/generation.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/llm/model_registry.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/llm/model_registry.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/main.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/main.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/projects/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/projects/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/projects/manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/projects/manager.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/projects/storage.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/projects/storage.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/schemas/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/schemas/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/schemas/action.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/schemas/action.py) | General backend schema scaffold. |
| [server/app/schemas/chat.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/schemas/chat.py) | General backend schema scaffold. |
| [server/app/schemas/project.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/schemas/project.py) | General backend schema scaffold. |
| [server/app/schemas/session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/schemas/session.py) | General backend schema scaffold. |
| [server/app/services/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/services/benchmark_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/benchmark_service.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/services/history_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/services/history_service.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/storage/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/storage/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/tools/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [server/app/tools/hierarchy_tools.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/hierarchy_tools.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/tools/instance_tools.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/instance_tools.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/tools/output_tools.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/output_tools.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/tools/registry.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/registry.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/tools/script_tools.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/script_tools.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/app/tools/test_tools.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/app/tools/test_tools.py) | Unimplemented module scaffold; see implementation and gap sections above. |
| [server/pyproject.toml](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/pyproject.toml) | Dependency/package metadata scaffold. |
| [server/requirements.txt](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/requirements.txt) | Dependency/package metadata scaffold. |
| [server/tests/__init__.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/__init__.py) | Intentional Python package marker; no behavior in this file. |
| [studio_plugin/README.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/README.md) | Plugin documentation scaffold. |
| [studio_plugin/default.project.json](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/default.project.json) | Plugin project/build manifest scaffold. |
| [studio_plugin/src/Client/ApprovalController.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Client/ApprovalController.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Client/BackendClient.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Client/BackendClient.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Client/ChatController.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Client/ChatController.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Shared/Constants.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Shared/Constants.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Shared/Serialization.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Shared/Serialization.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Shared/Types.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Shared/Types.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Studio/HierarchyReader.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Studio/HierarchyReader.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Studio/InstanceEditor.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Studio/InstanceEditor.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Studio/OutputReader.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Studio/OutputReader.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Studio/ScriptReader.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Studio/ScriptReader.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/Studio/TestRunner.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/Studio/TestRunner.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/UI/ChatPanel.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/UI/ChatPanel.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/UI/ContextPanel.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/UI/ContextPanel.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/UI/MainPanel.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/UI/MainPanel.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/UI/ProposalPanel.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/UI/ProposalPanel.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/UI/SettingsPanel.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/UI/SettingsPanel.lua) | Modular Studio plugin scaffold; not implemented. |
| [studio_plugin/src/init.server.lua](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/studio_plugin/src/init.server.lua) | Modular Studio plugin scaffold; not implemented. |

## 15. Test-file inventory

These are the 114 nonempty Python `test_*.py` modules under `server/tests/` at the pinned commit. Listing a test file does not claim that its cases were rerun for this report. Parameterized scenario counts, named test functions, symbolic schedule counts and actual pytest pass counts are different quantities.

| Test module | Statically named test functions/methods, before parameter expansion |
| --- | ---: |
| [server/tests/test_action_authorization_pipeline.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_action_authorization_pipeline.py) | 12 |
| [server/tests/test_action_authorization_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_action_authorization_service.py) | 46 |
| [server/tests/test_action_pipeline_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_action_pipeline_integration.py) | 10 |
| [server/tests/test_action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_action_service.py) | 48 |
| [server/tests/test_approval_planner_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_approval_planner_integration.py) | 11 |
| [server/tests/test_approval_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_approval_service.py) | 45 |
| [server/tests/test_autonomy_policy.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_autonomy_policy.py) | 47 |
| [server/tests/test_autonomy_policy_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_autonomy_policy_integration.py) | 10 |
| [server/tests/test_backup_vault.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_backup_vault.py) | 34 |
| [server/tests/test_change_preview_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_change_preview_http.py) | 5 |
| [server/tests/test_change_preview_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_change_preview_service.py) | 43 |
| [server/tests/test_chat_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_chat_service.py) | 12 |
| [server/tests/test_chat_service_Storage.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_chat_service_Storage.py) | 5 |
| [server/tests/test_chat_service_context_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_chat_service_context_integration.py) | 5 |
| [server/tests/test_cli_context_manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_cli_context_manager.py) | 5 |
| [server/tests/test_cli_planner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_cli_planner.py) | 8 |
| [server/tests/test_context_manager.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_context_manager.py) | 9 |
| [server/tests/test_conversation_store.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_conversation_store.py) | 6 |
| [server/tests/test_grounded_action_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_grounded_action_http.py) | 5 |
| [server/tests/test_grounded_action_service.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_grounded_action_service.py) | 41 |
| [server/tests/test_live_interruption_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_live_interruption_cli.py) | 12 |
| [server/tests/test_live_interruption_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_live_interruption_guard.py) | 24 |
| [server/tests/test_locked_policy_sandbox_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_locked_policy_sandbox_cli.py) | 8 |
| [server/tests/test_locked_sandbox_transaction.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_locked_sandbox_transaction.py) | 15 |
| [server/tests/test_ollama_provider.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_ollama_provider.py) | 11 |
| [server/tests/test_orchestrator.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_orchestrator.py) | 33 |
| [server/tests/test_orchestrator_approval_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_orchestrator_approval_integration.py) | 27 |
| [server/tests/test_orchestrator_approval_live_pipeline.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_orchestrator_approval_live_pipeline.py) | 5 |
| [server/tests/test_orchestrator_planner_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_orchestrator_planner_integration.py) | 5 |
| [server/tests/test_planner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_planner.py) | 18 |
| [server/tests/test_planner_context_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_planner_context_integration.py) | 8 |
| [server/tests/test_policy_bound_sandbox.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_policy_bound_sandbox.py) | 46 |
| [server/tests/test_policy_bound_sandbox_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_policy_bound_sandbox_cli.py) | 10 |
| [server/tests/test_policy_bound_scoped_cas.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_policy_bound_scoped_cas.py) | 29 |
| [server/tests/test_policy_scoped_cas_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_policy_scoped_cas_cli.py) | 11 |
| [server/tests/test_production_boundary_audit_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_production_boundary_audit_cli.py) | 11 |
| [server/tests/test_project_memory_store.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_project_memory_store.py) | 8 |
| [server/tests/test_queued_interruption_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_queued_interruption_cli.py) | 10 |
| [server/tests/test_queued_interruption_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_queued_interruption_guard.py) | 25 |
| [server/tests/test_queued_live_supervision.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_queued_live_supervision.py) | 20 |
| [server/tests/test_read_only_executor.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_read_only_executor.py) | 33 |
| [server/tests/test_read_only_executor_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_read_only_executor_http.py) | 6 |
| [server/tests/test_readonly_bridge_snapshot.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_readonly_bridge_snapshot.py) | 24 |
| [server/tests/test_robloxai_python_process_runner.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_robloxai_python_process_runner.py) | 9 |
| [server/tests/test_sandbox_policy_receipts.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_sandbox_policy_receipts.py) | 17 |
| [server/tests/test_sandbox_session_repair.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_sandbox_session_repair.py) | 14 |
| [server/tests/test_sandbox_transaction_journal.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_sandbox_transaction_journal.py) | 30 |
| [server/tests/test_sandbox_write_session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_sandbox_write_session.py) | 35 |
| [server/tests/test_sandbox_write_session_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_sandbox_write_session_http.py) | 7 |
| [server/tests/test_scoped_cas_lab_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_cas_lab_cli.py) | 9 |
| [server/tests/test_scoped_cas_lab_journal.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_cas_lab_journal.py) | 17 |
| [server/tests/test_scoped_cas_lab_session.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_cas_lab_session.py) | 19 |
| [server/tests/test_scoped_cas_lock_process.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_cas_lock_process.py) | 1 |
| [server/tests/test_scoped_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_cas_transport.py) | 16 |
| [server/tests/test_scoped_crash_drill.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_crash_drill.py) | 9 |
| [server/tests/test_scoped_crash_drill_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_crash_drill_cli.py) | 6 |
| [server/tests/test_scoped_epoch_envelope_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_epoch_envelope_model.py) | 13 |
| [server/tests/test_scoped_failure_matrix.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_failure_matrix.py) | 9 |
| [server/tests/test_scoped_plugin_h21_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_plugin_h21_upgrade.py) | 23 |
| [server/tests/test_scoped_plugin_h21_upgrade_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_plugin_h21_upgrade_cli.py) | 4 |
| [server/tests/test_scoped_plugin_h22_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_plugin_h22_upgrade.py) | 16 |
| [server/tests/test_scoped_plugin_h22_upgrade_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_plugin_h22_upgrade_cli.py) | 5 |
| [server/tests/test_scoped_plugin_h2_upgrade.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_plugin_h2_upgrade.py) | 29 |
| [server/tests/test_scoped_plugin_h2_upgrade_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_plugin_h2_upgrade_cli.py) | 7 |
| [server/tests/test_scoped_policy_receipts.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_policy_receipts.py) | 15 |
| [server/tests/test_scoped_recovery_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_recovery_cli.py) | 10 |
| [server/tests/test_scoped_recovery_readback.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_recovery_readback.py) | 19 |
| [server/tests/test_scoped_session_boundary_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_session_boundary_model.py) | 13 |
| [server/tests/test_scoped_transaction_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_transaction_audit.py) | 21 |
| [server/tests/test_scoped_v2_fault_coverage_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_fault_coverage_cli.py) | 5 |
| [server/tests/test_scoped_v2_fault_coverage_report.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_fault_coverage_report.py) | 24 |
| [server/tests/test_scoped_v2_host_role_correlation.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_host_role_correlation.py) | 41 |
| [server/tests/test_scoped_v2_lifecycle_fault_injection.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_lifecycle_fault_injection.py) | 14 |
| [server/tests/test_scoped_v2_lifecycle_fault_model.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_lifecycle_fault_model.py) | 12 |
| [server/tests/test_scoped_v2_shadow_binding.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_shadow_binding.py) | 28 |
| [server/tests/test_scoped_v2_shadow_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_shadow_cli.py) | 3 |
| [server/tests/test_scoped_v2_shadow_continuity.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_shadow_continuity.py) | 16 |
| [server/tests/test_scoped_v2_shadow_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_shadow_http.py) | 9 |
| [server/tests/test_scoped_v2_shadow_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_shadow_transport.py) | 12 |
| [server/tests/test_scoped_v2_wire_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_scoped_v2_wire_contract.py) | 19 |
| [server/tests/test_step18_5i1_h22_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i1_h22_static_guard.py) | 1 |
| [server/tests/test_step18_5i2_contract_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i2_contract_static_guard.py) | 4 |
| [server/tests/test_step18_5i3a_legacy_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3a_legacy_static_guard.py) | 4 |
| [server/tests/test_step18_5i3b2_shadow_static.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3b2_shadow_static.py) | 5 |
| [server/tests/test_step18_5i3b_shadow_static.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3b_shadow_static.py) | 7 |
| [server/tests/test_step18_5i3c_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3c_static_guard.py) | 7 |
| [server/tests/test_step18_5i3d_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3d_static_guard.py) | 6 |
| [server/tests/test_step18_5i3e_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3e_static_guard.py) | 6 |
| [server/tests/test_step18_5i3f_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3f_static_guard.py) | 8 |
| [server/tests/test_step18_5i3g_static_guard.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_step18_5i3g_static_guard.py) | 8 |
| [server/tests/test_studio_bridge.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_bridge.py) | 39 |
| [server/tests/test_studio_bridge_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_bridge_http.py) | 20 |
| [server/tests/test_studio_bridge_pipeline.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_bridge_pipeline.py) | 4 |
| [server/tests/test_studio_cas_lab.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_cas_lab.py) | 40 |
| [server/tests/test_studio_contract.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_contract.py) | 50 |
| [server/tests/test_studio_contract_action_integration.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_contract_action_integration.py) | 13 |
| [server/tests/test_studio_identity_boundary.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_identity_boundary.py) | 9 |
| [server/tests/test_studio_inspection.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_inspection.py) | 15 |
| [server/tests/test_studio_inspection_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_inspection_http.py) | 4 |
| [server/tests/test_studio_pending_epoch.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_pending_epoch.py) | 30 |
| [server/tests/test_studio_pending_epoch_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_pending_epoch_cli.py) | 5 |
| [server/tests/test_studio_sandbox_cas_transport.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_sandbox_cas_transport.py) | 45 |
| [server/tests/test_studio_sandbox_cas_transport_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_sandbox_cas_transport_http.py) | 22 |
| [server/tests/test_studio_session_continuity.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_studio_session_continuity.py) | 19 |
| [server/tests/test_supervised_queued_drill_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_supervised_queued_drill_cli.py) | 8 |
| [server/tests/test_trusted_scoped_dispatch_adapter.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_trusted_scoped_dispatch_adapter.py) | 31 |
| [server/tests/test_trusted_scoped_dispatch_cli.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_trusted_scoped_dispatch_cli.py) | 9 |
| [server/tests/test_trusted_write_dispatcher.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_trusted_write_dispatcher.py) | 43 |
| [server/tests/test_trusted_write_dispatcher_http.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_trusted_write_dispatcher_http.py) | 6 |
| [server/tests/test_watchdog_timing_evidence.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_watchdog_timing_evidence.py) | 8 |
| [server/tests/test_write_boundary_audit.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_write_boundary_audit.py) | 13 |
| [server/tests/test_write_boundary_recovery.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_write_boundary_recovery.py) | 11 |
| [server/tests/test_write_boundary_scope.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_write_boundary_scope.py) | 20 |
| [server/tests/test_write_target_lock.py](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/server/tests/test_write_target_lock.py) | 15 |

## 16. Primary references

- [Repository at the inspected commit](https://github.com/HabibX34/RobloxAI/tree/f4803b3708eb5174becbc2be88eccffc15b5b6f3).
- [Master roadmap, issue #3](https://github.com/HabibX34/RobloxAI/issues/3).
- [Step 18 parent issue and full discussion](https://github.com/HabibX34/RobloxAI/issues/21).
- [docs/step18_5/README.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/docs/step18_5/README.md) — accepted-stage index and evidence model.
- [docs/step18_5/VALIDATION_HISTORY.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/docs/step18_5/VALIDATION_HISTORY.md) — Windows checkpoints, interruption history and candidate fingerprints.
- [docs/step18_5/SECURITY_AND_ARCHITECTURE.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/docs/step18_5/SECURITY_AND_ARCHITECTURE.md) — channels, trust boundaries, quarantine and unresolved races.
- [docs/step18_5/ROADMAP_AND_HANDOFF.md](https://github.com/HabibX34/RobloxAI/blob/f4803b3708eb5174becbc2be88eccffc15b5b6f3/docs/step18_5/ROADMAP_AND_HANDOFF.md) — latest recorded accepted checkpoint and proposed next gates, with the I3G discrepancy described above.

The issue links are live discussion links and may change after this report. Source links point to the exact inspected commit. No future implementation, current local journal state, installed-plugin state or unrecorded Windows test result is assumed.
