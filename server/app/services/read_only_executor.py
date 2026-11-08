# -----------------============================-----------------
# ROBLOXAI | TRUSTED READ-ONLY EXECUTOR
# File: server/app/services/read_only_executor.py
# Version: 0.1.0  (development Step 15)
# Purpose: Execute bounded READ-ONLY Studio actions from validated plans,
#          using the already-authenticated StudioInspector and autonomy policy.
# Scope: Read-only Studio dispatch and optional local plan checkpoints.
# -----------------============================-----------------

from __future__ import annotations
# Allow type names in annotations without eagerly evaluating all imports.

from dataclasses import asdict, dataclass, replace
# Frozen records preserve exact execution receipts and prerequisite claims.

from datetime import datetime, timezone
# All public event timestamps use timezone-aware UTC.

from hashlib import sha256
# Fingerprint the manifest of actions required to complete an inspect step.

from json import dumps
# Canonical JSON avoids ambiguous manifest serialization.

from math import isfinite
# Reject infinity and NaN timeouts even though they are floats.

from threading import RLock
# Serialize executions so a batch cannot dispatch a duplicate read in parallel.

from typing import Callable, Literal
# Describes the trusted, injectable UTC clock.

from app.assistant.orchestrator import Orchestrator, ProposalNotFoundError
# Trusted registry of existing validated development plans and dependencies.

from app.services.action_service import (
    ActionService, ActionBatch, ProposedAction, ActionStateError, _actions_digest,
)
# ActionService keeps model-proposed text inert and fingerprints exact drafts.

from app.services.approval_service import proposal_fingerprint
# Recalculate parent-plan hash instead of assuming a prior review is current.

from app.services.autonomy_policy import (
    AutonomyPolicy, AutonomyRunBudget, AutonomyBudgetError, BudgetSnapshot, ModelOutputBudgetError, PolicyRequest,
)
# Step 12 classifies routine reads and enforces hard budgets/cancellation.
from app.services.job_runtime import JobRuntimeBudgetError
from app.services.dependency_scheduler import DependencyScheduler, ScheduleError
from app.services.operation_adapters import OperationAdapters, ReadOperationAdapter, ReportReviewAdapter, OperationCompletion, OperationReviewError

from app.storage.inspection_checkpoint_store import (
    DiscoveryCheckpoint, InspectionCheckpointError, InspectionCheckpointStore, ModelBudgetCheckpoint, SavedReadCheckpoint,
    InspectionJobStopped,
)
from app.tools import studio_contract as contract
# Step 11 independently validates target, operation, and canonical parameters.

from app.tools.studio_bridge import StudioBridgeError
# Step 13 explicitly distinguishes connection/timeouts/transport failures.

from app.tools.studio_inspection import InspectionReceipt, StudioInspector
# Step 14 is the ONLY bridge-backed read facade this executor invokes.


# ============================================================
# Public errors and READ-only receipts
# ============================================================

class ReadExecutionError(RuntimeError):
    """The trusted controller cannot dispatch this action safely."""


class ReadPrerequisiteError(ReadExecutionError):
    """A dependency lacks complete, still-current read-only evidence."""


class InspectionDraftError(ReadExecutionError):
    """The grounded planner could not prepare the next inspect step."""


class NoObservedModuleError(InspectionDraftError):
    """The discovery scope produced no eligible ModuleScript."""


@dataclass(frozen=True)
class ReadExecutionRecord:
    """Result of ONE validated request; NOT a write-authorization token.

    The nested inspection receipt is authenticated-plugin-reported data,
    NOT independent cryptographic attestation of Roblox Studio identity.
    Source text is retained only in process memory, not written to logs.
    """

    proposal_id: str
    step_id: str
    batch_id: str
    action_id: str
    action_fingerprint: str
    plan_fingerprint: str
    policy_fingerprint: str
    operation: str
    target: tuple[str, ...]
    outcome: str  # "succeeded" | "reported_error" | "transport_error" | "invalidated"
    reason: str | None
    receipt: InspectionReceipt | None
    finished_at: datetime

    @property
    def success(self) -> bool:
        """Only a valid unrevoked protocol success counts as evidence."""
        return self.outcome == "succeeded" and self.receipt is not None and self.receipt.success

    @property
    def can_modify_studio(self) -> bool:
        """Read receipts never carry write or execution authority."""
        return False


