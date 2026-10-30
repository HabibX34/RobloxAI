# -----------------============================-----------------
# ROBLOXAI | GROUNDED DRAFTING REAL LOCAL HTTP INTEGRATION TESTS
# File: server/tests/test_grounded_action_http.py
# Version: 0.1.0  (development Step 16)
# Purpose: Authenticate a fake plugin over REAL loopback HTTP, obtain a
#          hierarchy observation, draft an evidence-grounded next read, and
#          ensure only the trusted Step 15 executor sends the chosen action.
# Security: No real Roblox Studio, Ollama, script writes or project changes.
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
from app.services.grounded_action_service import GroundedActionService, GroundedGenerationError
from app.services.read_only_executor import TrustedReadOnlyExecutor, ReadPrerequisiteError
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
from app.tools.studio_inspection import StudioInspector
from app.tools import studio_contract as contract

TOKEN="K"*48
TARGET=("ServerScriptService","CheckpointTest")
SOURCE="return { Enabled = true }"
_LAST_SEQUENCE = {}


@pytest.fixture
def local_bridge():
    """Allocate a fresh local OS port and close it after every test."""
    bridge=StudioBridge(pairing_token=TOKEN)
    server=LocalStudioBridgeServer(bridge,port=0)
    server.start()
    try:
        yield bridge,server
    finally:
        server.close()


def post(server,endpoint,data,*,nonce=None):
    """Send real HTTP as the test-only local Studio peer."""
    headers={"Content-Type":"application/json","X-RobloxAI-Token":TOKEN}
    if nonce:headers["X-RobloxAI-Nonce"]=nonce
    client=http.client.HTTPConnection("127.0.0.1",server.port,timeout=3)
    try:
        client.request("POST",endpoint,body=json.dumps(data).encode(),headers=headers)
        response=client.getresponse()
        return response.status,json.loads(response.read())
    finally:
        client.close()


def start_session(server):
    """Negotiate exactly the read-only Step-11 capabilities."""
    status,body=post(server,"/v1/connect",{
        "type":"hello","versions":[1],"capabilities":sorted(contract.READ_OPERATIONS),
        "plugin_version":"0.2.0-step16-integration-test",
    },nonce=str(uuid4()))
    assert status==200
    _LAST_SEQUENCE[body["session_id"]] = 0
    return body["session_id"]


def context(bridge,*, approval=True):
    """All non-Studio services are the actual existing implementations."""
    plan=DevelopmentPlan(schema_version=1,goal="Inspect checkpoint module",assumptions=(),open_questions=(),
        steps=(
            PlanStep("S1","Inspect service","List observed nodes","inspect",()),
            PlanStep("S2","Read known module","Read source by verified path","inspect",("S1",)),
        ))
    fake_planner=Mock();fake_planner.create_plan.return_value=plan
    orchestrator=Orchestrator(fake_planner)
    proposal=orchestrator.propose("Read checkpoint safely",project_name="Neon Arena")
    actions=ActionService(orchestrator)
    policy=AutonomyPolicy(policy_from_config({"assistant":{"require_approval":approval}}))
    executor=TrustedReadOnlyExecutor(actions,orchestrator,policy,StudioInspector(bridge))
    provider=Mock()
    drafter=GroundedActionService(actions,orchestrator,executor,provider)
    return proposal,actions,executor,provider,drafter


def proposed(proposal,step,kind,target):
    """Build strict pre-validation action JSON, never actual Luau commands."""
    return json.dumps({"schema_version":1,"proposal_id":proposal.proposal_id,"step_id":step,
        "actions":[{"id":"A1","kind":kind,"target":list(target),
            "parameters":{"max_depth":2} if kind=="studio.inspect_hierarchy" else {}}]})


def plugin_result(request,*,missing=False):
    """Match exact request IDs, and report actual simulated target metadata."""
    p={"type":"response","version":1,"request_id":request["request_id"],
       "operation":request["operation"],"status":"ok","result":None,"error":None}
    if missing:
        p.update(status="error",error={"code":"target_not_found","message":"Not found in test place"})
    elif request["operation"]=="studio.inspect_hierarchy":
        root=request["target"]
        p["result"]={"root":root,"truncated":False,"nodes":[
            {"path":root,"class_name":"ServerScriptService","child_count":1},
            {"path":list(TARGET),"class_name":"ModuleScript","child_count":0},
        ]}
    else:
        p["result"]={"target":request["target"],"class_name":"ModuleScript",
           "source":SOURCE,"sha256":hashlib.sha256(SOURCE.encode()).hexdigest()}
    return p


