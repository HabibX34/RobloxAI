# -----------------============================-----------------
# File: test_orchestrator.py
# Description: Tests the preview-only Orchestrator v0.1, including
#              safety boundaries, plan validation, dependency review,
#              session tracking, and failure handling.
# -----------------============================-----------------

from dataclasses import FrozenInstanceError, replace
# Checks that proposal and review records cannot be reassigned,
# and creates malformed test records without modifying originals.

from datetime import timezone
# Checks that all proposal timestamps have an explicit UTC timezone.

from unittest.mock import Mock
# Records calls so tests prove review never regenerates or executes.

import pytest
# Supplies parametrization and expected-exception helpers.

from app.assistant.orchestrator import (
    OrchestrationError,
    Orchestrator,
    PlanProposal,
    PlanReview,
    ProposalNotFoundError,
    StepReview,
)
# Imports the public orchestration API under test.

from app.assistant.planner import DevelopmentPlan, PlanStep, PlannerValidationError
# Uses the exact data shapes already validated by the existing Planner.


# ============================================================
# Test helpers: realistic, immutable development proposals
# ============================================================

def make_plan() -> DevelopmentPlan:
    """Return an example plan with a two-step dependency chain."""

    # These are the same field names as the production Planner's output.
    # The example is synthetic; it makes no claims about real Studio files.
    return DevelopmentPlan(
        schema_version=1,
        goal="Design a modular checkpoint system",
        assumptions=("Existing checkpoint scripts have not been inspected",),
        open_questions=("Should checkpoints be per-player?",),
        steps=(
            PlanStep(
                id="S1",
                title="Inspect hierarchy",
                description="Find existing scripts without modifying anything",
                kind="inspect",
                depends_on=(),
            ),
            PlanStep(
                id="S2",
                title="Design checkpoint module",
                description="Draft a modular design for user review",
                kind="design",
                depends_on=("S1",),
            ),
        ),
    )


def make_orchestrator(*, max_proposals: int = 25):
    """Build a predictable planner double and production Orchestrator."""

    planner = Mock()
    planner.create_plan.return_value = make_plan()
    return Orchestrator(planner, max_proposals=max_proposals), planner


# ============================================================
# Proposal generation and forwarding
# ============================================================

def test_propose_calls_planner_only_once():
    """Each request must result in a single delegated planner call."""
    orchestrator, planner = make_orchestrator()
    orchestrator.propose("Build checkpoints")
    planner.create_plan.assert_called_once()


def test_request_and_context_forwarded_without_modification():
    """Selected project and history remain reference-only arguments."""
    orchestrator, planner = make_orchestrator()
    history = [{"role": "user", "content": "Prefer modular systems"}]
    original = [dict(item) for item in history]

    orchestrator.propose(
        "Build checkpoints",
        project_name="Neon Arena",
        project_context="Unverified Studio hierarchy",
        project_memory="Neon aesthetic confirmed",
        history=history,
    )

    # Verify precise forwarding, not a derived or edited history.
    planner.create_plan.assert_called_once_with(
        "Build checkpoints",
        project_name="Neon Arena",
        project_context="Unverified Studio hierarchy",
        project_memory="Neon aesthetic confirmed",
        history=history,
    )
    assert history == original


def test_proposal_keeps_project_and_goal():
    """Returned plan is explicitly associated with the selected project."""
    orchestrator, _ = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints", project_name="Neon Arena")
    assert proposal.project_name == "Neon Arena"
    assert proposal.plan.goal == "Design a modular checkpoint system"


def test_status_is_always_proposed():
    """Creating and reviewing a plan must never approve it."""
    orchestrator, _ = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints")
    assert proposal.status == "proposed"
    assert proposal.plan.status == "proposed"
    assert orchestrator.review(proposal.proposal_id).proposal.status == "proposed"


def test_proposal_id_is_unique():
    """Creating the same plan twice gives it two independent records."""
    orchestrator, _ = make_orchestrator()
    one = orchestrator.propose("A")
    two = orchestrator.propose("A")
    assert one.proposal_id != two.proposal_id


def test_created_at_uses_utc():
    """Proposal timestamps must be timezone-aware UTC values."""
    orchestrator, _ = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints")
    assert proposal.created_at.tzinfo is timezone.utc


def test_different_projects_remain_separate():
    """Proposals for different projects retain distinct project labels."""
    orchestrator, _ = make_orchestrator()
    alpha = orchestrator.propose("Checkpoints", project_name="Alpha")
    beta = orchestrator.propose("Checkpoints", project_name="Beta")
    assert orchestrator.get_proposal(alpha.proposal_id).project_name == "Alpha"
    assert orchestrator.get_proposal(beta.proposal_id).project_name == "Beta"


# ============================================================
# Review-only safety guarantees
# ============================================================

def test_review_has_correct_public_type():
    """Review returns the proposal together with immutable step previews."""
    orchestrator, _ = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints")
    review = orchestrator.review(proposal.proposal_id)
    assert isinstance(proposal, PlanProposal)
    assert isinstance(review, PlanReview)
    assert len(review.steps) == 2
    assert isinstance(review.steps[0], StepReview)


