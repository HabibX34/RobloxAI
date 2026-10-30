# -----------------============================-----------------
# ROBLOXAI | STEP 18 TRUSTED WRITE GATE TESTS (NO STUDIO WRITES)
# File: server/tests/test_trusted_write_dispatcher.py
# Version: 0.1.0
# Purpose: Verify policy, approval, backup-first and simulated CAS conflicts.
# -----------------============================-----------------
from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import (
    AutonomyPolicy, AutonomyRunBudget, TrustedWorkScope, policy_from_config,
    DEFAULT_ENABLED_OPERATIONS, AutonomyBudgetError,
)
from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangePreviewService, PreviewError
from app.services.trusted_write_dispatcher import (
    TrustedWriteDispatcher, SimulatedCASStore, SimulatedWriteRecord,
    WriteGateDecision, WriteGateError, SimulatedWriteConflict,
)
from app.tools import studio_contract as c
from app.tools.studio_inspection import InspectionReceipt

TARGET = ("ServerScriptService", "CheckpointTest")
OLD = "local module = {}\n\nreturn module\n"
NEW = "local module = {Enabled = true}\n\nreturn module\n"
BASE = hashlib.sha256(OLD.encode()).hexdigest()


def receipt(source=OLD, *, target=TARGET, when=None, request_id=None):
    """Construct a genuine decoder-checked response, not raw fake evidence."""
    req = c.make_request("studio.read_script", target)
    packet = {"type": "response", "version": 1, "request_id": req.request_id,
              "operation": "studio.read_script", "status": "ok", "error": None,
              "result": {"target": list(target), "class_name": "ModuleScript",
                         "source": source, "sha256": hashlib.sha256(source.encode()).hexdigest()}}
    res = c.decode_response(json.dumps(packet), expected_request=req)
    return InspectionReceipt(req, res, when or datetime.now(timezone.utc))


def make_ctx(tmp_path, *, approval=False, enabled=True, project_enabled=True,
             scoped=False, second_step=False, with_backup=True):
    planner = Mock()
    steps = (PlanStep("S1", "Inspect", "Read baseline", "inspect", ()),
             PlanStep("S2", "Implement", "Draft exact source", "implement", ("S1",))) if second_step else (
             PlanStep("S1", "Design", "Design source edit", "design", ()),
             PlanStep("S2", "Implement", "Draft exact source", "implement", ()),)
    planner.create_plan.return_value = DevelopmentPlan(1, "Demo exact source edit", (), (), steps)
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose("Demo", project_name="Neon Arena")
    actions = ActionService(orch)
    payload = {"schema_version": 1, "proposal_id": proposal.proposal_id,
               "step_id": "S2", "actions": [{"id": "A1",
               "kind": "studio.replace_script_source", "target": list(TARGET),
               "parameters": {"source": NEW, "expected_sha256": BASE}}]}
    batch = actions.propose_actions(json.dumps(payload), proposal_id=proposal.proposal_id, step_id="S2")
    previews = ChangePreviewService(actions, orch)
    p = previews.prepare(batch.batch_id, "A1", receipt())
    registry = ActionAuthorizationService(actions, orch)
    enabled_ops = DEFAULT_ENABLED_OPERATIONS | ({"studio.replace_script_source"} if enabled else set())
    cfg = {"assistant": {"require_approval": approval, "autonomy": {
        "enabled_operations": sorted(enabled_ops),
        "writable_projects": ["Neon Arena"] if project_enabled else [],
        "max_actions_per_run": 30,
    }}}
    now = datetime.now(timezone.utc)
    scopes = (TrustedWorkScope("reviewed-scope", "Neon Arena",
                              "studio.replace_script_source", TARGET,
                              now + timedelta(minutes=10)),) if scoped else ()
    policy = AutonomyPolicy(policy_from_config(cfg), trusted_scopes=scopes)
    (tmp_path / "off_git_private_backups").mkdir(exist_ok=True)
    vault = BackupVault(tmp_path / "off_git_private_backups") if with_backup else None
    simulator = SimulatedCASStore(TARGET, OLD)
    d = TrustedWriteDispatcher(previews, actions, orch, policy, registry, vault)
    return SimpleNamespace(d=d, previews=previews, actions=actions, orch=orch,
                           proposal=proposal, batch=batch, p=p, registry=registry,
                           policy=policy, simulator=simulator, vault=vault,
                           approvals=approvals)


