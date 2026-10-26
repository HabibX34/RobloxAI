# -----------------============================-----------------
# ROBLOXAI | STUDIO CONTRACT + ACTION SERVICE INTEGRATION TESTS
# File: server/tests/test_studio_contract_action_integration.py
# Version: 0.1.0  (development Step 11)
# Description: Checks read-only compatibility with real ActionService
#              and Orchestrator drafts; no approval or execution occurs.
# -----------------============================-----------------

from __future__ import annotations
# Allows type hints without forcing imports at module initialization.

import json
# Converts a tiny model-like action draft into strict JSON text.

from dataclasses import replace
# Creates intentionally altered frozen action drafts without mutation.

from unittest.mock import Mock
# Replaces Planner's LLM call; no local model is required by tests.

import pytest
# Supports negative-path assertions and test parametrization.

from app.assistant.orchestrator import Orchestrator
# Real proposal registry, already tested in previous milestones.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Real immutable plan and step records used by ActionService.

from app.services.action_service import ALLOWED_ROOTS, ActionService, ProposedAction, SUPPORTED_ACTIONS
# Actual Step-9 registry and its supported operation set.

from app.tools import studio_contract as contract
# Step-11 wire validator: deliberately NOT an executor or bridge.


# ============================================================
# Existing-service-compatible integration helpers
# ============================================================

def pipeline():
    """Create an authentic plan/action registry with a fake planner."""
    plan = DevelopmentPlan(
        schema_version=1,
        goal="Inspect existing Roblox checkpoint scripts before design",
        assumptions=(),
        open_questions=(),
        steps=(
            PlanStep(
                id="S1", title="Inspect project", description="Read existing project state",
                kind="inspect", depends_on=(),
            ),
        ),
    )
    planner = Mock()
    planner.create_plan.return_value = plan
    orchestrator = Orchestrator(planner)
    proposal = orchestrator.propose("Inspect existing checkpoint scripts")
    actions = ActionService(orchestrator)
    return proposal, actions, planner


def action_json(proposal_id: str, operation: str, target: list[str], parameters: dict) -> str:
    """Build one valid, unapproved ActionService request."""
    return json.dumps({
        "schema_version": 1,
        "proposal_id": proposal_id,
        "step_id": "S1",
        "actions": [{
            "id": "A1", "kind": operation,
            "target": target, "parameters": parameters,
        }],
    })


# ============================================================
# Compatibility and read-only action drafting
# ============================================================

def test_allowed_studio_roots_match_existing_action_service() -> None:
    """Fail in CI if the two modules ever disagree on target roots."""
    assert contract.ALLOWED_ROOTS == ALLOWED_ROOTS


def test_wire_operations_are_exact_subset_of_proposed_operations() -> None:
    """Write proposals remain possible, but cannot cross the read-only wire."""
    assert contract.READ_OPERATIONS < SUPPORTED_ACTIONS
    assert "studio.replace_script_source" not in contract.READ_OPERATIONS


def test_real_hierarchy_draft_adapts_to_an_inert_request() -> None:
    """A validated ActionService hierarchy draft becomes JSON DATA only."""
    proposal, action_service, planner = pipeline()
    batch = action_service.propose_actions(
        action_json(proposal.proposal_id, "studio.inspect_hierarchy", ["ServerScriptService"], {"max_depth": 2}),
        proposal_id=proposal.proposal_id, step_id="S1",
    )
    request = contract.draft_request_from_action(batch.actions[0])
    assert request.operation == "studio.inspect_hierarchy"
    assert request.target == ("ServerScriptService",)
    assert request.max_depth == 2
    assert contract.decode_request(contract.encode_request(request)) == request
    assert planner.create_plan.call_count == 1


def test_real_script_read_draft_adapts_without_source_access() -> None:
    """ActionService and the wire schema agree on parameterless reads."""
    proposal, action_service, planner = pipeline()
    batch = action_service.propose_actions(
        action_json(proposal.proposal_id, "studio.read_script", ["ServerScriptService", "CheckpointManager"], {}),
        proposal_id=proposal.proposal_id, step_id="S1",
    )
    req = contract.draft_request_from_action(batch.actions[0])
    assert req.operation == "studio.read_script"
    assert req.max_depth is None
    assert contract.decode_request(contract.encode_request(req)) == req
    assert planner.create_plan.call_count == 1


