# -----------------============================-----------------
# ROBLOXAI | REAL ACTION, POLICY AND BRIDGE COMPATIBILITY TESTS
# File: server/tests/test_studio_bridge_pipeline.py
# Version: 0.1.0  (development Step 13)
# Description: Confirms existing Planner/ActionService/AutonomyPolicy drafts
#              remain inert until a trusted controller makes a read request.
#              No Ollama, Studio, filesystem edit, or authorization is used.
# -----------------============================-----------------

from __future__ import annotations
# Keeps annotations from triggering import order issues.

import json
# Constructs representative model-generated action drafts as data only.

from unittest.mock import Mock
# Makes the Planner deterministic without requiring an Ollama server.

import pytest
# Checks that source replacements cannot cross the read-only boundary.

from app.assistant.orchestrator import Orchestrator
# Supplies the trusted proposal registry used by ActionService.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Supplies the exact immutable proposed-plan structure.

from app.services.action_service import ActionService
# Validates target/service paths, action kinds, and proposal ownership.

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
# Classifies routine operations without granting permission to execute.

from app.tools import studio_contract as c
# Converts read-only drafts to the strict Step 11 wire contract.

from app.tools import studio_bridge as b
# Bridges only read operations to the paired local test client.

from uuid import uuid4
# Generates a fresh test-only handshake nonce without requiring another test module.

# ============================================================
# Local bridge test helpers (avoid sibling-test imports)
# ============================================================

TOKEN = "P" * 48
# A synthetic fixed token for tests only; the actual bridge creates random tokens.


def bridge():
    """Create an isolated local bridge without opening HTTP or contacting Studio."""

    return b.StudioBridge(pairing_token=TOKEN)


def connect(core):
    """Pair a fake plugin using the same Step 11 hello schema as production."""

    hello = c.encode_hello(c.StudioHello(
        versions=(1,),
        capabilities=tuple(sorted(c.READ_OPERATIONS)),
        plugin_version="0.1.0-step13",
    ))
    return core.connect(hello, nonce=str(uuid4()), token=TOKEN)


def poll(session_id, sequence):
    """Build the plugin's sequence-numbered poll packet."""

    return {"type": "poll", "session_id": session_id, "sequence": sequence}


def result_envelope(session_id, sequence, response):
    """Wrap one reported result in the session's sequence-numbered envelope."""

    return {
        "type": "result", "session_id": session_id,
        "sequence": sequence, "response": response,
    }


def error_packet(request, code="permission_denied"):
    """Return an explicit error; fake-plugin tests never claim a live inspection."""

    return {
        "type": "response", "version": 1,
        "request_id": request.request_id,
        "operation": request.operation,
        "status": "error", "result": None,
        "error": {"code": code, "message": "Read handler not implemented yet"},
    }


# ============================================================
# Existing components: REAL validated proposal and action drafts
# ============================================================

def pipeline(step_kind="inspect"):
    """Create a correct plan registry and its action validator."""

    plan = DevelopmentPlan(
        schema_version=1, goal="Plan Roblox checkpoint inspection",
        assumptions=(), open_questions=(),
        steps=(PlanStep(id="S1", title="Inspect", description="Read only",
                        kind=step_kind, depends_on=()),),
    )
    planner = Mock()
    planner.create_plan.return_value = plan
    orchestrator = Orchestrator(planner)
    proposal = orchestrator.propose("Inspect existing scripts", project_name="Neon Arena")
    return proposal, ActionService(orchestrator), planner


def draft(proposal, operation, target, params):
    """Model JSON is validated, not executed, by the real ActionService."""

    return json.dumps({
        "schema_version": 1, "proposal_id": proposal.proposal_id,
        "step_id": "S1", "actions": [{
            "id": "A1", "kind": operation,
            "target": target, "parameters": params,
        }],
    })


def policy(approval=True):
    """Use the project's documented assistant settings shape."""

    return AutonomyPolicy(policy_from_config({
        "assistant": {"require_approval": approval, "max_actions_per_response": 10},
    }))


# ============================================================
# Read-only draft, policy, bridge and simulated response
# ============================================================

@pytest.mark.parametrize("operation,target,params", [
    ("studio.inspect_hierarchy", ["ServerScriptService"], {"max_depth": 2}),
    ("studio.read_script", ["ServerScriptService", "CheckpointManager"], {}),
])
def test_real_draft_to_bridge_is_inert_and_correlated(operation, target, params):
    proposal, registry, planner = pipeline()
    batch = registry.propose_actions(
        draft(proposal, operation, target, params),
        proposal_id=proposal.proposal_id, step_id="S1",
    )
    request = c.draft_request_from_action(batch.actions[0])
    decision = policy().evaluate_studio_read_request(request, project_name="Neon Arena")
    assert decision.outcome == "unattended"
    assert not decision.can_execute
    core = bridge()
    session = connect(core)["session_id"]
    core.enqueue_read(request)
    assert c.decode_request(json.dumps(core.poll(poll(session, 1))).encode()) == request
    core.submit_result(result_envelope(session, 2, error_packet(request)))
    observation = core.wait_result(request.request_id, timeout=0.1)
    assert observation.response.status == "error"
    assert observation.live_target_verified is False
    assert planner.create_plan.call_count == 1
    assert registry.get_batch(batch.batch_id) == batch


def test_policy_setting_is_not_a_transport_write_permission():
    proposal, registry, planner = pipeline(step_kind="implement")
    batch = registry.propose_actions(
        draft(proposal, "studio.replace_script_source",
              ["ServerScriptService", "CheckpointManager"],
              {"source": "return {}", "expected_sha256": "0" * 64}),
        proposal_id=proposal.proposal_id, step_id="S1",
    )
    for setting in (True, False):
        engine = policy(setting)
        # A successful validation of the write *proposal* cannot create
        # a Step 11 request or a new privileged HTTP action.
        with pytest.raises(c.StudioProtocolError, match="Write action"):
            c.draft_request_from_action(batch.actions[0])
    assert planner.create_plan.call_count == 1


def test_model_cannot_enqueue_write_message_through_bridge():
    core = bridge()
    connect(core)
    # The Step 11 wire parser refuses this operation before it could enter
    # the transport queue even if model JSON self-claims authorization.
    candidate = {"type": "request", "version": 1,
                 "request_id": "model-id", "operation": "studio.replace_script_source",
                 "target": ["ServerScriptService", "X"], "parameters": {},
                 "approved": True}
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(json.dumps(candidate))
    assert not core._tickets


def test_old_orchestrator_and_approval_interfaces_unchanged():
    proposal, registry, _ = pipeline()
    assert proposal.status == "proposed"
    assert all(not step.can_execute for step in registry._orchestrator.review(proposal.proposal_id).steps)
    assert not hasattr(b.StudioBridge, "authorize")
    assert not hasattr(b.StudioBridge, "run_luau")
