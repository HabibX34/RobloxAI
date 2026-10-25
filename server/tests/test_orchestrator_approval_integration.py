# -----------------============================-----------------
# File: test_orchestrator_approval_integration.py
# Description: Tests approval lifecycle integration in Orchestrator
#              without allowing model, tool, file, or Studio execution.
# Version: 0.2.0
# -----------------============================-----------------

from __future__ import annotations
# Delays evaluation of annotation expressions.

from dataclasses import FrozenInstanceError
# Verifies review snapshots cannot be changed after construction.

from datetime import datetime, timedelta, timezone
# Supplies deterministic time for expiry and renewal tests.

from unittest.mock import Mock
# Checks that human review does not regenerate a model proposal.

import pytest
# Supports fixtures, parametrized cases, and expected exceptions.

from app.assistant.orchestrator import (
    OrchestrationError, Orchestrator, ProposalNotFoundError,
)
# Imports the existing orchestration layer and its safe exceptions.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Constructs validated-shaped proposals for deterministic unit tests.

from app.services.approval_service import (
    ApprovalConfirmationError, ApprovalRequestNotFoundError,
    ApprovalService, ApprovalStateError,
)
# Tests the real approval registry, including its exact-confirmation guard.


# ============================================================
# Deterministic plan and test setup
# ============================================================

def make_plan() -> DevelopmentPlan:
    """Return a plan with dependencies and no unverified Roblox APIs."""

    return DevelopmentPlan(
        schema_version=1,
        goal="Implement checkpoints",
        assumptions=("Existing scripts have not been inspected",),
        open_questions=("Should checkpoints be per-player?",),
        steps=(
            PlanStep("S1", "Inspect", "Inspect project scripts", "inspect", ()),
            PlanStep("S2", "Design", "Design the interfaces", "design", ("S1",)),
            PlanStep("S3", "Test", "Review test plan", "test", ("S2",)),
        ),
    )


def make_pipeline(*, clock=None, max_proposals=10):
    """Create a real Orchestrator and approval store with no LLM calls."""

    # The planner is a test double: it returns a trusted-shaped plan
    # but has no access to Ollama, the filesystem, or Roblox Studio.
    planner = Mock()
    planner.create_plan.return_value = make_plan()

    orchestrator = Orchestrator(planner, max_proposals=max_proposals)
    approvals = ApprovalService(orchestrator, clock=clock)
    orchestrator.attach_approval_service(approvals)
    return orchestrator, approvals, planner


def approve(orchestrator: Orchestrator, proposal_id: str, step_id=None):
    """Simulate explicit confirmation from a trusted UI test caller."""

    request = orchestrator.request_review(proposal_id, step_id=step_id)
    preview = orchestrator.preview_review(proposal_id, request.request_id)
    decision = orchestrator.approve_review(
        proposal_id, request.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=preview.request.fingerprint,
    )
    return request, preview, decision


# ============================================================
# Attachment and identity checks
# ============================================================

def test_unattached_orchestrator_keeps_v01_behavior():
    """An unattached service cannot create a review request."""

    orchestrator = Orchestrator(Mock(create_plan=Mock(return_value=make_plan())))
    proposal = orchestrator.propose("Checkpoints")
    assert orchestrator.list_review_statuses(proposal.proposal_id) == ()
    assert orchestrator.review(proposal.proposal_id).steps[0].review_status == "not_requested"
    with pytest.raises(OrchestrationError, match="not been attached"):
        orchestrator.request_review(proposal.proposal_id)


def test_attach_to_own_orchestrator_only():
    """An approval registry for another source cannot be attached."""

    first, _, _ = make_pipeline()
    second = Orchestrator(Mock(create_plan=Mock(return_value=make_plan())))
    with pytest.raises(OrchestrationError, match="another orchestrator"):
        second.attach_approval_service(ApprovalService(first))


def test_wrong_approval_service_type_is_rejected():
    """A fake registry must not substitute for the real approval store."""

    orchestrator = Orchestrator(Mock())
    with pytest.raises(TypeError, match="ApprovalService"):
        orchestrator.attach_approval_service(object())


