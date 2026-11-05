# -----------------============================-----------------
# ROBLOXAI | TRUSTED READ-ONLY EXECUTOR UNIT TESTS
# File: server/tests/test_read_only_executor.py
# Version: 0.1.0  (development Step 15)
# Purpose: Verify exact read-only dispatch, grounded prerequisites, autonomy
#          budgets, stale actions, rejection, cancellations, and write denial.
# All observations are TEST-ONLY simulated plugin responses; no Studio edits.
# -----------------============================-----------------

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from app.assistant.planner import DevelopmentPlan, PlanStep
from app.assistant.orchestrator import Orchestrator
from app.services.action_service import ActionService
from app.services.autonomy_policy import AutonomyPolicy, AutonomyRunBudget, policy_from_config
from app.services.read_only_executor import (
    TrustedReadOnlyExecutor, ReadExecutionError, ReadPrerequisiteError,
)
from app.tools import studio_contract as c
from app.tools.studio_bridge import StudioBridge, BridgeTimeoutError
from app.tools.studio_inspection import StudioInspector, InspectionReceipt


PROJECT = "Neon Arena"


def setup(*, kinds=("inspect",), dependencies=None, require_approval=True, settings=None, max_records=250, open_questions=()):
    """Create authentic existing registries; only local Studio results are faked."""
    if dependencies is None:
        dependencies = tuple(() if i == 0 else (f"S{i}",) for i in range(len(kinds)))
    plan = DevelopmentPlan(schema_version=1, goal="Observe checkpoint Studio scripts",
        assumptions=(), open_questions=open_questions, steps=tuple(
            PlanStep(id=f"S{i+1}", title=f"Step {i+1}", description="Observe only",
                kind=kind, depends_on=dependencies[i])
            for i, kind in enumerate(kinds)
        ))
    fake = Mock(); fake.create_plan.return_value = plan
    orchestrator = Orchestrator(fake)
    proposal = orchestrator.propose("Inspect checkpoint scripts", project_name=PROJECT)
    service = ActionService(orchestrator)
    cfg={"assistant": {"require_approval": require_approval}}
    if settings:cfg["assistant"].update(settings)
    policy=AutonomyPolicy(policy_from_config(cfg))
    inspector=StudioInspector(StudioBridge(pairing_token="x"*48))
    executor=TrustedReadOnlyExecutor(service,orchestrator,policy,inspector,max_records=max_records)
    return proposal,service,orchestrator,policy,inspector,executor


def add(service, proposal, *, step="S1", kinds=("studio.inspect_hierarchy",), targets=None):
    """Make real ActionService model-format drafts using exact known IDs."""
    if targets is None:
        targets=[("ServerScriptService",)]*len(kinds)
    rows=[]
    for i,(kind,target) in enumerate(zip(kinds,targets),start=1):
        params=({"max_depth":2} if kind=="studio.inspect_hierarchy" else {}
            if kind=="studio.read_script" else
            {"source":"return {}", "expected_sha256":"0"*64})
        rows.append({"id":f"A{i}","kind":kind,"target":list(target),"parameters":params})
    data={"schema_version":1,"proposal_id":proposal.proposal_id,"step_id":step,"actions":rows}
    return service.propose_actions(json.dumps(data),proposal_id=proposal.proposal_id,step_id=step)


def reply(request, *, error=None):
    """Create a strict protocol-tested mock result tied to a fresh request."""
    response={"type":"response","version":1,"request_id":request.request_id,
        "operation":request.operation,"status":"error" if error else "ok", "result":None,"error":None}
    if error:
        response["error"]={"code":error,"message":"Simulated plugin read failure"}
    elif request.operation=="studio.inspect_hierarchy":
        root=list(request.target)
        response["result"]={"root":root,"truncated":False,"nodes":[
            {"path":root,"class_name":"ServerScriptService", "child_count":0}]}
    else:
        source="return { Enabled = true }"
        response["result"]={"target":list(request.target),"class_name":"ModuleScript",
            "source":source,"sha256":hashlib.sha256(source.encode()).hexdigest()}
    return InspectionReceipt(request=request,response=c.decode_response(json.dumps(response),expected_request=request),
                             received_at=datetime.now(timezone.utc))


