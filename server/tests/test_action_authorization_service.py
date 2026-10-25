# -----------------============================-----------------
# File: test_action_authorization_service.py
# Description: Verifies strict, per-action human authorization state,
#              fingerprint binding, expiration, replay resistance,
#              and fail-closed behavior WITHOUT running Studio tools.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Allows modern type annotations and forward references.

import json
# Builds strict JSON action descriptions for the real ActionService.

from dataclasses import FrozenInstanceError, replace
# Tests immutability and deliberately changed snapshots.

from datetime import datetime, timedelta, timezone
# Supplies a deterministic clock for expiry tests.

from types import SimpleNamespace
# Used only when checking an invalid constructor dependency.

from unittest.mock import Mock
# Substitutes a planner without invoking Ollama.

import pytest
# Supplies parametrized cases, fixtures, and exception assertions.

from app.assistant.orchestrator import Orchestrator
# Stores proposed development plans and calculates plan-review statuses.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Provides the exact frozen objects used by the production Planner.

from app.services.action_service import ActionService
# Validates action JSON and stores proposed, nonexecuting action batches.

from app.services.approval_service import ApprovalService
# Supplies independent human plan/step reviews.

from app.services.action_authorization_service import (
    ActionAuthorizationConfirmationError,
    ActionAuthorizationError,
    ActionAuthorizationNotFoundError,
    ActionAuthorizationService,
    ActionAuthorizationStateError,
)
# Imports the exact per-action decision boundary under test.


# ============================================================
# Real registries with a fake LLM planner; no network or filesystem
# ============================================================

@pytest.fixture
def pipeline():
    """Provide one real proposal and two real action batches."""

    # Control the clock; tests can move its value without sleeping.
    now = [datetime(2026, 10, 26, 8, 0, tzinfo=timezone.utc)]

    # Planner is only called when the Orchestrator creates a proposal.
    # This test must never query a local model or a running Studio instance.
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(
        schema_version=1,
        goal="Inspect then implement a checkpoint system",
        assumptions=("Existing scripts are unverified",),
        open_questions=("Which save data is required?",),
        steps=(
            PlanStep("S1", "Inspect project", "Inspect scripts", "inspect", ()),
            PlanStep("S2", "Implement module", "Draft code", "implement", ("S1",)),
        ),
    )

    orchestrator = Orchestrator(planner)
    approvals = ApprovalService(orchestrator, clock=lambda: now[0])
    orchestrator.attach_approval_service(approvals)
    proposal = orchestrator.propose("Plan checkpoints", project_name="Neon Arena")
    actions = ActionService(orchestrator)

    # Batch 1 has TWO independently reviewable read-only actions.
    read_batch = actions.propose_actions(json.dumps({
        "schema_version": 1,
        "proposal_id": proposal.proposal_id,
        "step_id": "S1",
        "actions": [
            {"id": "A1", "kind": "studio.inspect_hierarchy", "target": ["ServerScriptService"], "parameters": {"max_depth": 2}},
            {"id": "A2", "kind": "studio.read_script", "target": ["ServerScriptService", "Checkpoint"], "parameters": {}},
        ],
    }), proposal_id=proposal.proposal_id, step_id="S1")

    # Batch 2 holds proposed Luau source and an expected pre-change hash.
    source = "local Checkpoint = {}\nreturn Checkpoint\n"
    write_batch = actions.propose_actions(json.dumps({
        "schema_version": 1,
        "proposal_id": proposal.proposal_id,
        "step_id": "S2",
        "actions": [{
            "id": "A1",
            "kind": "studio.replace_script_source",
            "target": ["ServerScriptService", "Checkpoint"],
            "parameters": {"source": source, "expected_sha256": "0" * 64},
        }],
    }), proposal_id=proposal.proposal_id, step_id="S2")

    registry = ActionAuthorizationService(
        actions, orchestrator, ttl_minutes=20, clock=lambda: now[0],
    )
    return SimpleNamespace(
        now=now, planner=planner, orchestrator=orchestrator,
        approvals=approvals, proposal=proposal, actions=actions,
        registry=registry, read_batch=read_batch, write_batch=write_batch,
        source=source,
    )


