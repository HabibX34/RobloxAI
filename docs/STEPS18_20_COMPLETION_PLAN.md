# RobloxAI — full completion plan for Steps 18–20

## Current choice-A implementation — 19 November 2026

The user selected [trusted local Studio, choice A](STEP18/RELEASE_TRUST_DECISION.md).
The older strict platform-attestation/atomic-revocation prerequisites below
are historical, not blockers for this supported local contract. The ten old
connection pins and their reports remain unchanged. A separately versioned
[trusted local editor](STEP18/TRUSTED_LOCAL_EDITOR.md) now has real native
apply/restore, policy/scope/Instance/source refusal and lost-result quarantine
evidence. [PR #32](https://github.com/HabibX34/RobloxAI/pull/32) carries the
first milestone; its four hosted jobs passed. Reviewed same-journal
reconciliation and conditional restore now passed full local/native acceptance;
their source is awaiting a separate hosted CI pass before Step 18 closure.

Next, integrate the existing cumulative job runtime with actual edit/verify and
bounded tests/diagnosis/repair. General persistence, decision review, plugin
UI, audit/retention, adversarial hardening and release validation retain their
own open acceptance criteria. No stage is completed by historical or predicted
test counts. The user requested continued work through all 28 steps, stopping
only for a necessary unresolved question. The current supported source-edit
scope has native ModuleScript, disabled Script and disabled LocalScript
apply/restore evidence. General test/repair and durable job acceptance remain
separate from that write boundary.

## Development checkpoint — 15 November 2026

The [current status](IMPLEMENTATION_STATUS.md) and [development log](DEVELOPMENT_LOG.md)
track work after the historical plan below. All five native connection
scenarios were reported eligible for manual review on 11 November; the report
still has `native_gate_accepted: false`. Seven v0.18 exchange files documented
on GitHub but initially missing from `main` were located locally. During this
batch, `main` advanced to `8017afb` with all seven files; they match the tested
local package. Final Windows regression passed **4,601 tests and 214 subtests**
with 20 skips. Explicit synthetic rehearsal/audit/restart-refusal
evidence is [retained](evidence/2026-11-15/README.md).

This batch also makes setup/testing repeatable and gives chat private storage.
Next comes current read evidence and trusted policy/approval binding, then the
reviewed native mutation contract and operation/recovery integration. It does
not close a stage or enable general Studio writes. Dated results below retain
their historical meaning.

Updated 9 November 2026 (Asia/Riyadh). Planning baseline: current GitHub issues [#21](https://github.com/HabibX34/RobloxAI/issues/21), [#22](https://github.com/HabibX34/RobloxAI/issues/22), [#23](https://github.com/HabibX34/RobloxAI/issues/23), current workflow guides and developer-supplied Windows/native evidence. Historical issue entries and archived issue Markdown retain their original dates; use the current issues and linked acceptance records for present status.

**All three stages remain open.** This is a delivery plan, not a claim of new runtime capability. Source development and offline tests do not enable Studio writes.

## Current checkpoint — 9 November 2026

Windows offline v0.16 is accepted: 28 warning-strict unittest passes (5.546s), 28 focused pytest passes with 34 subtests (5.68s), and full regression **4,535 passed / 20 skipped / 146 subtests (171.27s)**. Default recorder is disabled with no listeners/files. GitHub **v0.15 and v0.16 source sync is verified** at `b6d5940fc80d5829cc29f1bde8fe525f0439718d`: all 356 relevant server/plugin source blobs match the tested candidate after LF normalization, including both payloads and unchanged connection dependencies. Developer configuration files are outside that equality claim. Next: the documented native paired IDLE/timeout experiment and retained fault evidence. Native V2 acceptance, command/result transport and broader operation/test/repair integration remain open; no general Studio writes are enabled.

## Delivery history — 8 November 2026

The [v0.11 shared runtime milestone](STEP20/SHARED_JOB_RUNTIME.md) delivers the cumulative resource/lifecycle foundation within Batch 2: twelve source/test files, schema 11, owned reservations before dispatch and a deadline including downtime. Final Linux verification passed 4,400 tests with 2 skips and 39 passing subtests; Windows regression is accepted: 4,382 passed, 20 skipped and 39 passing subtests in 124.80s. Native paired Studio recovery/readback is accepted: interrupted then completed attempts, current actions 2, cumulative actions 3, zero model calls and all five readback comparisons True. General scheduling, broader decision/approval recovery and uncertain-write reconciliation are still remaining work. This does not close Batch 2 or any stage.

### Accepted milestone: v0.12 dependency scheduling

The [v0.12 scheduler/step-state milestone](STEP20/DEPENDENCY_SCHEDULER.md) adds generic bounded dependency selection and schema-12 started/verified state around the trusted read adapter, with atomic receipt/state commits and fresh schedules on recovery. All twelve source/test files are delivered together. Final Linux verification passed 4,445 tests with 2 skips and 53 passing subtests; Windows regression is accepted: 4,427 passed, 20 skipped and 53 passing subtests in 136.72s. Native interruption/resume/readback is accepted: original S1 verified/S2 pending, fresh resumed S1/S2 verified, current actions 2/cumulative actions 3, zero model calls and ten True comparisons. This advances Batch 2 but leaves broader operation adapters and decision/approval recovery open. Accepted v0.11 evidence remains unchanged.

### Accepted milestone: v0.13 operation adapters and report review

The [v0.13 milestone](STEP20/OPERATION_REVIEW.md) adds concrete read/report-review adapters, a fixed inspect/read/review workflow and schema-13 pending/decided provenance using the existing ApprovalService. Recovery refreshes evidence and issues a new context-bound request; no saved approval becomes a grant. All twelve source/test files are delivered together. Final Linux verification passed 4,477 tests with 2 skips and 66 passing subtests; Windows regression is accepted from developer-supplied results: 32 warning-strict unittest passes (6.889s), 32 focused pytest passes with 13 passing subtests (7.30s), and 4,459 full-suite passes with 20 skips and 66 passing subtests (133.53s). Native interrupted-review/reissue and separate-process readback are accepted from developer-supplied evidence: interrupted → completed attempts, refreshed S1/S2 reads, newly issued S3 request linked to the prior pending request, explicit approval of the new request, current actions 2/cumulative actions 4, zero model calls, schedule sequence 6, all three resumed steps verified and all twelve comparisons True. Broader operation adapters, mid-run decisions and action authorization recovery remain open. Accepted v0.12 evidence is unchanged.

### Accepted milestone: v0.14 interruptible read/model waits

The [v0.14 candidate](STEP20/INTERRUPTIBLE_TRANSPORTS.md) advances Step 19-B with opt-in cancellation/deadline checks during Bridge reads and owned model HTTP worker waits. All eleven files are delivered together, with durable intent binding and charged reservations. The frozen legacy Bridge is unchanged; a separate wait adapter preserves its source inventory. Final local regression passed 4,499 tests with 2 skips and 84 passing subtests (101.22s), warning-strict unittest passed all 22 new tests (10.149s), and the final changed-wait/offline-pin subset passed 116 tests and 8 subtests (3.49s). Package reconstruction/drift checks passed. Local Windows regression is accepted: 22 warning-strict unittest passes (13.484s), 22 focused pytest passes with 18 subtests (13.82s), and 4,481 full-suite passes with 20 skips and 84 passing subtests (149.17s). Native v0.14 read-only compatibility is accepted from developer-supplied evidence: S1/S2 completed, current and cumulative actions 2, zero model calls, both schedule steps verified and all four readback comparisons True. GitHub source sync is verified at `f0308a39933bf1451a4aad3f5bb95718a93060e3`; accepted v0.13 native recovery evidence remains unchanged. Local worker cleanup is not remote quiescence or an abrupt-host process-tree guarantee. Human input waits and the broader operation/test/repair/recovery work remain open.

### Windows/native recovery and source sync accepted: v0.15 review-dependent inspection and recovery

The [v0.15 candidate](STEP20/MIDRUN_REVIEW.md) extends report review into a current prerequisite for another scoped read. All eleven files are delivered together, with no schema or plugin change. Recovery repeats reads and reissues review after pending/approved decisions, unfinished S4 dispatch and committed S4 checkpoint crashes. Typed decisions do not become action grants; current policy, evidence, budget/deadline and stop checks remain mandatory. Local full regression: 4,525 passed, 2 skipped, 112 passing subtests (110.25s); focused: 353 passed, 109 subtests (39.09s); warning-strict unittest: all 26 new tests passed (9.187s). Package compatibility/drift/patch checks passed. Local Windows regression is accepted: 26 warning-strict unittest passes (13.987s), 26 focused passes with 28 subtests (14.14s), and 4,507 full-suite passes with 20 skips and 112 subtests (162.27s). Native v0.15 approved-review interruption/resume and separate-process readback are accepted from developer-supplied evidence: the prior approval remains historical, fresh S1/S2 reads lead to a NEW review, S4 reads a different observed module, all S1–S4 complete, current actions 3/cumulative actions 5, zero model calls and all fourteen comparisons True. v0.15 source sync is verified at `b6d5940fc80d5829cc29f1bde8fe525f0439718d` (9 November 2026). The accepted v0.14 source is synced at `f0308a39933bf1451a4aad3f5bb95718a93060e3`; earlier acceptance is unchanged. Broader questions, operation types, action grants, write reconciliation and test/repair iteration remain open.

### Windows offline accepted; native V2 pending: v0.16 connection-only evidence recorder

The [Step 18 v0.16 evidence package](STEP18/18.5/V2_CONNECTION_EVIDENCE.md) addresses the next native V2 connection gate before command/result transport and edit/verify/repair integration. Six new source/test files wrap the unchanged connection-only host and peer, retain the 20-second window, capture source-free host facts, audit closed journals without modification, verify the existing restart refusal before listeners and keep operator declarations separate. No existing source/schema/plugin is replaced. Missing, empty, synthetic and inconclusive evidence remains incomplete; even complete declared coverage never automatically accepts the gate. Final Linux regression: **4,553 passed, 2 skipped, 146 subtests (88.00s)**; combined focused: **192 passed, 34 subtests (8.12s)**; warning-strict unittest: **28 passed (2.883s)**. Package compatibility/drift/patch reconstruction checks passed. Windows offline v0.16 is accepted as recorded above; native V2 acceptance remains pending. The ten unchanged connection dependencies match GitHub reference `850113d56f0173e938c4a59191c933b2cb6f1de9`; integration is over accepted local v0.15, whose source sync is now verified as recorded above. Earlier Windows/native read/review acceptance remains unchanged. Next: native paired IDLE/timeout and separately retained fault evidence, then a reviewed command/result transport with target/source/policy/approval/uncertainty boundaries. All Steps 18–20 remain open.

## 1. Current accepted position

| Stage | Accepted work | Remaining stage-wide gap |
| --- | --- | --- |
| 18 — trusted write boundary | Policy/preview/backup foundations; documented disposable CAS laboratory work; exact-scope locks/audit and uncertainty handling foundations; combined 18.5I offline acceptance; v2 protocol reference, synthetic session/durable-intent prototype and host correlation; Windows offline connection-peer acceptance | Native connection-only v2 acceptance; reviewed command/result transport; mutation-time trust/failure decision; integrated policy-bound write transactions and recovery; supported live write acceptance |
| 19 — autonomous run loop | Native authenticated-plugin-reported hierarchy/script reads; model-planned and deterministic discovery runs; dependency order, read receipts, bounded output reservations; checkpoint integration, durable operator stop, accepted cumulative runtime recovery and dependency scheduler/step-state integration; bounded read/report-review adapters with native fresh-request recovery | General operation scheduler; integrated authorized edits and verification; test/diagnose/replan loop; full input/output/time/action/retry accounting; in-flight cancellation behavior; end-to-end acceptance |
| 20 — durable jobs/recovery | SQLite inspection history, jobs/attempt ownership, fresh read recovery through later steps, cumulative model reservations, question/answer provenance, explicit selected-module continuation, schema 10 durable operator stop; schema 11 cumulative runtime and native readback; schema 12 atomic receipt/step-state checkpoints and fresh scheduled recovery; schema 13 pending/approved report-review provenance with native fresh request reissue/readback | General job persistence, decision review across operation types, stale grant rejection/reissue, uncertain provider/write reconciliation and complete crash/migration acceptance |

Latest accepted local Windows regression: **4,507 passed, 20 skipped, 112 passing subtests** for v0.15 (162.27s); [Windows acceptance and source-sync status](STEP20/MIDRUN_REVIEW.md#windows-regression-accepted--8-november-2026). v0.15 source sync remains pending; v0.14 source sync is verified at `f0308a39933bf1451a4aad3f5bb95718a93060e3`. Latest native recovery acceptance: [v0.15 approved-review interruption/resume/readback](STEP20/MIDRUN_REVIEW.md#native-approved-review-recovery-accepted--8-november-2026), with a fresh request after prior approval, S1–S4 complete, current actions 3/cumulative actions 5, zero model calls and fourteen True comparisons. Earlier native compatibility acceptance: [v0.14 two-read smoke/readback](STEP20/INTERRUPTIBLE_TRANSPORTS.md#native-read-only-compatibility-accepted--8-november-2026), with S1/S2 complete, current/cumulative actions 2, zero model calls and four True comparisons. Prior native recovery acceptance: [v0.13 interrupted-review/reissue/readback](STEP20/OPERATION_REVIEW.md#native-interrupted-review-and-readback-accepted--8-november-2026), with fresh request lineage, current actions 2/cumulative actions 4, zero model calls and twelve True comparisons. Earlier v0.12 evidence remains accepted: its [native scheduled recovery/readback](STEP20/DEPENDENCY_SCHEDULER.md#windows-regression-and-native-scheduled-recovery-accepted) is accepted with all ten comparisons True. Earlier v0.11 evidence remains accepted separately. See [shared runtime Windows acceptance](STEP20/SHARED_JOB_RUNTIME.md#windows-regression-accepted--8-november-2026). Its [native recovery/readback](STEP20/SHARED_JOB_RUNTIME.md#native-shared-runtime-recovery-and-readback-accepted) is accepted with cumulative actions 3 versus current-run actions 2, zero model calls and verified lineage. The prior v0.10 native stop after S1, cancelled history readback and stopped-job restart refusal remain accepted separately; see [durable stop acceptance](STEP20/DURABLE_JOB_STOP.md#native-durable-stop-and-restart-refusal-accepted).

Important limits:
- The combined 18.5I milestone is complete in its offline scope. It does not complete Step 18 or implement a live writer.
- The [v2 connection peer](STEP18/18.5/V2_CONNECTION_PEER.md#windows-offline-acceptance) passed Windows offline checks. Its native Studio gate remains pending.
- General free-text question resolution is still unreliable: a model has repeatedly asked answered or runtime-observable questions. Explicit module review is accepted only in its documented bounded workflow.
- Authenticated plugin observations are not independent Studio/place identity attestation.
- Durable stop prevents further supported job progress but does not claim instantaneous abortion of an already blocking transport call. Its receipt retains `quiescence_confirmed: false`.
- Persisted question answers, selected-module choices and stop records are not execution grants.

## 2. Step 18 — trusted write dispatcher and policy enforcement

### 18-A. Finish the connection-only native gate

Use the already delivered reviewed peer and [supervised procedure](STEP18/18.5/V2_CONNECTION_PEER.md#then-supervised-disposable-studio-experiment). Record actual Studio version, peer fingerprints, clean load, permission behavior, pairing and increasing idle sequence. Exercise both peer disconnects, unload/reload, timeout and late reply behavior. Confirm same-directory restart refuses persisted uncertainty.

**Exit evidence:** native observations and source-free host summaries, with inconclusive cases identified. No command delivery or editor mutation is part of this gate. Offline source matching alone cannot accept it.

### 18-B. Set the trust and mutation contract

Before a writer candidate, record the supported operation/target scope, local-machine trust assumptions, host-owned session and capability bindings, object identity checks, expiry/revocation and the exact editor callback behavior.

Explicitly resolve the post-probe crash race: an earlier successful host probe is not an atomic editor-time authority fence. If no platform mechanism supplies that guarantee, preserve uncertainty and quarantine; document the residual risk and distinguish any accepted disposable experiment from the still-blocked strict production guarantee. Matching place labels/challenges cannot be presented as independent identity proof.

**Exit evidence:** reviewed protocol and failure table for the concrete candidate. An unresolved required guarantee remains a blocker; no test-count shortcut.

### 18-C. Implement the complete bounded transaction

Extend the existing services rather than creating a second approval/policy stack:
1. Resolve a registered plan/action and completed prerequisites.
2. Apply trusted capability, operation, risk and approval policy.
3. Bind preview, project, unique target object/class, current source hash, proposed hash, policy and session context.
4. Hold the cooperating-process target lock across preflight, private backup, durable intent, delivery, editor result and fresh readback.
5. Use a separate versioned command/result protocol with strict bounds, correlation, replay rejection, original deadlines and one-shot authority.
6. Recheck target/source/context at the editor callback; callback retries must revalidate and must not consume another approval or silently renew authority.
7. Mark completion only after matching independent read-channel observation and durable recording. Treat that as authenticated-plugin-reported verification, not platform attestation.
8. Preserve ambiguous delivery/result/readback as uncertain; block replay and retain recovery evidence.

Initial experiments use public disposable fixture bytes and exact declared targets. Arbitrary model text cannot supply a capability, expand scope or enable an operation. Operation support must be declared and tested; unsupported create/delete/property/code-execution routes remain rejected.

**Exit evidence:** real-class synthetic HTTP/journal tests, conflict/replay/timeout/cancellation/concurrency tests and a reviewed default-disabled plugin candidate. Existing shadow/design frames cannot become commands and there is no silent legacy fallback.

### 18-D. Integrate recovery and native write acceptance

Prepare one concrete disposable experiment after the earlier gates. Verify default deny, separately reviewed apply and restore, exact-target conflicts, moved/replaced/duplicate-name targets, wrong classes, stale approvals, disconnect/expiry, lost result/ack and crash-boundary uncertainty.

Recovery first inspects under ownership/locking, classifies observations and preserves ambiguity. Baseline readback does not prove nondelivery. Restore is a new validated conditional action against current state, never an unconditional replay of backup bytes.

**Step 18 closes only when:** the declared supported write path enforces policy, prerequisites, target state, backup, authorization, stop, audit, verification and recoverable partial failure; both approval settings are tested; native evidence and the trust limitations satisfy the issue criteria. A disposable lab success alone does not close the production gate.

## 3. Step 19 — autonomous orchestration with safe iteration

### 19-A. Generalize the accepted inspection controller

Introduce shared job/step interfaces around existing Planner, Orchestrator, read executor and future trusted writer. Track objective, versioned plan, dependency readiness, active operation, verified evidence, pending decision and terminal reason. Preserve old read-only entry points through adapters.

Use a documented state model such as planned, awaiting decision, ready, running, verifying, completed, blocked, failed, cancelled and uncertain. Exact enum/schema design is implementation work, not an existing guarantee. Only verified evidence releases dependent steps.

### 19-B. Complete budget and cancellation semantics

Enforce shared limits for elapsed time, prompt/context usage, model output reservations, model calls, tool actions, diagnosis/replan attempts and retries. Preserve reservations across restart and provider uncertainty. Distinguish measured provider usage from conservative estimates; estimates cannot be described as exact token accounting.

Check stop/deadline before dispatch and before accepting replies/checkpoints. Add active transport cancellation where supported, bounded host cleanup and explicit unresolved-call status where it is not. Demonstrate that late results cannot restart work or grant authority. Do not relabel the current cooperative stop as proven instant transport abortion.

### 19-C. Integrate inspect → plan → act → verify

Route every operation through its existing trusted executor. Revalidate scope, current target state, policy and any required review immediately before dispatch. Writes depend on the accepted Step 18 transport.

Routine reads, grounded planning and permitted work inside a trusted scope should not ask the human repeatedly. With `require_approval = true`, significant changes, destructive actions and scope/permission expansion trigger the configured review. With false, bypass only discretionary review allowed by policy. Both modes retain authentication, validation, target checks, budgets, audit and stop controls. The model never approves itself.

### 19-D. Add bounded test, diagnosis and repair

Define a minimal trusted test capability and structured result adapter, coordinated with [Step 24 / issue #25](https://github.com/HabibX34/RobloxAI/issues/25). Step 19 needs sufficient real test evidence for its loop; the broader playtest/diagnostics suite remains Step 24 work.

Collect bounded failure evidence, diagnose, propose a revised plan and rerun gates. Retry only when operation semantics make it safe and budgets permit. Never retry an uncertain write automatically. Escalate missing decisions, unexpected state, scope expansion, repeated failure and exhausted limits.

**Step 19 closes only when:** a native supported workflow inspects, plans, performs an authorized bounded change, verifies it, consumes real test results and demonstrates bounded diagnosis/repair. Also verify failure, scope change, resource exhaustion and cancellation in both approval modes. Report intended, dispatched and verified work distinctly.

## 4. Step 20 — durable jobs, checkpoints and recovery

### 20-A. Generalize durable records

Extend inspection metadata to versioned jobs, plans/steps/dependencies, attempts/ownership, budgets, decision provenance, operation intent and verified/terminal/uncertain results. Keep the existing checkpoint history readable. Link existing Step 18 transaction IDs and journals rather than silently replacing them.

Persist decisions and necessary execution metadata without copying private script source into public reports. Keep conversation/project-memory storage separate.

### 20-B. Make decisions recoverable

Support reviewable questions before and during a run, bounded answer history and context-bound human plan/action decisions. Restore operator choices as intent, not proof that a target exists. Fresh tool evidence remains mandatory.

Keep operator clarifications in the effective planning request. Detect/contain repeated unresolved questions with explicit blocked states and retained budgets; do not erase open questions automatically. Expand typed review beyond the accepted two-step module workflow only with matching tests.

Persist approval provenance; on recovery recheck current project, plan/action, target/source, policy, session, expiry, revocation and ownership. Reissue or request fresh authorization as required. A saved approval boolean must never execute an action by itself.

### 20-C. Recover at every dispatch boundary

Model interruption before intent, after durable intent, during dispatch, after delivery, after editor mutation, after result, during readback and before durable completion. Distinguish known failures from uncertain outcomes.

Use ownership fencing and current evidence before continuing. Revalidate saved read dependencies as already demonstrated; coordinate write reconciliation with Step 18. Prevent automatic replay of non-idempotent work. Cancellation remains durable across future attempts. Provider uncertainty cannot refund reserved model budget.

**Exit evidence:** deterministic crash/fault matrix, separate-process ownership tests, stale plan/hash/policy/approval rejection and durable completion or quarantine at each boundary.

### 20-D. Migrations and Windows recovery acceptance

Use transactional versioned migrations, retain earlier inspection records and test against copies of real-shaped existing databases. Test rollback/downgrade where lossless; refuse downgrade when it would discard used decision/transaction history. Never delete journals/locks/history to pass acceptance.

Run Windows multi-process recovery covering clean interruption, abrupt host exit at reviewed boundaries, active-owner contention, stale owner, cancelled jobs, question review, changed targets and ambiguous writes. Record native observations separately from simulated faults.

**Step 20 closes only when:** completed work survives restart, stale authority cannot resume, questions/decisions remain reviewable, uncertain writes are reconciled without replay, supported migrations preserve history, and the complete regression plus native recovery matrix pass.

## 5. Delivery order and larger development batches

These are work batches, not renumbered stages or claims of completion.

| Order | Coherent batch | Result required |
| --- | --- | --- |
| 1 | Reconcile current status, docs navigation and stage acceptance checklist | One current plan linked from issues and docs; historical records retained |
| 2 | Shared Step 19/20 lifecycle and persistence interfaces, cumulative budgets, decision provenance and stop boundaries | General controller foundation and cross-process tests; old inspection paths still pass |
| 3 | Complete supervised connection-only v2 acceptance and concrete trust/failure contract | Native connection gate recorded; remaining writer blockers explicit |
| 4 | Step 18 command/result transport, policy-bound one-action transaction and journal/recovery integration | Synthetic adversarial tests, reviewed disabled plugin candidate and concrete disposable experiment |
| 5 | Native bounded apply/restore/conflict/recovery acceptance | Accepted supported write boundary or explicit unresolved production blocker |
| 6 | Integrate general act/verify/test/diagnose/replan and durable recovery | Full supported loop, bounded retries, valid external authority and restart reconciliation |
| 7 | Cross-stage acceptance and closure review | Separate completion evidence for #21, #22 and #23; no closure from test counts alone |

Batch 2 can progress while native gate 3 awaits the developer's Studio observations. Batches 4–6 must respect the preceding write gates. Each batch should deliver its implementation, adapters, tests, migration changes where needed and usage guidance together.

## 6. Development speed and validation policy

- Reuse the current services and storage; extract shared interfaces where necessary instead of duplicating systems.
- Prefer coherent vertical batches over another version for each single condition. Preserve clear acceptance checkpoints within each batch.
- Run relevant focused tests during development; run the full suite once the batch is stable and again only after changes or unresolved failures justify it.
- Group native scenarios into a single clear checklist with explicit expected results. Keep each experiment's journal and source fingerprints.
- Update issue main bodies and add dated comments after each delivered batch or supplied validation result. Update docs directly on GitHub as requested.
- Record actual counts, platform/skips and evidence type. Do not predict a passed count as acceptance.
- Keep Steps 21–28 visible; do not absorb all memory, UI, playtest tooling, observability and release work into these three stages.

## 7. Current validation commands

Run from the repository's `server` directory. These commands refer to files already delivered; future batches will include their exact added test commands. No rerun is needed solely to accept this documentation plan.

### Connection-only offline checks

```powershell
rpy -m pytest -q tests/test_v2_connection_lab.py tests/test_v2_connection_peer_source.py tests/test_trusted_write_dispatcher_http.py
rpy .\try_v2_connection_peer_source.py
rpy .\try_v2_connection_lab.py
```

Source checker should match reviewed source and create no copy; the default launcher stays disabled. Follow the [separate native procedure](STEP18/18.5/V2_CONNECTION_PEER.md#then-supervised-disposable-studio-experiment) for Stage 18-A.

### Inspection, recovery, question review and stop regression

```powershell
rpy -m pytest -q tests/test_inspection_job.py tests/test_inspection_checkpoint_store.py tests/test_inspection_read_recovery.py tests/test_inspection_question_review.py tests/test_inspection_module_review.py tests/test_inspection_job_control.py tests/test_read_only_executor.py tests/test_read_only_executor_http.py tests/test_orchestrator.py
rpy -m pytest -q
```

### Latest accepted cancellation readback

In the same PowerShell session where `$stopDb` names the actual acceptance database:

```powershell
rpy .\try_read_only_executor.py --checkpoint-db "$stopDb" --show-job "05c3b333-9f21-4dbb-a548-a912bc42adea"
rpy .\try_read_only_executor.py --checkpoint-db "$stopDb" --show-run "7b70e5fd-bbc9-44c9-8352-f51470bb8411"
```

Expected: cancelled job/run, reason `operator_cancelled`, S1-only completed evidence and no S2 read decision. Variables do not survive a PowerShell restart; reassign the real database path first. Do not create a replacement database or infer its path from a job ID.

## References

- [Master roadmap](https://github.com/HabibX34/RobloxAI/issues/3)
- [Step 18 current issue](https://github.com/HabibX34/RobloxAI/issues/21), [engineering handoff](STEP18/18.5/ROADMAP_AND_HANDOFF.md), [v2 acceptance gates](STEP18/18.5/v2_live_design/ACCEPTANCE_PLAN.md)
- [Step 19 current issue](https://github.com/HabibX34/RobloxAI/issues/22), [inspection guide](STEP19/STEP19_INSPECTION_RUN.md)
- [Step 20 current issue](https://github.com/HabibX34/RobloxAI/issues/23), [model resume](STEP20/STEP20_MODEL_PLANNED_RESUME.md), [read recovery](STEP20/READ_CHECKPOINT_RECOVERY.md), [questions](STEP20/OPERATOR_QUESTION_REVIEW.md), [explicit module review](STEP20/EXPLICIT_MODULE_REVIEW.md), [durable stop](STEP20/DURABLE_JOB_STOP.md)