def install_fake(monkeypatch, inspector, *, outcome=None, after=None):
    """Only fake the final Step14 read; all policy and plan checks are real."""
    calls=[]
    def read(operation,target,*,max_depth=None,timeout=15):
        request=c.make_request(operation,target,max_depth=max_depth)
        calls.append((request,timeout))
        if after is not None:after()
        if isinstance(outcome,Exception):raise outcome
        return reply(request,error=outcome)
    monkeypatch.setattr(inspector,"inspect",lambda target,*,max_depth,timeout=15:
        read("studio.inspect_hierarchy",target,max_depth=max_depth,timeout=timeout))
    monkeypatch.setattr(inspector,"read_script",lambda target,*,timeout=15:
        read("studio.read_script",target,timeout=timeout))
    return calls


@pytest.mark.parametrize("approval",[True,False])
@pytest.mark.parametrize("kind,target",[
    ("studio.inspect_hierarchy",("ServerScriptService",)),
    ("studio.read_script",("ServerScriptService","Checkpoint")),
])
def test_allowlisted_routine_reads_work_with_both_approval_settings(monkeypatch, approval, kind, target):
    p,s,o,policy,inspector,exe=setup(require_approval=approval)
    batch=add(s,p,kinds=(kind,),targets=(target,))
    calls=install_fake(monkeypatch,inspector)
    record=exe.execute(batch.batch_id,"A1")
    assert record.success and record.operation==kind
    assert record.target==target
    assert len(calls)==1 and calls[0][0].target==target
    assert record.receipt.transport_authenticated and not record.receipt.independently_verified
    assert not record.can_modify_studio
    assert exe.complete_inspect_step(p.proposal_id,"S1").action_count==1
    assert exe.step_completed(p.proposal_id,"S1")
    assert not policy.evaluate_studio_read_request(calls[0][0],project_name=PROJECT).can_execute


@pytest.mark.parametrize("error_code",["target_not_found","permission_denied","timeout","internal_error"])
def test_remote_errors_never_complete_step(monkeypatch,error_code):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    install_fake(monkeypatch,inspector,outcome=error_code)
    record=exe.execute(batch.batch_id,"A1")
    assert record.outcome=="reported_error" and not record.success
    assert record.reason==error_code
    with pytest.raises(ReadPrerequisiteError):exe.complete_inspect_step(p.proposal_id,"S1")


@pytest.mark.parametrize("exc",[BridgeTimeoutError("timed out"),c.StudioProtocolError("bad packet")])
def test_transport_and_protocol_failures_are_recorded(monkeypatch,exc):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    install_fake(monkeypatch,inspector,outcome=exc)
    record=exe.execute(batch.batch_id,"A1")
    assert record.outcome=="transport_error" and not record.success
    assert record.reason==type(exc).__name__
    with pytest.raises(ReadPrerequisiteError):exe.complete_inspect_step(p.proposal_id,"S1")


def test_no_exec_when_missing_selected_project(monkeypatch):
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    o._proposals[p.proposal_id]=replace(p,project_name=None)
    with pytest.raises(ReadExecutionError):exe.execute(batch.batch_id,"A1")
    assert not calls


def test_no_exec_if_action_is_write_even_when_approval_off_and_writes_enabled(monkeypatch):
    cfg={"autonomy":{"enabled_operations":["studio.inspect_hierarchy","studio.read_script","studio.replace_script_source"],
        "writable_projects":[PROJECT]}}
    p,s,o,pol,inspector,exe=setup(kinds=("implement",),require_approval=False,settings=cfg)
    batch=add(s,p,kinds=("studio.replace_script_source",),targets=(("ServerScriptService","Checkpoint"),))
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ReadExecutionError,match="write operations"):
        exe.execute(batch.batch_id,"A1")
    assert not calls and not exe.records()


@pytest.mark.parametrize("bad_id",["A2","",None,{},1])
def test_fake_action_ids_do_not_trigger_read(monkeypatch,bad_id):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ReadExecutionError):exe.execute(batch.batch_id,bad_id)
    assert not calls


@pytest.mark.parametrize("timeout",[0,-1,301,True,float('nan'),float('inf'),"15",None])
def test_invalid_timeout_fails_before_dispatch(monkeypatch,timeout):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ValueError):exe.execute(batch.batch_id,"A1",timeout=timeout)
    assert not calls


