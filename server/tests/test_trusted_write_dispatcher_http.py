# -----------------============================-----------------
# ROBLOXAI | STEP 18 REAL LOOPBACK / FAKE PLUGIN INTEGRATION TESTS
# File: server/tests/test_trusted_write_dispatcher_http.py
# Version: 0.1.0
# Purpose: Correlated HTTP reads + simulation-only CAS, NEVER Studio writes.
# -----------------============================-----------------
from __future__ import annotations

import hashlib
import http.client
import json
import threading
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import DEFAULT_ENABLED_OPERATIONS, AutonomyPolicy, policy_from_config
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangePreviewService, ChangeConflictError
from app.services.trusted_write_dispatcher import SimulatedCASStore, TrustedWriteDispatcher
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector
from app.tools import studio_contract as c

TOKEN = "I" * 48
OLD = "local module={}\nreturn module\n"
NEW = "local module={ok=true}\nreturn module\n"
TARGET = ("ServerScriptService", "CheckpointTest")


@pytest.fixture
def env(tmp_path):
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(1, "Check hash-bound write", (), (), (
        PlanStep("S1", "Design", "Choose safe target", "design", ()),
        PlanStep("S2", "Implement", "Preview exact edit", "implement", ()),
    ))
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose("Write preview", project_name="Neon Arena")
    actions = ActionService(orch)
    batch = actions.propose_actions(json.dumps({
        "schema_version": 1, "proposal_id": proposal.proposal_id, "step_id": "S2",
        "actions": [{"id": "A1", "kind": "studio.replace_script_source",
                     "target": list(TARGET), "parameters": {"source": NEW,
                     "expected_sha256": hashlib.sha256(OLD.encode()).hexdigest()}}],
    }), proposal_id=proposal.proposal_id, step_id="S2")
    cfg = {"assistant": {"require_approval": False, "autonomy": {
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | {"studio.replace_script_source"}),
        "writable_projects": ["Neon Arena"]}}}
    policy = AutonomyPolicy(policy_from_config(cfg))
    root = tmp_path / "private_vault"; root.mkdir()
    vault = BackupVault(root)
    previews = ChangePreviewService(actions, orch)
    registry = ActionAuthorizationService(actions, orch)
    dispatcher = TrustedWriteDispatcher(previews, actions, orch, policy, registry, vault)
    bridge = StudioBridge(pairing_token=TOKEN)
    http = LocalStudioBridgeServer(bridge, port=0); http.start()
    inspector = StudioInspector(bridge)
    yield SimpleNamespace(dispatcher=dispatcher, bridge=bridge, http=http, inspector=inspector,
                          previews=previews, batch=batch, vault=vault, store=SimulatedCASStore(TARGET, OLD))
    http.close()


def post(env, route, packet, *, nonce=None):
    headers = {"X-RobloxAI-Token": TOKEN, "Content-Type": "application/json"}
    if nonce is not None:
        headers["X-RobloxAI-Nonce"] = nonce
    conn = http.client.HTTPConnection("127.0.0.1", env.http.port, timeout=4)
    try:
        conn.request("POST", route, body=json.dumps(packet).encode(), headers=headers)
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def pair(env):
    status, data = post(env, "/v1/connect", {
        "type": "hello", "versions": [1], "capabilities": sorted(c.READ_OPERATIONS),
        "plugin_version": "step18-fake-read-only"}, nonce=str(uuid4()))
    assert status == 200
    return data["session_id"]


