# -----------------============================-----------------
# ROBLOXAI | AUTONOMY POLICY INTEGRATION TESTS
# File: server/tests/test_autonomy_policy_integration.py
# Version: 0.1.0
# Description: Confirms Step 12 works with Step 9 ActionService,
#              Step 11 StudioContract, and existing TOML configuration.
# These tests never run an LLM, connect to Studio, or authorize tools.
# -----------------============================-----------------

from __future__ import annotations
# Supports typed helpers without circular runtime dependencies.

import json
# Constructs full, valid model-like action drafts as inert JSON data.

import tomllib
# Exercises the standard-library parser used by RobloxAI configuration.

from dataclasses import FrozenInstanceError
# Confirms the integration cannot mutate old action drafts.

from unittest.mock import Mock
# Stubs a planner's model generation while retaining real validation.

import pytest
# Provides parametrized tests and failure assertions.

from app.assistant.orchestrator import Orchestrator
# Uses the existing actual proposal registry.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Creates the immutable plan type expected by ActionService.

from app.services.action_service import ActionService, SUPPORTED_ACTIONS
# Parses and validates inert proposed Studio operations.

from app.services.autonomy_policy import (
    AutonomyPolicy, AutonomyPolicyError, PolicyRequest, policy_from_config,
)
# Reads trusted settings and returns classification, never permissions.

from app.tools import studio_contract as contract
# Encodes, decodes and validates real read-only Studio request objects.


# ============================================================
# Existing component pipeline fixture: fake model, real registries
# ============================================================

def pipeline(step_kind="inspect"):
    """Create one proposal and its ActionService using existing types."""

    plan = DevelopmentPlan(
        schema_version=1,
        goal="Build a modular Roblox checkpoint system",
        assumptions=(), open_questions=(),
        steps=(PlanStep(
            id="S1", title="Examine Studio scripts", description="Find checkpoint modules",
            kind=step_kind, depends_on=(),
        ),),
    )
    fake_planner = Mock()
    fake_planner.create_plan.return_value = plan
    orchestrator = Orchestrator(fake_planner)
    proposal = orchestrator.propose("Review existing checkpoint game files", project_name="Neon Arena")
    return proposal, ActionService(orchestrator)


def action(proposal, *, kind="studio.inspect_hierarchy", target=None, parameters=None):
    """Make strict ActionService JSON without claiming tool authority."""

    target = target or ["ServerScriptService"]
    if parameters is None:
        parameters = {"max_depth": 2} if kind == "studio.inspect_hierarchy" else {}
    return json.dumps({
        "schema_version": 1, "proposal_id": proposal.proposal_id,
        "step_id": "S1", "actions": [{
            "id": "A1", "kind": kind, "target": target,
            "parameters": parameters,
        }],
    })


# ============================================================
# Configuration integration: existing settings and optional subtable
# ============================================================

def test_parses_existing_settings_toml_without_autonomy_subtable():
    """Original TOML syntax remains supported without config migrations."""
    settings = tomllib.loads('''
        [assistant]
        default_mode = "auto"
        require_approval = true
        max_actions_per_response = 10
    ''')
    policy = policy_from_config(settings)
    assert policy.require_approval
    assert policy.max_actions_per_response == 10


def test_optional_toml_autonomy_table_is_strict_and_works():
    """New settings use the ordinary nested TOML table syntax."""
    settings = tomllib.loads('''
        [assistant]
        require_approval = false
        max_actions_per_response = 10
        [assistant.autonomy]
        enabled_operations = ["workflow.plan", "studio.inspect_hierarchy", "studio.replace_script_source"]
        writable_projects = ["Neon Arena"]
        max_actions_per_run = 30
        max_retries_per_step = 2
        max_run_seconds = 600
    ''')
    engine = AutonomyPolicy(policy_from_config(settings))
    decision = engine.evaluate(PolicyRequest(
        operation="studio.replace_script_source",
        project_name="Neon Arena", target=("ServerScriptService", "Checkpoint")))
    assert decision.may_continue_without_prompt
    assert not decision.can_execute


@pytest.mark.parametrize("approval,expected", [(True, "review_required"), (False, "unattended")])
def test_exact_same_toml_permission_with_switch_changes_human_review_only(approval, expected):
    """Turning approval off changes UX, not the actual tool-execution gate."""
    text = f'''
        [assistant]
        require_approval = {str(approval).lower()}
        [assistant.autonomy]
        enabled_operations = ["studio.replace_script_source"]
        writable_projects = ["Neon Arena"]
    '''
    settings = policy_from_config(tomllib.loads(text))
    decision = AutonomyPolicy(settings).evaluate(PolicyRequest(
        operation="studio.replace_script_source", project_name="Neon Arena",
        target=("ServerScriptService", "Checkpoint"),
    ))
    assert decision.outcome == expected
    assert not decision.can_execute