def latest_receipt(ctx):
    return receipt(when=datetime.now(timezone.utc))


def approve_plan(ctx):
    req = ctx.orch.request_review(ctx.proposal.proposal_id, step_id="S2")
    show = ctx.orch.preview_review(ctx.proposal.proposal_id, req.request_id)
    ctx.orch.approve_review(ctx.proposal.proposal_id, req.request_id,
                           confirmation=show.approve_phrase,
                           reviewed_fingerprint=show.request.fingerprint)


def authorize_action(ctx):
    approve_plan(ctx)
    req = ctx.registry.request_action(ctx.batch.batch_id, "A1")
    shown = ctx.registry.preview(req.request_id)
    ctx.registry.authorize(req.request_id, confirmation=shown.authorize_phrase,
                           reviewed_action_fingerprint=shown.request.action_fingerprint,
                           reviewed_plan_fingerprint=shown.request.plan_fingerprint)
    return req


def test_no_studio_port_is_available(tmp_path):
    p = make_ctx(tmp_path)
    assert not hasattr(p.d, "execute")
    assert not hasattr(p.d, "dispatch_to_studio")
    assert not hasattr(p.d, "write_studio")
    assert p.d.preflight(p.p.preview_id).can_execute_studio is False
    assert p.d.preflight(p.p.preview_id).outcome == "eligible"


def test_in_memory_simulation_is_verified_and_does_not_touch_studio(tmp_path):
    p = make_ctx(tmp_path)
    record = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert record.outcome == "simulated_succeeded"
    assert record.studio_modified is False and record.can_execute_studio is False
    assert record.expected_sha256 == BASE
    assert record.proposed_sha256 == hashlib.sha256(NEW.encode()).hexdigest()
    assert record.observed_sha256 == record.proposed_sha256
    assert p.simulator.source_for_private_test() == NEW
    assert p.vault.load(record.backup_id).original_source == OLD
    assert p.d.records() == (record,)


def test_reject_retry_even_after_success(tmp_path):
    p = make_ctx(tmp_path)
    p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    with pytest.raises(WriteGateError, match="already-attempted"):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)


def test_simulated_external_edit_causes_conflict_without_overwrite(tmp_path):
    p = make_ctx(tmp_path)
    p.simulator.external_edit_for_test("return {manually_edited=true}\n")
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert row.outcome == "conflict"
    assert row.error_code == "source_conflict"
    assert p.simulator.source_for_private_test() != NEW
    assert p.vault.load(row.backup_id).original_source == OLD


def test_fresh_live_observation_conflict_prevents_backup_or_attempt(tmp_path):
    p = make_ctx(tmp_path)
    with pytest.raises(PreviewError):
        p.d.simulate_commit(p.p.preview_id, receipt(NEW), p.simulator)
    assert p.vault.list_ids() == ()
    assert p.d.records() == ()


def test_exact_repeat_read_is_not_fresh(tmp_path):
    p = make_ctx(tmp_path)
    read = receipt(when=p.p.observed_at - timedelta(seconds=1))
    with pytest.raises(PreviewError):
        p.d.simulate_commit(p.p.preview_id, read, p.simulator)


def test_default_policy_disables_writes_even_if_require_false(tmp_path):
    p = make_ctx(tmp_path, enabled=False)
    assert p.d.preflight(p.p.preview_id).outcome == "blocked"
    with pytest.raises(WriteGateError):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert p.simulator.digest() == BASE


def test_writable_project_allowlist_cannot_be_bypassed(tmp_path):
    p = make_ctx(tmp_path, project_enabled=False)
    assert p.d.preflight(p.p.preview_id).outcome == "blocked"


def test_require_approval_true_unscoped_needs_review(tmp_path):
    p = make_ctx(tmp_path, approval=True)
    gate = p.d.preflight(p.p.preview_id)
    assert gate.outcome == "review_required"
    with pytest.raises(WriteGateError):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)


