# -----------------============================-----------------
# ROBLOXAI | STEP 17 LOOPBACK PREVIEW INTEGRATION TESTS
# File: server/tests/test_change_preview_http.py
# Version: 0.1.0
# Purpose: Validate source-preview preconditions through actual localhost
#          HTTP with a FAKE plugin. Does not use Roblox Studio or send writes.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
import http.client
import json
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.approval_service import ApprovalService
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangeConflictError, ChangePreviewService
from app.tools import studio_contract as c
from app.tools.studio_bridge import BridgeUnavailableError, LocalStudioBridgeServer, StudioBridge
from app.tools.studio_inspection import StudioInspector

TOKEN = "S" * 48
BASE = "local module={}\nreturn module\n"
PROPOSED = "local module={ok=true}\nreturn module\n"
TARGET = ("ServerScriptService", "CheckpointTest")


@pytest.fixture
def env():
    plan = DevelopmentPlan(1,"Safe preview",(),(),(
        PlanStep("S1","Inspect","Read old code","inspect",()),
        PlanStep("S2","Edit","Preview new code","implement",("S1",)),
    ))
    planner = Mock(); planner.create_plan.return_value = plan
    orch = Orchestrator(planner)
    approver = ApprovalService(orch)
    orch.attach_approval_service(approver)
    proposal = orch.propose("Preview safe source",project_name="Neon Arena")
    actions = ActionService(orch)
    packet = {"schema_version":1,"proposal_id":proposal.proposal_id,"step_id":"S2", "actions":[{
        "id":"A1","kind":"studio.replace_script_source","target":list(TARGET),
        "parameters":{"source":PROPOSED,"expected_sha256":hashlib.sha256(BASE.encode()).hexdigest()},
    }]}
    batch = actions.propose_actions(json.dumps(packet),proposal_id=proposal.proposal_id,step_id="S2")
    bridge = StudioBridge(pairing_token=TOKEN)
    listener = LocalStudioBridgeServer(bridge,port=0)
    listener.start()
    yield SimpleNamespace(bridge=bridge,listener=listener,
                          inspector=StudioInspector(bridge),
                          previews=ChangePreviewService(actions,orch),
                          batch=batch)
    listener.close()


def post(listener,route,packet,*,token=TOKEN,nonce=None):
    headers = {"X-RobloxAI-Token":token,"Content-Type":"application/json"}
    if nonce is not None:
        headers["X-RobloxAI-Nonce"] = nonce
    conn = http.client.HTTPConnection("127.0.0.1",listener.port,timeout=4)
    try:
        conn.request("POST",route,body=json.dumps(packet).encode(),headers=headers)
        response = conn.getresponse()
        return response.status,json.loads(response.read())
    finally:
        conn.close()


def paired(listener):
    status,response = post(listener,"/v1/connect",{
        "type":"hello","versions":[1],"capabilities":sorted(c.READ_OPERATIONS),
        "plugin_version":"0.2.0-step14-fake-preview",
    },nonce=str(uuid4()))
    assert status==200
    return response["session_id"]


def exchange(env,*,source=BASE,mode="ok"):
    """Pair, dispatch ONE real HTTP read, and return a strict receipt or error."""
    sid = paired(env.listener)
    observed = {}
    def client():
        try:
            observed["receipt"] = env.inspector.read_script(TARGET,timeout=1.0)
        except Exception as exc:
            observed["error"] = exc
    worker = threading.Thread(target=client)
    worker.start()
    for attempt in range(50):
        status,body = post(env.listener,"/v1/poll",{
            "type":"poll","session_id":sid,"sequence":attempt+1,
        })
        assert status==200
        if body["type"]=="request":
            break
        time.sleep(0.005)
    else:
        pytest.fail("Fake Studio peer never received the queued request")
    response = {"type":"response","version":1,"request_id":body["request_id"],
                "operation":"studio.read_script","status":"ok","error":None,
                "result":{"target":body["target"],"class_name":"ModuleScript",
                          "source":source,"sha256":hashlib.sha256(source.encode()).hexdigest()}}
    if mode=="bad_hash":
        response["result"]["sha256"]="0"*64
    if mode=="foreign_request":
        response["request_id"]=str(uuid4())
    status,detail = post(env.listener,"/v1/result",{
        "type":"result","session_id":sid,"sequence":attempt+2,
        "response":response,
    })
    worker.join(timeout=2)
    assert not worker.is_alive()
    return observed,status,detail


def test_real_http_pairing_allows_inert_script_preview(env):
    outcome,status,detail=exchange(env)
    assert status==200 and detail["type"]=="ack"
    read=outcome["receipt"]
    assert read.success and read.transport_authenticated and not read.independently_verified
    p=env.previews.prepare(env.batch.batch_id,"A1",read)
    assert p.expected_sha256==hashlib.sha256(BASE.encode()).hexdigest()
    assert p.proposed_sha256==hashlib.sha256(PROPOSED.encode()).hexdigest()
    assert p.can_execute is False


def test_real_http_source_change_blocks_preview(env):
    outcome,status,_=exchange(env,source="return {changed=true}")
    assert status==200
    with pytest.raises(ChangeConflictError):
        env.previews.prepare(env.batch.batch_id,"A1",outcome["receipt"])


@pytest.mark.parametrize("mode",["bad_hash","foreign_request"])
def test_corrupted_authenticated_http_results_rejected(env,mode):
    outcome,status,_=exchange(env,mode=mode)
    assert status==400
    assert "receipt" not in outcome
    assert "error" in outcome


def test_unpaired_studio_never_yields_a_preview(env):
    with pytest.raises(BridgeUnavailableError):
        env.inspector.read_script(TARGET,timeout=0.2)
    assert env.previews._previews=={}


def test_optional_backup_only_after_trusted_read_and_explicit_save(env,tmp_path):
    outcome,status,_=exchange(env)
    assert status==200
    preview=env.previews.prepare(env.batch.batch_id,"A1",outcome["receipt"])
    root=tmp_path/"private-backups";root.mkdir()
    vault=BackupVault(root)
    assert vault.list_ids()==()
    backup=vault.save(preview)
    assert backup.original_source==BASE
    assert backup.can_execute is False
    assert len(vault.list_ids())==1