def test_every_step_is_blocked_from_execution():
    """Even inspect steps require explicit approval and a real executor."""
    orchestrator, _ = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints")
    review = orchestrator.review(proposal.proposal_id)
    assert all(step.can_execute is False for step in review.steps)
    assert all("explicit user approval" in step.blockers[0] for step in review.steps)
    assert all("No trusted tool executor" in step.blockers[1] for step in review.steps)


def test_dependencies_are_reported_as_unverified():
    """The second step must not appear runnable before S1 completion."""
    orchestrator, _ = make_orchestrator()
    review = orchestrator.review(orchestrator.propose("Build checkpoints").proposal_id)
    assert review.steps[0].depends_on == ()
    assert review.steps[1].depends_on == ("S1",)
    assert "Prerequisites not verified: S1" in review.steps[1].blockers


def test_open_questions_are_preserved_for_review():
    """The orchestrator does not silently resolve model questions."""
    orchestrator, _ = make_orchestrator()
    review = orchestrator.review(orchestrator.propose("Build checkpoints").proposal_id)
    assert review.open_questions == ("Should checkpoints be per-player?",)
    assert review.requires_approval is True


def test_review_does_not_call_planner_again():
    """Review is deterministic and does not use any generation tokens."""
    orchestrator, planner = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints")
    orchestrator.review(proposal.proposal_id)
    orchestrator.review(proposal.proposal_id)
    planner.create_plan.assert_called_once()


def test_no_execution_or_approval_methods_exist():
    """This release must not accidentally advertise unsafe operations."""
    orchestrator, _ = make_orchestrator()
    assert not hasattr(orchestrator, "approve")
    assert not hasattr(orchestrator, "execute")
    assert not hasattr(orchestrator, "dispatch_tool")


def test_review_is_immutable():
    """Callers cannot grant execution by assigning to review fields."""
    orchestrator, _ = make_orchestrator()
    review = orchestrator.review(orchestrator.propose("Build checkpoints").proposal_id)
    with pytest.raises(FrozenInstanceError):
        review.steps[0].blockers = ()
    with pytest.raises(FrozenInstanceError):
        review.proposal.project_name = "Different"


# ============================================================
# Local session lifecycle
# ============================================================

def test_list_proposals_preserves_insertion_order():
    """Oldest proposals are returned first, independent of their IDs."""
    orchestrator, _ = make_orchestrator()
    first = orchestrator.propose("First")
    second = orchestrator.propose("Second")
    assert orchestrator.list_proposals() == (first, second)


def test_get_returns_same_proposal():
    """Lookup returns the validated proposal stored at creation time."""
    orchestrator, _ = make_orchestrator()
    proposal = orchestrator.propose("Build checkpoints")
    assert orchestrator.get_proposal(proposal.proposal_id) is proposal


def test_discard_removes_only_target_proposal():
    """Discard cannot delete unrelated proposals or chat messages."""
    orchestrator, _ = make_orchestrator()
    first = orchestrator.propose("First")
    second = orchestrator.propose("Second")
    orchestrator.discard_proposal(first.proposal_id)
    assert orchestrator.list_proposals() == (second,)
    with pytest.raises(ProposalNotFoundError):
        orchestrator.get_proposal(first.proposal_id)


def test_discard_frees_proposal_capacity():
    """A removed proposal makes space for a replacement proposal."""
    orchestrator, _ = make_orchestrator(max_proposals=1)
    first = orchestrator.propose("First")
    orchestrator.discard_proposal(first.proposal_id)
    second = orchestrator.propose("Second")
    assert len(orchestrator.list_proposals()) == 1
    assert second.proposal_id != first.proposal_id


@pytest.mark.parametrize("invalid_id", ["missing", "", None, 123])
def test_unknown_ids_are_rejected(invalid_id):
    """Unrecognized IDs cannot trigger changes or create new proposals."""
    orchestrator, _ = make_orchestrator()
    with pytest.raises(ProposalNotFoundError, match="Unknown proposal"):
        orchestrator.get_proposal(invalid_id)
    with pytest.raises(ProposalNotFoundError):
        orchestrator.review(invalid_id)
    with pytest.raises(ProposalNotFoundError):
        orchestrator.discard_proposal(invalid_id)
    assert orchestrator.list_proposals() == ()


@pytest.mark.parametrize("bad_limit", [0, -5, True, False, 1.5, "3", None])
def test_rejects_invalid_proposal_limits(bad_limit):
    """Only real positive integers are accepted as session capacity."""
    planner = Mock()
    with pytest.raises(ValueError, match="max_proposals must be a positive integer"):
        Orchestrator(planner, max_proposals=bad_limit)


def test_proposal_limit_checked_before_generation():
    """A full session must not spend model tokens on rejected requests."""
    orchestrator, planner = make_orchestrator(max_proposals=1)
    orchestrator.propose("First")
    with pytest.raises(OrchestrationError, match="Proposal limit reached"):
        orchestrator.propose("Second")
    planner.create_plan.assert_called_once()
    assert len(orchestrator.list_proposals()) == 1


