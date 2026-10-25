# -----------------============================-----------------
# File: test_action_pipeline_integration.py
# Description: Tests real Planner, Orchestrator, ApprovalService, and
#              ActionService together without network or Studio access.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Allows concise type annotations throughout these integration tests.

import json
# Serializes fake model JSON and structured action proposals.

from unittest.mock import Mock
# Replaces Ollama generation with a predictable local response.

import pytest
# Checks rejection cases and parametrized invalid data.

from app.assistant.context_manager import ContextManager
# Provides the same input budgeting used in the existing CLI.

from app.assistant.orchestrator import Orchestrator
# Stores validated project proposals in the existing registry.

from app.assistant.planner import Planner, PlannerValidationError
# Validates actual model-shaped plans through the production parser.

from app.services.action_service import ActionService, ActionStateError, ActionValidationError
# Validates subsequent action drafts and reports execution blockers.

from app.services.approval_service import ApprovalService
# Records trusted human review of a plan, NOT an execution grant.


# ============================================================
# A real pipeline with one fake, non-executing model provider
# ============================================================

def make_pipeline():
    """Create a plan through actual Planner logic and attach human review."""

    provider = Mock()
    provider.generate.return_value = json.dumps({
        "schema_version": 1,
        "goal": "Inspect then implement an example checkpoint script",
        "assumptions": ["Script contents are not inspected yet"],
        "open_questions": ["Should the checkpoint persist?"],
        "steps": [
            {"id": "S1", "kind": "inspect", "title": "Inspect hierarchy", "description": "Find scripts", "depends_on": []},
            {"id": "S2", "kind": "implement", "title": "Draft a script", "description": "Suggest source for review", "depends_on": ["S1"]},
        ],
    })
    context = ContextManager(context_window=8192, max_output_tokens=4096)
    planner = Planner(provider, context_manager=context, max_steps=5)
    orchestrator = Orchestrator(planner)
    approvals = ApprovalService(orchestrator)
    orchestrator.attach_approval_service(approvals)
    actions = ActionService(orchestrator)
    proposal = orchestrator.propose("Plan a checkpoint script", project_name="Neon Arena")
    return provider, planner, orchestrator, approvals, actions, proposal


def create_action_batch(actions, proposal, *, kind="studio.inspect_hierarchy", step_id="S1"):
    """Draft an operation against a particular real proposal step."""

    target = ["Workspace"] if kind == "studio.inspect_hierarchy" else ["ServerScriptService", "Checkpoint"]
    params = (
        {"max_depth": 2}
        if kind == "studio.inspect_hierarchy" else
        {} if kind == "studio.read_script" else
        {"source": "return {}", "expected_sha256": "0" * 64}
    )
    text = json.dumps({
        "schema_version": 1,
        "proposal_id": proposal.proposal_id,
        "step_id": step_id,
        "actions": [{"id": "A1", "kind": kind, "target": target, "parameters": params}],
    })
    return actions.propose_actions(text, proposal_id=proposal.proposal_id, step_id=step_id)


# ============================================================
# Cross-layer checks: proposals never become permissions
# ============================================================

def test_real_planner_to_action_service_preserves_exact_binding():
    provider, planner, orchestrator, approvals, actions, proposal = make_pipeline()
    batch = create_action_batch(actions, proposal)
    assert proposal.plan.goal == "Inspect then implement an example checkpoint script"
    assert batch.proposal_id == proposal.proposal_id
    assert batch.project_name == "Neon Arena"
    assert batch.actions[0].target == ("Workspace",)
    assert actions.review_batch(batch.batch_id).can_execute is False
    provider.generate.assert_called_once()


