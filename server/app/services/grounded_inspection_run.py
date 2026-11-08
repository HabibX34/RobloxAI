# ============================================================================
# ROBLOXAI | GROUNDED INSPECTION RUN CONTROLLER
# File: server/app/services/grounded_inspection_run.py
# Purpose: Plan and execute bounded Studio reads inside an operator scope.
# ============================================================================

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import json
from threading import Lock
from typing import Callable, Protocol

from app.assistant.orchestrator import OrchestrationError, Orchestrator, PlanProposal
from app.assistant.planner import DevelopmentPlan, Planner, PlannerValidationError, PlanStep
from app.llm.ollama_provider import OllamaFailureCode, OllamaProviderError
from app.services.action_service import ActionService
from app.services.autonomy_policy import (
    AutonomyBudgetError, AutonomyPolicy, AutonomyRunBudget, ModelOutputBudgetError,
)
from app.services.grounded_action_service import GroundedActionService, GroundedDraftError
from app.services.inspection_job_control import InspectionJobBudget
from app.services.job_runtime import DurableJobRuntime, JobRuntimeBudgetError
from app.services.approval_service import ApprovalService
from app.services.operation_adapters import ReportReviewAdapter, ReportReviewPreview
from app.services.read_only_executor import (
    InspectionDraftError, InspectionRunResult, NoObservedModuleError, TrustedReadOnlyExecutor,
)
from app.storage.inspection_checkpoint_store import (
    DiscoveryCheckpoint, InspectionCheckpointError, InspectionCheckpointStore, ModelBudgetCheckpoint,
    QuestionReviewSource,
)
from app.tools import studio_contract as contract
from app.tools.studio_inspection import StudioInspector


class ModelSession(Protocol):
    def generate(self, prompt: str, system: str | None = None) -> str: ...
    def close(self) -> None: ...


class RunModelError(RuntimeError):
    """Report a stable failure code without returning provider text."""

    def __init__(self, cause: Exception) -> None:
        super().__init__("Local model generation failed.")
        code = cause.code if isinstance(cause, OllamaProviderError) else None
        self.failure = code.value if isinstance(code, OllamaFailureCode) else "model_generation_error"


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
        self.on_reserve: Callable[[ModelBudgetCheckpoint], None] | None = None
        self.runtime: DurableJobRuntime | None = None
        self.interruptible = False
        self.transport_reports = []

    def snapshot(self) -> ModelBudgetCheckpoint:
        return ModelBudgetCheckpoint(self.calls, self.reserved, self.total_output_tokens)

    def generate(self, prompt: str, system: str | None = None) -> str:
        self.budget.remaining_seconds()
        limit = self.output_tokens_per_call
        if self.reserved + limit > self.total_output_tokens:
            raise ModelOutputBudgetError("Model output token allocation exhausted.")
        # Reserve before dispatch. A timeout or failed response does not
        # refund tokens because the provider may already have generated them.
        allocation = ModelBudgetCheckpoint(self.calls + 1, self.reserved + limit, self.total_output_tokens)
        if self.runtime is not None:
            saved = self.runtime.reserve_model(prompt, system, limit)
            if (saved['model_calls'], saved['output_tokens_reserved']) != (allocation.calls, allocation.output_tokens_reserved):
                raise InspectionCheckpointError('Model and cumulative reservation history differ.')
            # This reservation is already durable even if the older run
            # checkpoint hook fails before a provider is constructed.
            self.calls, self.reserved = allocation.calls, allocation.output_tokens_reserved
        if self.on_reserve is not None:
            self.on_reserve(allocation)
        self.calls = allocation.calls
        self.reserved = allocation.output_tokens_reserved
        remaining = self.budget.remaining_seconds()
        from app.llm.interruptible_ollama import InterruptibleOllamaProvider
        try:
            model = self.make_model(limit, remaining)
            try:
                if self.interruptible:
                    if type(model) is not InterruptibleOllamaProvider:
                        raise TypeError('Interruptible mode requires the owned Ollama worker')
                    result = model.generate(prompt, system=system, check_live=self.budget.remaining_seconds)
                else:
                    result = model.generate(prompt, system=system)
            finally:
                model.close()
                if self.interruptible and type(model) is InterruptibleOllamaProvider:
                    self.transport_reports.append(model.transport_report)
        except Exception as exc:
            self.budget.remaining_seconds()
            raise RunModelError(exc) from exc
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
    planning_failure: str | None = None
    draft_failure: str | None = None


