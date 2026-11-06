# [ROADMAP] RobloxAI implementation steps and autonomy policy

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#3](https://github.com/HabibX34/RobloxAI/issues/3) |
| Roadmap step | Master roadmap |
| GitHub state | Open |
| Implementation status | Roadmap |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:31:34 +0300 |
| Last updated | 2026-10-30 10:29:13 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current roadmap position

The issue tracker has 17 closed numbered stages. Steps 18, 19 and 20 are open with implemented milestones. Steps 21–28 remain planned. The roadmap is the 29th issue in this archive. Its original body preserves an older snapshot of implementation progress. Use the index and individual issue files for the current status of each stage.

| Steps | Scope and status |
| --- | --- |
| 1–10 | Completed context, chat and planning foundations, proposal review, action drafts and exact-action authorization. |
| 11–17 | Completed contracts, autonomy policy, authenticated read Bridge, trusted inspection and grounded drafts, previews and backups. |
| 18 | Restricted write labs and v2 connection-only candidate. Windows offline acceptance is recorded for the peer. Native peer and general write acceptance remain open. |
| 19 | Read-only orchestration, deterministic discovery and model-planned live inspection are verified. The full plan, edit, test and repair loop remains open. |
| 20 | Durable read-only restart and deterministic resume are verified. Native model-planned resume restored S1 and stopped before S2 dispatch at draft validation. |
| 21–23 | Persistent summary provenance, exact message deletion and project retrieval remain planned. |
| 24–28 | Studio test and repair, full UI, unified observability, integrated hardening and release acceptance remain planned. |

## Dependency and autonomy rules

Steps 18–20 connect trust, execution and recovery. Step 18 owns the write boundary, Step 19 schedules bounded work through trusted operations, and Step 20 persists evidence and decisions across restart. Step 21's summary provenance is a prerequisite for Step 22 deletion invalidation. Step 23 builds on live reads and memory provenance. Later testing, UI and release stages depend on those operation and evidence contracts.

The autonomy setting controls discretionary human confirmation for policy-permitted operations. Exact scope, capability, validation, authentication, review requirements, budgets and stop controls still govern execution. Numbered stages use separate GitHub issue IDs. Dotted sub-stages preserve the parent numbering.

## Source code and evidence

- [docs/step18_5/ROADMAP_AND_HANDOFF.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/ROADMAP_AND_HANDOFF.md)
- [docs/STEP19_INSPECTION_RUN.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP19_INSPECTION_RUN.md)
- [docs/STEP20_MODEL_PLANNED_RESUME.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP20_MODEL_PLANNED_RESUME.md)

## Related issues

- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)
- [#29 Step 28 End-to-end acceptance suite and first integrated RobloxAI release](Step_28_issue-029_end-to-end-acceptance-suite-and-first-integrated-robloxai-release.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

# RobloxAI master roadmap

> **Current checkpoint (October 30, 2026): 1,353 passed / 2 skipped.** Development Steps 1–17 are marked complete. This roadmap tracks project *step numbers*, not GitHub issue IDs. Roblox Studio writes have **not** been implemented.

### Foundations

- [x] **Step 1:** [Context Manager v0.1](https://github.com/HabibX34/RobloxAI/issues/4) — locally verified
- [x] **Step 2:** [ChatService context integration](https://github.com/HabibX34/RobloxAI/issues/5) — locally verified
- [x] **Step 3:** [Context CLI activation](https://github.com/HabibX34/RobloxAI/issues/6) — locally verified
- [x] **Step 4:** [Planner v0.1](https://github.com/HabibX34/RobloxAI/issues/7) — locally verified
- [x] **Step 5:** [Planner v0.2 + /plan](https://github.com/HabibX34/RobloxAI/issues/8) — locally verified
- [x] **Step 6:** [Orchestrator v0.1](https://github.com/HabibX34/RobloxAI/issues/9) — locally verified
- [x] **Step 7:** [Approval System v0.1](https://github.com/HabibX34/RobloxAI/issues/10) — locally verified
- [x] **Step 8:** [Orchestrator review integration](https://github.com/HabibX34/RobloxAI/issues/11) — locally verified
- [x] **Step 9:** [Trusted Action System v0.1](https://github.com/HabibX34/RobloxAI/issues/12) — locally verified
- [x] **Step 10:** [Action-Level Authorization v0.1](https://github.com/HabibX34/RobloxAI/issues/13) — locally verified

### Studio connection & autonomous operations

- [x] **Step 11:** [Trusted Studio tool interface](https://github.com/HabibX34/RobloxAI/issues/14) 
- [x] **Step 12:** [Autonomy & settings.toml risk/approval policy](https://github.com/HabibX34/RobloxAI/issues/15) 
- [x] **Step 13:** [Roblox Studio plugin ↔ local bridge](https://github.com/HabibX34/RobloxAI/issues/16) 
- [x] **Step 14:** [Live read-only inspection](https://github.com/HabibX34/RobloxAI/issues/17) 
- [x] **Step 15:** [Read-only executor](https://github.com/HabibX34/RobloxAI/issues/18) 
- [x] **Step 16:** [Grounded model-to-action proposals](https://github.com/HabibX34/RobloxAI/issues/19) 
- [x] **Step 17:** [Write previews, source hashes, backups](https://github.com/HabibX34/RobloxAI/issues/20) 
- [ ] **Step 18:** [Trusted write dispatcher & policy enforcement](https://github.com/HabibX34/RobloxAI/issues/21) 
- [ ] **Step 19:** [Autonomous orchestration loop](https://github.com/HabibX34/RobloxAI/issues/22) 
- [ ] **Step 20:** [Persistent jobs & crash recovery](https://github.com/HabibX34/RobloxAI/issues/23) 

### Long-term memory and conversation controls

- [ ] **Step 21:** [Persistent conversation summarization](https://github.com/HabibX34/RobloxAI/issues/2) 
- [ ] **Step 22:** [Delete individual messages](https://github.com/HabibX34/RobloxAI/issues/1) 
- [ ] **Step 23:** [Project knowledge retrieval](https://github.com/HabibX34/RobloxAI/issues/24) 

### Testing, UX and release readiness

- [ ] **Step 24:** [Studio tests/playtest diagnostics](https://github.com/HabibX34/RobloxAI/issues/25) 
- [ ] **Step 25:** [Roblox Studio plugin UI](https://github.com/HabibX34/RobloxAI/issues/26) 
- [ ] **Step 26:** [Audit, diagnostics & resource limits](https://github.com/HabibX34/RobloxAI/issues/27) 
- [ ] **Step 27:** [Security & adversarial hardening](https://github.com/HabibX34/RobloxAI/issues/28) 
- [ ] **Step 28:** [End-to-end acceptance & integrated release](https://github.com/HabibX34/RobloxAI/issues/29) 

## How step numbering works
1. One issue for each numbered step, titled `[Step N]`. GitHub's issue numbers (#1, #2, etc.) are separate and may not match.
2. Insert new work without renumbering existing steps: e.g., `[Step 15.1]` between Steps 15 and 16, or `[Step 15.1.1]` if another inserted substep is needed.
3. Completed step = closed issue; planned/active step = open issue. Record local tests and live verification results in that issue before closing. Push code **only after passing local tests**.
4. The list is a living plan; no milestone assumes a Studio capability is already implemented until tested.

## Required operating behavior: autonomous by default
RobloxAI should not require the human to approve *every small action*. It should independently perform routine operations (read-only inspection, grounded planning, safe tests, bounded troubleshooting and small changes within an already trusted scope), obeying resource/action budgets and stop conditions.

### `config/settings.toml`
```toml
[assistant]
require_approval = true
```

**When true:** request user decisions for significant architecture or gameplay changes, writes outside the selected/approved work scope, destructive or irreversible changes, permission expansion, and other high-impact operations. Routine inspect/plan/test/retry operations should not trigger a second human prompt per substep.

**When false:** bypass discretionary human approval prompts **where permitted by the configured capability/risk policy**. This is an operating preference, not a permission grant and not a blanket disable of safety. Never bypass command allowlists, instance identity/path checks, target fingerprints, transaction/rollback requirements, per-run limits, authentication, hard safety limits, or emergency stop. Some operations may remain blocked regardless of this setting until explicitly enabled by separate trusted configuration. Model-generated text cannot change `require_approval` or grant capabilities.

**Compatibility work:** Existing Step 7 and Step 10 approval registries are **review-only** prototypes and should not be confused with actual tool permissions. Step 12 implements autonomy/risk policy; Step 18 enforces it in the real write executor.

## Cross-cutting requirements
- **Local-first workflow:** implement and test on the developer's PC; GitHub is the verified checkpoint, not a workspace for unfinished code.
- **Python code style:** decorative RobloxAI header on every file plus detailed comments explaining imports, interfaces and logic.
- **Grounded behavior:** do not claim to have inspected/changed Studio without matching verified tool results.
- **Memory safety:** omit older history from an input prompt without deleting raw SQLite messages. Separate summary model is optional and configurable; explicit message deletion invalidates affected summaries.
- **Security:** proposals, plan review, action review, and *actual capability authorization* are distinct. Least privilege, stale-target checks, cancellation and failure recovery are mandatory.
- **Tests:** keep full regression suite green; test both `require_approval` modes, negative and adversarial paths, and on-device integration before claiming completion.

## Future inserts
Create a new numbered issue and link it in the right place here, e.g., `[Step 15.1] Capture immutable Studio snapshots`. Don't rename Steps 16–28.

Current task: [Step 18 — Trusted write dispatcher and policy enforcement](https://github.com/HabibX34/RobloxAI/issues/21) — in preparation; not verified.


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