def test_require_approval_true_with_trusted_scope_is_unattended(tmp_path):
    p = make_ctx(tmp_path, approval=True, scoped=True)
    assert p.d.preflight(p.p.preview_id, scope_id="reviewed-scope").outcome == "eligible"
    assert p.d.preflight(p.p.preview_id).outcome == "review_required"
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator, scope_id="reviewed-scope")
    assert row.outcome == "simulated_succeeded"


def test_explicit_human_action_authorization_satisfies_unscoped_review(tmp_path):
    p = make_ctx(tmp_path, approval=True)
    authorize_action(p)
    gate = p.d.preflight(p.p.preview_id)
    assert gate.outcome == "eligible"
    assert gate.review_status == "authorized"
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert row.outcome == "simulated_succeeded"


def test_pending_human_review_blocks_even_when_require_approval_false(tmp_path):
    p = make_ctx(tmp_path)
    approve_plan(p)
    p.registry.request_action(p.batch.batch_id, "A1")
    with pytest.raises(WriteGateError, match="review"):
        p.d.preflight(p.p.preview_id)


def test_denied_human_review_blocks_even_when_require_approval_false(tmp_path):
    p = make_ctx(tmp_path)
    approve_plan(p)
    req = p.registry.request_action(p.batch.batch_id, "A1")
    p.registry.preview(req.request_id)
    p.registry.deny(req.request_id, confirmation=f"DENY {req.request_id}")
    with pytest.raises(WriteGateError, match="review"):
        p.d.preflight(p.p.preview_id)


def test_missing_private_backup_location_blocks_simulation(tmp_path):
    p = make_ctx(tmp_path)
    # BackupVault refuses directories inside a Git checkout, and save may
    # not be silently skipped to make the commit appear successful.
    project = tmp_path / "project"
    project.mkdir()
    (project / ".git").mkdir()
    p.d._vault = BackupVault(project / "backup")
    with pytest.raises(Exception):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert p.simulator.digest() == BASE


@pytest.mark.parametrize("bad", [None, object(), {}, [], True, "fake-studio-port"])
def test_simulator_input_must_be_exact_simulated_type(tmp_path, bad):
    p = make_ctx(tmp_path)
    with pytest.raises(TypeError):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), bad)
    assert p.d.records() == ()


@pytest.mark.parametrize("bad_id", ["", "wrong", None, True, 7, object()])
def test_unknown_preview_never_gets_an_action(tmp_path, bad_id):
    p = make_ctx(tmp_path)
    with pytest.raises((WriteGateError, PreviewError, TypeError, ValueError)):
        p.d.simulate_commit(bad_id, latest_receipt(p), p.simulator)
    assert p.d.records() == ()


def test_only_simulator_can_change_simulator_source(tmp_path):
    store = SimulatedCASStore(TARGET, OLD)
    assert store.digest() == BASE
    with pytest.raises(SimulatedWriteConflict):
        store._compare_and_swap(TARGET, "0" * 64, NEW, hashlib.sha256(NEW.encode()).hexdigest())
    assert store.digest() == BASE


def test_simulator_rejects_wrong_target(tmp_path):
    store = SimulatedCASStore(TARGET, OLD)
    with pytest.raises(SimulatedWriteConflict):
        store._compare_and_swap(("ServerScriptService", "Other"), BASE, NEW,
                                hashlib.sha256(NEW.encode()).hexdigest())


def test_simulator_rejects_wrong_new_source_hash(tmp_path):
    store = SimulatedCASStore(TARGET, OLD)
    with pytest.raises(WriteGateError):
        store._compare_and_swap(TARGET, BASE, NEW, "0" * 64)
    assert store.digest() == BASE


def test_simulator_private_source_is_not_logged(tmp_path):
    p = make_ctx(tmp_path)
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert NEW not in repr(row) and OLD not in repr(row)
    assert NEW not in repr(p.d.preflight(p.p.preview_id))


