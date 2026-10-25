# -----------------============================-----------------
# File: test_orchestrator_approval_live_pipeline.py
# Description: Verifies real Planner and ContextManager integration
#              through the Orchestrator human-review lifecycle.
# Version: 0.2.0
# -----------------============================-----------------

import json
# Constructs complete model responses without calling Ollama.

from unittest.mock import Mock
# Detects unapproved or repeated model-generation calls.

import pytest
# Confirms model errors and malformed output are rejected.

from app.assistant.context_manager import ContextManager
# Uses the same bounded prompt policy as the production CLI.

from app.assistant.orchestrator import Orchestrator
# Coordinates proposals and trusted human review metadata.

from app.assistant.planner import Planner, PlannerValidationError
# Validates real model-schema JSON before proposals can be stored.

from app.services.approval_service import ApprovalService
# Records human review decisions, never execution authorization.


# ============================================================
# Real pipeline with an in-process provider double
# ============================================================

def make_provider_result() -> str:
    """Return one complete JSON plan, without executable actions."""

    return json.dumps({
        "schema_version": 1,
        "goal": "Plan checkpoint system",
        "assumptions": ["Existing system must be inspected"],
        "open_questions": ["Per-player checkpoints?"],
        "steps": [
            {
                "id": "S1", "title": "Inspect project",
                "description": "Find existing checkpoint scripts",
                "kind": "inspect", "depends_on": [],
            },
            {
                "id": "S2", "title": "Design architecture",
                "description": "Draft checkpoint module interfaces",
                "kind": "design", "depends_on": ["S1"],
            },
        ],
    })


def make_pipeline(text=None):
    """Connect production components without a network or SQLite."""

    provider = Mock()
    provider.generate.return_value = text if text is not None else make_provider_result()
    manager = ContextManager(context_window=8192, max_output_tokens=4096)
    planner = Planner(provider, max_steps=5, context_manager=manager)
    orchestrator = Orchestrator(planner)
    approvals = ApprovalService(orchestrator)
    orchestrator.attach_approval_service(approvals)
    return provider, planner, orchestrator, approvals


# ============================================================
# Safe end-to-end review scenarios
# ============================================================

def test_real_pipeline_plan_review_is_only_metadata():
    """Live-shaped plans remain proposed even after a human decision."""

    provider, planner, orchestrator, approvals = make_pipeline()
    proposal = orchestrator.propose("Plan a checkpoint system", project_name="Neon Arena")
    req = orchestrator.request_review(proposal.proposal_id)
    preview = orchestrator.preview_review(proposal.proposal_id, req.request_id)
    orchestrator.approve_review(
        proposal.proposal_id, req.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=preview.request.fingerprint,
    )

    review = orchestrator.review(proposal.proposal_id)
    assert proposal.plan.status == "proposed"
    assert all(step.review_status == "approved" for step in review.steps)
    assert all(not step.can_execute for step in review.steps)
    assert planner.last_context_result is not None
    provider.generate.assert_called_once()


def test_real_pipeline_step_review_keeps_dependencies_blocked():
    """Reviewing S2 does not mark its prerequisite S1 completed."""

    _, _, orchestrator, _ = make_pipeline()
    p = orchestrator.propose("Plan checkpoints")
    r = orchestrator.request_review(p.proposal_id, step_id="S2")
    preview = orchestrator.preview_review(p.proposal_id, r.request_id)
    orchestrator.approve_review(
        p.proposal_id, r.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=r.fingerprint,
    )
    steps = orchestrator.review(p.proposal_id).steps
    assert steps[0].review_status == "not_requested"
    assert steps[1].review_status == "approved"
    assert "Prerequisites not verified: S1" in steps[1].blockers
    assert steps[1].can_execute is False


def test_model_output_with_fake_approval_field_is_rejected():
    """The LLM cannot inject an approval status into its own JSON."""

    response = json.loads(make_provider_result())
    response["approved"] = True
    _, _, orchestrator, approvals = make_pipeline(json.dumps(response))
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan checkpoints")
    assert orchestrator.list_proposals() == ()
    assert approvals.list_requests() == ()


def test_provider_length_error_does_not_create_a_proposal():
    """Truncated generation leaves review registry unchanged."""

    provider, _, orchestrator, approvals = make_pipeline()
    provider.generate.side_effect = RuntimeError("The response reached the generation-token limit")
    with pytest.raises(RuntimeError, match="generation-token limit"):
        orchestrator.propose("Plan checkpoints")
    assert orchestrator.list_proposals() == ()
    assert approvals.list_requests() == ()


def test_invalid_json_does_not_create_a_review_request():
    """Malformed generated text cannot enter the review pipeline."""

    _, _, orchestrator, approvals = make_pipeline('{"schema_version":1')
    with pytest.raises(PlannerValidationError):
        orchestrator.propose("Plan checkpoints")
    assert approvals.list_requests() == ()