def test_step_dependency_refuses_to_read_before_completed_prereq(monkeypatch):
    p,s,o,pol,inspector,exe=setup(kinds=("inspect","inspect"))
    first=add(s,p,step="S1");second=add(s,p,step="S2")
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ReadPrerequisiteError):exe.execute(second.batch_id,"A1")
    assert not calls
    assert exe.execute(first.batch_id,"A1").success
    exe.complete_inspect_step(p.proposal_id,"S1")
    assert exe.execute(second.batch_id,"A1").success
    exe.complete_inspect_step(p.proposal_id,"S2")
    assert exe.step_completed(p.proposal_id,"S2")


def test_new_draft_invalidates_completion_and_its_dependents(monkeypatch):
    p,s,o,pol,inspector,exe=setup(kinds=("inspect","inspect"))
    first=add(s,p,step="S1");second=add(s,p,step="S2")
    install_fake(monkeypatch,inspector)
    exe.execute(first.batch_id,"A1");exe.complete_inspect_step(p.proposal_id,"S1")
    exe.execute(second.batch_id,"A1");exe.complete_inspect_step(p.proposal_id,"S2")
    assert exe.step_completed(p.proposal_id,"S2")
    add(s,p,step="S1")
    assert not exe.step_completed(p.proposal_id,"S1")
    assert not exe.step_completed(p.proposal_id,"S2")


def test_discarded_batch_invalidates_completion(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    install_fake(monkeypatch,inspector)
    exe.execute(batch.batch_id,"A1");exe.complete_inspect_step(p.proposal_id,"S1")
    s.discard_batch(batch.batch_id)
    assert not exe.step_completed(p.proposal_id,"S1")


def test_multiple_read_actions_must_all_succeed_for_completion(monkeypatch):
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p,kinds=("studio.inspect_hierarchy","studio.read_script"),targets=(
        ("ServerScriptService",),("ServerScriptService","Checkpoint")))
    install_fake(monkeypatch,inspector)
    exe.execute(batch.batch_id,"A1")
    with pytest.raises(ReadPrerequisiteError):exe.complete_inspect_step(p.proposal_id,"S1")
    exe.execute(batch.batch_id,"A2")
    assert exe.complete_inspect_step(p.proposal_id,"S1").action_count==2