def approve_plan(pipeline, *, step_id=None):
    """Explicitly approve an existing scope through the real UI boundary."""

    # Preview the exact plan before copying its unique confirmation string.
    p = pipeline
    req = p.orchestrator.request_review(p.proposal.proposal_id, step_id=step_id)
    preview = p.orchestrator.preview_review(p.proposal.proposal_id, req.request_id)
    p.orchestrator.approve_review(
        p.proposal.proposal_id,
        req.request_id,
        confirmation=preview.approve_phrase,
        reviewed_fingerprint=preview.request.fingerprint,
    )
    return req


def authorize_one(pipeline, *, batch=None, action_id="A1"):
    """Review and authorize exactly one selected action."""

    p = pipeline
    batch = batch or p.read_batch
    req = p.registry.request_action(batch.batch_id, action_id)
    preview = p.registry.preview(req.request_id)
    decision = p.registry.authorize(
        req.request_id,
        confirmation=preview.authorize_phrase,
        reviewed_action_fingerprint=preview.request.action_fingerprint,
        reviewed_plan_fingerprint=preview.request.plan_fingerprint,
    )
    return req, preview, decision


# ============================================================
# Test: authorization requires an explicit, valid plan review first
# ============================================================

def test_unapproved_plan_cannot_request_action(pipeline):
    with pytest.raises(ActionAuthorizationStateError, match="currently approved"):
        pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert pipeline.registry.list_requests() == ()


def test_unapproved_step_cannot_request_action_even_after_other_step_approved(pipeline):
    approve_plan(pipeline, step_id="S1")
    with pytest.raises(ActionAuthorizationStateError):
        pipeline.registry.request_action(pipeline.write_batch.batch_id, "A1")


def test_step_specific_approval_allows_its_own_action(pipeline):
    approve_plan(pipeline, step_id="S1")
    request = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert request.step_id == "S1"
    assert request.action_id == "A1"