def dispatch(executor,server,session,batch,*,missing=False):
    """Wait for executor's outbound read and provide a real HTTP result."""
    result={}
    def run():
        try:result["record"]=executor.execute(batch.batch_id,"A1",timeout=1.5)
        except Exception as exc:result["exception"]=exc
    thread=threading.Thread(target=run)
    thread.start()
    request=None
    for index in range(100):
        status,response=post(server,"/v1/poll",{
            "type":"poll","session_id":session,"sequence":_LAST_SEQUENCE[session]+index+1,
        })
        assert status==200
        if response["type"]=="request":
            request=response; seq=_LAST_SEQUENCE[session]+index+2
            break
        time.sleep(0.003)
    if request is None:
        thread.join(timeout=3)
        pytest.fail(f"No read request was queued by trusted executor: {list(result)}")
    status,ack=post(server,"/v1/result",{
        "type":"result","session_id":session,"sequence":seq,
        "response":plugin_result(request,missing=missing),
    })
    _LAST_SEQUENCE[session] = seq
    thread.join(timeout=3)
    assert not thread.is_alive() and status==200 and ack["type"]=="ack"
    assert "exception" not in result
    return result["record"]


def first_inspection(p,a,e,server,session):
    """Run a trusted root inspection and complete S1 before drafting S2."""
    batch=a.propose_actions(proposed(p,"S1","studio.inspect_hierarchy",("ServerScriptService",)),
        proposal_id=p.proposal_id,step_id="S1")
    record=dispatch(e,server,session,batch)
    assert record.success
    e.complete_inspect_step(p.proposal_id,"S1")
    return record


@pytest.mark.parametrize("approval",[True,False])
def test_real_local_http_grounded_read_workflow(local_bridge,approval):
    bridge,server=local_bridge
    session=start_session(server)
    p,a,e,provider,d= context(bridge,approval=approval)
    root=first_inspection(p,a,e,server,session)
    assert root.receipt.hierarchy.nodes[1].path==TARGET
    provider.generate.return_value=proposed(p,"S2","studio.read_script",TARGET)
    candidate=d.propose(p.proposal_id,"S2",goal="Inspect known checkpoint module")
    assert candidate.evidence_request_ids==(root.receipt.request.request_id,)
    assert not candidate.can_execute and len(e.records())==1
    # Only a trusted controller can authorize dispatch through executor.
    second=dispatch(e,server,session,candidate.batch)
    assert second.success and second.receipt.source_sha256_validated
    assert second.receipt.script.source==SOURCE
    e.complete_inspect_step(p.proposal_id,"S2")
    assert e.step_completed(p.proposal_id,"S2")


def test_http_hierarchy_does_not_allow_fabricated_script_read(local_bridge):
    bridge,server=local_bridge;session=start_session(server)
    p,a,e,provider,d=context(bridge)
    first_inspection(p,a,e,server,session)
    provider.generate.return_value=proposed(p,"S2","studio.read_script",("ServerScriptService","NotThere"))
    with pytest.raises(GroundedGenerationError,match="not observed"):
        d.propose(p.proposal_id,"S2",goal="Find module")
    assert len(e.records())==1 and len(a.list_batches())==1


def test_http_transport_refuses_script_mutation_proposal(local_bridge):
    bridge,server=local_bridge;session=start_session(server)
    p,a,e,provider,d=context(bridge)
    first_inspection(p,a,e,server,session)
    # No dispatch path accepts writes; invalid ActionService schema is blocked.
    candidate=proposed(p,"S2","studio.replace_script_source",TARGET)
    provider.generate.return_value=candidate
    with pytest.raises(GroundedGenerationError):
        d.propose(p.proposal_id,"S2",goal="Read only")
    assert len(e.records())==1


def test_bad_remote_result_cannot_ground_new_step(local_bridge):
    bridge,server=local_bridge;session=start_session(server)
    p,a,e,provider,d=context(bridge)
    batch=a.propose_actions(proposed(p,"S1","studio.inspect_hierarchy",("ServerScriptService",)),
        proposal_id=p.proposal_id,step_id="S1")
    record=dispatch(e,server,session,batch,missing=True)
    assert not record.success
    assert d.evidence(p.proposal_id).nodes==()
    with pytest.raises(ReadPrerequisiteError):e.complete_inspect_step(p.proposal_id,"S1")


def test_empty_remote_plugin_does_not_create_grounded_evidence(local_bridge):
    bridge,server=local_bridge
    p,a,e,provider,d=context(bridge)
    snapshot=d.evidence(p.proposal_id)
    assert snapshot.request_ids==() and snapshot.nodes==()
    assert not bridge.connected
    assert not e.records()
