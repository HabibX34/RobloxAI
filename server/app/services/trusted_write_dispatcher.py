# -----------------============================-----------------
# ROBLOXAI | TRUSTED WRITE DISPATCHER — SIMULATION-FIRST GATE
# File: server/app/services/trusted_write_dispatcher.py
# Version: 0.1.0  (development Step 18, stage 1)
# Purpose: Authorize, backup, conflict-check, and audit bounded Luau changes.
# Security: REAL ROBLOX STUDIO WRITES ARE NOT IMPLEMENTED OR REACHABLE.
#          This module can mutate ONLY its private in-memory simulator.
#          The Studio bridge/plugin are unchanged and remain READ-ONLY.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import RLock
from typing import Callable
from uuid import uuid4

from app.assistant.orchestrator import Orchestrator
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.autonomy_policy import (
    AutonomyPolicy, AutonomyRunBudget, AutonomyBudgetError, PolicyRequest,
)
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import (
    ChangePreviewService, ScriptChangePreview, PreviewError, ChangeConflictError,
)
from app.tools.studio_inspection import InspectionReceipt

_WRITE = "studio.replace_script_source"


class WriteGateError(RuntimeError):
    """The current trusted scope, review, or evidence forbids a write."""


class SimulatedWriteConflict(WriteGateError):
    """The exact target or expected SHA-256 differs inside the simulator."""


@dataclass(frozen=True)
class WriteGateDecision:
    """A trusted UX/policy classification, NEVER executable permission."""

    preview_id: str
    operation: str
    target: tuple[str, ...]
    policy_fingerprint: str
    action_fingerprint: str
    outcome: str  # eligible | review_required | blocked
    reason: str
    review_status: str
    scope_id: str | None

    @property
    def can_execute_studio(self) -> bool:
        return False


@dataclass(frozen=True)
class SimulatedWriteRecord:
    """A durable *in-process* outcome; neither Studio proof nor permission.

    `unknown` requires manual inspection before any retry, just as a real
    transport would. A missing reply is NEVER assumed to mean no mutation.
    """

    transaction_id: str
    preview_id: str
    batch_id: str
    action_id: str
    target: tuple[str, ...]
    outcome: str  # simulated_succeeded | conflict | failed | unknown
    expected_sha256: str
    proposed_sha256: str
    observed_sha256: str | None
    backup_id: str
    policy_fingerprint: str
    error_code: str | None
    finished_at: datetime

    @property
    def studio_modified(self) -> bool:
        return False

    @property
    def can_execute_studio(self) -> bool:
        return False


class SimulatedCASStore:
    """Strict in-memory representation of ONE script, never a Studio writer.

    This type deliberately has no network, filesystem, Studio bridge, or
    Luau execution method. Its private RLock makes compare-and-swap atomic
    *for simulated data only*. That does not prove Roblox CAS correctness.
    """

    def __init__(self, target: tuple[str, ...], source: str) -> None:
        if (type(target) is not tuple or len(target) < 2 or
            any(type(x) is not str or not x for x in target)):
            raise ValueError("A specific canonical simulated script target is required")
        if type(source) is not str:
            raise ValueError("Initial simulator source must be a string")
        source.encode("utf-8")
        self._target, self._source, self._lock = target, source, RLock()

    def digest(self) -> str:
        with self._lock:
            return hashlib.sha256(self._source.encode("utf-8")).hexdigest()

    def source_for_private_test(self) -> str:
        """Never print this value; source may contain secrets."""
        with self._lock:
            return self._source

    def external_edit_for_test(self, source: str) -> None:
        """Simulate an external user editing a script between reads."""
        if type(source) is not str:
            raise ValueError("Simulated source must be a string")
        source.encode("utf-8")
        with self._lock:
            self._source = source

    def _compare_and_swap(self, target: tuple[str, ...], expected: str,
                          new_source: str, proposed: str) -> str:
        """Single atomic simulator action, strictly limited to this object."""
        with self._lock:
            if target != self._target:
                raise SimulatedWriteConflict("Simulated target changed")
            current = self.digest()
            if current != expected:
                raise SimulatedWriteConflict("Simulated source changed before commit")
            if hashlib.sha256(new_source.encode("utf-8")).hexdigest() != proposed:
                raise WriteGateError("Proposed source bytes do not match expected digest")
            self._source = new_source
            return self.digest()


