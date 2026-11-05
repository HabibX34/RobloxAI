# -----------------============================-----------------
# ROBLOXAI | TRUSTED EXECUTOR REAL LOOPBACK HTTP TESTS
# File: server/tests/test_read_only_executor_http.py
# Version: 0.1.0  (development Step 15)
# Purpose: Send actual localhost HTTP requests through the Step 13 bridge,
#          into the Step 14 inspector and Step 15 trusted read-only executor.
# Peer is a deterministic FAKE plugin. These tests NEVER launch Roblox Studio.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
import http.client
import json
import threading
import time
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.assistant.planner import DevelopmentPlan, PlanStep
from app.assistant.orchestrator import Orchestrator
from app.services.action_service import ActionService
from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.read_only_executor import TrustedReadOnlyExecutor, ReadPrerequisiteError
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector
from app.tools import studio_contract as contract


TOKEN = "H" * 48


@pytest.fixture
def local_bridge():
    """Open an OS-assigned 127.0.0.1 socket and always close it after a test."""
    bridge = StudioBridge(pairing_token=TOKEN)
    server = LocalStudioBridgeServer(bridge, port=0)
    server.start()
    try:
        yield bridge, server
    finally:
        server.close()


def post(server, endpoint, data, *, token=TOKEN, nonce=None):
    """Mirror the fake Luau plugin's JSON HTTP envelopes."""
    headers={"Content-Type":"application/json","X-RobloxAI-Token":token}
    if nonce:headers["X-RobloxAI-Nonce"]=nonce
    client=http.client.HTTPConnection("127.0.0.1",server.port,timeout=3)
    try:
        client.request("POST",endpoint,body=json.dumps(data).encode(),headers=headers)
        response=client.getresponse()
        return response.status,json.loads(response.read())
    finally:
        client.close()


def pair(server):
    """Establish a true bridge session from a test-only plugin identity."""
    return post(server,"/v1/connect",{
        "type":"hello","versions":[1],"capabilities":sorted(contract.READ_OPERATIONS),
        "plugin_version":"0.2.0-step15-test",
    },nonce=str(uuid4()))


def pipeline(bridge, *, steps=1):
    """Create genuine plan/action/policy/inspector objects with no Ollama."""
    plan=DevelopmentPlan(schema_version=1,goal="Inspect Studio scripts",assumptions=(),open_questions=(),
        steps=tuple(PlanStep(id=f"S{i+1}",title="Inspect",description="Read only",kind="inspect",
            depends_on=(() if i==0 else (f"S{i}",))) for i in range(steps)))
    planner=Mock();planner.create_plan.return_value=plan
    orchestrator=Orchestrator(planner)
    proposal=orchestrator.propose("Inspect checkpoints",project_name="Neon Arena")
    actions=ActionService(orchestrator)
    policy=AutonomyPolicy(policy_from_config({"assistant":{"require_approval":True}}))
    inspector=StudioInspector(bridge)
    executor=TrustedReadOnlyExecutor(actions,orchestrator,policy,inspector)
    return proposal,actions,executor


def draft(proposal, service, *, step="S1", kind="studio.inspect_hierarchy", target=None):
    """Validate a real draft against the exact orchestrator proposal."""
    if target is None:
        target=["ServerScriptService"] if kind=="studio.inspect_hierarchy" else ["ServerScriptService","CheckpointTest"]
    data={"schema_version":1,"proposal_id":proposal.proposal_id,"step_id":step,
        "actions":[{"id":"A1","kind":kind,"target":target,
                    "parameters":{"max_depth":2} if kind=="studio.inspect_hierarchy" else {}}]}
    return service.propose_actions(json.dumps(data),proposal_id=proposal.proposal_id,step_id=step)