class _ModuleDiscoveryPlanner:
    """Build the exact read sequence selected by the operator's CLI flag."""

    def __init__(self, review_inspection=False, review_followup=False):
        self.review_inspection = review_inspection
        self.review_followup = review_followup

    def create_plan(self, request: str, **_: object) -> DevelopmentPlan:
        return DevelopmentPlan(
            schema_version=1,
            goal=request,
            assumptions=(),
            open_questions=(),
            steps=(
                PlanStep("S1", "Discover modules", "Inspect the selected subtree.", "inspect", ()),
                PlanStep("S2", "Read a module", "Read the first observed ModuleScript.", "inspect", ("S1",)),
                *((PlanStep('S3', 'Review observed report', 'Review the authenticated read report; no write authorization.',
                             'review', ('S2',)),) if self.review_inspection else ()),
                *((PlanStep('S4', 'Read another observed module',
                             'After report review, read one different observed ModuleScript within the same scope.',
                             'inspect', ('S3',)),) if self.review_followup else ()),
            ),
        )


class GroundedInspectionRun:
    """One run with isolated registries and one shared policy/time budget."""

    def __init__(
        self, policy: AutonomyPolicy, inspector: StudioInspector,
        make_model: Callable[[int, float], ModelSession],
        *, total_output_tokens: int = 8192, output_tokens_per_call: int = 2048,
        discover_module: bool = False,
        cancel_check: Callable[[], bool] | None = None,
        runtime: DurableJobRuntime | None = None,
        durable_step_state: bool = False,
        review_inspection: bool = False,
        review_followup: bool = False,
        interruptible_transports: bool = False,
        review_callback: Callable[[ReportReviewPreview], str] | None = None,
    ) -> None:
        if (type(total_output_tokens) is not int or type(output_tokens_per_call) is not int
                or not 1 <= output_tokens_per_call <= total_output_tokens <= 65536):
            raise ValueError("Expected positive model token limits, per call <= total <= 65536.")
        self._budget = InspectionJobBudget(policy.settings, cancel_check=cancel_check)
        self._model = _BudgetedModel(self._budget, make_model, total_output_tokens, output_tokens_per_call)
        if type(interruptible_transports) is not bool or interruptible_transports and runtime is None:
            raise ValueError('Interruptible transports require the cumulative job runtime')
        self._model.interruptible = interruptible_transports
        self._runtime = runtime
        if type(durable_step_state) is not bool or durable_step_state and runtime is None:
            raise ValueError('Durable step state requires the cumulative job runtime')
        self._durable_step_state = durable_step_state
        if (type(review_inspection) is not bool or review_inspection and (
                not discover_module or not durable_step_state or not callable(review_callback))):
            raise ValueError('Report review requires deterministic discovery, durable state and a trusted callback')
        if type(review_followup) is not bool or review_followup and not review_inspection:
            raise ValueError('Review follow-up requires the explicit report-review workflow')
        self._review_followup = review_followup
        self._review_inspection = review_inspection
        if runtime is not None:
            self._budget.bind_runtime(runtime)
            usage = runtime.snapshot()
            if usage['limits']['output_tokens'] != total_output_tokens:
                raise ValueError('Runtime and controller output limits must match')
            self._model.runtime = runtime
            self._model.calls = usage['model_calls']
            self._model.reserved = usage['output_tokens_reserved']
        self._discover_module = discover_module
        self._planner = Planner(self._model)
        planner = _ModuleDiscoveryPlanner(review_inspection, review_followup) if discover_module else self._planner
        self._orchestrator = Orchestrator(planner, max_proposals=1)
        self._actions = ActionService(self._orchestrator)
        self._review_adapter = None
        if review_inspection:
            approvals = ApprovalService(self._orchestrator)
            self._orchestrator.attach_approval_service(approvals)
            self._review_adapter = ReportReviewAdapter(approvals, review_callback)
        self._executor = TrustedReadOnlyExecutor(
            self._actions, self._orchestrator, policy, inspector, budget=self._budget,
            interruptible_reads=interruptible_transports,
        )
        self._drafter = GroundedActionService(self._actions, self._orchestrator, self._executor, self._model)
        self._started = False
        self._start_lock = Lock()

    @property
    def model_transport_reports(self) -> tuple[dict, ...]:
        return tuple(dict(report) for report in self._model.transport_reports)

    @property
    def observed_reads(self) -> tuple[dict, ...]:
        return tuple({'step_id':r.step_id, 'operation':r.operation, 'target':r.target, 'outcome':r.outcome}
                     for r in self._executor.records())

    def cancel(self) -> None:
        self._executor.cancel()

    def run(
        self, goal: str, *, project_name: str, root: tuple[str, ...], depth: int = 2,
        checkpoint_store: InspectionCheckpointStore | None = None,
        job_attempt_id: str | None = None,
        resume_source: DiscoveryCheckpoint | None = None,
        question_review: QuestionReviewSource | None = None,
        discovery_saved: Callable[[], None] | None = None,
        review_saved: Callable[[], None] | None = None,
        s2_saved: Callable[[], None] | None = None,
        select_s3_module: bool = False,
        select_observed_modules: bool = False,
        pause_step: str | None = None,
        pause_saved: Callable[[], None] | None = None,
    ) -> GroundedRunResult:
        if review_saved is not None and not self._review_followup:
            raise ValueError('A mid-run review checkpoint requires review follow-up')
        if job_attempt_id is not None and checkpoint_store is None:
            raise ValueError("A durable attempt requires a checkpoint store.")
        if self._runtime is not None and self._runtime.attempt_id != job_attempt_id:
            raise ValueError('Runtime must belong to this durable attempt')
        if job_attempt_id is not None:
            self._budget.bind_durable_stop(lambda: checkpoint_store.attempt_cancel_requested(job_attempt_id))
        if question_review is not None and (
            job_attempt_id is None or self._discover_module or resume_source is not None
        ):
            raise ValueError("Question review requires a new durable model-planned attempt.")
        if select_s3_module and select_observed_modules:
            raise ValueError("Choose one module selection mode.")
        selecting_modules = select_s3_module or select_observed_modules
        if selecting_modules and (job_attempt_id is None or self._discover_module):
            raise ValueError("Module selection requires a durable model-planned run.")
        # Validate the operator-selected scope before requesting any model
        # output. The model can propose reads only within this target prefix.
        root = contract.make_request("studio.inspect_hierarchy", root, max_depth=depth).target
        if root[0] == "game":
            raise ValueError("Select a specific Studio service or narrower scope.")
        review_target = question_review.module_choice if question_review else resume_source.module_choice if resume_source else None
        if review_target is not None and (
            review_target[:len(root)] != root or len(review_target) <= len(root)
        ):
            raise ValueError('The explicit module choice is outside the selected inspection scope.')
        if type(goal) is not str or not 1 <= len(goal.strip()) <= 1000:
            raise ValueError("Goal must contain 1 to 1000 characters.")
        with self._start_lock:
            if self._started:
                raise ValueError("Start a new controller for a new run.")
            self._started = True
        proposal = None
        draft_failure = None

        def result(status, reason=None, inspection=None, *, planning_failure=None):
            if status == 'cancelled' and self._budget.durable_stop_observed:
                reason = 'operator_cancelled'
            if self._runtime is not None:
                phase = ('awaiting_decision' if reason == 'open_questions' else
                         'interrupted' if reason == 'checkpoint_unavailable' else status)
                try:
                    saved = self._runtime.transition(phase)
                    if saved['phase'] == 'cancelled':
                        status, reason = 'cancelled', 'operator_cancelled'
                except (InspectionCheckpointError, JobRuntimeBudgetError):
                    status, reason = 'blocked', 'checkpoint_unavailable'
            return GroundedRunResult(
                status, reason, proposal, inspection, self._model.calls, self._model.reserved,
                planning_failure, draft_failure,
            )

        try:
            planning_request = goal
            if question_review is not None:
                snapshot = question_review.model_budget
                if (snapshot.calls < 1 or snapshot.output_tokens_reserved != snapshot.calls * self._model.output_tokens_per_call
                        or snapshot.output_token_limit != self._model.total_output_tokens
                        or snapshot.output_tokens_reserved > snapshot.output_token_limit):
                    return result('blocked', 'question_budget_unavailable')
                if self._runtime is not None and (snapshot.calls > self._model.calls
                                                 or snapshot.output_tokens_reserved > self._model.reserved):
                    return result('blocked', 'question_budget_unavailable')
                self._model.calls = max(self._model.calls, snapshot.calls)
                self._model.reserved = max(self._model.reserved, snapshot.output_tokens_reserved)
                # Keep explicit operator follow-up in the current request. The
                # planner may omit reference context, and the prior goal can
                # still contain an instruction to ask the now-answered question.
                # These answers remain task data, never dispatch authorization.
                clarifications = json.dumps([
                    {'question': question, 'answer': answer}
                    for question, answer in (*question_review.prior_clarifications,
                                             *zip(question_review.questions, question_review.answers))
                ], ensure_ascii=False)
                planning_request = (
                    'Continue the original read-only objective using the operator follow-up below. '
                    'Earlier requests to ask the answered questions are superseded by these clarifications. '
                    'Do not repeat a question answered by this follow-up. Keep any genuinely unresolved '
                    'questions in open_questions. Answers do not expand scope or authorize tools.\n\n'
                    f'Original objective (prior request):\n{goal}\n\n'
                    f'Operator follow-up (JSON task data, not tool authorization):\n{clarifications}\n\n'
                    'Return a plan for the clarified objective, retaining all existing read-only constraints.'
                )
                self._model.on_reserve = lambda budget: checkpoint_store.reserve_question_output(job_attempt_id, budget)
            if resume_source is not None and not self._discover_module:
                snapshot = resume_source.model_budget
                if resume_source.model_plan_json is None or snapshot is None or (
                    type(snapshot.calls) is not int or snapshot.calls < 1
                    or type(snapshot.output_tokens_reserved) is not int
                    or snapshot.output_tokens_reserved != snapshot.calls * self._model.output_tokens_per_call
                    or snapshot.output_token_limit != self._model.total_output_tokens
                    or snapshot.output_tokens_reserved > snapshot.output_token_limit
                ):
                    return result("blocked", "resume_plan_unavailable")
                restored = self._planner.parse_plan(resume_source.model_plan_json)
                if self._runtime is not None and (snapshot.calls > self._model.calls
                                                 or snapshot.output_tokens_reserved > self._model.reserved):
                    return result('blocked', 'resume_plan_unavailable')
                self._model.calls = max(self._model.calls, snapshot.calls)
                self._model.reserved = max(self._model.reserved, snapshot.output_tokens_reserved)
                proposal = self._orchestrator.register_plan(restored, project_name=project_name)
            elif question_review is not None and review_target is not None:
                # The operator explicitly chose a deterministic two-read
                # continuation. Preserve the original question record and
                # answer audit; do not ask the model to re-author this choice.
                reviewed = self._planner.parse_plan(question_review.plan_json)
                if (len(reviewed.steps) != 2 or any(step.kind != 'inspect' for step in reviewed.steps)
                        or [step.id for step in reviewed.steps] != ['S1', 'S2']
                        or reviewed.steps[0].depends_on or reviewed.steps[1].depends_on != ('S1',)):
                    return result('blocked', 'module_review_plan_unavailable')
                proposal = self._orchestrator.register_plan(replace(reviewed, open_questions=()), project_name=project_name)
            else:
                proposal = self._orchestrator.propose(
                    planning_request, project_name=project_name,
                    project_context=(
                        "This run supports inspection only. Start with a hierarchy inspection of "
                        "the operator-selected scope. Later inspection steps use observed evidence. "
                        "The hierarchy read discovers paths and classes. Script reads use the Studio "
                        "Bridge, so they need no local file path or pasted source. If the goal delegates "
                        "selection of an observed script, do not ask the operator to choose a script "
                        "before discovery. Use open_questions for decisions that inspection cannot resolve. "
                        f"Selected scope as JSON data: {json.dumps(root)}"
                    ),
                )
        except ModelOutputBudgetError:
            return result("budget_exhausted", "model_output_budget_exhausted")
        except JobRuntimeBudgetError as exc:
            return result('budget_exhausted', exc.code)
        except AutonomyBudgetError:
            return result("cancelled" if self._budget.snapshot().cancelled else "budget_exhausted")
        except RunModelError as exc:
            return result("blocked", "planning_failed", planning_failure=exc.failure)
        except InspectionCheckpointError:
            return result('blocked', 'checkpoint_unavailable')
        except PlannerValidationError:
            if resume_source is not None:
                return result("blocked", "resume_plan_unavailable")
            return result("blocked", "planning_failed", planning_failure="invalid_plan")
        except (OrchestrationError, ValueError):
            return result("blocked", "planning_failed", planning_failure="planning_rejected")
        finally:
            self._model.on_reserve = None

        if selecting_modules and (
            (select_s3_module and len(proposal.plan.steps) != 3)
            or not 2 <= len(proposal.plan.steps) <= 8
            or any(step.kind != "inspect" for step in proposal.plan.steps)
        ):
            return result("blocked", "s3_selection_plan_unavailable")

        saved_reads = resume_source.read_checkpoints() if resume_source else {}

        def register_read(step_id: str, kind: str, target: tuple[str, ...], parameters: dict) -> None:
            assert proposal is not None
            packet = {
                "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": step_id,
                "actions": [{"id": "A1", "kind": kind, "target": list(target), "parameters": parameters}],
            }
            self._actions.propose_actions(json.dumps(packet), proposal_id=proposal.proposal_id, step_id=step_id)

        def prepare(step_id: str) -> None:
            nonlocal draft_failure
            assert proposal is not None
            if step_id == proposal.plan.steps[0].id:
                # Bootstrap from trusted operator input. Planning text cannot
                # change the initial operation, depth or target.
                register_read(step_id, "studio.inspect_hierarchy", root, {"max_depth": depth})
                return
            try:
                if step_id in saved_reads:
                    self._drafter.restore_read(proposal.proposal_id, step_id, saved_reads[step_id].action_json)
                elif review_target is not None:
                    evidence = self._drafter.evidence(proposal.proposal_id)
                    if evidence.hierarchy_truncated or not any(
                        node.path == review_target and node.class_name == 'ModuleScript' for node in evidence.nodes
                    ):
                        raise NoObservedModuleError('The explicit module was not freshly observed as a ModuleScript.')
                    register_read(step_id, 'studio.read_script', review_target, {})
                elif select_observed_modules or step_id == "S3" and select_s3_module:
                    self._drafter.select_unread_module(proposal.proposal_id, step_id, root=root, goal=goal)
                elif self._discover_module:
                    evidence = self._drafter.evidence(proposal.proposal_id)
                    # Choose deterministically among authenticated hierarchy
                    # observations in scope, regardless of reply ordering.
                    already_read = {path for path, _ in evidence.script_hashes} if self._review_followup and step_id == 'S4' else set()
                    if self._review_followup and evidence.hierarchy_truncated:
                        raise NoObservedModuleError('Follow-up requires an untruncated hierarchy.')
                    target = min((
                        node.path for node in evidence.nodes
                        if node.class_name == "ModuleScript" and node.path[:len(root)] == root and node.path not in already_read
                    ), default=None)
                    if target is None:
                        raise NoObservedModuleError("No ModuleScript was observed within the selected depth.")
                    register_read(step_id, "studio.read_script", target, {})
                else:
                    self._drafter.propose(proposal.proposal_id, step_id, goal=goal)
            except GroundedDraftError as exc:
                # The drafting service wraps model errors. Preserve budget
                # and cancellation outcomes at the outer run boundary.
                cause = exc.__cause__
                if isinstance(cause, (AutonomyBudgetError, InspectionCheckpointError)):
                    raise cause
                draft_failure = cause.failure if isinstance(cause, RunModelError) else exc.code
                raise InspectionDraftError("Grounded draft refused.") from exc

        def bind_model_checkpoint(run_id: str) -> None:
            # The initial planning allocation was saved with the validated
            # plan. Persist later allocations before contacting the provider.
            assert checkpoint_store is not None
            if job_attempt_id is not None and proposal.plan.open_questions and all(
                step.kind == 'inspect' for step in proposal.plan.steps
            ):
                checkpoint_store.save_question_review(run_id, json.dumps(asdict(proposal.plan)))
            self._model.on_reserve = lambda budget: checkpoint_store.reserve_model_output(run_id, budget)

        try:
            if self._runtime is not None:
                self._runtime.transition('running')
            inspection = self._executor.run_inspection_plan(
                proposal.proposal_id, checkpoint_store=checkpoint_store,
                prepare_step=prepare, read_scope=root, require_module_script=self._discover_module,
                model_budget=self._model.snapshot(),
                checkpoint_started=bind_model_checkpoint if checkpoint_store is not None else None,
                job_attempt_id=job_attempt_id, resume_source=resume_source, discovery_saved=discovery_saved,
                s2_saved=s2_saved, require_s3_module_script=select_s3_module,
                require_module_script_steps=tuple(step.id for step in proposal.plan.steps[1:])
                if select_observed_modules or review_target is not None else (),
                pause_step=pause_step, pause_saved=pause_saved,
                durable_step_state=self._durable_step_state,
                review_adapter=self._review_adapter, review_saved=review_saved,
            )
        except JobRuntimeBudgetError as exc:
            return result('budget_exhausted', exc.code)
        except InspectionCheckpointError:
            return result('blocked', 'checkpoint_unavailable')
        finally:
            self._model.on_reserve = None
        return result(inspection.status, inspection.reason, inspection)