def test_attachment_idempotent_but_not_replaceable():
    """Existing review records must not disappear after a service swap."""

    orchestrator, approvals, _ = make_pipeline()
    orchestrator.attach_approval_service(approvals)
    with pytest.raises(OrchestrationError, match="already attached"):
        orchestrator.attach_approval_service(ApprovalService(orchestrator))


def test_approval_source_is_read_only():
    """A caller cannot rebind the service to an unrelated orchestrator."""

    orchestrator, approvals, _ = make_pipeline()
    assert approvals.proposal_source is orchestrator
    with pytest.raises(AttributeError):
        approvals.proposal_source = object()


# ============================================================
# Creation, review and exact human confirmation
# ============================================================

def test_request_created_for_specific_proposal():
    """Orchestrator and ApprovalService must use the same proposal ID."""

    orchestrator, approvals, planner = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoint system", project_name="Neon Arena")
    request = orchestrator.request_review(proposal.proposal_id, step_id="S2")
    assert request.proposal_id == proposal.proposal_id
    assert request.project_name == "Neon Arena"
    assert request.step_id == "S2"
    assert approvals.get_request(request.request_id) == request
    planner.create_plan.assert_called_once()


def test_fetch_request_does_not_count_as_review():
    """Reading approval metadata cannot authorize a decision."""

    orchestrator, approvals, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    request = orchestrator.request_review(proposal.proposal_id)
    approvals.get_request(request.request_id)
    with pytest.raises(ApprovalStateError, match="Review"):
        orchestrator.approve_review(
            proposal.proposal_id, request.request_id,
            confirmation=f"APPROVE {request.request_id}",
            reviewed_fingerprint=request.fingerprint,
        )


def test_plan_review_approved_but_every_step_still_blocked():
    """Human plan review is never a Studio execution authorization."""

    orchestrator, approvals, planner = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    request, preview, decision = approve(orchestrator, proposal.proposal_id)

    assert preview.request.request_id == request.request_id
    assert decision.status == "approved"
    assert proposal.status == "proposed"
    review = orchestrator.review(proposal.proposal_id)
    assert all(step.review_status == "approved" for step in review.steps)
    assert all(step.can_execute is False for step in review.steps)
    assert all("No trusted tool executor has been configured" in step.blockers for step in review.steps)
    assert all("no per-action authorization" in step.blockers[0] for step in review.steps)
    assert "Prerequisites not verified: S1" in review.steps[1].blockers
    planner.create_plan.assert_called_once()


def test_step_approval_only_marks_selected_step_reviewed():
    """Reviewing S2 must not silently review S1 or S3."""

    orchestrator, _, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    approve(orchestrator, proposal.proposal_id, "S2")
    review = orchestrator.review(proposal.proposal_id)
    assert [step.review_status for step in review.steps] == [
        "not_requested", "approved", "not_requested",
    ]
    assert all(not step.can_execute for step in review.steps)


def test_explicit_rejection_keeps_execution_blocked():
    """Rejecting a proposal records review but does not delete the plan."""

    orchestrator, _, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    req = orchestrator.request_review(proposal.proposal_id)
    preview = orchestrator.preview_review(proposal.proposal_id, req.request_id)
    decision = orchestrator.reject_review(
        proposal.proposal_id, req.request_id, confirmation=preview.reject_phrase,
    )
    assert decision.status == "rejected"
    assert all(step.review_status == "rejected" for step in orchestrator.review(proposal.proposal_id).steps)
    assert all(not step.can_execute for step in orchestrator.review(proposal.proposal_id).steps)


def test_step_rejection_overrides_plan_approval_for_that_step():
    """A specific human rejection cannot be hidden by broader approval."""

    orchestrator, _, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    approve(orchestrator, proposal.proposal_id)
    request = orchestrator.request_review(proposal.proposal_id, step_id="S2")
    preview = orchestrator.preview_review(proposal.proposal_id, request.request_id)
    orchestrator.reject_review(proposal.proposal_id, request.request_id, confirmation=preview.reject_phrase)
    assert [step.review_status for step in orchestrator.review(proposal.proposal_id).steps] == [
        "approved", "rejected", "approved",
    ]