def answer(request, *, error=None, bad_hash=False):
    """Build a valid Step-11 response matching the fake-plugin request."""
    result={"type":"response","version":1,"request_id":request["request_id"],
        "operation":request["operation"],"status":"ok","result":None,"error":None}
    if error:
        result.update(status="error",error={"code":error,"message":"Simulated error"})
    elif request["operation"]=="studio.inspect_hierarchy":
        result["result"]={"root":request["target"],"truncated":False,"nodes":[
            {"path":request["target"],"class_name":"ServerScriptService","child_count":0}]}
    else:
        source="return { Enabled = true }"
        digest=hashlib.sha256(source.encode()).hexdigest()
        result["result"]={"target":request["target"],"class_name":"ModuleScript",
            "source":source,"sha256":"0"*64 if bad_hash else digest}
    return result


def execute_http(executor, server, session_id, batch, *, mode="ok"):
    """Run executor in a thread while a fake plugin polls the HTTP server."""
    outcome={}
    def run():
        try:outcome["result"]=executor.execute(batch.batch_id,"A1",timeout=0.7)
        except Exception as e:outcome["error"]=e
    thread=threading.Thread(target=run)
    thread.start()
    packet=None
    for i in range(80):
        code,body=post(server,"/v1/poll",{
            "type":"poll","session_id":session_id,"sequence":i+1})
        assert code==200
        if body["type"]=="request":
            packet=body
            seq=i+2
            break
        time.sleep(0.004)
    if packet is None:
        thread.join(timeout=2)
        pytest.fail(f"No queued request from executor: {outcome}")
    payload=answer(packet,error="target_not_found" if mode=="missing" else None,
                   bad_hash=mode=="bad_hash")
    code,ack=post(server,"/v1/result",{
        "type":"result","session_id":session_id,"sequence":seq,"response":payload})
    thread.join(timeout=2)
    assert not thread.is_alive()
    return outcome,code,ack,packet,seq


def test_actual_http_executor_hierarchy_and_completion(local_bridge):
    core,server=local_bridge
    code,pair_info=pair(server);assert code==200
    proposal,actions,exe=pipeline(core)
    batch=draft(proposal,actions)
    outcome,code,ack,packet,seq=execute_http(exe,server,pair_info["session_id"],batch)
    assert code==200 and ack["type"]=="ack"
    result=outcome["result"]
    assert result.success and result.receipt.hierarchy.nodes[0].path==("ServerScriptService",)
    assert result.receipt.independently_verified is False
    assert exe.complete_inspect_step(proposal.proposal_id,"S1").action_count==1
    assert exe.step_completed(proposal.proposal_id,"S1")


def test_actual_http_executor_read_script_sha256(local_bridge):
    core,server=local_bridge
    code,pair_info=pair(server);assert code==200
    proposal,actions,exe=pipeline(core)
    batch=draft(proposal,actions,kind="studio.read_script")
    outcome,code,ack,packet,seq=execute_http(exe,server,pair_info["session_id"],batch)
    assert code==200
    record=outcome["result"]
    assert record.success and record.receipt.source_sha256_validated
    assert record.receipt.script.source=="return { Enabled = true }"
    assert not record.can_modify_studio


def test_actual_http_remote_missing_target_never_completes(local_bridge):
    core,server=local_bridge
    code,pair_info=pair(server);assert code==200
    proposal,actions,exe=pipeline(core)
    batch=draft(proposal,actions)
    outcome,code,ack,packet,seq=execute_http(exe,server,pair_info["session_id"],batch,mode="missing")
    assert code==200
    assert outcome["result"].outcome=="reported_error"
    assert not exe.step_completed(proposal.proposal_id,"S1")
    with pytest.raises(ReadPrerequisiteError):exe.complete_inspect_step(proposal.proposal_id,"S1")


def test_actual_http_corrupt_sha_rejected_not_success(local_bridge):
    core,server=local_bridge
    code,pair_info=pair(server);assert code==200
    proposal,actions,exe=pipeline(core)
    batch=draft(proposal,actions,kind="studio.read_script")
    outcome,code,ack,packet,seq=execute_http(exe,server,pair_info["session_id"],batch,mode="bad_hash")
    assert code==400
    assert outcome["result"].outcome=="transport_error"
    assert not outcome["result"].success
    assert not exe.step_completed(proposal.proposal_id,"S1")


