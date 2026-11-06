# [Step 12] Autonomy and risk policy from settings.toml

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#15](https://github.com/HabibX34/RobloxAI/issues/15) |
| Roadmap step | 12 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:23 +0300 |
| Last updated | 2026-10-27 01:24:05 +0300 |
| Closed | 2026-10-27 01:24:05 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`AutonomyPolicy` classifies routine work, bounded writes, major decisions and blocked operations. It evaluates configured capabilities, selected project, reviewed scope and whether discretionary confirmation is required. Routine permitted reads can proceed unattended. Disabled capabilities and hard prohibitions are still enforced under either `require_approval` setting.

`AutonomyRunBudget` tracks action reservations, retry counts, elapsed time and cancellation. Execution layers apply those limits around actual work.

## Acceptance and follow-on work

The issue records 163 unit tests and 12 integration tests, with 870 passing in the full suite. The manual check exercised both approval modes and cancellation. Step 19 adds run-wide orchestration and Step 26 adds resource accounting and audit coverage across the product.

## Source code and evidence

- [server/app/services/autonomy_policy.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/autonomy_policy.py)
- [config/settings.toml](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/config/settings.toml)

## Related issues

- [#18 Step 15 Read-only executor and step prerequisite verification](Step_15_issue-018_read-only-executor-and-step-prerequisite-verification.md)
- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](../open_issues/Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](../open_issues/Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#27 Step 26 Observability, audit trail, cost/resource limits, and privacy](../open_issues/Step_26_issue-027_observability-audit-trail-cost-resource-limits-and-privacy.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Implement user-configurable risk/capability policy: routine read/inspect/planning/test work runs automatically; meaningful architecture choices or destructive writes require human review when `assistant.require_approval = true`. When false, discretionary human prompts may be skipped within explicit scopes, risk limits, and tool allowlists—never bypass trusted validation.

### Implementation boundaries
- Depends on: Step 11.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
Tests cover both settings, safe/unsafe operation classification, self-authorizing model text rejection, default deny, bounded autonomy, and changes of settings mid-session; no tools executed yet.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 12.1]` or a corresponding dotted number without renumbering existing issues.

## Implementation checkpoint — Step 12 v0.1 (prepared, awaiting local verification)
- Prepared **six new files**, including `server/app/services/autonomy_policy.py`, 175 automated tests, a demonstration, and configuration documentation.
- New tests: **175 passed** in isolated reconstructed environment.
- Combined component snapshot: **810 passed**, but the developer's complete **870-test local suite has not yet been run**.
- No existing code or `settings.toml` was changed. Studio transport and tool execution remain disabled.
- **Do not close** until local tests pass and the developer confirms the live dry-run output.

### Mode semantics
- `require_approval = true`: routine work unattended; high-impact decisions and unscoped permitted edits trigger review.
- `require_approval = false`: discretionary review skipped for configured capabilities, subject to explicit project scopes; prohibited and unenabled actions remain blocked.
- Neither mode grants executor capabilities; `can_execute=False` in v0.1.


## Locally verified completion — October 27, 2026
- Step 12 unit tests: **163 passed in 0.25 s**.
- Step 12 integration tests: **12 passed in 0.08 s**.
- Full project regression: **870 passed in 1.80 s**.
- Manual `try_autonomy_policy.py` confirmed unattended routine inspections, major-decision review with `require_approval=true`, unattended major decisions with `false`, default-blocked writes in both modes, and cancellation/action limits.
- No live Studio calls or writes were performed; policy is a decision layer, not an executor.
- Developer confirmed GitHub source files are up to date.


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
