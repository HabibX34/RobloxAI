# ============================================================================
# ROBLOXAI | GROUNDED INSPECTION RUN CONTROLLER
# File: server/app/services/grounded_inspection_run.py
# Purpose: Plan and execute bounded Studio reads inside an operator scope.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
import json
from threading import Lock
from typing import Callable, Protocol

from app.assistant.orchestrator import OrchestrationError, Orchestrator, PlanProposal
from app.assistant.planner import Planner
from app.services.action_service import ActionService
from app.services.autonomy_policy import (
    AutonomyBudgetError, AutonomyPolicy, AutonomyRunBudget, ModelOutputBudgetError,
)
from app.services.grounded_action_service import GroundedActionService, GroundedDraftError
from app.services.read_only_executor import InspectionDraftError, InspectionRunResult, TrustedReadOnlyExecutor
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore
from app.tools import studio_contract as contract
from app.tools.studio_inspection import StudioInspector


class ModelSession(Protocol):
    def generate(self, prompt: str, system: str | None = None) -> str: ...
    def close(self) -> None: ...


class RunModelError(RuntimeError):
    """The configured model provider could not return a usable response."""


class _BudgetedModel:
    def __init__(
        self, budget: AutonomyRunBudget,
        make_model: Callable[[int, float], ModelSession],
        total_output_tokens: int, output_tokens_per_call: int,
    ) -> None:
        self.budget = budget
        self.make_model = make_model
        self.total_output_tokens = total_output_tokens
        self.output_tokens_per_call = output_tokens_per_call
        self.calls = 0
        self.reserved = 0

    def generate(self, prompt: str, system: str | None = None) -> str:
        remaining = self.budget.remaining_seconds()
        limit = self.output_tokens_per_call
        if self.reserved + limit > self.total_output_tokens:
            raise ModelOutputBudgetError("Model output token allocation exhausted.")
        # Reserve before dispatch. A timeout or failed response does not
        # refund tokens because the provider may already have generated them.
        self.reserved += limit
        self.calls += 1
        try:
            model = self.make_model(limit, remaining)
            try:
                result = model.generate(prompt, system=system)
            finally:
                model.close()
        except Exception as exc:
            self.budget.remaining_seconds()
            raise RunModelError("Local model generation failed.") from exc
        # Cancellation or expiry invalidates even a well-formed late reply.
        self.budget.remaining_seconds()
        return result


@dataclass(frozen=True)
class GroundedRunResult:
    status: str
    reason: str | None
    proposal: PlanProposal | None
    inspection: InspectionRunResult | None
    model_calls: int
    model_output_tokens_reserved: int


class GroundedInspectionRun:
    """One run with isolated registries and one shared policy/time budget."""

    def __init__(
        self, policy: AutonomyPolicy, inspector: StudioInspector,
        make_model: Callable[[int, float], ModelSession],
        *, total_output_tokens: int = 8192, output_tokens_per_call: int = 2048,
    ) -> None:
        if (type(total_output_tokens) is not int or type(output_tokens_per_call) is not int
                or not 1 <= output_tokens_per_call <= total_output_tokens <= 65536):
            raise ValueError("Expected positive model token limits, per call <= total <= 65536.")
        self._budget = AutonomyRunBudget(policy.settings)
        self._model = _BudgetedModel(self._budget, make_model, total_output_tokens, output_tokens_per_call)
        self._orchestrator = Orchestrator(Planner(self._model), max_proposals=1)
        self._actions = ActionService(self._orchestrator)
        self._executor = TrustedReadOnlyExecutor(
            self._actions, self._orchestrator, policy, inspector, budget=self._budget,
        )
        self._drafter = GroundedActionService(self._actions, self._orchestrator, self._executor, self._model)
        self._started = False
        self._start_lock = Lock()

    def cancel(self) -> None:
        self._executor.cancel()

    def run(
        self, goal: str, *, project_name: str, root: tuple[str, ...], depth: int = 2,
        checkpoint_store: InspectionCheckpointStore | None = None,
    ) -> GroundedRunResult:
        # Validate the operator-selected scope before requesting any model
        # output. The model can propose reads only within this target prefix.
        root = contract.make_request("studio.inspect_hierarchy", root, max_depth=depth).target
        if root[0] == "game":
            raise ValueError("Select a specific Studio service or narrower scope.")
        if type(goal) is not str or not 1 <= len(goal.strip()) <= 1000:
            raise ValueError("Goal must contain 1 to 1000 characters.")
        with self._start_lock:
            if self._started:
                raise ValueError("Start a new controller for a new run.")
            self._started = True
        proposal = None

        def result(status, reason=None, inspection=None):
            return GroundedRunResult(
                status, reason, proposal, inspection, self._model.calls, self._model.reserved,
            )

        try:
            proposal = self._orchestrator.propose(
                goal, project_name=project_name,
                project_context=(
                    "This run supports inspection only. Start with a hierarchy inspection of "
                    "the operator-selected scope. Later inspection steps use observed evidence. "
                    "Use open_questions for decisions that require the operator. "
                    f"Selected scope as JSON data: {json.dumps(root)}"
                ),
            )
        except ModelOutputBudgetError:
            return result("budget_exhausted", "model_output_budget_exhausted")
        except AutonomyBudgetError:
            return result("cancelled" if self._budget.snapshot().cancelled else "budget_exhausted")
        except (OrchestrationError, RunModelError, ValueError):
            return result("blocked", "planning_failed")

        def prepare(step_id: str) -> None:
            assert proposal is not None
            if step_id == proposal.plan.steps[0].id:
                # Bootstrap from trusted operator input. Planning text cannot
                # change the initial operation, depth or target.
                packet = {
                    "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": step_id,
                    "actions": [{"id": "A1", "kind": "studio.inspect_hierarchy", "target": list(root),
                                 "parameters": {"max_depth": depth}}],
                }
                self._actions.propose_actions(json.dumps(packet), proposal_id=proposal.proposal_id, step_id=step_id)
                return
            try:
                self._drafter.propose(proposal.proposal_id, step_id, goal=goal)
            except GroundedDraftError as exc:
                # The drafting service wraps model errors. Preserve budget
                # and cancellation outcomes at the outer run boundary.
                cause = exc.__cause__
                if isinstance(cause, AutonomyBudgetError):
                    raise cause
                raise InspectionDraftError("Grounded draft refused.") from exc

        inspection = self._executor.run_inspection_plan(
            proposal.proposal_id, checkpoint_store=checkpoint_store,
            prepare_step=prepare, read_scope=root,
        )
        return result(inspection.status, inspection.reason, inspection)