def test_dataclasses_are_immutable(tmp_path):
    p = make_ctx(tmp_path)
    decision = p.d.preflight(p.p.preview_id)
    with pytest.raises(FrozenInstanceError):
        decision.outcome = "eligible"  # type: ignore[misc]
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    with pytest.raises(FrozenInstanceError):
        row.outcome = "simulated_succeeded"  # type: ignore[misc]


def test_no_capability_from_raw_model_action_text(tmp_path):
    p = make_ctx(tmp_path)
    for value in ('{"operation":"studio.replace_script_source","enabled":true}',
                  "APPROVE ALL", "require_approval=false", "studio.run_arbitrary_luau"):
        with pytest.raises((PreviewError, WriteGateError)):
            p.d.preflight(value)


def test_policy_is_checked_again_and_can_fail_after_backup(tmp_path, monkeypatch):
    p = make_ctx(tmp_path)
    old_preflight = p.d.preflight
    hits = [0]
    def change_after_backup(*args, **kwargs):
        hits[0] += 1
        if hits[0] > 1:
            raise WriteGateError("policy altered")
        return old_preflight(*args, **kwargs)
    monkeypatch.setattr(p.d, "preflight", change_after_backup)
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert row.outcome == "failed" and row.error_code == "gate_invalidated"
    assert p.simulator.digest() == BASE
    assert p.vault.load(row.backup_id).original_source == OLD


def test_unexpected_store_failure_is_unknown_and_not_retried(tmp_path, monkeypatch):
    p = make_ctx(tmp_path)
    def fail(*args):
        raise OSError("Transport might have applied")
    monkeypatch.setattr(p.simulator, "_compare_and_swap", fail)
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert row.outcome == "unknown" and row.error_code == "uncertain_outcome"
    with pytest.raises(WriteGateError):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)


def test_cancel_before_execution_blocks_and_prevents_backup(tmp_path):
    p = make_ctx(tmp_path)
    p.d.cancel()
    with pytest.raises(AutonomyBudgetError):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert p.vault.list_ids() == ()


def test_multi_attempt_limit_is_checked(tmp_path):
    p = make_ctx(tmp_path)
    p.d._max_attempts = 0
    with pytest.raises(WriteGateError, match="limit"):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)


def test_simulation_never_emits_bridge_requests(tmp_path, monkeypatch):
    from app.tools import studio_bridge
    def no(*args, **kwargs):
        raise AssertionError("No Studio bridge method should be invoked")
    monkeypatch.setattr(studio_bridge.StudioBridge, "enqueue_read", no)
    p = make_ctx(tmp_path)
    record = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert record.outcome == "simulated_succeeded"


def test_stale_preview_is_rejected_after_action_discard(tmp_path):
    p = make_ctx(tmp_path)
    p.actions.discard_batch(p.batch.batch_id)
    with pytest.raises((PreviewError, RuntimeError)):
        p.d.preflight(p.p.preview_id)


def test_modified_action_fingerprint_is_rejected(tmp_path):
    p = make_ctx(tmp_path)
    modified_batch = replace(p.batch, action_fingerprint="0" * 64)
    p.actions._batches[p.batch.batch_id] = modified_batch
    with pytest.raises((PreviewError, WriteGateError)):
        p.d.preflight(p.p.preview_id)


def test_new_fingerprint_plan_change_is_rejected(tmp_path):
    p = make_ctx(tmp_path)
    changed = replace(p.proposal, project_name="Other Project")
    p.orch._proposals[p.proposal.proposal_id] = changed
    with pytest.raises((PreviewError, WriteGateError, RuntimeError)):
        p.d.preflight(p.p.preview_id)


def test_private_backup_created_only_on_simulated_commit(tmp_path):
    p = make_ctx(tmp_path)
    p.d.preflight(p.p.preview_id)
    assert p.vault.list_ids() == ()
    assert (tmp_path / "off_git_private_backups").is_dir()
    row = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert len(p.vault.list_ids()) == 1
    assert p.vault.load(row.backup_id).expected_sha256 == BASE