def test_read_request_cannot_carry_action_source_text() -> None:
    """Even a manually forged read draft cannot smuggle executable Luau."""
    draft = ProposedAction(
        id="A1", kind="studio.read_script",
        target=("ServerScriptService", "CheckpointManager"),
        source="while true do end",
    )
    with pytest.raises(contract.StudioProtocolError, match="replacement source"):
        contract.draft_request_from_action(draft)


def test_read_request_cannot_carry_expected_write_hash() -> None:
    """Only future write protocols should see write preconditions."""
    draft = ProposedAction(
        id="A1", kind="studio.read_script",
        target=("ServerScriptService", "CheckpointManager"),
        expected_sha256="0" * 64,
    )
    with pytest.raises(contract.StudioProtocolError, match="replacement source"):
        contract.draft_request_from_action(draft)


def test_replace_script_draft_never_adapts_to_wire_request() -> None:
    """A write proposal is never a read-only Studio tool request."""
    draft = ProposedAction(
        id="A1", kind="studio.replace_script_source",
        target=("ServerScriptService", "CheckpointManager"),
        source="return true", expected_sha256="0" * 64,
    )
    with pytest.raises(contract.StudioProtocolError, match="Write action"):
        contract.draft_request_from_action(draft)


def test_adapter_rejects_arbitrary_model_dict() -> None:
    """Only the real immutable Step-9 record type reaches the adapter."""
    with pytest.raises(contract.StudioProtocolError, match="ProposedAction"):
        contract.draft_request_from_action({"kind": "studio.read_script", "approved": True})


def test_forged_invalid_depth_fails_revalidation() -> None:
    """A direct ProposedAction constructor cannot bypass wire validation."""
    draft = ProposedAction(
        id="A1", kind="studio.inspect_hierarchy",
        target=("ServerScriptService",), max_depth=500,
    )
    with pytest.raises(contract.StudioProtocolError, match="max_depth"):
        contract.draft_request_from_action(draft)


def test_forged_read_action_cannot_add_hierarchy_depth() -> None:
    """Parameter contamination from a different operation is rejected."""
    draft = ProposedAction(
        id="A1", kind="studio.read_script",
        target=("ServerScriptService", "CheckpointManager"), max_depth=1,
    )
    with pytest.raises(contract.StudioProtocolError, match="does not accept max_depth"):
        contract.draft_request_from_action(draft)


def test_plan_proposal_is_not_changed_by_adapter() -> None:
    """Wire-request creation does not cause a second model generation."""
    proposal, action_service, planner = pipeline()
    batch = action_service.propose_actions(
        action_json(proposal.proposal_id, "studio.inspect_hierarchy", ["ServerScriptService"], {"max_depth": 2}),
        proposal_id=proposal.proposal_id, step_id="S1",
    )
    before = batch
    req = contract.draft_request_from_action(batch.actions[0])
    assert action_service.get_batch(batch.batch_id) == before
    assert req.request_id is not None
    assert planner.create_plan.call_count == 1
    # The request contains correlation data only. No authorization fields.
    assert "approval" not in contract.encode_request(req).decode("utf-8")


def test_wire_contract_has_no_dispatch_methods() -> None:
    """Plan review, action review, and wire encoding still cannot execute."""
    assert not hasattr(contract, "dispatch")
    assert not hasattr(contract, "execute")
    assert not hasattr(contract, "send_request")
    assert not hasattr(contract, "approve")


@pytest.mark.parametrize("root", [
    "Workspace", "ServerScriptService", "ReplicatedStorage", "StarterPlayer",
    "StarterGui", "ServerStorage", "Lighting", "TestService",
])
def test_action_service_roots_are_usable_for_read_inspection(root) -> None:
    """Common known service roots remain compatible with legacy drafts."""
    req = contract.make_request("studio.inspect_hierarchy", (root,), max_depth=1)
    assert req.target == (root,)