def test_duplicate_execute_never_enqueues_second_read(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    exe.execute(batch.batch_id,"A1")
    with pytest.raises(ReadExecutionError,match="only once"):
        exe.execute(batch.batch_id,"A1")
    assert len(calls)==1


def test_cancel_before_execution_no_dispatch(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    exe.cancel()
    from app.services.autonomy_policy import AutonomyBudgetError
    with pytest.raises(AutonomyBudgetError):exe.execute(batch.batch_id,"A1")
    assert not calls


def test_cancel_during_inspection_invalidates_result(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    install_fake(monkeypatch,inspector,after=exe.cancel)
    result=exe.execute(batch.batch_id,"A1")
    assert result.outcome=="invalidated" and not result.success
    from app.services.autonomy_policy import AutonomyBudgetError
    with pytest.raises(AutonomyBudgetError):exe.complete_inspect_step(p.proposal_id,"S1")


def test_budget_action_limit_blocks_additional_read(monkeypatch):
    p,s,o,pol,inspector,exe=setup(settings={"autonomy":{"max_actions_per_run":1}})
    batch=add(s,p,kinds=("studio.inspect_hierarchy","studio.inspect_hierarchy"))
    calls=install_fake(monkeypatch,inspector)
    exe.execute(batch.batch_id,"A1")
    from app.services.autonomy_policy import AutonomyBudgetError
    with pytest.raises(AutonomyBudgetError):exe.execute(batch.batch_id,"A2")
    assert len(calls)==1


def test_record_limit_blocks_unbounded_history(monkeypatch):
    p,s,o,pol,inspector,exe=setup(max_records=1)
    batch=add(s,p,kinds=("studio.inspect_hierarchy","studio.inspect_hierarchy"))
    calls=install_fake(monkeypatch,inspector)
    exe.execute(batch.batch_id,"A1")
    with pytest.raises(ReadExecutionError,match="receipt limit"):
        exe.execute(batch.batch_id,"A2")
    assert len(calls)==1


@pytest.mark.parametrize("step_kind",["design","implement","test","review"])
def test_noninspect_steps_cannot_claim_completion(monkeypatch,step_kind):
    p,s,o,pol,inspector,exe=setup(kinds=(step_kind,))
    batch=add(s,p)
    install_fake(monkeypatch,inspector)
    assert exe.execute(batch.batch_id,"A1").success
    with pytest.raises(ReadPrerequisiteError,match="INSPECT"):
        exe.complete_inspect_step(p.proposal_id,"S1")


def test_plan_change_blocks_read_even_if_draft_registered(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    o._proposals[p.proposal_id]=replace(p,project_name="another-project")
    with pytest.raises(ReadExecutionError):exe.execute(batch.batch_id,"A1")
    assert not calls


def test_modified_action_fingerprint_blocks_read(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    s._batches[batch.batch_id]=replace(batch,action_fingerprint="0"*64)
    with pytest.raises(ReadExecutionError,match="fingerprint"):
        exe.execute(batch.batch_id,"A1")
    assert not calls


def test_policy_operation_disabled_blocks_read(monkeypatch):
    p,s,o,pol,inspector,exe=setup(settings={"autonomy":{"enabled_operations":["workflow.plan"]}})
    batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ReadExecutionError,match="policy"):
        exe.execute(batch.batch_id,"A1")
    assert not calls


def test_stale_or_missing_parent_proposal_blocks_read(monkeypatch):
    p,s,o,pol,inspector,exe=setup();batch=add(s,p)
    calls=install_fake(monkeypatch,inspector)
    o.discard_proposal(p.proposal_id)
    with pytest.raises(ReadExecutionError):exe.execute(batch.batch_id,"A1")
    assert not calls


def test_exact_inspector_instance_required():
    p,s,o,pol,inspector,exe=setup()
    with pytest.raises(TypeError):TrustedReadOnlyExecutor(s,o,pol,object())


def test_foreign_orchestrator_rejected():
    p,s,o,pol,inspector,exe=setup()
    other=Orchestrator(Mock())
    with pytest.raises(ReadExecutionError):TrustedReadOnlyExecutor(s,other,pol,inspector)


def test_mismatched_budget_policy_is_rejected():
    p,s,o,pol,inspector,exe=setup()
    other=AutonomyRunBudget(policy_from_config({"assistant":{"require_approval":False}}))
    with pytest.raises(ReadExecutionError):TrustedReadOnlyExecutor(s,o,pol,inspector,budget=other)


def test_no_write_or_arbitrary_eval_entrypoint():
    for item in ("replace_script","delete_instance","run_luau","shell","execute_model_text","authorize"):
        assert not hasattr(TrustedReadOnlyExecutor,item)

# ============================================================
# Review, in-flight state changes, and tampered receipt hardening
# ============================================================

def test_human_rejection_blocks_even_a_routine_read(monkeypatch):
    """An explicit human refusal must not be bypassed by unattended policy."""
    from app.services.approval_service import ApprovalService
    p,s,o,pol,inspector,exe=setup()
    store=ApprovalService(o)
    o.attach_approval_service(store)
    batch=add(s,p)
    req=o.request_review(p.proposal_id)
    preview=o.preview_review(p.proposal_id,req.request_id)
    o.reject_review(p.proposal_id,req.request_id,confirmation=preview.reject_phrase)
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ReadExecutionError,match="human review"):
        exe.execute(batch.batch_id,"A1")
    assert not calls


def test_pending_human_review_blocks_until_resolved(monkeypatch):
    """An outstanding review never silently means approval."""
    from app.services.approval_service import ApprovalService
    p,s,o,pol,inspector,exe=setup()
    store=ApprovalService(o)
    o.attach_approval_service(store)
    batch=add(s,p)
    o.request_review(p.proposal_id)
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(ReadExecutionError,match="human review"):
        exe.execute(batch.batch_id,"A1")
    assert not calls


def test_human_approval_is_not_required_for_unreviewed_routine_read(monkeypatch):
    """No per-read prompt is needed when no human review was requested."""
    from app.services.approval_service import ApprovalService
    p,s,o,pol,inspector,exe=setup()
    o.attach_approval_service(ApprovalService(o))
    batch=add(s,p)
    install_fake(monkeypatch,inspector)
    assert exe.execute(batch.batch_id,"A1").success


def test_cancelled_budget_invalidates_finished_step_state(monkeypatch):
    """Cancel means no future claims of current run completion."""
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p)
    install_fake(monkeypatch,inspector)
    exe.execute(batch.batch_id,"A1")
    exe.complete_inspect_step(p.proposal_id,"S1")
    exe.cancel()
    assert exe.budget.snapshot().cancelled
    # A previously successful read remains an immutable historical receipt,
    # but the run cannot execute new work; it does not become a write grant.
    assert not exe.records()[0].can_modify_studio


def test_changing_parent_plan_during_a_read_invalidates_result(monkeypatch):
    """An observed result must still match the exact plan at its finish."""
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p)
    def drift():
        o._proposals[p.proposal_id]=replace(p,project_name="A different game")
    install_fake(monkeypatch,inspector,after=drift)
    result=exe.execute(batch.batch_id,"A1")
    assert result.outcome=="invalidated" and not result.success


def test_changing_policy_during_a_read_invalidates_result(monkeypatch):
    """An old permit-like policy result must never be reused after reconfig."""
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p)
    def drift():
        exe._policy=AutonomyPolicy(policy_from_config({
            "assistant":{"require_approval":True,"autonomy":{"enabled_operations":[]}},
        }))
    install_fake(monkeypatch,inspector,after=drift)
    result=exe.execute(batch.batch_id,"A1")
    assert result.outcome=="invalidated" and not result.success


