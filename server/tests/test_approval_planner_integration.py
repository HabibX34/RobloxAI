# -----------------============================-----------------
# File: test_approval_planner_integration.py
# Description: Tests the real Planner → Orchestrator → ApprovalService
#              proposal-review pipeline using a fake local model.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Enables deferred annotation evaluation.

import json
# Serializes representative model outputs into valid JSON.

from unittest.mock import Mock
# Records fake provider calls without starting Ollama.

import pytest
# Asserts expected failures and isolates each test case.

from app.assistant.context_manager import ContextManager
# Enforces the same input budget as the existing chat integration.

from app.assistant.planner import Planner, PlannerValidationError
# Validates the model's plan schema instead of accepting its claims.

from app.assistant.orchestrator import Orchestrator
# Assigns and tracks proposal IDs without executing proposed steps.

from app.services.approval_service import (
    ApprovalConfirmationError,
    ApprovalService,
    ApprovalStateError,
)
# Records explicit human review decisions independently of execution.


# ============================================================
# Shared provider response fixture
# ============================================================

def model_json(*, goal: str = "Build a checkpoint system") -> str:
    """Produce a valid two-step response matching Planner schema v1."""

    return json.dumps({
        "schema_version": 1,
        "goal": goal,
        "assumptions": ["No project scripts have been inspected yet"],
        "open_questions": ["Should checkpoints persist after leaving?"],
        "steps": [
            {"id": "S1", "title": "Inspect project", "description": "Inspect existing Roblox scripts.", "kind": "inspect", "depends_on": []},
            {"id": "S2", "title": "Design modules", "description": "Design checkpoint interfaces.", "kind": "design", "depends_on": ["S1"]},
        ],
    })


def make_pipeline(response: str | None = None):
    """Wire the real components with a non-networked provider mock."""

    provider = Mock()
    provider.generate.return_value = response if response is not None else model_json()
    manager = ContextManager(context_window=8192, max_output_tokens=4096)
    planner = Planner(provider, max_steps=5, context_manager=manager)
    orchestrator = Orchestrator(planner)
    approvals = ApprovalService(orchestrator)
    return provider, planner, orchestrator, approvals


# ============================================================
# Integration and trust-boundary tests
# ============================================================

def test_end_to_end_approval_does_not_execute_any_step():
    provider, planner, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints", project_name="Neon Arena")
    request = approvals.create_request(proposal.proposal_id)
    preview = approvals.review(request.request_id)
    decision = approvals.approve(request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=request.fingerprint)

    assert decision.status == "approved"
    assert proposal.status == "proposed"
    assert all(not step.can_execute for step in orchestrator.review(proposal.proposal_id).steps)
    assert planner.last_context_result is not None
    provider.generate.assert_called_once()


def test_end_to_end_explicit_rejection():
    _, _, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    preview = approvals.review(approvals.create_request(proposal.proposal_id).request_id)
    decision = approvals.reject(preview.request.request_id, confirmation=preview.reject_phrase)
    assert decision.status == "rejected"
    assert orchestrator.get_proposal(proposal.proposal_id) is proposal


def test_model_cannot_inject_approval_status():
    payload = json.loads(model_json())
    payload["approved"] = True
    _, _, orchestrator, approvals = make_pipeline(json.dumps(payload))
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan checkpoints")
    assert orchestrator.list_proposals() == ()
    assert approvals.list_requests() == ()


def test_model_cannot_append_tool_call_to_step():
    payload = json.loads(model_json())
    payload["steps"][0]["tool_call"] = {"execute": True}
    _, _, orchestrator, approvals = make_pipeline(json.dumps(payload))
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan checkpoints")
    assert approvals.list_requests() == ()


def test_invalid_json_never_creates_approval_request():
    _, _, orchestrator, approvals = make_pipeline('{"schema_version":1')
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan checkpoints")
    assert orchestrator.list_proposals() == ()
    assert approvals.list_requests() == ()


def test_provider_error_never_creates_proposal_or_request():
    provider, _, orchestrator, approvals = make_pipeline()
    provider.generate.side_effect = RuntimeError("The response reached the generation-token limit")
    with pytest.raises(RuntimeError, match="generation-token limit"):
        orchestrator.propose("Plan checkpoints")
    assert orchestrator.list_proposals() == ()
    assert approvals.list_requests() == ()


def test_two_identical_plan_texts_cannot_swap_approval_digests():
    _, _, orchestrator, approvals = make_pipeline()
    first = orchestrator.propose("Plan checkpoints")
    second = orchestrator.propose("Plan checkpoints")
    first_preview = approvals.review(approvals.create_request(first.proposal_id).request_id)
    second_preview = approvals.review(approvals.create_request(second.proposal_id).request_id)
    assert first_preview.request.fingerprint != second_preview.request.fingerprint
    with pytest.raises(ApprovalConfirmationError):
        approvals.approve(
            first_preview.request.request_id,
            confirmation=first_preview.approve_phrase,
            reviewed_fingerprint=second_preview.request.fingerprint,
        )


def test_selected_project_is_fingerprint_bound():
    _, _, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints", project_name="Neon Arena")
    request = approvals.create_request(proposal.proposal_id)
    assert request.project_name == "Neon Arena"
    assert request.fingerprint


def test_discarded_proposal_rejects_approval_after_preview():
    _, _, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    preview = approvals.review(approvals.create_request(proposal.proposal_id).request_id)
    orchestrator.discard_proposal(proposal.proposal_id)
    with pytest.raises(ApprovalStateError, match="stale"):
        approvals.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)


def test_step_review_is_independent_of_plan_review():
    _, _, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    whole = approvals.create_request(proposal.proposal_id)
    step = approvals.create_request(proposal.proposal_id, step_id="S1")
    assert whole.fingerprint == step.fingerprint
    assert whole.request_id != step.request_id
    assert approvals.review(step.request_id).steps[0][0] == "S1"
    assert len(approvals.review(whole.request_id).steps) == 2


def test_review_does_not_request_second_generation():
    provider, _, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    request = approvals.create_request(proposal.proposal_id)
    approvals.review(request.request_id)
    approvals.get_status(request.request_id)
    provider.generate.assert_called_once()
