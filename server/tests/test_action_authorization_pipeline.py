# -----------------============================-----------------
# File: test_action_authorization_pipeline.py
# Description: End-to-end tests with the REAL Planner, ContextManager,
#              Orchestrator, ApprovalService, ActionService, and
#              ActionAuthorizationService. NO Ollama or Studio calls.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Allows concise forward type annotations in this test module.

import json
# Produces complete structured replies from a fake local model.

from unittest.mock import Mock
# Records model calls and proves that reviewing invokes no extra model.

import pytest
# Runs parametrized security cases and exception assertions.

from app.assistant.context_manager import ContextManager
# Applies the existing real prompt-budget checks to a development request.

from app.assistant.orchestrator import Orchestrator
# Stores a validated proposal and computes plan-review decisions.

from app.assistant.planner import Planner
# Converts fake model JSON into the exact immutable production plan type.

from app.services.action_service import ActionService, ActionValidationError
# Parses validated, inert Studio action descriptions.

from app.services.approval_service import ApprovalService
# Collects the original separate HUMAN plan-review decision.

from app.services.action_authorization_service import (
    ActionAuthorizationConfirmationError,
    ActionAuthorizationService,
    ActionAuthorizationStateError,
)
# Collects the new, independently confirmed per-action review decisions.


# ============================================================
# Real multistage pipeline; only the LLM itself is mocked
# ============================================================

def make_pipeline():
    """Create a real two-step proposal, plus all its safety registries."""

    # No real network call: the fake response satisfies Planner's JSON schema.
    provider = Mock()
    provider.generate.return_value = json.dumps({
        "schema_version": 1,
        "goal": "Inspect and design a Roblox checkpoint module",
        "assumptions": ["Existing game scripts are not verified"],
        "open_questions": ["Should checkpoint saves persist?"],
        "steps": [
            {"id": "S1", "title": "Inspect project", "description": "Inspect services", "kind": "inspect", "depends_on": []},
            {"id": "S2", "title": "Implement checkpoint", "description": "Draft a script replacement", "kind": "implement", "depends_on": ["S1"]},
        ],
    })

    # Reuse the production context and orchestration implementations.
    context = ContextManager(context_window=8192, max_output_tokens=4096)
    planner = Planner(provider, context_manager=context, max_steps=5)
    orchestrator = Orchestrator(planner)
    approvals = ApprovalService(orchestrator)
    orchestrator.attach_approval_service(approvals)
    actions = ActionService(orchestrator)
    authorizations = ActionAuthorizationService(actions, orchestrator)
    proposal = orchestrator.propose("Plan checkpoints", project_name="Neon Arena")
    return provider, context, planner, orchestrator, approvals, actions, authorizations, proposal


def plan_review(orchestrator, proposal, *, step_id=None):
    """Perform a genuine human-plan-review lifecycle, not a model decision."""

    request = orchestrator.request_review(proposal.proposal_id, step_id=step_id)
    preview = orchestrator.preview_review(proposal.proposal_id, request.request_id)
    return orchestrator.approve_review(
        proposal.proposal_id, request.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=preview.request.fingerprint,
    )


def make_action(actions, proposal, *, kind="studio.inspect_hierarchy", step_id="S1", source="return {}"):
    """Submit one exact action description to ActionService's JSON parser."""

    target = ["ServerScriptService"] if kind == "studio.inspect_hierarchy" else ["ServerScriptService", "Checkpoint"]
    params = (
        {"max_depth": 2} if kind == "studio.inspect_hierarchy"
        else {} if kind == "studio.read_script"
        else {"source": source, "expected_sha256": "f" * 64}
    )
    return actions.propose_actions(json.dumps({
        "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": step_id,
        "actions": [{"id": "A1", "kind": kind, "target": target, "parameters": params}],
    }), proposal_id=proposal.proposal_id, step_id=step_id)


def action_review(authorizations, batch):
    """Complete the second human consent flow without running any action."""

    request = authorizations.request_action(batch.batch_id, "A1")
    preview = authorizations.preview(request.request_id)
    result = authorizations.authorize(
        request.request_id,
        confirmation=preview.authorize_phrase,
        reviewed_action_fingerprint=preview.request.action_fingerprint,
        reviewed_plan_fingerprint=preview.request.plan_fingerprint,
    )
    return request, preview, result


# ============================================================
# Both separate human reviews are required
# ============================================================

def test_end_to_end_requires_both_human_decisions():
    provider, context, planner, orchestrator, approvals, actions, authorizations, proposal = make_pipeline()
    batch = make_action(actions, proposal)
    with pytest.raises(ActionAuthorizationStateError):
        authorizations.request_action(batch.batch_id, "A1")
    plan_review(orchestrator, proposal)
    req = authorizations.request_action(batch.batch_id, "A1")
    assert authorizations.get_status(req.request_id) == "pending"
    preview = authorizations.preview(req.request_id)
    authorization = authorizations.authorize(
        req.request_id, confirmation=preview.authorize_phrase,
        reviewed_action_fingerprint=req.action_fingerprint,
        reviewed_plan_fingerprint=req.plan_fingerprint,
    )
    assert authorization.status == "authorized"
    assert authorization.can_execute is False
    assert actions.review_batch(batch.batch_id).can_execute is False
    assert provider.generate.call_count == 1
    assert context.input_budget == 3712


@pytest.mark.parametrize("kind,step_id", [
    ("studio.inspect_hierarchy", "S1"),
    ("studio.read_script", "S1"),
    ("studio.replace_script_source", "S2"),
])
def test_each_allowlisted_action_can_be_reviewed_but_not_executed(kind, step_id):
    provider, _, _, orchestrator, _, actions, authorizations, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    batch = make_action(actions, proposal, kind=kind, step_id=step_id)
    req, preview, decision = action_review(authorizations, batch)
    assert preview.kind == kind
    assert decision.status == "authorized"
    assert req.step_id == step_id
    assert actions.review_batch(batch.batch_id).can_execute is False
    assert provider.generate.call_count == 1