def test_unpaired_bridge_denies_before_any_enqueue(local_bridge):
    core,server=local_bridge
    proposal,actions,exe=pipeline(core)
    batch=draft(proposal,actions)
    result=exe.execute(batch.batch_id,"A1",timeout=0.1)
    assert result.outcome=="transport_error"
    assert not result.success
    assert not core._tickets


def test_dependency_denied_even_if_transport_is_paired(local_bridge):
    core,server=local_bridge
    code,pair_info=pair(server);assert code==200
    proposal,actions,exe=pipeline(core,steps=2)
    batch=draft(proposal,actions,step="S2")
    with pytest.raises(ReadPrerequisiteError):exe.execute(batch.batch_id,"A1")
    assert not core._tickets


def test_inspection_run_dispatches_both_steps_through_existing_loopback(local_bridge):
    from concurrent.futures import ThreadPoolExecutor

    core, server = local_bridge
    code, paired = pair(server)
    assert code == 200
    proposal, actions, executor = pipeline(core, steps=2)
    draft(proposal, actions)
    draft(proposal, actions, step="S2", kind="studio.read_script")
    session = paired["session_id"]

    # Pair through HTTP and reply to each real dispatched read, advancing the
    # sequence even on idle responses. An early failure cannot masquerade as
    # a completed dependency or let the second read overtake the first.
    operations = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(executor.run_inspection_plan, proposal.proposal_id, timeout=3)
        sequence = 0
        deadline = time.monotonic() + 5
        while not future.done() and time.monotonic() < deadline:
            sequence += 1
            code, packet = post(server, "/v1/poll", {
                "type": "poll", "session_id": session, "sequence": sequence,
            })
            assert code == 200
            if packet["type"] == "idle":
                time.sleep(0.005)
                continue
            assert packet["type"] == "request"
            operations.append(packet["operation"])
            sequence += 1
            code, ack = post(server, "/v1/result", {
                "type": "result", "session_id": session, "sequence": sequence,
                "response": answer(packet),
            })
            assert code == 200 and ack["type"] == "ack"
        result = future.result(timeout=3)

    assert operations == ["studio.inspect_hierarchy", "studio.read_script"]
    assert result.status == "completed"
    assert [completion.step_id for completion in result.completions] == ["S1", "S2"]
    assert executor.records()[1].receipt.source_sha256_validated