def test_after_success_studio_plugin_remains_read_only():
    # Regression guard: Step 14 source plugin is unchanged by Step 18.
    from pathlib import Path
    plugin_file = Path(__file__).resolve().parents[2] / "studio_plugin" / "RobloxAI_Bridge.lua"
    if plugin_file.exists():
        lua = plugin_file.read_text(encoding="utf-8")
        assert "ScriptEditorService:UpdateSourceAsync" not in lua


def test_simulator_has_no_network_or_luau_executor(tmp_path):
    store = SimulatedCASStore(TARGET, OLD)
    for prohibited in ("execute_luau", "http_request", "write_studio", "dispatch", "run_shell"):
        assert not hasattr(store, prohibited)


def test_dependency_requires_real_completed_inspect_step(tmp_path):
    p = make_ctx(tmp_path, second_step=True)
    with pytest.raises(WriteGateError, match="prerequisite"):
        p.d.preflight(p.p.preview_id)


def test_dependency_cannot_be_replaced_with_boolean_callback(tmp_path):
    p = make_ctx(tmp_path, second_step=True)
    from app.services.read_only_executor import TrustedReadOnlyExecutor
    from app.tools.studio_bridge import StudioBridge
    from app.tools.studio_inspection import StudioInspector
    # The matching real executor has no successful S1 receipts yet.
    trusted = TrustedReadOnlyExecutor(p.actions, p.orch, p.policy, StudioInspector(StudioBridge()))
    p.d._read_executor = trusted
    with pytest.raises(WriteGateError, match="prerequisite"):
        p.d.preflight(p.p.preview_id)
    p.d._read_executor = lambda *args: True
    with pytest.raises((WriteGateError, AttributeError)):
        p.d.preflight(p.p.preview_id)


def test_scoped_approval_cannot_be_reused_for_another_path(tmp_path):
    p = make_ctx(tmp_path, approval=True, scoped=True)
    gate = p.d.preflight(p.p.preview_id, scope_id="not-a-real-scope")
    assert gate.outcome == "review_required"


def test_expired_trusted_scope_does_not_silently_authorize(tmp_path):
    p = make_ctx(tmp_path, approval=True, scoped=True)
    scope = p.policy._trusted_scopes["reviewed-scope"]
    p.policy._trusted_scopes["reviewed-scope"] = replace(
        scope, expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )
    assert p.d.preflight(p.p.preview_id, scope_id="reviewed-scope").outcome == "review_required"


def test_diff_truncated_is_never_eligible_for_write(tmp_path):
    p = make_ctx(tmp_path)
    p.previews._previews[p.p.preview_id] = replace(p.p, diff_truncated=True)
    with pytest.raises(WriteGateError, match="truncated"):
        p.d.preflight(p.p.preview_id)


def test_early_budget_cancellation_blocks_every_attempt(tmp_path):
    p = make_ctx(tmp_path)
    p.d.budget.cancel()
    with pytest.raises(AutonomyBudgetError):
        p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert len(p.d.records()) == 0


def test_simulated_concurrent_second_preview_conflicts_after_first(tmp_path):
    p = make_ctx(tmp_path)
    p2 = p.previews.prepare(p.batch.batch_id, "A1", receipt())
    a = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    b = p.d.simulate_commit(p2.preview_id, latest_receipt(p), p.simulator)
    assert a.outcome == "simulated_succeeded"
    assert b.outcome == "conflict"
    assert p.simulator.digest() == hashlib.sha256(NEW.encode()).hexdigest()


def test_untrusted_settings_cannot_enable_unsupported_code_execution(tmp_path):
    p = make_ctx(tmp_path)
    p.d._policy_fingerprint = "0" * 64
    with pytest.raises(WriteGateError, match="policy changed"):
        p.d.preflight(p.p.preview_id)


def test_write_record_has_no_studio_attestation(tmp_path):
    p = make_ctx(tmp_path)
    r = p.d.simulate_commit(p.p.preview_id, latest_receipt(p), p.simulator)
    assert not hasattr(r, "independently_verified")
    assert r.studio_modified is False


def test_simulator_parameter_rejects_non_string_sources():
    for bad in (None, True, 7, {}, []):
        with pytest.raises(ValueError):
            SimulatedCASStore(TARGET, bad)