def test_plan_review_allows_request_but_does_not_authorize(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert pipeline.registry.get_status(req.request_id) == "pending"
    assert pipeline.registry.get_decision(req.request_id) is None
    assert pipeline.registry.action_status(pipeline.read_batch.batch_id, "A1") == "pending"


def test_rejected_step_prevents_request_even_with_plan_approval(pipeline):
    approve_plan(pipeline)
    p = pipeline
    req = p.orchestrator.request_review(p.proposal.proposal_id, step_id="S1")
    preview = p.orchestrator.preview_review(p.proposal.proposal_id, req.request_id)
    p.orchestrator.reject_review(p.proposal.proposal_id, req.request_id, confirmation=preview.reject_phrase)
    with pytest.raises(ActionAuthorizationStateError):
        p.registry.request_action(p.read_batch.batch_id, "A1")


# ============================================================
# Test: review records remain independent, exact, and nonexecuting
# ============================================================

def test_authorize_one_action_only(pipeline):
    approve_plan(pipeline)
    req, preview, decision = authorize_one(pipeline)
    assert decision.status == "authorized"
    assert pipeline.registry.get_status(req.request_id) == "authorized"
    assert pipeline.registry.action_status(pipeline.read_batch.batch_id, "A1") == "authorized"
    assert pipeline.registry.action_status(pipeline.read_batch.batch_id, "A2") == "not_requested"
    assert decision.can_execute is False
    assert preview.can_execute is False
    assert pipeline.actions.review_batch(pipeline.read_batch.batch_id).can_execute is False


def test_complete_target_and_code_appear_in_preview(pipeline):
    approve_plan(pipeline)
    request = pipeline.registry.request_action(pipeline.write_batch.batch_id, "A1")
    preview = pipeline.registry.preview(request.request_id)
    assert preview.goal == pipeline.proposal.plan.goal
    assert preview.step_title == "Implement module"
    assert preview.kind == "studio.replace_script_source"
    assert preview.source == pipeline.source
    assert preview.expected_sha256 == "0" * 64
    assert preview.target == ("ServerScriptService", "Checkpoint")
    assert "live Studio" in preview.warnings[0]
    assert preview.can_execute is False


def test_read_preview_has_no_invented_source_or_expected_hash(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A2")
    preview = pipeline.registry.preview(req.request_id)
    assert preview.source is None
    assert preview.expected_sha256 is None
    assert preview.max_depth is None
    assert preview.kind == "studio.read_script"


def test_inspection_preview_includes_depth(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert pipeline.registry.preview(req.request_id).max_depth == 2


def test_fingerprints_and_exact_scope_bound_to_request(pipeline):
    approve_plan(pipeline)
    req, preview, dec = authorize_one(pipeline)
    assert req.batch_id == pipeline.read_batch.batch_id
    assert req.proposal_id == pipeline.proposal.proposal_id
    assert req.project_name == "Neon Arena"
    assert req.plan_fingerprint == pipeline.read_batch.plan_fingerprint
    assert req.action_fingerprint == pipeline.read_batch.action_fingerprint
    assert dec.plan_fingerprint == req.plan_fingerprint
    assert dec.action_fingerprint == req.action_fingerprint
    assert dec.action_id == "A1"
    assert preview.request is req


def test_review_does_not_call_planner_again(pipeline):
    approve_plan(pipeline)
    authorize_one(pipeline)
    assert pipeline.planner.create_plan.call_count == 1


def test_approval_does_not_grant_executor_methods(pipeline):
    approve_plan(pipeline)
    authorize_one(pipeline)
    for name in ("execute", "dispatch", "apply_changes", "run_studio_action", "grant_token", "consume_grant"):
        assert not hasattr(pipeline.registry, name)
    assert pipeline.actions.review_batch(pipeline.read_batch.batch_id).can_execute is False


# ============================================================
# Test: exact confirmation and non-replay
# ============================================================

@pytest.mark.parametrize("bad_phrase", ["", "yes", "APPROVE", "AUTHORIZE", "authorize wrong", "AUTHORIZE 123", None, True, 12])
def test_wrong_authorization_phrase_is_rejected(pipeline, bad_phrase):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    preview = pipeline.registry.preview(req.request_id)
    with pytest.raises(ActionAuthorizationConfirmationError, match="Exact human"):
        pipeline.registry.authorize(
            req.request_id,
            confirmation=bad_phrase,
            reviewed_action_fingerprint=preview.request.action_fingerprint,
            reviewed_plan_fingerprint=preview.request.plan_fingerprint,
        )
    assert pipeline.registry.get_status(req.request_id) == "pending"


@pytest.mark.parametrize("wrong_hash", ["", "0" * 64, None, True, 123, "a" * 64])
def test_action_hash_must_match_exact_batch(pipeline, wrong_hash):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    preview = pipeline.registry.preview(req.request_id)
    with pytest.raises(ActionAuthorizationConfirmationError, match="fingerprint"):
        pipeline.registry.authorize(
            req.request_id,
            confirmation=preview.authorize_phrase,
            reviewed_action_fingerprint=wrong_hash,
            reviewed_plan_fingerprint=preview.request.plan_fingerprint,
        )
    assert pipeline.registry.get_decision(req.request_id) is None


@pytest.mark.parametrize("wrong_hash", ["", "0" * 64, None, True, 123])
def test_plan_hash_must_match_exact_parent(pipeline, wrong_hash):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    preview = pipeline.registry.preview(req.request_id)
    with pytest.raises(ActionAuthorizationConfirmationError, match="fingerprint"):
        pipeline.registry.authorize(
            req.request_id,
            confirmation=preview.authorize_phrase,
            reviewed_action_fingerprint=preview.request.action_fingerprint,
            reviewed_plan_fingerprint=wrong_hash,
        )
    assert pipeline.registry.get_status(req.request_id) == "pending"


def test_must_preview_before_authorizing(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    with pytest.raises(ActionAuthorizationStateError, match="Review the exact action"):
        pipeline.registry.authorize(
            req.request_id, confirmation=f"AUTHORIZE {req.request_id}",
            reviewed_action_fingerprint=req.action_fingerprint,
            reviewed_plan_fingerprint=req.plan_fingerprint,
        )


def test_get_request_does_not_mark_reviewed(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert pipeline.registry.get_request(req.request_id) == req
    assert pipeline.registry.list_requests() == (req,)
    with pytest.raises(ActionAuthorizationStateError, match="Review"):
        pipeline.registry.deny(req.request_id, confirmation=f"DENY {req.request_id}")


def test_cannot_authorize_twice(pipeline):
    approve_plan(pipeline)
    req, preview, _ = authorize_one(pipeline)
    with pytest.raises(ActionAuthorizationStateError, match="authorized"):
        pipeline.registry.authorize(
            req.request_id, confirmation=preview.authorize_phrase,
            reviewed_action_fingerprint=req.action_fingerprint,
            reviewed_plan_fingerprint=req.plan_fingerprint,
        )


def test_authorized_request_cannot_be_replaced_while_active(pipeline):
    approve_plan(pipeline)
    authorize_one(pipeline)
    with pytest.raises(ActionAuthorizationStateError, match="active request"):
        pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")


def test_pending_request_cannot_be_duplicated(pipeline):
    approve_plan(pipeline)
    pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    with pytest.raises(ActionAuthorizationStateError):
        pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")


def test_distinct_action_can_request_separately(pipeline):
    approve_plan(pipeline)
    first = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    second = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A2")
    assert first.request_id != second.request_id
    assert first.action_id == "A1"
    assert second.action_id == "A2"
    assert len(pipeline.registry.list_requests()) == 2


def test_cross_request_phrase_is_rejected(pipeline):
    approve_plan(pipeline)
    first = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    second = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A2")
    first_preview = pipeline.registry.preview(first.request_id)
    second_preview = pipeline.registry.preview(second.request_id)
    with pytest.raises(ActionAuthorizationConfirmationError):
        pipeline.registry.authorize(
            second.request_id,
            confirmation=first_preview.authorize_phrase,
            reviewed_action_fingerprint=second_preview.request.action_fingerprint,
            reviewed_plan_fingerprint=second_preview.request.plan_fingerprint,
        )
    assert pipeline.registry.get_status(first.request_id) == "pending"
    assert pipeline.registry.get_status(second.request_id) == "pending"


# ============================================================
# Test: denials, renewals, expiry and invalidation
# ============================================================

def test_denial_records_only_one_action(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    preview = pipeline.registry.preview(req.request_id)
    decision = pipeline.registry.deny(req.request_id, confirmation=preview.deny_phrase)
    assert decision.status == "denied"
    assert decision.can_execute is False
    assert pipeline.registry.action_status(pipeline.read_batch.batch_id, "A2") == "not_requested"
    assert pipeline.registry.get_status(req.request_id) == "denied"


@pytest.mark.parametrize("phrase", ["", "DENY", "deny", "DENY invalid", None, True, 11])
def test_denial_requires_exact_human_phrase(pipeline, phrase):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    pipeline.registry.preview(req.request_id)
    with pytest.raises(ActionAuthorizationConfirmationError):
        pipeline.registry.deny(req.request_id, confirmation=phrase)
    assert pipeline.registry.get_status(req.request_id) == "pending"


def test_denied_action_can_be_re_reviewed_with_new_request(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    preview = pipeline.registry.preview(req.request_id)
    pipeline.registry.deny(req.request_id, confirmation=preview.deny_phrase)
    second = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert second.request_id != req.request_id
    assert pipeline.registry.action_status(pipeline.read_batch.batch_id, "A1") == "pending"
    assert pipeline.registry.get_status(req.request_id) == "denied"


def test_older_authorization_expires_without_erasing_audit_metadata(pipeline):
    approve_plan(pipeline)
    req, _, dec = authorize_one(pipeline)
    assert pipeline.registry.get_status(req.request_id) == "authorized"
    pipeline.now[0] += timedelta(minutes=21)
    assert pipeline.registry.get_status(req.request_id) == "expired"
    assert pipeline.registry.get_decision(req.request_id) == dec
    assert pipeline.registry.action_status(pipeline.read_batch.batch_id, "A1") == "expired"


def test_new_request_possible_after_expiration_and_plan_approval_renewal(pipeline):
    approve_plan(pipeline)
    first, _, _ = authorize_one(pipeline)
    pipeline.now[0] += timedelta(minutes=31)
    # Old plan review expired too; new human plan review is required.
    approve_plan(pipeline)
    second = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    assert second.request_id != first.request_id
    assert pipeline.registry.get_status(first.request_id) == "expired"


def test_expired_pending_request_cannot_be_decided(pipeline):
    approve_plan(pipeline)
    req = pipeline.registry.request_action(pipeline.read_batch.batch_id, "A1")
    preview = pipeline.registry.preview(req.request_id)
    pipeline.now[0] += timedelta(minutes=21)
    with pytest.raises(ActionAuthorizationStateError):
        pipeline.registry.authorize(
            req.request_id, confirmation=preview.authorize_phrase,
            reviewed_action_fingerprint=req.action_fingerprint,
            reviewed_plan_fingerprint=req.plan_fingerprint,
        )


def test_discarded_batch_invalidates_existing_authorization(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    pipeline.actions.discard_batch(pipeline.read_batch.batch_id)
    assert pipeline.registry.get_status(req.request_id) == "stale"


def test_discarded_plan_invalidates_existing_authorization(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    pipeline.orchestrator.discard_proposal(pipeline.proposal.proposal_id)
    assert pipeline.registry.get_status(req.request_id) == "stale"


def test_changed_batch_action_fingerprint_invalidates_authorization(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    old = pipeline.actions.get_batch(pipeline.read_batch.batch_id)
    altered = replace(old, action_fingerprint="0" * 64)
    pipeline.actions._batches[old.batch_id] = altered
    assert pipeline.registry.get_status(req.request_id) == "stale"


def test_mutated_action_payload_with_original_fingerprint_is_detected(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    batch = pipeline.actions.get_batch(pipeline.read_batch.batch_id)
    changed = replace(batch.actions[0], target=("Workspace",))
    pipeline.actions._batches[batch.batch_id] = replace(batch, actions=(changed, batch.actions[1]))
    assert pipeline.registry.get_status(req.request_id) == "stale"


def test_changed_plan_invalidates_existing_authorization(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    original = pipeline.orchestrator.get_proposal(pipeline.proposal.proposal_id)
    mutated = replace(original, project_name="Elsewhere")
    pipeline.orchestrator._proposals[original.proposal_id] = mutated
    assert pipeline.registry.get_status(req.request_id) == "stale"


def test_review_expiration_invalidates_authorization(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    pipeline.now[0] += timedelta(minutes=31)
    assert pipeline.registry.get_status(req.request_id) == "stale"


def test_step_rejection_after_approval_invalidates_older_action_authorization(pipeline):
    approve_plan(pipeline)
    req, _, _ = authorize_one(pipeline)
    conflicting = pipeline.orchestrator.request_review(pipeline.proposal.proposal_id, step_id="S1")
    preview = pipeline.orchestrator.preview_review(pipeline.proposal.proposal_id, conflicting.request_id)
    pipeline.orchestrator.reject_review(pipeline.proposal.proposal_id, conflicting.request_id, confirmation=preview.reject_phrase)
    assert pipeline.registry.get_status(req.request_id) == "stale"


# ============================================================
# Test: malformed inputs and configuration
# ============================================================

@pytest.mark.parametrize("action_id", ["", "A0", "A3", "a1", "A999", "A1 ", None, 1, True])
def test_unknown_action_id_rejected(pipeline, action_id):
    approve_plan(pipeline)
    with pytest.raises(ValueError, match="action ID|batch_id and action_id"):
        pipeline.registry.request_action(pipeline.read_batch.batch_id, action_id)


@pytest.mark.parametrize("batch_id", ["", "no-batch", None, 123, True])
def test_unknown_batch_id_rejected(pipeline, batch_id):
    approve_plan(pipeline)
    with pytest.raises((ValueError, ActionAuthorizationStateError)):
        pipeline.registry.request_action(batch_id, "A1")


@pytest.mark.parametrize("req_id", ["", "no-such-request", None, True, 123])
def test_unknown_request_id_rejected(pipeline, req_id):
    with pytest.raises(ActionAuthorizationNotFoundError):
        pipeline.registry.get_request(req_id)
    with pytest.raises(ActionAuthorizationNotFoundError):
        pipeline.registry.get_status(req_id)
    with pytest.raises(ActionAuthorizationNotFoundError):
        pipeline.registry.get_decision(req_id)


@pytest.mark.parametrize("ttl", [0, -1, 1441, 1.0, True, "20"])
def test_invalid_ttl_rejected(pipeline, ttl):
    with pytest.raises(ValueError, match="ttl_minutes"):
        ActionAuthorizationService(pipeline.actions, pipeline.orchestrator, ttl_minutes=ttl)


@pytest.mark.parametrize("limit", [0, -1, 1001, 3.2, True, None])
def test_invalid_request_limit_rejected(pipeline, limit):
    with pytest.raises(ValueError, match="max_requests"):
        ActionAuthorizationService(pipeline.actions, pipeline.orchestrator, max_requests=limit)


def test_capacity_error_does_not_mutate_previous_request(pipeline):
    approve_plan(pipeline)
    registry = ActionAuthorizationService(pipeline.actions, pipeline.orchestrator, max_requests=1)
    first = registry.request_action(pipeline.read_batch.batch_id, "A1")
    with pytest.raises(ActionAuthorizationStateError, match="limit"):
        registry.request_action(pipeline.read_batch.batch_id, "A2")
    assert registry.list_requests() == (first,)


def test_registry_bound_to_exact_orchestrator_instance(pipeline):
    other = Orchestrator(Mock())
    with pytest.raises(ValueError, match="different Orchestrator"):
        ActionAuthorizationService(pipeline.actions, other)


@pytest.mark.parametrize("bad_clock", [
    lambda: datetime(2026, 10, 26),
    lambda: None,
    lambda: "wrong",
])
def test_naive_or_invalid_clock_rejected(pipeline, bad_clock):
    approve_plan(pipeline)
    registry = ActionAuthorizationService(pipeline.actions, pipeline.orchestrator, clock=bad_clock)
    with pytest.raises(ActionAuthorizationError, match="timezone-aware"):
        registry.request_action(pipeline.read_batch.batch_id, "A1")


def test_public_records_are_immutable(pipeline):
    approve_plan(pipeline)
    req, preview, decision = authorize_one(pipeline)
    with pytest.raises(FrozenInstanceError):
        req.action_id = "A2"
    with pytest.raises(FrozenInstanceError):
        preview.source = "hacked"
    with pytest.raises(FrozenInstanceError):
        decision.status = "executed"


def test_constructors_reject_non_registry_inputs(pipeline):
    with pytest.raises(TypeError, match="ActionService"):
        ActionAuthorizationService(object(), pipeline.orchestrator)
    with pytest.raises(TypeError, match="Orchestrator"):
        ActionAuthorizationService(pipeline.actions, object())


def test_authorization_registry_has_no_external_side_effects(pipeline):
    approve_plan(pipeline)
    authorize_one(pipeline)
    assert pipeline.planner.create_plan.call_count == 1
    assert pipeline.actions.list_batches() == (pipeline.read_batch, pipeline.write_batch)
    assert len(pipeline.orchestrator.list_proposals()) == 1
    assert len(pipeline.approvals.list_requests()) == 1