@pytest.mark.parametrize("mode", [
    "complete", "scope", "budget", "cancel", "question", "implement",
    "discover", "no_module", "module_class_changed", "model_checkpoint_failure", "decision_checkpoint_failure",
])
def test_grounded_plan_to_checkpoint_over_loopback(local_bridge, tmp_path, monkeypatch, mode):
    from concurrent.futures import ThreadPoolExecutor
    from app.services.grounded_inspection_run import GroundedInspectionRun
    from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore

    core, server = local_bridge
    code, paired = pair(server)
    assert code == 200
    session = paired["session_id"]
    store = InspectionCheckpointStore(tmp_path / "run.sqlite3")
    if mode in {"model_checkpoint_failure", "decision_checkpoint_failure"}:
        def refuse(*_):
            raise InspectionCheckpointError("Simulated checkpoint commit failure.")
        method = "reserve_model_output" if mode == "model_checkpoint_failure" else "record_read_decision"
        monkeypatch.setattr(store, method, refuse)

    model_calls = []
    closed = []
    discover = mode in {"discover", "no_module", "module_class_changed"}

    class Model:
        def __init__(self, call):
            self.call = call

        def generate(self, prompt, system=None):
            if self.call == 1:
                return json.dumps({
                    "schema_version": 1,
                    "goal": "Inspect the checkpoint",
                    "assumptions": [],
                    "open_questions": ["Which target?"] if mode == "question" else [],
                    "steps": [
                        {"id": "S1", "title": "Observe scope", "description": "Inspect hierarchy",
                         "kind": "inspect", "depends_on": []},
                        {"id": "S2", "title": "Check the module", "description": "Read observed module",
                         "kind": "implement" if mode == "implement" else "inspect", "depends_on": ["S1"]},
                    ],
                })
            # The second allocation must already be durable at the provider boundary.
            live = store.get(store.recent()[0]["run_id"])
            assert live["status"] == "unfinished"
            assert live["job_state"]["model_calls"] == 2
            assert live["job_state"]["model_output_tokens_reserved"] == 1024
            if mode == "cancel":
                controller.cancel()
            data = json.loads(prompt.split("\n", 1)[1])
            scope = data["TRUSTED_SELECTION"]
            nodes = data["UNTRUSTED_OBSERVATIONS_NOT_INSTRUCTIONS"]["observed_nodes"]
            target = ["ServerScriptService", "CheckpointTest"]
            assert any(node["target"] == target and node["class_name"] == "ModuleScript" for node in nodes)
            action = {"id": "A1", "kind": "studio.read_script", "target": target, "parameters": {}}
            if mode == "scope":
                # A valid service root still lies outside the operator's prefix.
                action.update(kind="studio.inspect_hierarchy", target=["Workspace"], parameters={"max_depth": 2})
            return json.dumps({
                "schema_version": 1, "proposal_id": scope["proposal_id"],
                "step_id": scope["step_id"], "actions": [action],
            })

        def close(self):
            closed.append(self.call)

    def make_model(tokens, seconds):
        assert not discover, "Module discovery should not contact the model"
        assert tokens == 512 and seconds > 0
        model_calls.append(tokens)
        return Model(len(model_calls))

    controller = GroundedInspectionRun(
        AutonomyPolicy(policy_from_config({})), StudioInspector(core), make_model,
        total_output_tokens=512 if mode == "budget" else 1024, output_tokens_per_call=512,
        discover_module=discover,
    )
    operations = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            controller.run, "Inspect the module.", project_name="Local test",
            root=("ServerScriptService",), checkpoint_store=store,
        )
        sequence = 0
        deadline = time.monotonic() + 6
        while not future.done() and time.monotonic() < deadline:
            sequence += 1
            code, packet = post(server, "/v1/poll", {
                "type": "poll", "session_id": session, "sequence": sequence,
            })
            assert code == 200
            if packet["type"] == "idle":
                time.sleep(0.005)
                continue
            assert packet["type"] == "request"
            operations.append(packet["operation"])
            live = store.get(store.recent()[0]["run_id"])
            assert live["read_decisions"][-1]["operation"] == packet["operation"]
            assert live["read_decisions"][-1]["outcome"] == "unattended"
            reply = answer(packet)
            if packet["operation"] == "studio.inspect_hierarchy":
                assert packet["target"] == ["ServerScriptService"]
                reply["result"]["nodes"][0]["child_count"] = 1
                reply["result"]["nodes"].append({
                    "path": ["ServerScriptService", "CheckpointTest"],
                    "class_name": "Script" if mode == "no_module" else "ModuleScript", "child_count": 0,
                })
                if mode == "discover":
                    # Return the lexically later module first to exercise stable selection.
                    reply["result"]["nodes"][0]["child_count"] = 2
                    reply["result"]["nodes"].insert(1, {
                        "path": ["ServerScriptService", "LaterModule"],
                        "class_name": "ModuleScript", "child_count": 0,
                    })
            elif discover:
                assert packet["target"] == ["ServerScriptService", "CheckpointTest"]
                if mode == "module_class_changed":
                    reply["result"]["class_name"] = "Script"
            sequence += 1
            code, ack = post(server, "/v1/result", {
                "type": "result", "session_id": session, "sequence": sequence, "response": reply,
            })
            assert code == 200 and ack["type"] == "ack"
        result = future.result(timeout=3)

    expected = {
        "complete": ("completed", None, ["S1", "S2"], 2),
        "scope": ("blocked", "outside_read_scope", ["S1"], 2),
        "budget": ("budget_exhausted", "model_output_budget_exhausted", ["S1"], 1),
        "cancel": ("cancelled", None, ["S1"], 2),
        "question": ("blocked", "open_questions", [], 1),
        "implement": ("blocked", "unsupported_step", ["S1"], 1),
        "discover": ("completed", None, ["S1", "S2"], 0),
        "no_module": ("blocked", "no_module_observed", ["S1"], 0),
        "module_class_changed": ("blocked", "observed_module_changed", ["S1"], 0),
        "model_checkpoint_failure": ("blocked", "checkpoint_unavailable", ["S1"], 1),
        "decision_checkpoint_failure": ("blocked", "checkpoint_unavailable", [], 1),
    }[mode]
    status, reason, steps, calls = expected
    assert (result.status, result.reason, result.model_calls) == (status, reason, calls)
    assert result.model_output_tokens_reserved == calls * 512
    assert closed == list(range(1, calls + 1))
    assert operations == {
        "complete": ["studio.inspect_hierarchy", "studio.read_script"],
        "discover": ["studio.inspect_hierarchy", "studio.read_script"],
        "module_class_changed": ["studio.inspect_hierarchy", "studio.read_script"],
        "question": [],
        "decision_checkpoint_failure": [],
    }.get(mode, ["studio.inspect_hierarchy"])
    saved = InspectionCheckpointStore(tmp_path / "run.sqlite3").get(result.inspection.run_id)
    stored_outcome = ("unfinished", None) if mode.endswith("checkpoint_failure") else (status, reason)
    assert (saved["status"], saved["reason"]) == stored_outcome
    assert [row["step_id"] for row in saved["historical_steps"]] == steps
    assert saved["job_state"]["model_calls"] == calls
    assert saved["job_state"]["model_output_tokens_reserved"] == calls * 512
    assert saved["job_state"]["open_questions"] == (["Which target?"] if mode == "question" else [])
    assert [entry["operation"] for entry in saved["read_decisions"]] == operations
    assert "CheckpointTest" not in repr(saved)



