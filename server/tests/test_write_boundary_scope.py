# ============================================================================
# ROBLOXAI | STEP 18.5A EXACT-SCOPE BOUNDARY TESTS
# File: server/tests/test_write_boundary_scope.py
# Version: 0.1.0
# Purpose: Real trusted registries + verified plugin-reported read; no writes.
# ============================================================================

import hashlib
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import AutonomyPolicy, DEFAULT_ENABLED_OPERATIONS, policy_from_config
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangePreviewService
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.write_boundary_scope import (
    ExactWriteScope, ScopedWriteEvidence, WriteBoundaryError,
    compile_write_evidence, validate_identity,
)
from app.services.write_boundary_preflight import audited_write_preflight
from app.services.write_boundary_audit import WriteBoundaryAudit
from app.services.write_target_lock import StudioTargetLock
from app.tools import studio_contract
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector, InspectionReceipt

PROJECT = "DISPOSABLE_SANDBOX_LAB_ONLY"
TARGET = ("ServerStorage", "RobloxAI_CAS_Sandbox")
ORIGINAL = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }"
PROPOSED = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 2 }"


def make_receipt(source=ORIGINAL, target=TARGET, cls="ModuleScript", *, received_at=None):
    req = studio_contract.make_request("studio.read_script", target)
    response = studio_contract.decode_response(json.dumps({
        "type": "response", "version": 1, "request_id": req.request_id,
        "operation": "studio.read_script", "status": "ok", "error": None,
        "result": {"target": list(target), "class_name": cls,
                   "source": source, "sha256": hashlib.sha256(source.encode()).hexdigest()},
    }), expected_request=req)
    return InspectionReceipt(req, response, received_at or datetime.now(timezone.utc))


@pytest.fixture
def env(tmp_path):
    backup = tmp_path / "backup"; backup.mkdir()
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(1, "Exact scope candidate", (), (), (
        PlanStep("S1", "Design", "Bounded", "design", ()),
        PlanStep("S2", "Implement", "Bounded CAS", "implement", ()),
    ))
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch); orch.attach_approval_service(approvals)
    proposal = orch.propose("Exact candidate", project_name=PROJECT)
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch)
    auth = ActionAuthorizationService(actions, orch)
    config = {"assistant": {"require_approval": True, "autonomy": {
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | {"studio.replace_script_source"}),
        "writable_projects": [PROJECT],
    }}}
    policy = AutonomyPolicy(policy_from_config(config))
    gate = TrustedWriteDispatcher(previews, actions, orch, policy, auth, BackupVault(backup))
    payload = {"schema_version": 1, "proposal_id": proposal.proposal_id,
               "step_id": "S2", "actions": [{"id": "A1", "kind": "studio.replace_script_source",
               "target": list(TARGET), "parameters": {"source": PROPOSED,
               "expected_sha256": hashlib.sha256(ORIGINAL.encode()).hexdigest()}}]}
    batch = actions.propose_actions(json.dumps(payload), proposal_id=proposal.proposal_id, step_id="S2")
    preview = previews.prepare(batch.batch_id, "A1", make_receipt())
    scope = ExactWriteScope(project=PROJECT, target=TARGET, script_class="ModuleScript")
    inspector = StudioInspector(StudioBridge())
    inspector.read_script = lambda target, *, timeout=20: make_receipt(target=target)
    return SimpleNamespace(scope=scope, preview=preview, gate=gate, previews=previews,
                           auth=auth, orch=orch, approvals=approvals, proposal=proposal,
                           actions=actions, batch=batch, inspector=inspector)


def approve(env):
    req = env.orch.request_review(env.proposal.proposal_id, step_id="S2")
    view = env.orch.preview_review(env.proposal.proposal_id, req.request_id)
    env.orch.approve_review(env.proposal.proposal_id, req.request_id,
                            confirmation=view.approve_phrase,
                            reviewed_fingerprint=view.request.fingerprint)
    act = env.auth.request_action(env.batch.batch_id, "A1")
    shown = env.auth.preview(act.request_id)
    env.auth.authorize(act.request_id, confirmation=shown.authorize_phrase,
                       reviewed_action_fingerprint=shown.request.action_fingerprint,
                       reviewed_plan_fingerprint=shown.request.plan_fingerprint)


def compile_from_env(env, *, fresh=None, scope=None):
    return compile_write_evidence(gate=env.gate, previews=env.previews,
                                  preview_id=env.preview.preview_id,
                                  fresh_receipt=fresh or make_receipt(),
                                  scope=scope or env.scope)


@pytest.mark.parametrize("target", [(), ("ServerStorage",), ("Workspace", "Script"),
                                    ("ServerStorage", ".."), ("ServerStorage", "A/B"),
                                    ("ServerStorage", "A*"), ("ServerStorage", ""),
                                    ("ServerStorage", "A"*65), ["ServerStorage", "Safe"]])
def test_reject_noncanonical_target(target):
    with pytest.raises(WriteBoundaryError):
        ExactWriteScope(PROJECT, target, "ModuleScript")


@pytest.mark.parametrize("project", ["", "../prod", "a/b", ".", "..", "a" * 81, "\u202epath", 4])
def test_reject_invalid_project(project):
    with pytest.raises(WriteBoundaryError):
        ExactWriteScope(project, TARGET, "ModuleScript")


