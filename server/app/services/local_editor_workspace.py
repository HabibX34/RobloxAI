# ============================================================================
# ROBLOXAI | OPERATOR EDIT PROPOSALS USING EXISTING TRUSTED REGISTRIES
# File: server/app/services/local_editor_workspace.py
# Purpose: Exact source proposals and conditional restore; never self-approve.
# Security: Operator-selected scope/config only; no raw HTTP/model write API.
# ============================================================================
import json

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.change_preview_service import ChangePreviewService
from app.services.local_editor_session import LocalEditorSession
from app.services.read_only_executor import TrustedReadOnlyExecutor
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.local_editor_contract import EditorError, source_digest
from app.tools.studio_inspection import StudioInspector


class _OperatorPlan:
    """A declared operator proposal, not an LLM execution or tool grant."""
    def create_plan(self, request, **_):
        return DevelopmentPlan(1, request, (), (), (
            PlanStep("S1", "Review exact source replacement", request, "implement", ()),
        ))


class LocalEditorWorkspace:
    def __init__(self, session, policy_config, *, trusted_scopes=(), budget=None):
        if type(session) is not LocalEditorSession:
            raise TypeError("owned_editor_session_required")
        self.session = session
        self.orchestrator = Orchestrator(_OperatorPlan(), max_proposals=100)
        self.approvals = ApprovalService(self.orchestrator)
        self.orchestrator.attach_approval_service(self.approvals)
        self.actions = ActionService(self.orchestrator)
        self.authorizations = ActionAuthorizationService(self.actions, self.orchestrator)
        self.previews = ChangePreviewService(self.actions, self.orchestrator)
        self.policy = AutonomyPolicy(policy_from_config(policy_config), trusted_scopes=trusted_scopes)
        self.inspector = StudioInspector(session.bridge)
        # The general workflow uses the existing genuine read executor to
        # satisfy write prerequisites. Its shared budget is injected only by
        # the trusted controller; old operator-only callers keep their defaults.
        self.read_executor = TrustedReadOnlyExecutor(self.actions, self.orchestrator, self.policy,
            self.inspector, budget=budget, interruptible_reads=True)
        self.gate = TrustedWriteDispatcher(self.previews, self.actions, self.orchestrator,
            self.policy, self.authorizations, session.vault, read_executor=self.read_executor, budget=budget)
        self.editor = session.dispatcher(self.gate)

    def propose(self, target, proposed_source, *, goal="Review selected source replacement"):
        source_digest(proposed_source)
        context = self.session.channel.binding()
        self.editor.read_guard(tuple(target), context)
        receipt = self.inspector.read_script(tuple(target), timeout=3,
            check_live=lambda: self.editor.read_guard(tuple(target), context))
        if self.session.channel.binding() != context or receipt.script is None:
            raise EditorError("current_script_receipt_required")
        return self._propose_receipt(receipt, proposed_source, goal)

    def _propose_receipt(self, receipt, proposed_source, goal):
        script = receipt.script
        if not self.session.scope.permits(self.session.scope.project_name, receipt.request.target, script.class_name):
            raise EditorError("selected_scope_required")
        proposal = self.orchestrator.propose(goal, project_name=self.session.scope.project_name)
        payload = {"schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": "S1",
                   "actions": [{"id": "A1", "kind": "studio.replace_script_source",
                                "target": list(receipt.request.target),
                                "parameters": {"source": proposed_source, "expected_sha256": script.sha256}}]}
        batch = self.actions.propose_actions(json.dumps(payload), proposal_id=proposal.proposal_id, step_id="S1")
        return self.previews.prepare(batch.batch_id, "A1", receipt)

    def propose_restore(self, backup_id):
        record = self.session.vault.load(backup_id)
        if not self.session.scope.permits(record.project_name, record.target, record.script_class):
            raise EditorError("backup_belongs_to_different_project_or_scope")
        context = self.session.channel.binding()
        self.editor.read_guard(record.target, context)
        receipt = self.inspector.read_script(record.target, timeout=3,
            check_live=lambda: self.editor.read_guard(record.target, context))
        if self.session.channel.binding() != context:
            raise EditorError("restore_binding_changed")
        draft = self.session.vault.propose_recovery(backup_id, receipt)
        # A reverse edit enters the same registries and requires current
        # policy/review and a second fresh read before normal dispatch.
        return self._propose_receipt(receipt, draft.original_source, "Review conditional source restore")
