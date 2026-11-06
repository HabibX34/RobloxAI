# [Step 26] Observability, audit trail, cost/resource limits, and privacy

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#27](https://github.com/HabibX34/RobloxAI/issues/27) |
| Roadmap step | 26 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:34:19 +0300 |
| Last updated | 2026-10-26 02:34:19 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status and foundation

Scoped write journals, policy receipts, read decisions, run manifests and model-output reservations already cover specific workflows. Step 26 unifies provenance and resource accounting across general trusted jobs. It depends on Steps 18 and 20.

## Implementation requirements

1. Define correlated events for request, job, plan version, action, policy and review decision, dispatch, tool result, fresh readback and checkpoint.
2. Record resource reservations and observed usage for time, model input/output, actions and retries. Expose where estimates differ from measured values and enforce limits across supported execution paths.
3. Add operator-facing diagnostics for current progress, failures, uncertain outcomes and stop reasons. Preserve the distinction between plugin-reported and independently verified evidence.
4. Add configurable retention and redaction. Keep pairing secrets, credentials and private source backups outside routine logs, and bound diagnostic payloads.

## Acceptance

Trace an actual read or authorized edit to the exact reviewed action and outcome. Exercise redaction, retention, budget exhaustion and corrupt or missing evidence. Validate that reported policy and progress states come from trusted records.

## Source code and evidence

- [server/app/services/autonomy_policy.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/autonomy_policy.py)
- [server/app/services/scoped_transaction_audit.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/services/scoped_transaction_audit.py)
- [server/app/storage/inspection_checkpoint_store.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/storage/inspection_checkpoint_store.py)
- [server/app/core/logging.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/core/logging.py) (empty scaffold)

## Related issues

- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)
- [#28 Step 27 Security, fault injection, concurrency, and recovery hardening](Step_27_issue-028_security-fault-injection-concurrency-and-recovery-hardening.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Record locally where tool actions originated, approval/policy decisions, target versions, before/after checks, failure logs and resource use; make diagnostics visible without leaking secrets.

### Dependencies
Steps 18, 20.

### Acceptance criteria
Audit spans plan → exact actions → actual outcomes; user-configurable retention and redaction; no model-derived permission claims.

### Standard completion checklist
- Detailed explanatory code comments and required RobloxAI banner in every new Python file.
- Deterministic tests plus live demonstration where relevant.
- Full local regression suite passes; GitHub code is pushed **only afterward**.
- Update issue with actual results and close once verified.

### Roadmap
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). New discoveries can be inserted using dotted step numbers, e.g., `Step 26.1`.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