@pytest.mark.parametrize("klass", ["Folder", "", "Terrain", "script", None])
def test_reject_non_script_classes(klass):
    with pytest.raises(WriteBoundaryError):
        ExactWriteScope(PROJECT, TARGET, klass)


@pytest.mark.parametrize("limit", [0, -1, 65537, True, "12"])
def test_reject_invalid_byte_budget(limit):
    with pytest.raises(WriteBoundaryError):
        ExactWriteScope(PROJECT, TARGET, "ModuleScript", limit)


def test_scope_is_inert_and_exact():
    scope = ExactWriteScope(PROJECT, TARGET, "ModuleScript")
    assert not scope.grants_execution
    assert scope.project == PROJECT and scope.target == TARGET
    validate_identity(PROJECT, TARGET, "ModuleScript")


def test_no_plan_review_blocks_evidence(env):
    with pytest.raises((WriteBoundaryError, Exception)):
        compile_from_env(env)


def test_valid_approved_real_registry_produces_source_free_inert_evidence(env):
    approve(env)
    item = compile_from_env(env)
    assert type(item) is ScopedWriteEvidence and not item.grants_execution
    assert item.project == PROJECT and item.target == TARGET
    assert item.expected_sha256 == hashlib.sha256(ORIGINAL.encode()).hexdigest()
    assert item.proposed_sha256 == hashlib.sha256(PROPOSED.encode()).hexdigest()
    assert ORIGINAL not in repr(item) and PROPOSED not in repr(item)


def test_scope_mismatch_blocks_even_after_approvals(env):
    approve(env)
    other = ExactWriteScope("Different", TARGET, "ModuleScript")
    with pytest.raises(WriteBoundaryError, match="outside_exact_scope"):
        compile_from_env(env, scope=other)


def test_target_mismatch_blocks_even_after_approvals(env):
    approve(env)
    other = ExactWriteScope(PROJECT, ("ServerScriptService", "Unrelated"), "ModuleScript")
    with pytest.raises(WriteBoundaryError):
        compile_from_env(env, scope=other)


def test_class_mismatch_blocks(env):
    approve(env)
    other = ExactWriteScope(PROJECT, TARGET, "Script")
    with pytest.raises(WriteBoundaryError):
        compile_from_env(env, scope=other)


def test_source_size_blocks(env):
    approve(env)
    other = ExactWriteScope(PROJECT, TARGET, "ModuleScript", max_source_bytes=5)
    with pytest.raises(WriteBoundaryError, match="byte"):
        compile_from_env(env, scope=other)


def test_source_mutation_detected_even_with_preview_hash_unchanged(env):
    approve(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, proposed_source="do evil")
    with pytest.raises(Exception):
        compile_from_env(env)


def test_stale_source_fails(env):
    approve(env)
    with pytest.raises(Exception):
        compile_from_env(env, fresh=make_receipt("return {value=88}"))


def test_wrong_read_target_fails(env):
    approve(env)
    with pytest.raises(Exception):
        compile_from_env(env, fresh=make_receipt(target=("ServerStorage", "Wrong")))


def test_wrong_read_class_fails(env):
    approve(env)
    with pytest.raises(Exception):
        compile_from_env(env, fresh=make_receipt(cls="Script"))


def test_old_read_timestamp_fails(env):
    approve(env)
    with pytest.raises(Exception):
        compile_from_env(env, fresh=make_receipt(received_at=datetime.now(timezone.utc)-timedelta(hours=1)))


def test_reused_original_read_receipt_fails(env):
    approve(env)
    old_request = env.preview.observation_request_id
    new = make_receipt()
    with pytest.raises(Exception):
        compile_from_env(env, fresh=replace(new, request=replace(new.request, request_id=old_request)))


def test_audited_workflow_holds_lock_during_fresh_read_and_writes_no_studio(env, tmp_path):
    approve(env)
    locks = tmp_path / 'lock'; locks.mkdir()
    audits = tmp_path / 'audit'; audits.mkdir()
    target_lock = StudioTargetLock(locks, project=PROJECT, target=TARGET)
    original_read = env.inspector.read_script
    def check_lock(target, *, timeout=20):
        assert target_lock.held
        return original_read(target, timeout=timeout)
    env.inspector.read_script = check_lock
    archived = audited_write_preflight(gate=env.gate, previews=env.previews,
                    inspector=env.inspector, preview_id=env.preview.preview_id,
                    scope=env.scope, lock=target_lock, audit=WriteBoundaryAudit(audits))
    assert archived.state == 'inert_preflight_only' and not archived.grants_execution
    assert not target_lock.held
    assert len(tuple(audits.iterdir())) == 1


def test_mismatched_lock_rejected_before_any_read(env, tmp_path):
    locks = tmp_path / 'lock'; locks.mkdir()
    audits = tmp_path / 'audit'; audits.mkdir()
    other = StudioTargetLock(locks, project=PROJECT, target=('ServerStorage','Other'))
    with pytest.raises(WriteBoundaryError, match='mismatch'):
        audited_write_preflight(gate=env.gate, previews=env.previews, inspector=env.inspector,
                     preview_id=env.preview.preview_id, scope=env.scope, lock=other, audit=WriteBoundaryAudit(audits))


def test_wrong_service_objects_rejected(env):
    approve(env)
    with pytest.raises(WriteBoundaryError, match='trusted'):
        compile_write_evidence(gate=object(), previews=env.previews,
            preview_id=env.preview.preview_id, fresh_receipt=make_receipt(), scope=env.scope)