def exchange_read(env, session_id, sequence, *, source=OLD, bad_hash=False):
    captured = {}
    # An idle poll consumes its sequence. Wait for the actual enqueue instead
    # of racing the worker and then replaying the same sequence on an idle.
    queued = threading.Event()
    original_enqueue = env.bridge.enqueue_read
    def enqueue(request):
        result = original_enqueue(request)
        queued.set()
        return result
    env.bridge.enqueue_read = enqueue
    def worker():
        try:
            captured["receipt"] = env.inspector.read_script(TARGET, timeout=1.5)
        except Exception as exc:
            captured["error"] = exc
    runner = threading.Thread(target=worker)
    try:
        runner.start()
        assert queued.wait(timeout=1), "Synthetic read was not enqueued"
        status, payload = post(env, "/v1/poll", {
            "type": "poll", "session_id": session_id, "sequence": sequence})
        assert status == 200 and payload["type"] == "request"
        assert payload["operation"] == "studio.read_script"
        response = {"type": "response", "version": 1, "request_id": payload["request_id"],
                    "operation": "studio.read_script", "status": "ok", "error": None,
                    "result": {"target": payload["target"], "class_name": "ModuleScript",
                               "source": source, "sha256": "0" * 64 if bad_hash else hashlib.sha256(source.encode()).hexdigest()}}
        status, ack = post(env, "/v1/result", {
            "type": "result", "session_id": session_id, "sequence": sequence + 1,
            "response": response})
    finally:
        env.bridge.enqueue_read = original_enqueue
        runner.join(timeout=3)
    assert not runner.is_alive()
    return captured, status


def test_real_http_baseline_and_fresh_read_permit_simulated_commit(env):
    sid = pair(env)
    first, status = exchange_read(env, sid, 1)
    assert status == 200
    preview = env.previews.prepare(env.batch.batch_id, "A1", first["receipt"])
    assert env.dispatcher.preflight(preview.preview_id).outcome == "eligible"
    second, status = exchange_read(env, sid, 3)
    assert status == 200
    record = env.dispatcher.simulate_commit(preview.preview_id, second["receipt"], env.store)
    assert record.outcome == "simulated_succeeded"
    assert record.studio_modified is False
    assert env.vault.load(record.backup_id).original_source == OLD
    assert env.store.source_for_private_test() == NEW


def test_real_http_concurrent_plugin_edit_blocks_even_simulation(env):
    sid = pair(env)
    first, _ = exchange_read(env, sid, 1)
    preview = env.previews.prepare(env.batch.batch_id, "A1", first["receipt"])
    second, status = exchange_read(env, sid, 3, source="return {manually_changed=true}")
    assert status == 200
    with pytest.raises(ChangeConflictError):
        env.dispatcher.simulate_commit(preview.preview_id, second["receipt"], env.store)
    assert env.vault.list_ids() == ()
    assert env.store.digest() == hashlib.sha256(OLD.encode()).hexdigest()


def test_bad_http_source_hash_never_reaches_dispatcher(env):
    sid = pair(env)
    received, status = exchange_read(env, sid, 1, bad_hash=True)
    assert status == 400 and "receipt" not in received
    assert env.dispatcher.records() == ()


def test_unpaired_state_cannot_fabricate_simulation_read(env):
    from app.tools.studio_bridge import BridgeUnavailableError
    with pytest.raises(BridgeUnavailableError):
        env.inspector.read_script(TARGET, timeout=0.2)
    assert env.vault.list_ids() == ()


def test_real_http_two_reads_do_not_enqueue_any_write_packet(env):
    sid = pair(env)
    first, _ = exchange_read(env, sid, 1)
    preview = env.previews.prepare(env.batch.batch_id, "A1", first["receipt"])
    second, _ = exchange_read(env, sid, 3)
    env.dispatcher.simulate_commit(preview.preview_id, second["receipt"], env.store)
    status, packet = post(env, "/v1/poll", {
        "type": "poll", "session_id": sid, "sequence": 5})
    assert status == 200
    assert packet["type"] != "request"


def test_live_http_success_does_not_claim_independent_studio_attestation(env):
    sid = pair(env)
    first, _ = exchange_read(env, sid, 1)
    assert first["receipt"].transport_authenticated is True
    assert first["receipt"].independently_verified is False
    p = env.previews.prepare(env.batch.batch_id, "A1", first["receipt"])
    assert p.can_execute is False
    assert env.dispatcher.preflight(p.preview_id).can_execute_studio is False