class TrustedWriteDispatcher:
    """Step 18 stage-1 trust gate with NO real Studio write path.

    Rules checked at preflight and again at simulated commit:
    * exact registered preview/plan/action and current policy fingerprint;
    * enabled operation + explicitly writable project + selected target;
    * review status (pending/denied/stale/expired ALWAYS blocks);
    * `require_approval` only changes discretionary prompts, NOT capabilities;
    * every prerequisite INSPECT step has validated Step 15 completion;
    * a new authenticated Studio source receipt still matches baseline;
    * original source is backed up to a private off-Git vault FIRST;
    * simulator atomically compares its own current hash before mutation;
    * an attempt is one-shot, even on a conflict or unknown outcome.

    There is no `StudioBridge.enqueue_write`, no plugin mutation operation,
    and no production CAS transport in this class. The methods' `simulate_`
    names are deliberately explicit. Do not call simulation a Studio write.
    """

    def __init__(
        self,
        previews: ChangePreviewService,
        actions: ActionService,
        orchestrator: Orchestrator,
        policy: AutonomyPolicy,
        authorizations: ActionAuthorizationService,
        vault: BackupVault,
        *,
        read_executor: object | None = None,
        budget: AutonomyRunBudget | None = None,
        clock: Callable[[], datetime] | None = None,
        max_attempts: int = 40,
    ) -> None:
        from app.services.read_only_executor import TrustedReadOnlyExecutor

        if (not isinstance(previews, ChangePreviewService) or
            not isinstance(actions, ActionService) or
            not isinstance(orchestrator, Orchestrator) or
            not isinstance(policy, AutonomyPolicy) or
            not isinstance(authorizations, ActionAuthorizationService) or
            not isinstance(vault, BackupVault)):
            raise TypeError("Real trusted Step 9/12/17 services are required")
        if previews._actions is not actions or previews._orchestrator is not orchestrator:
            raise WriteGateError("Preview, action, and plan registries must be the same instance graph")
        if actions._orchestrator is not orchestrator:
            raise WriteGateError("ActionService belongs to a different Orchestrator")
        if authorizations._actions is not actions or authorizations._orchestrator is not orchestrator:
            raise WriteGateError("Human consent registry belongs to a different plan/action graph")
        if read_executor is not None and (
            not isinstance(read_executor, TrustedReadOnlyExecutor)
            or read_executor._actions is not actions
            or read_executor._orchestrator is not orchestrator
        ):
            raise WriteGateError("Dependencies require the matching trusted read-only executor")
        if budget is not None and (not isinstance(budget, AutonomyRunBudget) or budget.settings != policy.settings):
            raise WriteGateError("Action budget must match current trusted policy")
        if type(max_attempts) is not int or not 1 <= max_attempts <= 500:
            raise ValueError("max_attempts must be 1..500")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable")
        self._previews, self._actions = previews, actions
        self._orchestrator, self._policy = orchestrator, policy
        self._authorizations, self._vault = authorizations, vault
        self._read_executor = read_executor
        self._budget = budget or AutonomyRunBudget(policy.settings)
        self._policy_fingerprint = policy.policy_fingerprint
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._attempted: set[str] = set()
        self._records: list[SimulatedWriteRecord] = []
        self._max_attempts = max_attempts
        self._lock = RLock()

    @property
    def budget(self) -> AutonomyRunBudget:
        return self._budget

    def cancel(self) -> None:
        self._budget.cancel()

    def records(self) -> tuple[SimulatedWriteRecord, ...]:
        with self._lock:
            return tuple(self._records)

    def _clock_now(self) -> datetime:
        value = self._clock()
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise WriteGateError("Trusted clock must be timezone-aware")
        return value.astimezone(timezone.utc)

    def _validated(self, preview_id: str, scope_id: str | None):
        """Compute state from trusted registry objects, not model JSON."""
        preview = self._previews.get(preview_id)
        if not preview.has_change or preview.diff_truncated:
            raise WriteGateError("Empty/truncated previews are not eligible for writes")
        batch = self._actions.get_batch(preview.batch_id)
        proposal = self._orchestrator.get_proposal(preview.proposal_id)
        step = next((step for step in proposal.plan.steps if step.id == preview.step_id), None)
        if step is None or step.kind != "implement":
            raise WriteGateError("Write action must belong to an implement step")
        if not isinstance(proposal.project_name, str) or not proposal.project_name:
            raise WriteGateError("Selected trusted project is missing")
        if (batch.project_name != proposal.project_name or
            batch.action_fingerprint != preview.action_fingerprint or
            batch.plan_fingerprint != preview.plan_fingerprint):
            raise WriteGateError("Plan/project/action fingerprint changed")
        if self._policy_fingerprint != self._policy.policy_fingerprint:
            raise WriteGateError("Trusted policy changed since dispatcher construction")
        if len(batch.actions) != 1:
            raise WriteGateError("Stage 1 supports exactly one write action per batch")
        action = batch.actions[0]
        if (action.id != preview.action_id or action.kind != _WRITE or
            action.target != preview.target or action.expected_sha256 != preview.expected_sha256 or
            action.source != preview.proposed_source):
            raise WriteGateError("Exact script-replacement action does not match preview")
        # An already pending or denied plan review is authoritative. An absent
        # review is permissible ONLY if the current policy allows unattended
        # bounded work; a human request isn't silently skipped.
        row = next((r for r in self._orchestrator.review(proposal.proposal_id).steps if r.step_id == step.id), None)
        if row is None or row.review_status in {"pending", "rejected", "stale", "expired"}:
            raise WriteGateError("Current parent plan review prevents a write")
        # Step 10 decisions are maintained by the trusted UI. An active denial,
        # pending request, or stale consent blocks even in unattended mode.
        authorization_status = self._authorizations.action_status(batch.batch_id, action.id)
        if authorization_status in {"pending", "denied", "stale", "expired"}:
            raise WriteGateError("Existing action-level human review prevents a write")
        decision = self._policy.evaluate(PolicyRequest(
            operation=action.kind, project_name=proposal.project_name,
            target=action.target, actions_in_batch=len(batch.actions),
            scope_id=scope_id,
        ))
        if decision.policy_fingerprint != self._policy_fingerprint:
            raise WriteGateError("Current policy fingerprint mismatch")
        # Inspect-dependency evidence must come from the existing Step 15
        # executor, not an LLM assertion, a mock boolean, or a plan string.
        for dependency in step.depends_on:
            dep = next((s for s in proposal.plan.steps if s.id == dependency), None)
            if dep is None or dep.kind != "inspect":
                raise WriteGateError("Only verified inspect dependencies are supported in Stage 1")
            if self._read_executor is None or not self._read_executor.step_completed(proposal.proposal_id, dependency):
                raise WriteGateError("A required read-only prerequisite is not complete")
        return preview, batch, action, decision, authorization_status

    def preflight(self, preview_id: str, *, scope_id: str | None = None) -> WriteGateDecision:
        """Show whether current UX should block, request review, or proceed.

        Even `eligible` is NOT an executable token, Studio capability, or a
        claim about source freshness. Every check runs again at simulation.
        """
        with self._lock:
            preview, batch, action, decision, status = self._validated(preview_id, scope_id)
            if decision.outcome == "blocked":
                outcome, reason = "blocked", "; ".join(decision.reasons)
            elif decision.outcome == "review_required" and status != "authorized":
                outcome, reason = "review_required", "Human must review this exact action in trusted UI"
            else:
                outcome, reason = "eligible", "Preflight passes; Studio writes remain disabled"
            return WriteGateDecision(
                preview_id=preview_id, operation=action.kind, target=action.target,
                policy_fingerprint=decision.policy_fingerprint,
                action_fingerprint=batch.action_fingerprint,
                outcome=outcome, reason=reason, review_status=status, scope_id=scope_id,
            )

    def simulate_commit(self, preview_id: str, fresh_receipt: InspectionReceipt,
                        simulator: SimulatedCASStore, *, scope_id: str | None = None) -> SimulatedWriteRecord:
        """Simulate a hash-protected commit, not a Roblox Studio operation.

        Backup happens BEFORE simulator mutation, never after. The simulator
        itself performs a second hash comparison under its lock, demonstrating
        how an actual Studio-side CAS *would need* to behave.
        """
        if type(simulator) is not SimulatedCASStore:
            raise TypeError("Only the in-memory CAS simulator is supported; no Studio writer exists")
        with self._lock:
            if type(preview_id) is not str or preview_id in self._attempted:
                raise WriteGateError("Unknown or already-attempted preview")
            if len(self._attempted) >= self._max_attempts:
                raise WriteGateError("Write attempt limit reached")
            self._budget._check_live()
            gate = self.preflight(preview_id, scope_id=scope_id)
            if gate.outcome != "eligible":
                raise WriteGateError("Write blocked by trusted policy/human review: " + gate.outcome)
            preview = self._previews.get(preview_id)
            # Hash guard reuses Step 17 validation of a DIFFERENT, later read
            # receipt; no arbitrary dictionary or stale data can substitute.
            self._previews.dry_run_check(preview_id, fresh_receipt)
            # Only the private backup vault may persist source; it refuses
            # directories inside a Git checkout and performs integrity checks.
            backup = self._vault.save(preview)
            self._budget.reserve_actions(1)
            self._attempted.add(preview_id)
            code: str | None = None
            observed: str | None = None
            outcome = "unknown"
            try:
                # Re-evaluate in case policy/plan/review changed while the
                # trusted backup was being saved (must fail closed).
                if self.preflight(preview_id, scope_id=scope_id).outcome != "eligible":
                    raise WriteGateError("Write policy changed after backup")
                self._budget._check_live()
                observed = simulator._compare_and_swap(
                    preview.target, preview.expected_sha256, preview.proposed_source,
                    preview.proposed_sha256,
                )
                outcome = "simulated_succeeded"
            except SimulatedWriteConflict:
                outcome, code = "conflict", "source_conflict"
                observed = simulator.digest()
            except (WriteGateError, AutonomyBudgetError):
                outcome, code = "failed", "gate_invalidated"
                observed = simulator.digest()
            except Exception:
                # Do not retry an unknown mutation: a real transport could
                # have applied the update and merely lost its reply.
                outcome, code = "unknown", "uncertain_outcome"
            record = SimulatedWriteRecord(
                transaction_id=str(uuid4()), preview_id=preview_id,
                batch_id=preview.batch_id, action_id=preview.action_id,
                target=preview.target, outcome=outcome,
                expected_sha256=preview.expected_sha256,
                proposed_sha256=preview.proposed_sha256,
                observed_sha256=observed, backup_id=backup.backup_id,
                policy_fingerprint=self._policy_fingerprint, error_code=code,
                finished_at=self._clock_now(),
            )
            self._records.append(record)
            return record