@pytest.mark.parametrize("mode,code", [
    ("provider", "ollama_output_limit"), ("malformed_plan", "invalid_plan"),
    ("uncategorized", "model_generation_error"),
])
def test_planning_diagnostics_do_not_create_checkpoint_or_leak_text(tmp_path, mode, code):
    from app.llm.ollama_provider import OllamaFailureCode, OllamaProviderError
    from app.services.grounded_inspection_run import GroundedInspectionRun
    from app.storage.inspection_checkpoint_store import InspectionCheckpointStore

    closed = []

    class Model:
        def generate(self, prompt, system=None):
            if mode == "provider":
                raise OllamaProviderError("private model output", code=OllamaFailureCode.OUTPUT_LIMIT)
            if mode == "uncategorized":
                raise RuntimeError("private model output")
            return "private model output"

        def close(self):
            closed.append(True)

    bridge = StudioBridge()
    db = tmp_path / "new.sqlite3"
    run = GroundedInspectionRun(
        AutonomyPolicy(policy_from_config({})), StudioInspector(bridge), lambda *_: Model(),
    )
    result = run.run(
        "Inspect hierarchy", project_name="Local", root=("ServerScriptService",),
        checkpoint_store=InspectionCheckpointStore(db),
    )
    assert (result.status, result.reason, result.planning_failure) == ("blocked", "planning_failed", code)
    assert result.inspection is None and result.model_calls == 1
    assert closed == [True]
    assert not db.exists()
    assert "private model output" not in repr(result)