def test_inspector_request_wrong_target_does_not_count_as_success(monkeypatch):
    """Even an ill-behaved read facade cannot substitute another target."""
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p)
    def wrong(target,*,max_depth,timeout):
        request=c.make_request("studio.inspect_hierarchy",("Workspace",),max_depth=max_depth)
        return reply(request)
    monkeypatch.setattr(inspector,"inspect",wrong)
    record=exe.execute(batch.batch_id,"A1")
    assert record.outcome=="transport_error" and not record.success


def test_malicious_read_draft_with_hidden_source_rejected(monkeypatch):
    """Re-validate model-like immutable actions at the trusted boundary."""
    p,s,o,pol,inspector,exe=setup()
    batch=add(s,p)
    forged=replace(batch.actions[0],source="print('unauthorized')")
    from app.services.action_service import _actions_digest
    altered=replace(batch,actions=(forged,),
        action_fingerprint=_actions_digest((forged,),proposal_id=p.proposal_id,step_id="S1"))
    s._batches[batch.batch_id]=altered
    calls=install_fake(monkeypatch,inspector)
    with pytest.raises(c.StudioProtocolError):exe.execute(batch.batch_id,"A1")
    assert not calls


@pytest.mark.parametrize("require_approval", [True, False])
def test_run_inspection_plan_completes_dependencies_once(monkeypatch, require_approval):
    proposal, actions, _, _, inspector, executor = setup(
        kinds=("inspect", "inspect"), require_approval=require_approval,
    )
    add(actions, proposal)
    add(actions, proposal, step="S2", kinds=("studio.read_script",),
        targets=[("ServerScriptService", "Checkpoint")])
    calls = install_fake(monkeypatch, inspector)

    result = executor.run_inspection_plan(proposal.proposal_id)
    assert result.status == "completed"
    assert result.stopped_at is None
    assert [step.step_id for step in result.completions] == ["S1", "S2"]
    assert [request.operation for request, _ in calls] == [
        "studio.inspect_hierarchy", "studio.read_script",
    ]
    assert "return { Enabled = true }" not in repr(result)

    repeated = executor.run_inspection_plan(proposal.proposal_id)
    assert repeated.status == "completed"
    assert repeated.budget.actions_reserved == 2
    assert len(calls) == 2


def test_run_stops_at_implementation_step(monkeypatch):
    proposal, actions, _, _, inspector, executor = setup(kinds=("inspect", "implement"))
    add(actions, proposal)
    add(actions, proposal, step="S2", kinds=("studio.replace_script_source",),
        targets=[("ServerScriptService", "Checkpoint")])
    calls = install_fake(monkeypatch, inspector)

    result = executor.run_inspection_plan(proposal.proposal_id)
    assert (result.status, result.reason, result.stopped_at) == ("blocked", "unsupported_step", "S2")
    assert [step.step_id for step in result.completions] == ["S1"]
    assert len(calls) == 1


