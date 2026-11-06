# [Step 28] End-to-end acceptance suite and first integrated RobloxAI release

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#29](https://github.com/HabibX34/RobloxAI/issues/29) |
| Roadmap step | 28 |
| GitHub state | Open |
| Implementation status | Planned |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:34:23 +0300 |
| Last updated | 2026-10-26 02:34:23 +0300 |
| Closed | — |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |

## Current status

The release issue depends on Steps 1–27. Several inspection, checkpoint and disposable lab milestones have recorded evidence. The integrated release still needs the remaining features and a reproducible acceptance run.

## Implementation requirements

1. Define the release candidate by commit and package. Document the supported Windows setup, Python dependencies, Ollama configuration and Studio plugin installation and pairing.
2. Run a full workflow that covers live inspection, grounded planning, exact action review, bounded edits, conflict refusal, test and repair, durable progress and recovery. Include memory retrieval, summary invalidation and message deletion.
3. Verify both approval modes, cancellation, stale evidence, restart, recovery and supported resource limits. Record the expected result and actual evidence for each case.
4. Run the complete regression on the release candidate and validate the local demo on a clean environment. Record skipped cases and known limitations alongside the release scope.
5. Record user acceptance and publish the first integrated release with its version, setup steps, validation evidence and supported capabilities.

## Acceptance

The release checklist should tie each accepted claim to source and observed results. Make unresolved platform limitations and unsupported operations clear in the release documentation. The package must allow the operator to reproduce the supported workflow from installation through verified outcome.

## Source code and evidence

- [README.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/README.md)
- [docs/STEP19_INSPECTION_RUN.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP19_INSPECTION_RUN.md)
- [docs/STEP20_MODEL_PLANNED_RESUME.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/STEP20_MODEL_PLANNED_RESUME.md)
- [docs/step18_5/ROADMAP_AND_HANDOFF.md](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/docs/step18_5/ROADMAP_AND_HANDOFF.md)

## Related issues

- [#21 Step 18 Trusted write dispatcher with action-scope policy enforcement](Step_18_issue-021_trusted-write-dispatcher-with-action-scope-policy-enforcement.md)
- [#22 Step 19 Autonomous orchestrator run loop with safe iteration](Step_19_issue-022_autonomous-orchestrator-run-loop-with-safe-iteration.md)
- [#23 Step 20 Durable jobs, checkpoints, and restart recovery](Step_20_issue-023_durable-jobs-checkpoints-and-restart-recovery.md)
- [#25 Step 24 Automated Roblox testing, playtest diagnostics, and repair loop](Step_24_issue-025_automated-roblox-testing-playtest-diagnostics-and-repair-loop.md)
- [#26 Step 25 Roblox Studio plugin UI and user decision controls](Step_25_issue-026_roblox-studio-plugin-ui-and-user-decision-controls.md)
- [#27 Step 26 Observability, audit trail, cost/resource limits, and privacy](Step_26_issue-027_observability-audit-trail-cost-resource-limits-and-privacy.md)
- [#28 Step 27 Security, fault injection, concurrency, and recovery hardening](Step_27_issue-028_security-fault-injection-concurrency-and-recovery-hardening.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Verify the complete local assistant workflow against the project's original acceptance checklist, including Studio inspection, trusted edits, autonomous iteration, persistence/recovery, test verification, and controlled approval UX.

### Dependencies
Steps 1–27.

### Acceptance criteria
Publish reproducible local demo and green full test suite; document limitations and exact accepted checklist items, then tag first integrated release after user validation.

### Standard completion checklist
- Detailed explanatory code comments and required RobloxAI banner in every new Python file.
- Deterministic tests plus live demonstration where relevant.
- Full local regression suite passes; GitHub code is pushed **only afterward**.
- Update issue with actual results and close once verified.

### Roadmap
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). New discoveries can be inserted using dotted step numbers, e.g., `Step 28.1`.

<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