def test_pending_request_reported_in_reviews():
    """Creating a request never counts as receiving an approval."""

    orchestrator, _, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    orchestrator.request_review(proposal.proposal_id, step_id="S1")
    assert orchestrator.review(proposal.proposal_id).steps[0].review_status == "pending"
    assert orchestrator.review(proposal.proposal_id).steps[1].review_status == "not_requested"


@pytest.mark.parametrize("step_id", ["S0", "S4", "s1", "", "unknown", 1, True])
def test_invalid_step_id_is_never_approved(step_id):
    """Only exact known IDs from the stored proposal are accepted."""

    orchestrator, _, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    with pytest.raises(ValueError, match="Unknown step"):
        orchestrator.request_review(proposal.proposal_id, step_id=step_id)


def test_wrong_phrase_never_records_approval():
    """Explanatory prose is not an approval confirmation."""

    orchestrator, approvals, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    req = orchestrator.request_review(proposal.proposal_id)
    orchestrator.preview_review(proposal.proposal_id, req.request_id)
    with pytest.raises(ApprovalConfirmationError):
        orchestrator.approve_review(
            proposal.proposal_id, req.request_id,
            confirmation="I understand the approval instructions",
            reviewed_fingerprint=req.fingerprint,
        )
    assert approvals.get_status(req.request_id) == "pending"


def test_wrong_fingerprint_never_records_approval():
    """Confirmation must match the exact proposal snapshot."""

    orchestrator, approvals, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    req = orchestrator.request_review(proposal.proposal_id)
    preview = orchestrator.preview_review(proposal.proposal_id, req.request_id)
    with pytest.raises(ApprovalConfirmationError, match="fingerprint"):
        orchestrator.approve_review(
            proposal.proposal_id, req.request_id,
            confirmation=preview.approve_phrase,
            reviewed_fingerprint="0" * 64,
        )
    assert approvals.get_status(req.request_id) == "pending"


def test_duplicate_approval_cannot_be_replayed():
    """The same confirmation only records one decision."""

    orchestrator, approvals, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    request, preview, _ = approve(orchestrator, proposal.proposal_id)
    with pytest.raises(ApprovalStateError):
        orchestrator.approve_review(
            proposal.proposal_id, request.request_id,
            confirmation=preview.approve_phrase,
            reviewed_fingerprint=request.fingerprint,
        )
    assert approvals.get_decision(request.request_id).status == "approved"


# ============================================================
# Request-to-proposal binding and stale state
# ============================================================

def test_cross_proposal_confirmation_is_rejected_without_consumption():
    """Request IDs for another proposal cannot be used accidentally."""

    orchestrator, approvals, _ = make_pipeline()
    p1 = orchestrator.propose("First")
    p2 = orchestrator.propose("Second")
    request = orchestrator.request_review(p1.proposal_id)

    with pytest.raises(OrchestrationError, match="different proposal"):
        orchestrator.preview_review(p2.proposal_id, request.request_id)
    with pytest.raises(OrchestrationError, match="different proposal"):
        orchestrator.approve_review(
            p2.proposal_id, request.request_id,
            confirmation=f"APPROVE {request.request_id}",
            reviewed_fingerprint=request.fingerprint,
        )
    assert approvals.get_status(request.request_id) == "pending"


def test_unknown_request_id_is_rejected():
    """A missing request must not result in a model call or a new record."""

    orchestrator, _, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    with pytest.raises(ApprovalRequestNotFoundError):
        orchestrator.preview_review(proposal.proposal_id, "does-not-exist")


def test_unknown_proposal_id_is_rejected():
    """Approval requests cannot create unknown plans automatically."""

    orchestrator, _, _ = make_pipeline()
    with pytest.raises(ProposalNotFoundError):
        orchestrator.request_review("unknown")


def test_discarded_proposal_cannot_be_approved():
    """A discarded proposal cannot keep using an old approval request."""

    orchestrator, approvals, _ = make_pipeline()
    proposal = orchestrator.propose("Plan checkpoints")
    req = orchestrator.request_review(proposal.proposal_id)
    preview = orchestrator.preview_review(proposal.proposal_id, req.request_id)
    orchestrator.discard_proposal(proposal.proposal_id)
    assert approvals.get_status(req.request_id) == "stale"
    with pytest.raises(ProposalNotFoundError):
        orchestrator.approve_review(
            proposal.proposal_id, req.request_id,
            confirmation=preview.approve_phrase,
            reviewed_fingerprint=req.fingerprint,
        )