@dataclass(frozen=True)
class ReadStepCompletion:
    """Exact manifest of successful reads for one INSPECT step.

    This is an executor bookkeeping claim (not a verification of the
    semantics of design, implementation, tests, or human review).
    """

    proposal_id: str
    step_id: str
    plan_fingerprint: str
    manifest_fingerprint: str
    action_count: int
    recorded_at: datetime

    @property
    def independently_verified(self) -> bool:
        """A paired plugin isn't independent Studio process attestation."""
        return False


@dataclass(frozen=True)
class InspectionRunResult:
    """Source-free outcome and evidence references for one inspection run."""

    proposal_id: str
    status: Literal["completed", "blocked", "failed", "cancelled", "budget_exhausted"]
    reason: str | None
    stopped_at: str | None
    completions: tuple[ReadStepCompletion, ...]
    budget: BudgetSnapshot
    read_failure: str | None = None
    run_id: str | None = None
    operation_completions: tuple[OperationCompletion, ...] = ()


# ============================================================
# The only supported external read operations
# ============================================================

class TrustedReadOnlyExecutor:
    """Consume trusted, stored action drafts through StudioInspector only.

    Security invariants:
    - The LLM never chooses trusted project identity, policy, or bridge.
    - ActionService and Orchestrator must be the SAME object graph.
    - A proposed plan step is not marked complete by model assertions.
    - An inspection step completes only after ALL currently registered
      draft read actions succeed, with no extra or stale drafts.
    - New drafts/discards invalidate old step completion manifests.
    - A rejected/pending/stale human review blocks execution; an absent
      review does not interrupt routine reads that policy allows.
    - Read-only execution never consumes Step 10's write consent records.
    - Cancellation is checked both before AND after an outstanding read.
    - This class has no write dispatcher, arbitrary shell, or Luau runner.
    """

    def __init__(
        self,
        actions: ActionService,
        orchestrator: Orchestrator,
        policy: AutonomyPolicy,
        inspector: StudioInspector,
        *,
        budget: AutonomyRunBudget | None = None,
        max_records: int = 250,
        interruptible_reads: bool = False,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(actions, ActionService) or not isinstance(orchestrator, Orchestrator):
            raise TypeError("actions and orchestrator must be real trusted service instances")
        if actions._orchestrator is not orchestrator:
            raise ReadExecutionError("ActionService belongs to a different Orchestrator")
        if not isinstance(policy, AutonomyPolicy) or not isinstance(inspector, StudioInspector):
            raise TypeError("policy and inspector must be the trusted service types")
        if budget is not None and (not isinstance(budget, AutonomyRunBudget) or budget.settings != policy.settings):
            raise ReadExecutionError("Budget must use the exact same trusted policy settings")
        if type(max_records) is not int or not 1 <= max_records <= 1000:
            raise ValueError("max_records must be an integer between 1 and 1000")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable")

        if type(interruptible_reads) is not bool:
            raise TypeError('interruptible_reads must be bool')
        self._interruptible_reads = interruptible_reads
        self._actions = actions
        self._orchestrator = orchestrator
        self._policy = policy
        self._inspector = inspector
        self._budget = budget or AutonomyRunBudget(policy.settings)
        self._policy_fingerprint = policy.policy_fingerprint
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._max_records = max_records
        self._records: dict[tuple[str, str], ReadExecutionRecord] = {}
        self._completions: dict[tuple[str, str], ReadStepCompletion] = {}
        self._review_adapter: ReportReviewAdapter | None = None
        self._lock = RLock()

    @property
    def budget(self) -> AutonomyRunBudget:
        """Expose the existing bounded, cancellable Step 12 budget."""
        return self._budget

    def cancel(self) -> None:
        """Stop future dispatches, including one returning from a live read.

        We deliberately avoid acquiring the executor's dispatch lock here:
        a caller can cancel even while another thread is awaiting Studio.
        A result already in flight may arrive, but cannot count as success.
        """
        self._budget.cancel()

    def records(self) -> tuple[ReadExecutionRecord, ...]:
        """Immutable session-only results in chronological insertion order."""
        with self._lock:
            return tuple(self._records.values())

    def _checked_plan_and_batch(self, batch_id: str) -> tuple[ActionBatch, object, object]:
        """Check exact stored plan/action fingerprints, current policy and review."""
        try:
            batch = self._actions.get_batch(batch_id)
            proposal = self._orchestrator.get_proposal(batch.proposal_id)
        except (ActionStateError, ProposalNotFoundError) as exc:
            raise ReadExecutionError("Action batch or parent proposal no longer exists") from exc
        if proposal.project_name is None or type(proposal.project_name) is not str or not proposal.project_name.strip():
            raise ReadExecutionError("A trusted, selected project name is required")
        if batch.project_name != proposal.project_name:
            raise ReadExecutionError("Action batch project no longer matches the selected project")
        if proposal_fingerprint(proposal) != batch.plan_fingerprint:
            raise ReadExecutionError("Parent plan fingerprint is stale")
        if _actions_digest(batch.actions, proposal_id=batch.proposal_id, step_id=batch.step_id) != batch.action_fingerprint:
            raise ReadExecutionError("Action descriptions no longer match their fingerprint")
        steps = {step.id: step for step in proposal.plan.steps}
        step = steps.get(batch.step_id)
        if step is None:
            raise ReadExecutionError("Selected plan step is missing")
        review = next((r for r in self._orchestrator.review(batch.proposal_id).steps if r.step_id == step.id), None)
        if review is None or review.review_status in {"rejected", "pending", "stale", "expired"}:
            raise ReadExecutionError("Existing human review prevents unattended read")
        if self._policy.policy_fingerprint != self._policy_fingerprint:
            raise ReadExecutionError("Trusted policy changed during this run")
        return batch, proposal, step

    def _manifest(self, proposal_id: str, step_id: str) -> tuple[str, tuple[tuple[str, ProposedAction, str, str], ...]]:
        """Bind step completion to ALL currently registered exact actions.

        The manifest includes each batch fingerprint and action ID, so
        adding another read, changing an action, or discarding a batch
        invalidates an already completed step.
        """
        rows: list[tuple[str, ProposedAction, str, str]] = []
        for batch in self._actions.list_batches():
            if batch.proposal_id == proposal_id and batch.step_id == step_id:
                self._checked_plan_and_batch(batch.batch_id)
                for action in batch.actions:
                    # Non-read actions make read-only step completion impossible.
                    if action.kind not in contract.READ_OPERATIONS:
                        raise ReadPrerequisiteError("A step containing writes cannot be completed by the read-only executor")
                    contract.draft_request_from_action(action)
                    rows.append((batch.batch_id, action, batch.action_fingerprint, batch.plan_fingerprint))
        if not rows:
            raise ReadPrerequisiteError("A step without recorded read actions cannot count as complete")
        signature = [
            {"batch": batch_id, "action": action.id, "action_hash": action_hash, "plan_hash": plan_hash}
            for batch_id, action, action_hash, plan_hash in rows
        ]
        raw = dumps(signature, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return sha256(raw.encode("utf-8")).hexdigest(), tuple(rows)

    def _completion_current(
        self, proposal_id: str, step_id: str, seen: frozenset[str] = frozenset(),
        verified: set[str] | None = None,
    ) -> bool:
        """Validate stored completion AND all recursively required steps."""
        if step_id in seen:
            return False
        # Memoize only within a single validation walk. A later call checks
        # the registry again, while shared prerequisites are checked once.
        if verified is None:
            verified = set()
        if step_id in verified:
            return True
        try:
            proposal = self._orchestrator.get_proposal(proposal_id)
            step = next(row for row in proposal.plan.steps if row.id == step_id)
            if step.kind == 'review':
                if (self._review_adapter is None or self._review_adapter.evidence(proposal_id, step_id) is None
                        or not all(self._completion_current(proposal_id, dep, seen | {step_id}, verified)
                                   for dep in step.depends_on)):
                    return False
                verified.add(step_id)
                return True
            recorded = self._completions.get((proposal_id, step_id))
            if recorded is None:
                return False
            if step.kind != "inspect" or proposal_fingerprint(proposal) != recorded.plan_fingerprint:
                return False
            manifest, rows = self._manifest(proposal_id, step_id)
            if manifest != recorded.manifest_fingerprint or len(rows) != recorded.action_count:
                return False
            for batch_id, action, action_hash, plan_hash in rows:
                result = self._records.get((batch_id, action.id))
                if result is None or not result.success or result.action_fingerprint != action_hash or result.plan_fingerprint != plan_hash:
                    return False
            if not all(self._completion_current(proposal_id, dep, seen | {step_id}, verified)
                       for dep in step.depends_on):
                return False
            verified.add(step_id)
            return True
        except (ReadExecutionError, ReadPrerequisiteError, ActionStateError, ProposalNotFoundError, StopIteration, contract.StudioProtocolError):
            return False

    def step_completed(self, proposal_id: str, step_id: str) -> bool:
        """Check a completion against the current plan, drafts and evidence."""
        with self._lock:
            return self._completion_current(proposal_id, step_id)

    @staticmethod
    def _checkpoint_digest(receipt: InspectionReceipt | None) -> str | None:
        if receipt is None:
            return None
        hierarchy = receipt.hierarchy
        script = receipt.script
        if hierarchy is not None and not hierarchy.truncated:
            snapshot = {
                "version": 1, "root": hierarchy.root, "depth": receipt.request.max_depth,
                "nodes": sorted((node.path, node.class_name, node.child_count) for node in hierarchy.nodes),
            }
        elif script is not None and receipt.source_sha256_validated:
            snapshot = {"version": 1, "target": script.target, "class": script.class_name, "sha256": script.sha256}
        else:
            return None
        canonical = dumps(snapshot, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        return sha256(canonical.encode("ascii")).hexdigest()

    def run_inspection_plan(
        self, proposal_id: str, *, timeout: float = 15.0,
        checkpoint_store: InspectionCheckpointStore | None = None,
        prepare_step: Callable[[str], None] | None = None,
        read_scope: tuple[str, ...] | None = None,
        require_module_script: bool = False,
        model_budget: ModelBudgetCheckpoint | None = None,
        checkpoint_started: Callable[[str], None] | None = None,
        job_attempt_id: str | None = None,
        resume_source: DiscoveryCheckpoint | None = None,
        discovery_saved: Callable[[], None] | None = None,
        s2_saved: Callable[[], None] | None = None,
        require_s3_module_script: bool = False,
        require_module_script_steps: tuple[str, ...] = (),
        pause_step: str | None = None,
        pause_saved: Callable[[], None] | None = None,
        durable_step_state: bool = False,
        review_adapter: ReportReviewAdapter | None = None,
        review_saved: Callable[[], None] | None = None,
    ) -> InspectionRunResult:
        """Run registered inspect steps in the plan's validated dependency order.

        The existing executor remains the dispatch boundary. A run stops at the
        first unresolved question, unsupported step, invalid draft or failed
        read. Successful receipts from this executor may be reused only for
        the same stored action and plan fingerprints. Trusted callers can
        register drafts after prerequisites complete and supply a target
        prefix that every action in the run must satisfy.
        """
        if type(timeout) not in (float, int) or not isfinite(timeout) or not 0 < timeout <= 300:
            raise ValueError("timeout must be a finite number between 0 and 300")

        if job_attempt_id is not None and checkpoint_store is None:
            raise ValueError("A durable attempt requires a checkpoint store.")
        if type(durable_step_state) is not bool or durable_step_state and job_attempt_id is None:
            raise ValueError('Durable step state requires an owned inspection attempt.')
        if review_adapter is not None and not durable_step_state:
            raise ValueError('Operation review requires durable scheduled state.')
        if review_adapter is not None:
            if (type(review_adapter) is not ReportReviewAdapter
                    or review_adapter.approvals._orchestrator is not self._orchestrator
                    or self._review_adapter not in (None, review_adapter)):
                raise ValueError('Review adapter must belong to this executor and plan registry')
            self._review_adapter = review_adapter
        if review_saved is not None and (review_adapter is None or not callable(review_saved)):
            raise ValueError('Review checkpoint requires a trusted report-review callback')
        if (resume_source is not None or discovery_saved is not None or s2_saved is not None
                or pause_step is not None) and job_attempt_id is None:
            raise ValueError("Resume checkpoints require a durable inspection run.")
        with self._lock:
            completed: list[ReadStepCompletion] = []
            operation_completions: list[OperationCompletion] = []
            adapters = OperationAdapters(ReadOperationAdapter(self), review_adapter) if durable_step_state else None
            step_id: str | None = None
            run_id: str | None = None

            def result(status, reason=None, read_failure=None, *, persist=True):
                # Recheck completed manifests before reporting progress. An
                # earlier read remains historical evidence after draft drift.
                current = tuple(entry for entry in completed
                                if self._completion_current(proposal_id, entry.step_id))
                if status == "completed" and len(current) != len(completed):
                    status, reason = "blocked", "evidence_changed"
                outcome = InspectionRunResult(
                    proposal_id, status, reason, step_id, current,
                    self._budget.snapshot(), read_failure, run_id,
                    tuple(c for c in operation_completions if adapters.evidence(c.kind, proposal_id, c.step_id) == c.manifest_fingerprint),
                )
                if persist and checkpoint_store is not None and run_id is not None:
                    try:
                        persisted = checkpoint_store.finish(run_id, outcome)
                        if persisted is not None:
                            outcome = persisted
                    except InspectionCheckpointError:
                        return replace(outcome, status="blocked", reason="checkpoint_unavailable")
                return outcome

            try:
                self._budget._check_live()
                proposal = self._orchestrator.get_proposal(proposal_id)
                def current_evidence(step):
                    if adapters is not None:
                        kind = next(s.kind for s in proposal.plan.steps if s.id == step)
                        return adapters.evidence(kind, proposal_id, step)
                    if self._completion_current(proposal_id, step):
                        return self._completions[(proposal_id, step)].manifest_fingerprint
                    return None
                scheduler = DependencyScheduler(proposal.plan, supported_kinds=adapters.supported_kinds,
                                                evidence=current_evidence) if durable_step_state else None
                from app.services.inspection_review_workflow import supported_review_plan
                if review_adapter is not None and not supported_review_plan(proposal.plan):
                    return result('blocked', 'unsupported_review_plan')
                if checkpoint_store is not None:
                    run_id = checkpoint_store.begin(
                        proposal_id, proposal_fingerprint(proposal),
                        open_questions=proposal.plan.open_questions, model_budget=model_budget,
                        job_attempt_id=job_attempt_id,
                    )
                    if checkpoint_started is not None:
                        checkpoint_started(run_id)
                    if scheduler is not None:
                        checkpoint_store.schedule_begin(run_id, scheduler.definition(proposal_fingerprint(proposal)))
                if proposal.plan.open_questions:
                    return result("blocked", "open_questions")

                model_plan_json = None
                if (job_attempt_id is not None and model_budget is not None
                        and len(proposal.plan.steps) >= 2
                        and (not require_module_script and all(step.kind == "inspect" for step in proposal.plan.steps)
                             or review_adapter is not None)):
                    model_plan_json = dumps(asdict(proposal.plan), ensure_ascii=True, sort_keys=True, separators=(",", ":"))
                track_discovery = job_attempt_id is not None and (require_module_script or model_plan_json is not None)
                if ((discovery_saved is not None or resume_source is not None or pause_step is not None)
                        and not track_discovery
                        or resume_source is not None and model_plan_json != resume_source.model_plan_json):
                    return result("blocked", "resume_plan_unavailable")

                track_reads = model_plan_json is not None and len(proposal.plan.steps) >= 3
                saved_reads = resume_source.read_checkpoints() if resume_source else {}
                if (s2_saved is not None or saved_reads or pause_step not in (None, "S1")) and not track_reads:
                    return result("blocked", "resume_plan_unavailable")
                if pause_step is not None and pause_step not in {step.id for step in proposal.plan.steps[:-1]}:
                    return result("blocked", "resume_plan_unavailable")
                saved_prefix = False

                # Orchestrator validates that every prerequisite appears earlier.
                pending_steps = iter(proposal.plan.steps)
                while True:
                    step = scheduler.next_step() if scheduler is not None else next(pending_steps, None)
                    if step is None:
                        break
                    step_id = step.id
                    self._budget._check_live()
                    if step.kind == 'review' and review_adapter is not None:
                        if not all(self._completion_current(proposal_id, dep) for dep in step.depends_on):
                            return result('blocked', 'prerequisite_incomplete')
                        scheduler.start(step_id)
                        checkpoint_store.schedule_start(run_id, step_id, kind='review')
                        prefix = proposal.plan.steps[:int(step_id[1:]) - 1]
                        def subject(prefix=prefix):
                            observed = []
                            for prior in prefix:
                                if not self._completion_current(proposal_id, prior.id):
                                    raise OperationReviewError('review_evidence_changed')
                                manifest, rows = self._manifest(proposal_id, prior.id)
                                digests = [self._checkpoint_digest(self._records[(batch, action.id)].receipt)
                                           for batch, action, _, _ in rows]
                                if any(digest is None for digest in digests):
                                    raise OperationReviewError('review_evidence_unavailable')
                                observed.append([prior.id, manifest, digests])
                            return sha256(dumps([proposal_fingerprint(proposal), self._policy_fingerprint, observed],
                                                sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest()
                        observations = tuple((prior.id, action.kind, action.target,
                            self._checkpoint_digest(self._records[(batch, action.id)].receipt))
                            for prior in prefix
                            for batch, action, _, _ in self._manifest(proposal_id, prior.id)[1])
                        receipt = adapters.require('review').execute(proposal_id, step_id,
                            store=checkpoint_store, run_id=run_id, budget=self._budget,
                            subject=subject, policy_fingerprint=self._policy_fingerprint, observations=observations)
                        operation_completions.append(receipt)
                        scheduler.verify(step_id)
                        if review_saved is not None:
                            review_saved()
                        continue
                    if step.kind != "inspect":
                        return result("blocked", "unsupported_step")
                    if not all(self._completion_current(proposal_id, dep) for dep in step.depends_on):
                        return result("blocked", "prerequisite_incomplete")
                    if scheduler is not None:
                        scheduler.start(step_id)
                        checkpoint_store.schedule_start(run_id, step_id)
                    if prepare_step is not None:
                        prepare_step(step_id)
                        self._budget._check_live()
                    manifest, rows = self._manifest(proposal_id, step_id)
                    if read_scope is not None and any(
                        action.target[:len(read_scope)] != read_scope for _, action, _, _ in rows
                    ):
                        return result("blocked", "outside_read_scope")
                    for batch_id, action, action_hash, plan_hash in rows:
                        elapsed = self._budget._check_live()
                        if self._manifest(proposal_id, step_id)[0] != manifest:
                            return result("blocked", "drafts_changed")
                        record = self._records.get((batch_id, action.id))
                        if record is None:
                            remaining = self._budget.settings.max_run_seconds - elapsed
                            dispatch = adapters.require('inspect').execute if adapters is not None else self.execute
                            record = dispatch(
                                batch_id, action.id, timeout=min(timeout, remaining),
                                checkpoint=(checkpoint_store, run_id)
                                if checkpoint_store is not None and run_id is not None else None,
                            )
                            self._budget._check_live()
                        if not record.success:
                            # Report only the validated protocol code or the
                            # executor's exception class, never plugin text.
                            return result("failed", "read_failed", record.reason)
                        if action.kind == "studio.read_script" and (
                            require_module_script or step_id in require_module_script_steps
                            or (require_s3_module_script and step_id == "S3")
                        ):
                            # The class may have changed between discovery and
                            # the editor read. Preserve S1, but do not certify S2.
                            script = record.receipt.script if record.receipt else None
                            if script is None or script.class_name != "ModuleScript":
                                return result("blocked", "observed_module_changed")
                        if record.action_fingerprint != action_hash or record.plan_fingerprint != plan_hash:
                            return result("blocked", "evidence_changed")
                    if self._manifest(proposal_id, step_id)[0] != manifest:
                        return result("blocked", "drafts_changed")
                    discovery_sha256 = None
                    read_checkpoint = None
                    if track_discovery and step_id == "S1":
                        if len(rows) == 1:
                            batch_id, action, _, _ = rows[0]
                            receipt = self._records[(batch_id, action.id)].receipt
                            if action.kind == "studio.inspect_hierarchy":
                                discovery_sha256 = self._checkpoint_digest(receipt)
                        if discovery_sha256 is None and (resume_source is not None or discovery_saved is not None
                                                         or s2_saved is not None or pause_step is not None):
                            return result("blocked", "resume_evidence_unavailable")
                        if resume_source is not None and discovery_sha256 != resume_source.hierarchy_sha256:
                            return result("blocked", "resume_evidence_changed")

                    if track_reads and saved_prefix and step_id != "S1":
                        expected = saved_reads.get(step_id)
                        if len(rows) == 1:
                            batch_id, action, _, _ = rows[0]
                            digest = self._checkpoint_digest(self._records[(batch_id, action.id)].receipt)
                            if digest is not None:
                                action_json = dumps({
                                    "id": action.id, "kind": action.kind, "target": action.target,
                                    "parameters": {"max_depth": action.max_depth} if action.max_depth is not None else {},
                                }, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
                                read_checkpoint = SavedReadCheckpoint(action_json, digest)
                        if read_checkpoint is None and (
                            step_id == pause_step or step_id == "S2" and s2_saved is not None or expected is not None
                        ):
                            return result("blocked", "resume_evidence_unavailable")
                        if expected is not None and read_checkpoint != expected:
                            return result("blocked", "resume_evidence_changed")

                    completion = self.complete_inspect_step(proposal_id, step_id)
                    if completion.manifest_fingerprint != manifest:
                        return result("blocked", "drafts_changed")
                    if checkpoint_store is not None and run_id is not None:
                        if read_checkpoint is not None:
                            checkpoint_store.save_step(run_id, completion, read_checkpoint=read_checkpoint)
                        elif discovery_sha256 is None:
                            checkpoint_store.save_step(run_id, completion)
                        else:
                            checkpoint_store.save_step(
                                run_id, completion, discovery_sha256=discovery_sha256, resume_source=resume_source,
                                model_plan_json=model_plan_json,
                            )
                    completed.append(completion)
                    if scheduler is not None:
                        scheduler.verify(step_id)
                    if discovery_sha256 is not None:
                        saved_prefix = True
                        if discovery_saved is not None:
                            discovery_saved()
                    if step_id != "S1":
                        saved_prefix = saved_prefix and read_checkpoint is not None
                        if read_checkpoint is not None and step_id == "S2" and s2_saved is not None:
                            s2_saved()
                    if saved_prefix and step_id == pause_step and pause_saved is not None:
                        pause_saved()
                self._budget._check_live()
                step_id = None
                return result("completed")
            except InspectionJobStopped:
                self._budget.cancel()
                return result('cancelled', 'operator_cancelled')
            except ScheduleError as exc:
                step_id = exc.step_id
                return result('blocked', exc.reason)
            except OperationReviewError as exc:
                return result('blocked', exc.code)
            except InspectionCheckpointError:
                return result("blocked", "checkpoint_unavailable", persist=False)
            except NoObservedModuleError:
                return result("blocked", "no_module_observed")
            except InspectionDraftError:
                return result("blocked", "grounded_draft_refused")
            except ModelOutputBudgetError:
                return result("budget_exhausted", "model_output_budget_exhausted")
            except JobRuntimeBudgetError as exc:
                return result('budget_exhausted', exc.code)
            except AutonomyBudgetError:
                return result("cancelled" if self._budget.snapshot().cancelled else "budget_exhausted")
            except (ReadExecutionError, ProposalNotFoundError, contract.StudioProtocolError):
                return result("blocked", "trusted_read_refused")

    def complete_inspect_step(self, proposal_id: str, step_id: str) -> ReadStepCompletion:
        """Mark a pure INSPECT step complete using observed read results.

        Design/implement/test/review steps need other real evidence and
        may never be falsely certified by this executor.
        """
        with self._lock:
            try:
                proposal = self._orchestrator.get_proposal(proposal_id)
            except ProposalNotFoundError as exc:
                raise ReadPrerequisiteError("Unknown parent proposal") from exc
            step = next((s for s in proposal.plan.steps if s.id == step_id), None)
            if step is None or step.kind != "inspect":
                raise ReadPrerequisiteError("Only an actual INSPECT plan step can be completed here")
            self._budget._check_live()
            for dep in step.depends_on:
                if not self._completion_current(proposal_id, dep):
                    raise ReadPrerequisiteError("A prerequisite inspect step is not currently complete")
            manifest, rows = self._manifest(proposal_id, step_id)
            for batch_id, action, action_hash, plan_hash in rows:
                record = self._records.get((batch_id, action.id))
                if record is None or not record.success or record.action_fingerprint != action_hash or record.plan_fingerprint != plan_hash:
                    raise ReadPrerequisiteError("Every registered read must have a valid success result")
            completion = ReadStepCompletion(
                proposal_id=proposal_id, step_id=step_id,
                plan_fingerprint=proposal_fingerprint(proposal),
                manifest_fingerprint=manifest, action_count=len(rows),
                recorded_at=self._checked_clock(),
            )
            self._completions[(proposal_id, step_id)] = completion
            return completion

    def _checked_clock(self) -> datetime:
        """Refuse naive timestamps in developer-supplied test clocks."""
        now = self._clock()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise ReadExecutionError("Trusted clock must return a timezone-aware datetime")
        return now

    def execute(
        self, batch_id: str, action_id: str, *, timeout: float = 15.0,
        checkpoint: tuple[InspectionCheckpointStore, str] | None = None,
    ) -> ReadExecutionRecord:
        """Dispatch one exact draft READ to StudioInspector after all guards.

        Requests are serialized here. The bridge itself can deliver only
        one in-flight read. No callable or arbitrary command from model
        content is ever invoked.
        """
        if type(timeout) not in (float, int) or not isfinite(timeout) or not 0 < timeout <= 300:
            raise ValueError("timeout must be a finite number between 0 and 300")
        if type(batch_id) is not str or type(action_id) is not str:
            raise ReadExecutionError("Batch and action IDs must be strings")
        with self._lock:
            if (batch_id, action_id) in self._records:
                raise ReadExecutionError("An action can be dispatched only once per executor session")
            if len(self._records) >= self._max_records:
                raise ReadExecutionError("Executor session receipt limit reached")
            batch, proposal, step = self._checked_plan_and_batch(batch_id)
            action = next((a for a in batch.actions if a.id == action_id), None)
            if action is None:
                raise ReadExecutionError("Action ID is not part of the selected batch")
            if action.kind not in contract.READ_OPERATIONS:
                raise ReadExecutionError("Studio write operations are NEVER supported by this executor")
            # This checks source / expected SHA smuggling and strict target.
            draft_request = contract.draft_request_from_action(action)
            for dependency in step.depends_on:
                if not self._completion_current(proposal.proposal_id, dependency):
                    raise ReadPrerequisiteError("Prerequisite has not completed verified read-only work")
            decision = self._policy.evaluate(PolicyRequest(
                operation=action.kind, project_name=proposal.project_name,
                target=action.target, actions_in_batch=len(batch.actions),
            ))
            checked_at = self._checked_clock()
            if checkpoint is not None:
                # This is a policy observation, not a dispatch receipt.
                # Commit it even for a denial, and stop if the journal fails.
                store, run_id = checkpoint
                store.record_read_decision(run_id, batch, action_id, decision, checked_at)
                timeout = min(timeout, self._budget.remaining_seconds())
            if decision.outcome != "unattended" or decision.policy_fingerprint != self._policy_fingerprint:
                raise ReadExecutionError("Current trusted policy does not allow an unattended read")
            self._budget.reserve_actions(1)

            # No outbound request can be sent until every guard above passes.
            receipt: InspectionReceipt | None = None
            reason: str | None = None
            outcome = "transport_error"
            try:
                control = {'check_live': self._budget.remaining_seconds} if self._interruptible_reads else {}
                if action.kind == "studio.inspect_hierarchy":
                    receipt = self._inspector.inspect(draft_request.target, max_depth=draft_request.max_depth, timeout=timeout, **control)
                else:
                    receipt = self._inspector.read_script(draft_request.target, timeout=timeout, **control)
                if (receipt.request.operation != action.kind or receipt.request.target != action.target
                    or receipt.request.max_depth != draft_request.max_depth
                    or receipt.response.request_id != receipt.request.request_id
                    or not receipt.transport_authenticated):
                    raise ReadExecutionError("Inspection receipt did not match the trusted action")
                if receipt.success:
                    outcome = "succeeded"
                else:
                    outcome = "reported_error"
                    reason = receipt.error.code if receipt.error is not None else "remote_error"
            except (StudioBridgeError, contract.StudioProtocolError, ReadExecutionError, AutonomyBudgetError) as exc:
                # Do not log source text, pairing secrets or untrusted errors.
                outcome = "transport_error"
                reason = type(exc).__name__
                receipt = None

            # A cancellation or stale plan during the round-trip cannot
            # turn a previously valid request into a completed dependency.
            try:
                self._budget._check_live()
                checked_batch, _, _ = self._checked_plan_and_batch(batch_id)
                if checked_batch.action_fingerprint != batch.action_fingerprint:
                    raise ReadExecutionError("Action batch changed while Studio was reading")
                decision_after = self._policy.evaluate(PolicyRequest(
                    operation=action.kind, project_name=proposal.project_name,
                    target=action.target, actions_in_batch=len(batch.actions),
                ))
                if decision_after.outcome != "unattended" or decision_after.policy_fingerprint != decision.policy_fingerprint:
                    raise ReadExecutionError("Read policy no longer allows this action")
                for dependency in step.depends_on:
                    if not self._completion_current(proposal.proposal_id, dependency):
                        raise ReadPrerequisiteError("Prerequisite changed during read")
            except (AutonomyBudgetError, ReadExecutionError, ReadPrerequisiteError) as exc:
                outcome = "invalidated"
                reason = type(exc).__name__

            record = ReadExecutionRecord(
                proposal_id=batch.proposal_id, step_id=batch.step_id,
                batch_id=batch_id, action_id=action_id,
                action_fingerprint=batch.action_fingerprint,
                plan_fingerprint=batch.plan_fingerprint,
                policy_fingerprint=decision.policy_fingerprint,
                operation=action.kind, target=action.target,
                outcome=outcome, reason=reason, receipt=receipt,
                finished_at=self._checked_clock(),
            )
            self._records[(batch_id, action_id)] = record
            return record