@pytest.mark.parametrize("fault", ["read_error", "cancel", "draft_added", "action_limit"])
def test_run_stops_before_dependent_read(monkeypatch, fault):
    settings = {"autonomy": {"max_actions_per_run": 1}} if fault == "action_limit" else None
    proposal, actions, _, _, inspector, executor = setup(kinds=("inspect", "inspect"), settings=settings)
    add(actions, proposal)
    add(actions, proposal, step="S2")

    after = {"cancel": executor.cancel, "draft_added": lambda: add(actions, proposal)}.get(fault)
    calls = install_fake(monkeypatch, inspector, after=after,
                         outcome="target_not_found" if fault == "read_error" else None)
    result = executor.run_inspection_plan(proposal.proposal_id)

    expected = {
        "read_error": ("failed", "S1", []),
        "cancel": ("cancelled", "S1", []),
        "draft_added": ("blocked", "S1", []),
        "action_limit": ("budget_exhausted", "S2", ["S1"]),
    }[fault]
    assert (result.status, result.stopped_at, [step.step_id for step in result.completions]) == expected
    assert len(calls) == 1
    assert not executor.step_completed(proposal.proposal_id, "S2")


def test_run_with_open_questions_performs_no_reads(monkeypatch):
    proposal, actions, _, _, inspector, executor = setup(open_questions=("Which scope?",))
    add(actions, proposal)
    calls = install_fake(monkeypatch, inspector)

    result = executor.run_inspection_plan(proposal.proposal_id)
    assert (result.status, result.reason, result.completions) == ("blocked", "open_questions", ())
    assert not calls


def test_shared_dependencies_are_checked_without_expanding_every_path(monkeypatch):
    steps = 12
    dependencies = tuple(tuple(f"S{i + 1}" for i in range(index)) for index in range(steps))
    proposal, actions, _, _, inspector, executor = setup(
        kinds=("inspect",) * steps, dependencies=dependencies,
    )
    batches = [add(actions, proposal, step=f"S{i + 1}") for i in range(steps)]
    install_fake(monkeypatch, inspector)
    assert executor.run_inspection_plan(proposal.proposal_id).status == "completed"

    original = executor._manifest
    checks = 0

    def counted(*args):
        nonlocal checks
        checks += 1
        return original(*args)

    monkeypatch.setattr(executor, "_manifest", counted)
    assert executor.step_completed(proposal.proposal_id, "S12")
    assert checks <= steps * 2

    # Memoization lasts only for the walk. Removing an earlier draft must
    # still invalidate a descendant on the next call.
    actions.discard_batch(batches[0].batch_id)
    assert not executor.step_completed(proposal.proposal_id, "S12")


def test_checkpoint_retains_first_step_and_safe_read_error(monkeypatch, tmp_path):
    from app.storage.inspection_checkpoint_store import InspectionCheckpointStore

    proposal, actions, _, _, inspector, executor = setup(kinds=("inspect", "inspect"))
    add(actions, proposal)
    add(actions, proposal, step="S2", kinds=("studio.read_script",),
        targets=[("ServerScriptService", "MissingPrivateScript")])
    install_fake(monkeypatch, inspector)
    monkeypatch.setattr(inspector, "read_script", lambda target, *, timeout:
        reply(c.make_request("studio.read_script", target), error="target_not_found"))

    path = tmp_path / "inspection.sqlite3"
    result = executor.run_inspection_plan(proposal.proposal_id, checkpoint_store=InspectionCheckpointStore(path))
    assert (result.status, result.stopped_at, result.read_failure) == ("failed", "S2", "target_not_found")
    saved = InspectionCheckpointStore(path).get(result.run_id)
    assert saved["status"] == "failed"
    assert saved["read_failure"] == "target_not_found"
    assert [row["step_id"] for row in saved["historical_steps"]] == ["S1"]
    assert "MissingPrivateScript" not in repr(saved)
    assert "Simulated plugin read failure" not in repr(saved)


def test_checkpoint_write_failure_stops_before_next_read(monkeypatch, tmp_path):
    from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore

    proposal, actions, _, _, inspector, executor = setup(kinds=("inspect", "inspect"))
    add(actions, proposal)
    add(actions, proposal, step="S2")
    calls = install_fake(monkeypatch, inspector)
    store = InspectionCheckpointStore(tmp_path / "inspection.sqlite3")

    def fail(*_):
        raise InspectionCheckpointError("Cannot persist step")

    monkeypatch.setattr(store, "save_step", fail)
    result = executor.run_inspection_plan(proposal.proposal_id, checkpoint_store=store)
    assert (result.status, result.reason, result.stopped_at) == ("blocked", "checkpoint_unavailable", "S1")
    assert len(calls) == 1
    assert store.get(result.run_id)["status"] == "unfinished"
    assert not store.get(result.run_id)["historical_steps"]