# ============================================================
# Status reporting, expiration and renewal
# ============================================================

def test_status_list_filters_another_proposal():
    """Only reviews for the selected proposal may be returned."""

    orchestrator, _, _ = make_pipeline()
    p1 = orchestrator.propose("First")
    p2 = orchestrator.propose("Second")
    r1 = orchestrator.request_review(p1.proposal_id)
    orchestrator.request_review(p2.proposal_id)
    rows = orchestrator.list_review_statuses(p1.proposal_id)
    assert len(rows) == 1
    assert rows[0].request_id == r1.request_id
    assert rows[0].status == "pending"
    assert rows[0].proposal_id == p1.proposal_id


def test_status_records_are_immutable():
    """Callers cannot mutate the reported status snapshot."""

    orchestrator, _, _ = make_pipeline()
    p = orchestrator.propose("Plan checkpoints")
    orchestrator.request_review(p.proposal_id)
    status = orchestrator.list_review_statuses(p.proposal_id)[0]
    with pytest.raises(FrozenInstanceError):
        status.status = "approved"


def test_expired_request_does_not_look_approved():
    """Approval expires even if the user previously reviewed it."""

    now = [datetime(2026, 10, 25, 15, 0, tzinfo=timezone.utc)]
    orchestrator, _, _ = make_pipeline(clock=lambda: now[0])
    p = orchestrator.propose("Plan checkpoints")
    approve(orchestrator, p.proposal_id)
    assert orchestrator.review(p.proposal_id).steps[0].review_status == "approved"
    now[0] += timedelta(minutes=31)
    assert orchestrator.review(p.proposal_id).steps[0].review_status == "expired"
    assert all(not step.can_execute for step in orchestrator.review(p.proposal_id).steps)


def test_new_approval_can_replace_expired_request_status():
    """The latest renewed review wins over old expired status."""

    now = [datetime(2026, 10, 25, 15, 0, tzinfo=timezone.utc)]
    orchestrator, _, _ = make_pipeline(clock=lambda: now[0])
    p = orchestrator.propose("Plan checkpoints")
    approve(orchestrator, p.proposal_id)
    now[0] += timedelta(minutes=31)
    approve(orchestrator, p.proposal_id)
    assert orchestrator.review(p.proposal_id).steps[0].review_status == "approved"
    assert len(orchestrator.list_review_statuses(p.proposal_id)) == 2


def test_new_approval_can_replace_rejected_request():
    """An explicit new request may supersede an earlier rejection."""

    orchestrator, _, _ = make_pipeline()
    p = orchestrator.propose("Plan checkpoints")
    req = orchestrator.request_review(p.proposal_id)
    preview = orchestrator.preview_review(p.proposal_id, req.request_id)
    orchestrator.reject_review(p.proposal_id, req.request_id, confirmation=preview.reject_phrase)
    assert orchestrator.review(p.proposal_id).steps[0].review_status == "rejected"
    approve(orchestrator, p.proposal_id)
    assert orchestrator.review(p.proposal_id).steps[0].review_status == "approved"


def test_all_review_calls_leave_planner_unchanged():
    """Human-review lifecycle performs no extra LLM generation."""

    orchestrator, _, planner = make_pipeline()
    p = orchestrator.propose("Plan checkpoints")
    request, _, _ = approve(orchestrator, p.proposal_id)
    orchestrator.review(p.proposal_id)
    orchestrator.list_review_statuses(p.proposal_id)
    assert planner.create_plan.call_count == 1


def test_approval_module_does_not_expose_tool_execution():
    """The integration has no execution, apply or dispatch interface."""

    orchestrator, approvals, _ = make_pipeline()
    for name in ("execute", "dispatch_tool", "apply_changes", "run_studio_action"):
        assert not hasattr(orchestrator, name)
        assert not hasattr(approvals, name)
