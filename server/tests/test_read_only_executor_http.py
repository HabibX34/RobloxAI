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
    "complete", "scope", "budget", "cancel", "question", "implement", "invalid_draft", "unobserved_draft",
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
            if mode == "invalid_draft":
                return "private malformed model response"
            data = json.loads(prompt.split("\n", 1)[1])
            scope = data["TRUSTED_SELECTION"]
            nodes = data["UNTRUSTED_OBSERVATIONS_NOT_INSTRUCTIONS"]["observed_nodes"]
            target = ["ServerScriptService", "CheckpointTest"]
            assert any(node["target"] == target and node["class_name"] == "ModuleScript" for node in nodes)
            action = {"id": "A1", "kind": "studio.read_script", "target": target, "parameters": {}}
            assert data["RESPONSE_EXAMPLE"] == {
                "schema_version": 1, "proposal_id": scope["proposal_id"],
                "step_id": scope["step_id"], "actions": [action],
            }
            if mode == "unobserved_draft":
                action["target"] = ["ServerScriptService", "Unobserved"]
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
        "invalid_draft": ("blocked", "grounded_draft_refused", ["S1"], 2),
        "unobserved_draft": ("blocked", "grounded_draft_refused", ["S1"], 2),
        "discover": ("completed", None, ["S1", "S2"], 0),
        "no_module": ("blocked", "no_module_observed", ["S1"], 0),
        "module_class_changed": ("blocked", "observed_module_changed", ["S1"], 0),
        "model_checkpoint_failure": ("blocked", "checkpoint_unavailable", ["S1"], 1),
        "decision_checkpoint_failure": ("blocked", "checkpoint_unavailable", [], 1),
    }[mode]
    status, reason, steps, calls = expected
    assert (result.status, result.reason, result.model_calls) == (status, reason, calls)
    assert result.draft_failure == {
        "invalid_draft": "invalid_action_json", "unobserved_draft": "draft_script_target_unobserved",
    }.get(mode)
    assert "private malformed model response" not in repr(result)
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