def test_real_human_review_does_not_authorize_action():
    provider, _, orchestrator, _, actions, proposal = make_pipeline()
    batch = create_action_batch(actions, proposal, kind="studio.replace_script_source", step_id="S2")
    request = orchestrator.request_review(proposal.proposal_id)
    preview = orchestrator.preview_review(proposal.proposal_id, request.request_id)
    orchestrator.approve_review(
        proposal.proposal_id, request.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=request.fingerprint,
    )
    review = actions.review_batch(batch.batch_id)
    assert review.step_review_status == "approved"
    assert review.can_execute is False
    assert "No per-action authorization exists" in review.blockers
    provider.generate.assert_called_once()


def test_planning_review_does_not_execute_or_call_provider_again():
    provider, _, orchestrator, _, actions, proposal = make_pipeline()
    batch = create_action_batch(actions, proposal)
    orchestrator.review(proposal.proposal_id)
    actions.review_batch(batch.batch_id)
    assert provider.generate.call_count == 1


def test_rejected_specific_step_blocks_new_drafts_even_with_plan_approval():
    _, _, orchestrator, _, actions, proposal = make_pipeline()
    plan_request = orchestrator.request_review(proposal.proposal_id)
    plan_preview = orchestrator.preview_review(proposal.proposal_id, plan_request.request_id)
    orchestrator.approve_review(proposal.proposal_id, plan_request.request_id, confirmation=plan_preview.approve_phrase, reviewed_fingerprint=plan_request.fingerprint)
    step_request = orchestrator.request_review(proposal.proposal_id, step_id="S2")
    step_preview = orchestrator.preview_review(proposal.proposal_id, step_request.request_id)
    orchestrator.reject_review(proposal.proposal_id, step_request.request_id, confirmation=step_preview.reject_phrase)
    with pytest.raises(ActionStateError, match="rejected"):
        create_action_batch(actions, proposal, kind="studio.replace_script_source", step_id="S2")


def test_model_attempted_execution_field_is_rejected_without_side_effect():
    provider, _, _, approvals, actions, proposal = make_pipeline()
    text = json.dumps({
        "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": "S1",
        "actions": [{
            "id": "A1", "kind": "studio.inspect_hierarchy", "target": ["Workspace"],
            "parameters": {"max_depth": 1}, "execute_now": True,
        }],
    })
    with pytest.raises(ActionValidationError):
        actions.propose_actions(text, proposal_id=proposal.proposal_id, step_id="S1")
    assert actions.list_batches() == ()
    assert approvals.list_requests() == ()
    provider.generate.assert_called_once()


def test_planner_fails_before_action_service_when_invalid_json():
    provider = Mock()
    provider.generate.return_value = '{"schema_version":1, "steps": [}'
    planner = Planner(provider)
    orchestrator = Orchestrator(planner)
    actions = ActionService(orchestrator)
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan something")
    assert actions.list_batches() == ()


@pytest.mark.parametrize("kind", ["studio.inspect_hierarchy", "studio.read_script"])
def test_inert_read_descriptions_do_not_invoke_studio(kind):
    _, _, _, _, actions, proposal = make_pipeline()
    batch = create_action_batch(actions, proposal, kind=kind)
    assert actions.review_batch(batch.batch_id).can_execute is False


def test_action_source_never_enters_planner_system_prompt():
    provider, _, _, _, actions, proposal = make_pipeline()
    create_action_batch(actions, proposal, kind="studio.replace_script_source", step_id="S2")
    _, kwargs = provider.generate.call_args
    assert "expected_sha256" not in kwargs["system"]


def test_dropped_plan_invalidates_prior_action_draft():
    _, _, orchestrator, _, actions, proposal = make_pipeline()
    draft = create_action_batch(actions, proposal)
    orchestrator.discard_proposal(proposal.proposal_id)
    assert actions.review_batch(draft.batch_id).step_review_status == "stale"
    assert actions.review_batch(draft.batch_id).can_execute is False


def test_approval_service_and_action_service_are_independent_registries():
    _, _, _, approvals, actions, proposal = make_pipeline()
    create_action_batch(actions, proposal)
    assert approvals.list_requests() == ()
    assert len(actions.list_batches()) == 1