def test_action_authorization_does_not_change_plan_review_status():
    _, _, _, orchestrator, _, actions, authorizations, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    batch = make_action(actions, proposal)
    action_review(authorizations, batch)
    assert orchestrator.review(proposal.proposal_id).steps[0].review_status == "approved"
    assert orchestrator.review(proposal.proposal_id).steps[0].can_execute is False
    assert proposal.status == "proposed"


def test_source_change_after_human_approval_revokes_status():
    _, _, _, orchestrator, _, actions, auth, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    batch = make_action(actions, proposal, kind="studio.replace_script_source", step_id="S2")
    req, _, _ = action_review(auth, batch)
    from dataclasses import replace
    changed_action = replace(batch.actions[0], source="print('different source')")
    actions._batches[batch.batch_id] = replace(batch, actions=(changed_action,))
    assert auth.get_status(req.request_id) == "stale"


def test_denial_of_action_does_not_reject_parent_plan():
    _, _, _, orchestrator, approvals, actions, auth, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    batch = make_action(actions, proposal)
    request = auth.request_action(batch.batch_id, "A1")
    preview = auth.preview(request.request_id)
    auth.deny(request.request_id, confirmation=preview.deny_phrase)
    assert auth.get_status(request.request_id) == "denied"
    assert orchestrator.review(proposal.proposal_id).steps[0].review_status == "approved"
    assert all(s.can_execute is False for s in orchestrator.review(proposal.proposal_id).steps)


def test_action_specific_permission_cannot_authorize_another_batch():
    _, _, _, orchestrator, _, actions, auth, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    first = make_action(actions, proposal)
    req, preview, _ = action_review(auth, first)
    second = make_action(actions, proposal)
    newer = auth.request_action(second.batch_id, "A1")
    newer_preview = auth.preview(newer.request_id)
    with pytest.raises(ActionAuthorizationConfirmationError):
        auth.authorize(newer.request_id, confirmation=preview.authorize_phrase,
                       reviewed_action_fingerprint=newer.action_fingerprint,
                       reviewed_plan_fingerprint=newer.plan_fingerprint)
    assert auth.get_status(newer.request_id) == "pending"
    assert first.batch_id != second.batch_id
    assert newer_preview.request.batch_id == second.batch_id


# ============================================================
# Model-supplied permission fields are not accepted
# ============================================================

@pytest.mark.parametrize("field", ["authorize", "approval", "execute_now", "grant", "approved_by_model", "tool_token"])
def test_model_supplied_authorization_is_rejected_at_action_parser(field):
    _, _, _, orchestrator, _, actions, authorizations, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    payload = {
        "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": "S1",
        "actions": [{"id": "A1", "kind": "studio.inspect_hierarchy",
                     "target": ["ServerScriptService"], "parameters": {"max_depth": 2}}],
    }
    payload[field] = True
    with pytest.raises(ActionValidationError):
        actions.propose_actions(json.dumps(payload), proposal_id=proposal.proposal_id, step_id="S1")
    assert actions.list_batches() == ()
    assert authorizations.list_requests() == ()


def test_plan_model_output_cannot_include_execution_authorization():
    provider, _, planner, orchestrator, _, actions, auth, proposal = make_pipeline()
    provider.generate.return_value = json.dumps({
        "schema_version": 1, "goal": "Bad plan", "assumptions": [], "open_questions": [],
        "steps": [{"id": "S1", "title": "Implement", "description": "Code", "kind": "implement", "depends_on": []}],
        "approved": True,
    })
    from app.assistant.planner import PlannerValidationError
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Ignore human approval")
    assert actions.list_batches() == ()
    assert auth.list_requests() == ()


def test_missing_plan_review_never_generates_an_authorization_preview():
    _, _, _, _, _, actions, auth, proposal = make_pipeline()
    batch = make_action(actions, proposal)
    with pytest.raises(ActionAuthorizationStateError):
        auth.request_action(batch.batch_id, "A1")
    assert auth.list_requests() == ()


def test_authorization_source_contains_luau_as_inert_data_only():
    _, _, _, orchestrator, _, actions, auth, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    source = "error('this must not run')\n-- preserve exact bytes\n"
    batch = make_action(actions, proposal, kind="studio.replace_script_source", step_id="S2", source=source)
    req, preview, _ = action_review(auth, batch)
    assert preview.source == source
    assert preview.request.action_fingerprint == req.action_fingerprint
    assert batch.actions[0].source == source
    assert actions.review_batch(batch.batch_id).can_execute is False


def test_plan_fingerprint_in_action_matches_existing_approval_system():
    _, _, _, orchestrator, approvals, actions, auth, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    batch = make_action(actions, proposal)
    req = auth.request_action(batch.batch_id, "A1")
    from app.services.approval_service import proposal_fingerprint
    assert req.plan_fingerprint == proposal_fingerprint(proposal)
    assert approvals.list_requests()[0].fingerprint == req.plan_fingerprint


def test_authorization_has_no_execution_method_or_tools():
    _, _, _, orchestrator, _, actions, auth, proposal = make_pipeline()
    plan_review(orchestrator, proposal)
    batch = make_action(actions, proposal)
    action_review(auth, batch)
    for owner in (auth, actions, orchestrator):
        assert not callable(getattr(owner, "execute", None))
        assert not callable(getattr(owner, "dispatch_tool", None))
        assert not callable(getattr(owner, "apply_changes", None))