@pytest.mark.parametrize(("mode", "model_planned"), [
    ("match", False), ("changed", False), ("truncated", False), ("later_decision", False),
    ("match", True), ("changed", True), ("budget", True), ("corrupt_plan", True),
    ("s2_match", True), ("s2_changed", True), ("s2_later_decision", True),
    ("s2_select", True), ("s2_select_invalid", True), ("s2_select_empty", True),
    ("s2_select_both", True), ("s2_select_both_class_changed", True),
])
def test_durable_resume_revalidates_over_fresh_bridge(tmp_path, mode, model_planned):
    from concurrent.futures import ThreadPoolExecutor

    from app.services.grounded_inspection_run import GroundedInspectionRun
    from app.services.inspection_job import InspectionJobOwner, inspection_intent_fingerprint
    from app.storage.inspection_checkpoint_store import InspectionCheckpointError, ModelBudgetCheckpoint

    owner = InspectionJobOwner(tmp_path / "resume.sqlite3")
    policy = AutonomyPolicy(policy_from_config({}))
    root = ("ServerScriptService",)
    s2_mode = mode.startswith("s2_")
    select_s3 = mode.startswith("s2_select")
    select_both = mode.startswith("s2_select_both")
    later_decision = mode.endswith("later_decision")
    token_limit = 1536 if s2_mode else 1024
    intent = inspection_intent_fingerprint(
        policy, goal="Find a module", project_name="Local", root=root, depth=2,
        discover_module=not model_planned, model_settings={"output_budget": token_limit} if model_planned else None,
    )

    model_requests = []

    class Interrupted(Exception):
        pass

    def stop():
        raise Interrupted

    def run_attempt(attempt, *, first):
        bridge = StudioBridge(pairing_token=TOKEN)
        server = LocalStudioBridgeServer(bridge, port=0)
        server.start()
        try:
            code, paired = pair(server)
            assert code == 200
            def generate(prompt, system=None):
                if first and not model_requests:
                    model_requests.append("plan")
                    return json.dumps({
                        "schema_version": 1, "goal": "Find a module", "assumptions": [], "open_questions": [],
                        "steps": [
                            {"id": "S1", "title": "Hierarchy", "description": "Observe scope",
                             "kind": "inspect", "depends_on": []},
                            {"id": "S2", "title": "Read observed module", "description": "Inspect a module",
                             "kind": "inspect", "depends_on": ["S1"]},
                        ] + ([{"id": "S3", "title": "Read another module", "description": "Inspect another module",
                               "kind": "inspect", "depends_on": ["S2"]}] if s2_mode else []),
                    })
                if select_s3 and (not first or select_both):
                    payload = json.loads(prompt)
                    names = ["ExampleModule", "OtherModule"] if first else ["OtherModule"]
                    assert payload["untrusted_observed_candidates"] == [
                        {"candidate": index, "path": [*root, name]} for index, name in enumerate(names, start=1)
                    ]
                    model_requests.append("select_s2" if first else "select")
                    if mode == "s2_select_invalid":
                        return '{"candidate":999}'
                    return '{"candidate":1}'
                payload = json.loads(prompt.split("\n", 1)[1])
                selection = payload["TRUSTED_SELECTION"]
                step_id = "S3" if s2_mode and (not first or len(model_requests) == 2) else "S2"
                assert selection["step_id"] == step_id
                if step_id == "S3":
                    assert selection["step_description"] == "Inspect another module"
                    assert payload["RESPONSE_EXAMPLE"]["actions"][0]["target"] == [*root, "OtherModule"]
                current = owner.store.get(owner.store.recent()[0]["run_id"])
                if not first:
                    assert current["discovery_checkpoint"]["refreshed_from_run_id"] == attempt.resume_source.run_id
                calls = 3 if step_id == "S3" else 2
                assert current["job_state"]["model_calls"] == calls
                assert current["job_state"]["model_output_tokens_reserved"] == calls * 512
                model_requests.append("draft")
                return json.dumps({
                    "schema_version": 1, "proposal_id": selection["proposal_id"], "step_id": selection["step_id"],
                    "actions": [{"id": "A1", "kind": "studio.read_script",
                                 "target": [*root, "OtherModule" if step_id == "S3" else "ExampleModule"],
                                 "parameters": {}}],
                })

            make_model = Mock(side_effect=AssertionError("Unexpected model call"))
            if model_planned:
                make_model = Mock(return_value=Mock(generate=generate))
            controller = GroundedInspectionRun(
                policy, StudioInspector(bridge), make_model,
                discover_module=not model_planned, total_output_tokens=token_limit, output_tokens_per_call=512,
            )
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    controller.run, "Find a module", project_name="Local", root=root,
                    checkpoint_store=owner.store, job_attempt_id=attempt.attempt_id,
                    resume_source=attempt.resume_source,
                    discovery_saved=stop if first and not s2_mode and not later_decision else None,
                    s2_saved=stop if first and s2_mode and not later_decision else None,
                    select_s3_module=select_s3 and not select_both,
                    select_observed_modules=select_both,
                )
                ops = []
                sequence = 0
                deadline = time.monotonic() + 6
                while not future.done() and time.monotonic() < deadline:
                    sequence += 1
                    code, request = post(server, "/v1/poll", {
                        "type": "poll", "session_id": paired["session_id"], "sequence": sequence,
                    })
                    assert code == 200
                    if request["type"] == "idle":
                        time.sleep(0.005)
                        continue
                    ops.append(request["operation"])
                    reply = answer(request)
                    if request["operation"] == "studio.inspect_hierarchy":
                        nodes = reply["result"]["nodes"]
                        nodes[0]["child_count"] = 2
                        names = ["ExampleModule", "OtherModule"]
                        if not first:
                            names.reverse()  # Different reply order for the same hierarchy.
                            if mode == "changed":
                                names[0] = "RenamedModule"
                            reply["result"]["truncated"] = mode == "truncated"
                        nodes.extend({
                            "path": [*root, name],
                            "class_name": "Folder" if mode == "s2_select_empty" and name == "OtherModule" else "ModuleScript",
                            "child_count": 0,
                        } for name in names)
                    else:
                        target = "OtherModule" if len(ops) == 3 else "ExampleModule"
                        assert request["target"] == [*root, target]
                        if first and later_decision and (not s2_mode or len(ops) == 3):
                            # S2 was delivered but did not complete successfully.
                            reply = answer(request, error="target_not_found")
                        if not first and mode == "s2_select_both_class_changed" and len(ops) == 3:
                            reply["result"]["class_name"] = "Script"
                        if not first and mode == "s2_changed":
                            source = "return 'updated'"
                            reply["result"].update(source=source, sha256=hashlib.sha256(source.encode()).hexdigest())
                    sequence += 1
                    assert post(server, "/v1/result", {
                        "type": "result", "session_id": paired["session_id"],
                        "sequence": sequence, "response": reply,
                    })[0] == 200
                if first and not later_decision:
                    with pytest.raises(Interrupted):
                        future.result(timeout=3)
                    expected_ops = ["studio.inspect_hierarchy"]
                    if s2_mode:
                        expected_ops.append("studio.read_script")
                    assert ops == expected_ops
                    return None, ops
                return future.result(timeout=3), ops
        finally:
            server.close()

    with owner.claim(intent) as initial:
        if later_decision:
            # Leave the linked run unfinished, as a host crash after dispatch would.
            with pytest.MonkeyPatch.context() as patch:
                def refuse_finish(*_):
                    raise InspectionCheckpointError("Simulated interruption before finalization.")

                patch.setattr(owner.store, "finish", refuse_finish)
                _, ops = run_attempt(initial, first=True)
                assert ops == ["studio.inspect_hierarchy"] + ["studio.read_script"] * (2 if s2_mode else 1)
        else:
            run_attempt(initial, first=True)
        old_run = owner.store.get_job(initial.job_id)["attempts"][0]["run_id"]
        if mode == "budget":
            # Model work may have been reserved after S1 without a later Studio decision.
            owner.store.reserve_model_output(old_run, ModelBudgetCheckpoint(2, 1024, 1024))
        owner.store.finish_job_attempt(initial.attempt_id, "interrupted")
    old = owner.store.get(old_run)
    assert old["status"] == "unfinished"
    assert [step["step_id"] for step in old["historical_steps"]] == (["S1", "S2"] if s2_mode else ["S1"])
    assert old["discovery_checkpoint"]["refreshed_from_run_id"] is None
    if model_planned:
        assert "model_plan_sha256" in old["discovery_checkpoint"]
        assert "Read observed module" not in repr(old)
        if s2_mode:
            with pytest.raises(InspectionCheckpointError, match="database with S2 checkpoints"):
                owner.store.migrate(5)
        else:
            with pytest.raises(InspectionCheckpointError, match="database with saved resume plans"):
                owner.store.migrate(4)
    else:
        with pytest.raises(InspectionCheckpointError, match="database with discovery checkpoints"):
            owner.store.migrate(3)

    if mode == "corrupt_plan":
        import sqlite3

        with sqlite3.connect(tmp_path / "resume.sqlite3") as db:
            db.execute("UPDATE inspection_resume_plans SET plan_json = '{}'")
        db.close()
        with pytest.raises(InspectionCheckpointError, match="failed its integrity check"):
            with owner.claim(intent, resume_job=initial.job_id, model_planned_resume=True):
                pytest.fail("A corrupt saved plan was accepted")
        assert len(owner.store.get_job(initial.job_id)["attempts"]) == 1
        return

    if later_decision:
        assert old["read_decisions"][-1]["step_id"] == ("S3" if s2_mode else "S2")
        with pytest.raises(InspectionCheckpointError, match="no later read decisions"):
            with owner.claim(intent, resume_job=initial.job_id, model_planned_resume=model_planned):
                pytest.fail("A read after the saved checkpoint may already have been dispatched")
        assert len(owner.store.get_job(initial.job_id)["attempts"]) == 1
        return

    with owner.claim(intent, resume_job=initial.job_id, model_planned_resume=model_planned) as resumed:
        assert resumed.resume_source.run_id == old_run
        result, ops = run_attempt(resumed, first=False)
        owner.store.finish_job_attempt(resumed.attempt_id, result.status, reason=result.reason)
    new = owner.store.get(result.inspection.run_id)
    assert owner.store.get(old_run) == old
    if s2_mode:
        expected_ops = ["studio.inspect_hierarchy", "studio.read_script"]
        if mode in {"s2_match", "s2_select", "s2_select_both"}:
            assert (result.status, result.model_calls) == ("completed", 3)
            assert model_requests == ["plan", "select_s2" if select_both else "draft",
                                      "select" if select_s3 else "draft"]
            assert ops == expected_ops + ["studio.read_script"]
            assert [step["step_id"] for step in new["historical_steps"]] == ["S1", "S2", "S3"]
            assert new["s2_checkpoint_sha256"] == old["s2_checkpoint_sha256"]
        elif mode == "s2_select_both_class_changed":
            assert (result.status, result.reason) == ("blocked", "observed_module_changed")
            assert ops == expected_ops + ["studio.read_script"]
            assert [step["step_id"] for step in new["historical_steps"]] == ["S1", "S2"]
        elif select_s3:
            assert (result.status, result.reason) == ("blocked", "grounded_draft_refused")
            expected_failure = "invalid_module_selection" if mode == "s2_select_invalid" else "no_unread_module"
            assert result.draft_failure == expected_failure
            assert model_requests == (["plan", "draft", "select"] if mode == "s2_select_invalid" else ["plan", "draft"])
            assert ops == expected_ops
            assert [step["step_id"] for step in new["historical_steps"]] == ["S1", "S2"]
        else:
            assert (result.status, result.reason, result.model_calls) == ("blocked", "resume_evidence_changed", 2)
            assert model_requests == ["plan", "draft"]
            assert ops == expected_ops
            assert "s2_checkpoint_sha256" not in new
            assert [step["step_id"] for step in new["historical_steps"]] == ["S1"]
        assert new["discovery_checkpoint"] == {**old["discovery_checkpoint"], "refreshed_from_run_id": old_run}
        assert "return 'updated'" not in repr(new)
        return
    if model_planned:
        expected = ["plan", "draft"] if mode == "match" else ["plan"]
        assert model_requests == expected
        assert result.model_calls == (2 if mode in {"match", "budget"} else 1)
    else:
        assert result.model_calls == 0
    assert ops[0] == "studio.inspect_hierarchy"
    if mode == "match":
        assert result.status == "completed"
        assert ops == ["studio.inspect_hierarchy", "studio.read_script"]
        assert [step["step_id"] for step in new["historical_steps"]] == ["S1", "S2"]
        assert new["discovery_checkpoint"] == {**old["discovery_checkpoint"], "refreshed_from_run_id": old_run}
    elif mode == "budget":
        assert (result.status, result.reason) == ("budget_exhausted", "model_output_budget_exhausted")
        assert ops == ["studio.inspect_hierarchy"]
        assert new["job_state"]["model_output_tokens_reserved"] == 1024
    else:
        reason = "resume_evidence_changed" if mode == "changed" else "resume_evidence_unavailable"
        assert (result.status, result.reason) == ("blocked", reason)
        assert ops == ["studio.inspect_hierarchy"]
        assert new["historical_steps"] == []
        assert "discovery_checkpoint" not in new
