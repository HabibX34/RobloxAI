# -----------------============================-----------------
# File: test_approval_service.py
# Description: Tests explicit, expiring, scope-bound approval reviews
#              without calling Ollama, writing SQLite, or editing Studio.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Supports modern type annotations without eager evaluation.

from dataclasses import FrozenInstanceError
# Confirms approval records cannot be reassigned after construction.

from datetime import datetime, timedelta, timezone
# Provides fixed, deterministic UTC times for expiration tests.

from unittest.mock import Mock
# Verifies review operations do not cause additional model generation.

import pytest
# Supplies reusable fixtures and concise exception assertions.

from app.assistant.orchestrator import Orchestrator, ProposalNotFoundError
# Uses the REAL read-only Orchestrator to register proposals.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Creates valid immutable proposal data without an LLM call.

from app.services.approval_service import (
    ApprovalConfirmationError,
    ApprovalError,
    ApprovalRequestNotFoundError,
    ApprovalService,
    ApprovalStateError,
    proposal_fingerprint,
)
# Imports the public API under test and its typed failures.


# ============================================================
# Deterministic proposal and clock fixtures
# ============================================================

class FixedClock:
    """Test clock that can advance without actual waiting."""

    def __init__(self):
        self.current = datetime(2026, 10, 26, 10, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.current

    def advance(self, minutes: int):
        self.current += timedelta(minutes=minutes)


def make_plan(goal: str = "Design checkpoints") -> DevelopmentPlan:
    """Make a two-step, validated-shaped proposal fixture."""

    return DevelopmentPlan(
        schema_version=1,
        goal=goal,
        assumptions=("Existing systems have not yet been inspected",),
        open_questions=("Which checkpoints should persist?",),
        steps=(
            PlanStep("S1", "Inspect existing project", "Inspect scripts first.", "inspect", ()),
            PlanStep("S2", "Design checkpoint system", "Design, do not execute.", "design", ("S1",)),
        ),
    )


@pytest.fixture
def environment():
    """Return the real orchestrator, a proposal, the service, and clock."""

    # The fake planner is injected ONLY into Orchestrator; approving must
    # never request a second generation call or inspect an actual project.
    fake_planner = Mock()
    fake_planner.create_plan.return_value = make_plan()
    orchestrator = Orchestrator(fake_planner)
    proposal = orchestrator.propose("Plan a checkpoint system", project_name="Neon Arena")
    clock = FixedClock()
    service = ApprovalService(orchestrator, clock=clock)
    return orchestrator, proposal, service, clock, fake_planner


def reviewed_request(environment, *, step_id=None):
    """Create and review a request, returning its preview."""

    _, proposal, service, _, _ = environment
    request = service.create_request(proposal.proposal_id, step_id=step_id)
    return service.review(request.request_id)


# ============================================================
# Creation and preview behavior
# ============================================================

def test_new_request_starts_pending(environment):
    _, proposal, service, _, _ = environment
    request = service.create_request(proposal.proposal_id)
    assert request.scope == "plan"
    assert request.step_id is None
    assert request.project_name == "Neon Arena"
    assert service.get_status(request.request_id) == "pending"
    assert service.get_decision(request.request_id) is None


def test_requests_expire_after_configured_minutes(environment):
    _, proposal, service, clock, _ = environment
    request = service.create_request(proposal.proposal_id)
    assert request.expires_at - request.created_at == timedelta(minutes=30)
    clock.advance(30)
    assert service.get_status(request.request_id) == "expired"


def test_list_requests_is_a_tuple(environment):
    _, proposal, service, _, _ = environment
    first = service.create_request(proposal.proposal_id)
    second = service.create_request(proposal.proposal_id, step_id="S1")
    assert service.list_requests() == (first, second)
    assert isinstance(service.list_requests(), tuple)


def test_request_records_are_immutable(environment):
    _, proposal, service, _, _ = environment
    request = service.create_request(proposal.proposal_id)
    with pytest.raises(FrozenInstanceError):
        request.proposal_id = "tampered"


def test_preview_contains_full_goal_notes_and_steps(environment):
    preview = reviewed_request(environment)
    assert preview.goal == "Design checkpoints"
    assert preview.assumptions == ("Existing systems have not yet been inspected",)
    assert preview.open_questions == ("Which checkpoints should persist?",)
    assert [row[0] for row in preview.steps] == ["S1", "S2"]
    assert preview.steps[1][3] == ("S1",)
    assert preview.approve_phrase == f"APPROVE {preview.request.request_id}"
    assert preview.reject_phrase == f"REJECT {preview.request.request_id}"


@pytest.mark.parametrize("step_id", ["S1", "S2"])
def test_step_scope_previews_only_its_step(environment, step_id):
    preview = reviewed_request(environment, step_id=step_id)
    assert preview.request.scope == "step"
    assert preview.request.step_id == step_id
    assert len(preview.steps) == 1
    assert preview.steps[0][0] == step_id


@pytest.mark.parametrize("step_id", ["", "S0", "S3", "s1", "S1 ", 1, True])
def test_unknown_step_is_rejected(environment, step_id):
    _, proposal, service, _, _ = environment
    with pytest.raises(ValueError, match="Unknown step"):
        service.create_request(proposal.proposal_id, step_id=step_id)
    assert service.list_requests() == ()


def test_unknown_proposal_cannot_create_request(environment):
    _, _, service, _, _ = environment
    with pytest.raises(ProposalNotFoundError):
        service.create_request("not-present")


def test_unreviewed_request_cannot_be_approved(environment):
    _, proposal, service, _, _ = environment
    request = service.create_request(proposal.proposal_id)
    with pytest.raises(ApprovalStateError, match="Review"):
        service.approve(request.request_id, confirmation=f"APPROVE {request.request_id}", reviewed_fingerprint=request.fingerprint)
    assert service.get_decision(request.request_id) is None


def test_unreviewed_request_cannot_be_rejected(environment):
    _, proposal, service, _, _ = environment
    request = service.create_request(proposal.proposal_id)
    with pytest.raises(ApprovalStateError, match="Review"):
        service.reject(request.request_id, confirmation=f"REJECT {request.request_id}")


def test_review_does_not_decide_approval(environment):
    preview = reviewed_request(environment)
    _, _, service, _, _ = environment
    assert service.get_status(preview.request.request_id) == "pending"
    assert service.get_decision(preview.request.request_id) is None


# ============================================================
# Explicit approval decisions
# ============================================================

def test_explicit_approval_records_a_nonexecuting_decision(environment):
    preview = reviewed_request(environment)
    _, proposal, service, clock, _ = environment
    decision = service.approve(
        preview.request.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=preview.request.fingerprint,
    )
    assert decision.status == "approved"
    assert decision.proposal_id == proposal.proposal_id
    assert decision.fingerprint == preview.request.fingerprint
    assert decision.decided_at == clock.current
    assert service.get_status(preview.request.request_id) == "approved"
    assert service.get_decision(preview.request.request_id) == decision
    # The Orchestrator's preview is STILL non-executable; no adapter exists.
    review = environment[0].review(proposal.proposal_id)
    assert proposal.status == "proposed"
    assert all(not step.can_execute for step in review.steps)


def test_wrong_confirmation_keeps_request_pending(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    with pytest.raises(ApprovalConfirmationError, match="confirmation"):
        service.approve(preview.request.request_id, confirmation="yes", reviewed_fingerprint=preview.request.fingerprint)
    assert service.get_status(preview.request.request_id) == "pending"


@pytest.mark.parametrize("fingerprint", ["", "0" * 64, 42, None, True])
def test_wrong_fingerprint_keeps_request_pending(environment, fingerprint):
    preview = reviewed_request(environment)
    service = environment[2]
    with pytest.raises(ApprovalConfirmationError, match="fingerprint"):
        service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=fingerprint)
    assert service.get_decision(preview.request.request_id) is None


@pytest.mark.parametrize("confirmation", ["APPROVE", "APPROVE wrong-id", "approve test", None, 1, True])
def test_wrong_approval_phrases_are_rejected(environment, confirmation):
    preview = reviewed_request(environment)
    service = environment[2]
    with pytest.raises(ApprovalConfirmationError):
        service.approve(preview.request.request_id, confirmation=confirmation, reviewed_fingerprint=preview.request.fingerprint)


def test_approval_decision_is_immutable(environment):
    preview = reviewed_request(environment)
    decision = environment[2].approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    with pytest.raises(FrozenInstanceError):
        decision.status = "proposed"


def test_approved_request_cannot_be_approved_twice(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    with pytest.raises(ApprovalStateError, match="approved"):
        service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)


def test_approval_does_not_call_planner_twice(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    environment[4].create_plan.assert_called_once()


def test_approval_of_step_does_not_mark_prerequisites_complete(environment):
    preview = reviewed_request(environment, step_id="S2")
    service = environment[2]
    decision = service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    assert decision.step_id == "S2"
    assert environment[0].review(environment[1].proposal_id).steps[1].can_execute is False


# ============================================================
# Explicit rejection decisions
# ============================================================

def test_explicit_rejection_records_a_decision(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    decision = service.reject(preview.request.request_id, confirmation=preview.reject_phrase)
    assert decision.status == "rejected"
    assert service.get_status(preview.request.request_id) == "rejected"
    assert service.get_decision(preview.request.request_id) == decision


def test_wrong_rejection_phrase_does_not_reject(environment):
    preview = reviewed_request(environment)
    with pytest.raises(ApprovalConfirmationError):
        environment[2].reject(preview.request.request_id, confirmation="REJECT unknown")
    assert environment[2].get_status(preview.request.request_id) == "pending"


def test_rejected_request_cannot_be_approved(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    service.reject(preview.request.request_id, confirmation=preview.reject_phrase)
    with pytest.raises(ApprovalStateError):
        service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)


def test_rejected_scope_can_be_re_reviewed(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    service.reject(preview.request.request_id, confirmation=preview.reject_phrase)
    new_request = service.create_request(preview.request.proposal_id)
    assert new_request.request_id != preview.request.request_id
    assert service.get_status(new_request.request_id) == "pending"
    assert service.get_status(preview.request.request_id) == "rejected"


# ============================================================
# Invalidated, expired, or duplicate requests
# ============================================================

@pytest.mark.parametrize("decided", [False, True])
def test_discarded_proposal_invalidates_request(environment, decided):
    preview = reviewed_request(environment)
    orchestrator, proposal, service, _, _ = environment
    if decided:
        service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    orchestrator.discard_proposal(proposal.proposal_id)
    assert service.get_status(preview.request.request_id) == "stale"
    if not decided:
        with pytest.raises(ApprovalStateError, match="stale"):
            service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    else:
        # Historical decisions remain readable but do not stay current.
        assert service.get_decision(preview.request.request_id).status == "approved"


def test_changed_goal_invalidates_fingerprint(environment):
    preview = reviewed_request(environment)
    proposal = environment[1]
    # Deliberately simulate an illicit mutation to verify the hash guard.
    object.__setattr__(proposal.plan, "goal", "CHANGED GOAL")
    assert environment[2].get_status(preview.request.request_id) == "stale"


def test_changed_step_invalidates_fingerprint(environment):
    preview = reviewed_request(environment)
    step = environment[1].plan.steps[0]
    object.__setattr__(step, "description", "CHANGED STEP")
    assert environment[2].get_status(preview.request.request_id) == "stale"


def test_changed_project_label_invalidates_fingerprint(environment):
    preview = reviewed_request(environment)
    object.__setattr__(environment[1], "project_name", "Other Project")
    assert environment[2].get_status(preview.request.request_id) == "stale"


def test_expired_pending_request_cannot_be_approved(environment):
    preview = reviewed_request(environment)
    service, clock = environment[2:4]
    clock.advance(31)
    with pytest.raises(ApprovalStateError, match="expired"):
        service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)


def test_expired_pending_request_cannot_be_reviewed(environment):
    _, proposal, service, clock, _ = environment
    request = service.create_request(proposal.proposal_id)
    clock.advance(31)
    with pytest.raises(ApprovalStateError, match="pending"):
        service.review(request.request_id)


def test_approval_eventually_expires(environment):
    preview = reviewed_request(environment)
    service, clock = environment[2:4]
    service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    clock.advance(31)
    assert service.get_status(preview.request.request_id) == "expired"
    assert service.get_decision(preview.request.request_id).status == "approved"


def test_pending_duplicate_scope_is_blocked(environment):
    _, proposal, service, _, _ = environment
    service.create_request(proposal.proposal_id, step_id="S1")
    with pytest.raises(ApprovalStateError, match="active request"):
        service.create_request(proposal.proposal_id, step_id="S1")


def test_approved_duplicate_scope_is_blocked(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    service.approve(preview.request.request_id, confirmation=preview.approve_phrase, reviewed_fingerprint=preview.request.fingerprint)
    with pytest.raises(ApprovalStateError, match="active request"):
        service.create_request(preview.request.proposal_id)


def test_different_scopes_can_be_reviewed_independently(environment):
    _, proposal, service, _, _ = environment
    plan = service.create_request(proposal.proposal_id)
    s1 = service.create_request(proposal.proposal_id, step_id="S1")
    s2 = service.create_request(proposal.proposal_id, step_id="S2")
    assert len({plan.request_id, s1.request_id, s2.request_id}) == 3


def test_unknown_request_ids_are_rejected(environment):
    service = environment[2]
    for invalid in ["not-found", None, 10]:
        with pytest.raises(ApprovalRequestNotFoundError):
            service.get_status(invalid)
        with pytest.raises(ApprovalRequestNotFoundError):
            service.get_decision(invalid)
        with pytest.raises(ApprovalRequestNotFoundError):
            service.review(invalid)


def test_request_limit_blocks_without_discarding_requests(environment):
    orchestrator, proposal, _, clock, _ = environment
    service = ApprovalService(orchestrator, max_requests=1, clock=clock)
    first = service.create_request(proposal.proposal_id)
    with pytest.raises(ApprovalStateError, match="limit"):
        service.create_request(proposal.proposal_id, step_id="S1")
    assert service.list_requests() == (first,)


def test_expired_scope_can_be_requested_again(environment):
    _, proposal, service, clock, _ = environment
    old = service.create_request(proposal.proposal_id)
    clock.advance(31)
    new = service.create_request(proposal.proposal_id)
    assert old.request_id != new.request_id
    assert service.get_status(new.request_id) == "pending"


# ============================================================
# Input validation and canonical fingerprints
# ============================================================

@pytest.mark.parametrize("kwargs", [
    {"ttl_minutes": 0}, {"ttl_minutes": 1441},
    {"ttl_minutes": True}, {"ttl_minutes": 1.5},
    {"max_requests": 0}, {"max_requests": False},
])
def test_invalid_configuration_is_rejected(environment, kwargs):
    with pytest.raises(ValueError):
        ApprovalService(environment[0], **kwargs)


def test_missing_orchestrator_method_is_rejected():
    with pytest.raises(TypeError, match="get_proposal"):
        ApprovalService(object())


def test_invalid_clock_argument_is_rejected(environment):
    with pytest.raises(TypeError, match="clock"):
        ApprovalService(environment[0], clock=100)


def test_naive_clock_result_is_rejected(environment):
    service = ApprovalService(environment[0], clock=lambda: datetime(2026, 10, 26))
    with pytest.raises(ApprovalError, match="aware datetime"):
        service.create_request(environment[1].proposal_id)


def test_non_datetime_clock_result_is_rejected(environment):
    service = ApprovalService(environment[0], clock=lambda: "not a date")
    with pytest.raises(ApprovalError, match="aware datetime"):
        service.create_request(environment[1].proposal_id)


def test_fingerprint_is_stable_for_same_proposal(environment):
    proposal = environment[1]
    one = proposal_fingerprint(proposal)
    two = proposal_fingerprint(proposal)
    assert one == two
    assert len(one) == 64


def test_fingerprint_rejects_unauthorized_dict():
    with pytest.raises(TypeError):
        proposal_fingerprint({"status": "approved"})


def test_fingerprint_changes_when_step_dependency_changes(environment):
    proposal = environment[1]
    original = proposal_fingerprint(proposal)
    object.__setattr__(proposal.plan.steps[1], "depends_on", ())
    assert proposal_fingerprint(proposal) != original


def test_no_extra_ollama_calls_during_review_rejection_and_status(environment):
    preview = reviewed_request(environment)
    service = environment[2]
    service.get_status(preview.request.request_id)
    service.reject(preview.request.request_id, confirmation=preview.reject_phrase)
    service.get_decision(preview.request.request_id)
    environment[4].create_plan.assert_called_once()