# ============================================================
# Bad model output and failed provider calls
# ============================================================

def test_planner_error_propagates_without_saving():
    """Malformed model JSON cannot create a stored proposal."""
    orchestrator, planner = make_orchestrator()
    planner.create_plan.side_effect = PlannerValidationError("Invalid JSON")
    with pytest.raises(PlannerValidationError, match="Invalid JSON"):
        orchestrator.propose("Build checkpoints")
    assert orchestrator.list_proposals() == ()


def test_provider_error_propagates_without_saving():
    """Token-length/provider errors retain their original message."""
    orchestrator, planner = make_orchestrator()
    planner.create_plan.side_effect = RuntimeError("response reached token limit")
    with pytest.raises(RuntimeError, match="token limit"):
        orchestrator.propose("Build checkpoints")
    assert orchestrator.list_proposals() == ()


def test_rejects_non_plan_from_custom_planner():
    """A substituted planner cannot inject arbitrary data as a plan."""
    orchestrator, planner = make_orchestrator()
    planner.create_plan.return_value = {"status": "approved", "steps": []}
    with pytest.raises(OrchestrationError, match="DevelopmentPlan"):
        orchestrator.propose("Build checkpoints")
    assert orchestrator.list_proposals() == ()


@pytest.mark.parametrize("invalid_version", [0, 2, True, "1"])
def test_rejects_unsupported_schema_version(invalid_version):
    """Accept only integer schema_version 1 from delegated planners."""
    orchestrator, planner = make_orchestrator()
    planner.create_plan.return_value = replace(make_plan(), schema_version=invalid_version)
    with pytest.raises(OrchestrationError, match="schema_version=1"):
        orchestrator.propose("Build checkpoints")
    assert orchestrator.list_proposals() == ()


def test_rejects_empty_goal():
    """A malformed delegated plan without a goal must be rejected."""
    orchestrator, planner = make_orchestrator()
    planner.create_plan.return_value = replace(make_plan(), goal=" ")
    with pytest.raises(OrchestrationError, match="no valid goal"):
        orchestrator.propose("Build checkpoints")


def test_rejects_empty_steps():
    """Every executable workflow proposal needs at least one step."""
    orchestrator, planner = make_orchestrator()
    planner.create_plan.return_value = replace(make_plan(), steps=())
    with pytest.raises(OrchestrationError, match="include steps"):
        orchestrator.propose("Build checkpoints")


def test_rejects_broken_step_order():
    """A substituted planner cannot return missing/out-of-order IDs."""
    orchestrator, planner = make_orchestrator()
    plan = make_plan()
    planner.create_plan.return_value = replace(plan, steps=tuple(reversed(plan.steps)))
    with pytest.raises(OrchestrationError, match="invalid step IDs"):
        orchestrator.propose("Build checkpoints")


def test_rejects_unknown_step_kind():
    """No executable or invented kinds can enter a proposal preview."""
    orchestrator, planner = make_orchestrator()
    plan = make_plan()
    planner.create_plan.return_value = replace(
        plan, steps=(replace(plan.steps[0], kind="delete_everything"), plan.steps[1])
    )
    with pytest.raises(OrchestrationError, match="Invalid step kind"):
        orchestrator.propose("Build checkpoints")


def test_rejects_future_dependency():
    """A step cannot claim an unresolved future step has completed."""
    orchestrator, planner = make_orchestrator()
    plan = make_plan()
    planner.create_plan.return_value = replace(
        plan, steps=(replace(plan.steps[0], depends_on=("S2",)), plan.steps[1])
    )
    with pytest.raises(OrchestrationError, match="invalid prerequisite"):
        orchestrator.propose("Build checkpoints")


def test_rejects_duplicate_dependency():
    """Duplicate dependencies are rejected as malformed plan data."""
    orchestrator, planner = make_orchestrator()
    plan = make_plan()
    planner.create_plan.return_value = replace(
        plan, steps=(plan.steps[0], replace(plan.steps[1], depends_on=("S1", "S1")))
    )
    with pytest.raises(OrchestrationError, match="duplicates"):
        orchestrator.propose("Build checkpoints")


def test_rejects_non_string_dependency():
    """Malformed dependency contents cannot crash with TypeError."""
    orchestrator, planner = make_orchestrator()
    plan = make_plan()
    planner.create_plan.return_value = replace(
        plan, steps=(plan.steps[0], replace(plan.steps[1], depends_on=(["S1"],)))
    )
    with pytest.raises(OrchestrationError, match="must be step IDs"):
        orchestrator.propose("Build checkpoints")


def test_failed_second_proposal_preserves_first():
    """Provider failures cannot destroy previously stored proposals."""
    orchestrator, planner = make_orchestrator()
    first = orchestrator.propose("Working proposal")
    planner.create_plan.side_effect = RuntimeError("Ollama unavailable")
    with pytest.raises(RuntimeError, match="Ollama unavailable"):
        orchestrator.propose("Broken proposal")
    assert orchestrator.list_proposals() == (first,)
