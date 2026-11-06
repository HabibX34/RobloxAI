# [Step 11] Trusted Studio tool interface and versioned contracts

[Issue archive index](../README.md)

| Field | Value |
| --- | --- |
| GitHub issue | [#14](https://github.com/HabibX34/RobloxAI/issues/14) |
| Roadmap step | 11 |
| GitHub state | Closed |
| Implementation status | Completed |
| Opened by | `HabibX34` |
| Opened | 2026-10-26 02:33:22 +0300 |
| Last updated | 2026-10-27 00:57:51 +0300 |
| Closed | 2026-10-27 00:57:51 +0300 |
| Labels | — |
| Assignees | — |
| Milestone | — |
| Discussion comments | 0 |
| State reason | completed |

## Implemented behavior

`studio_contract.py` defines versioned negotiation, read requests, hierarchy and script responses, structured errors and response correlation. Supported operations are hierarchy inspection and script reading. The contract bounds body size, target segments, hierarchy depth and node count, and script-source size. It checks that returned paths and request IDs match the request.

## Acceptance and follow-on work

The issue records 146 contract tests and 20 action integration tests, with 695 passing in the full suite. The simulated negotiation was accepted for this stage. Step 13 implements the authenticated transport and Step 14 verifies actual Studio reads.

## Source code and evidence

- [server/app/tools/studio_contract.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/app/tools/studio_contract.py)
- [server/tests/test_studio_contract.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/tests/test_studio_contract.py)
- [server/tests/test_studio_contract_action_integration.py](https://github.com/HabibX34/RobloxAI/blob/72141b4ddcc92c326d409b16c0b7e4808c253ef3/server/tests/test_studio_contract_action_integration.py)

## Related issues

- [#12 Step 9 Trusted Action System v0.1 — validated drafts](Step_09_issue-012_trusted-action-system-v0-1-validated-drafts.md)
- [#16 Step 13 Roblox Studio plugin ↔ local server bridge](Step_13_issue-016_roblox-studio-plugin-local-server-bridge.md)
- [#17 Step 14 Live read-only hierarchy and script inspection](Step_14_issue-017_live-read-only-hierarchy-and-script-inspection.md)

## GitHub issue body

The text below preserves the issue body as captured, including earlier checkpoints and status headings.

<!-- BEGIN ARCHIVED ISSUE BODY -->

## Status: PLANNED

### Goal
Define explicit command/result schema for Studio hierarchy inspection, script reads, and future writes. Specify typed errors, target identities, capability names, timeouts, max payloads, and compatibility/version negotiation.

### Implementation boundaries
- Depends on: Step 10.
- This is a future design/implementation task, **not** functionality already present.
- New Python files must use the RobloxAI decorative banner and extensive inline explanation comments.
- Preserve current CLI, conversation records, and project memory until explicitly tested integrations are ready.
- Commit only after the full local suite passes.

### Acceptance criteria
No live Studio changes. Tests reject unknown commands, malformed targets, oversized payloads, unsupported versions, and invented tool results.

### Configuration and autonomy
See [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3). `require_approval` controls discretionary human confirmation for high-impact decisions, not schema validation, exact-target verification, risk limits, authentication, audit or stop controls.

### Insertions
If extra work is discovered between steps, create `[Step 11.1]` or a corresponding dotted number without renumbering existing issues.

## Verified completion — October 27, 2026
- Local Step 11 tests: **146 passed** (`test_studio_contract.py`) and **20 passed** (`test_studio_contract_action_integration.py`).
- Complete local suite: **695 passed in 1.81 s**.
- Manual `try_studio_contract.py` produced correct simulated negotiation, hierarchy response and script SHA-256, with explicit **NOT LIVE / NOT AUTHENTICATED** labels.
- Developer reports GitHub code is up to date.
- Live Studio bridge and authenticated transport remain future Steps 13–14.


<!-- END ARCHIVED ISSUE BODY -->

## GitHub discussion

The issue has zero comments.