# ============================================================
# Studio read request / ActionService compatibility tests
# ============================================================

def test_policy_operation_names_match_existing_action_service():
    """Policy must never invent new edit-capable kinds outside Step 9."""
    assert "studio.replace_script_source" in SUPPORTED_ACTIONS
    assert contract.READ_OPERATIONS < SUPPORTED_ACTIONS


@pytest.mark.parametrize("operation,target,params", [
    ("studio.inspect_hierarchy", ["ServerScriptService"], {"max_depth": 2}),
    ("studio.read_script", ["ServerScriptService", "Checkpoint"], {}),
])
def test_action_draft_roundtrips_to_studio_request_then_policy(operation, target, params):
    """An authentic Step 9 draft can receive an inert Step 12 decision."""
    proposal, action_service = pipeline()
    batch = action_service.propose_actions(
        action(proposal, kind=operation, target=target, parameters=params),
        proposal_id=proposal.proposal_id, step_id="S1",
    )
    draft = batch.actions[0]
    tool_request = contract.draft_request_from_action(draft)
    roundtrip = contract.decode_request(contract.encode_request(tool_request))
    engine = AutonomyPolicy(policy_from_config({"assistant": {"require_approval": True}}))
    decision = engine.evaluate_studio_read_request(roundtrip, project_name="Neon Arena")
    assert decision.outcome == "unattended"
    assert decision.can_execute is False
    assert action_service.review_batch(batch.batch_id).can_execute is False


def test_policy_rejects_a_fake_studio_request_dict():
    """Model JSON cannot masquerade as the actual validated wire object."""
    engine = AutonomyPolicy(policy_from_config({"assistant": {}}))
    with pytest.raises(AutonomyPolicyError, match="StudioToolRequest"):
        engine.evaluate_studio_read_request({
            "operation": "studio.inspect_hierarchy", "target": ["ServerScriptService"],
        }, project_name="Neon Arena")


def test_approval_false_never_unblocks_existing_action_service():
    """Even when policy says unattended, execution remains unavailable."""
    proposal, action_service = pipeline()
    batch = action_service.propose_actions(
        action(proposal), proposal_id=proposal.proposal_id, step_id="S1",
    )
    policy = AutonomyPolicy(policy_from_config({"assistant": {"require_approval": False}}))
    decision = policy.evaluate(PolicyRequest(
        operation=batch.actions[0].kind,
        target=batch.actions[0].target,
        project_name=batch.project_name,
    ))
    assert decision.may_continue_without_prompt
    assert not decision.can_execute
    assert not action_service.review_batch(batch.batch_id).can_execute


def test_real_script_replacement_is_still_not_executable_under_approval_false():
    """Existing ActionService + action authorization cannot be bypassed."""
    proposal, service = pipeline(step_kind="implement")
    write_json = action(proposal, kind="studio.replace_script_source",
                        target=["ServerScriptService", "Checkpoint"],
                        parameters={"source": "return {}", "expected_sha256": "a" * 64})
    batch = service.propose_actions(write_json, proposal_id=proposal.proposal_id, step_id="S1")
    config = {"assistant": {
        "require_approval": False,
        "autonomy": {
            "enabled_operations": ["studio.replace_script_source"],
            "writable_projects": ["Neon Arena"],
        },
    }}
    decision = AutonomyPolicy(policy_from_config(config)).evaluate(PolicyRequest(
        operation=batch.actions[0].kind,
        project_name="Neon Arena", target=batch.actions[0].target,
    ))
    assert decision.outcome == "unattended"
    assert not decision.can_execute
    assert not service.review_batch(batch.batch_id).can_execute
    with pytest.raises(contract.StudioProtocolError):
        contract.draft_request_from_action(batch.actions[0])


def test_validated_action_drafts_remain_immutable():
    """A policy review does not turn proposal records into mutable tools."""
    proposal, service = pipeline()
    batch = service.propose_actions(action(proposal), proposal_id=proposal.proposal_id, step_id="S1")
    with pytest.raises(FrozenInstanceError):
        batch.actions[0].kind = "studio.replace_script_source"


def test_policy_never_changes_conversation_or_approval_registries():
    """The classification call has no hidden ChatService or LLM effects."""
    proposal, service = pipeline()
    before = service.list_batches()
    engine = AutonomyPolicy(policy_from_config({"assistant": {}}))
    for _ in range(10):
        engine.evaluate(PolicyRequest(operation="workflow.plan"))
    assert service.list_batches() == before
    assert proposal.status == "proposed"
