# ============================================================================
# ROBLOXAI | STEP 18.5D TRUSTED DISPATCH ADAPTER TESTS
# File: server/tests/test_trusted_scoped_dispatch_adapter.py
# Version: 0.1.0
# Purpose: Only registered exact human-approved actions reach scoped CAS.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
import json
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
from app.services.scoped_cas_lab_journal import ScopedLabJournal
from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
from app.services.trusted_scoped_dispatch_adapter import TrustedScopedDispatchAdapter, ScopedDispatchError
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.scoped_cas_transport import (
    PROJECT, ALLOWED_TARGETS, SCOPED_PROTOCOL, ScopedCASCoordinator,
)
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector, InspectionReceipt
from app.tools import studio_contract

OLD = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }"
NEW = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 9, phase = 'dispatcher' }"


def receipt(source, target, klass="ModuleScript"):
    request = studio_contract.make_request("studio.read_script", target)
    response = studio_contract.decode_response(json.dumps({
        "type": "response", "version": 1, "request_id": request.request_id,
        "operation": "studio.read_script", "status": "ok", "error": None,
        "result": {"target": list(target), "class_name": klass,
                   "source": source, "sha256": sha256(source.encode()).hexdigest()},
    }), expected_request=request)
    return InspectionReceipt(request, response, datetime.now(timezone.utc))


@pytest.fixture(params=ALLOWED_TARGETS, ids=["A", "B"])
def env(tmp_path, request):
    dirs = {name: tmp_path / name for name in ("backup", "journal", "receipts", "locks")}
    for path in dirs.values():
        path.mkdir()
    backup = BackupVault(dirs["backup"])
    journal = ScopedLabJournal(dirs["journal"])
    receipts = ScopedPolicyReceiptStore(dirs["receipts"])
    current = {"source": OLD, "reads": 0}
    target = request.param
    inspector = StudioInspector(StudioBridge())
    def read(target_, *, timeout=20):
        current["reads"] += 1
        return receipt(current["source"], target_)
    inspector.read_script = read
    coordinator = ScopedCASCoordinator()
    pair = coordinator.pair(coordinator.pairing_token_for_local_console_only, SCOPED_PROTOCOL)
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(1, "Review scoped dispatch", (), (), (
        PlanStep("S1", "Design", "Inspect target", "design", ()),
        PlanStep("S2", "Implement", "Approved source change", "implement", ()),
    ))
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose("Local trusted scoped dispatch", project_name=PROJECT)
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch)
    auth = ActionAuthorizationService(actions, orch)
    policy = AutonomyPolicy(policy_from_config({"assistant": {
        "require_approval": True, "autonomy": {
            "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | {"studio.replace_script_source"}),
            "writable_projects": [PROJECT],
        }}}))
    gate = TrustedWriteDispatcher(previews, actions, orch, policy, auth, backup)
    payload = {"schema_version": 1, "proposal_id": proposal.proposal_id,
               "step_id": "S2", "actions": [{"id": "A1",
               "kind": "studio.replace_script_source", "target": list(target),
               "parameters": {"source": NEW, "expected_sha256": sha256(OLD.encode()).hexdigest()}}]}
    batch = actions.propose_actions(json.dumps(payload), proposal_id=proposal.proposal_id, step_id="S2")
    preview = previews.prepare(batch.batch_id, "A1", receipt(OLD, target))
    def adapter(enabled=True):
        return TrustedScopedDispatchAdapter(
            gate=gate, previews=previews, inspector=inspector,
            coordinator=coordinator, backup=backup, journal=journal, receipts=receipts,
            lock_dir=dirs["locks"], enable_disposable_lab=enabled,
        )
    d = adapter()
    yield SimpleNamespace(d=d, adapter=adapter, dirs=dirs, gate=gate, auth=auth,
                          orch=orch, proposal=proposal, actions=actions,
                          batch=batch, preview=preview, previews=previews, target=target,
                          current=current, coordinator=coordinator, pair=pair, backup=backup,
                          journal=journal, receipts=receipts, policy=policy)
    d.close()


def approve(e):
    req = e.orch.request_review(e.proposal.proposal_id, step_id="S2")
    shown = e.orch.preview_review(e.proposal.proposal_id, req.request_id)
    e.orch.approve_review(e.proposal.proposal_id, req.request_id,
                          confirmation=shown.approve_phrase,
                          reviewed_fingerprint=req.fingerprint)
    req2 = e.auth.request_action(e.batch.batch_id, "A1")
    shown2 = e.auth.preview(req2.request_id)
    e.auth.authorize(req2.request_id, confirmation=shown2.authorize_phrase,
                     reviewed_action_fingerprint=req2.action_fingerprint,
                     reviewed_plan_fingerprint=req2.plan_fingerprint)
    return req2


def bind(e):
    return e.d.bind(preview_id=e.preview.preview_id,
                    batch_id=e.batch.batch_id, action_id="A1")


def prepare(e):
    b = bind(e)
    prepared = e.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)
    assert prepared.lock_held and prepared.state == "prepared"
    return b, prepared


def finish(e, b):
    rid = e.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    packet = e.coordinator.poll(e.pair["session"], 1)
    assert packet["request_id"] == rid
    e.current["source"] = NEW
    e.coordinator.report(e.pair["session"], 2, request_id=rid,
                         outcome="succeeded", code="written", observed_sha256=b.proposed_sha256)
    return e.d.progress(b.dispatch_id)


def test_unapproved_binding_is_denied(env):
    with pytest.raises(ScopedDispatchError, match="authorization"):
        bind(env)
    assert env.journal.audit() == []


def test_plan_only_denied(env):
    req = env.orch.request_review(env.proposal.proposal_id, step_id="S2")
    view = env.orch.preview_review(env.proposal.proposal_id, req.request_id)
    env.orch.approve_review(env.proposal.proposal_id, req.request_id,
                            confirmation=view.approve_phrase, reviewed_fingerprint=req.fingerprint)
    with pytest.raises(ScopedDispatchError):
        bind(env)


def test_opt_in_missing_rejected_before_binding(env):
    d = env.adapter(False)
    with pytest.raises(ScopedDispatchError, match="opt_in"):
        d.bind(preview_id=env.preview.preview_id, batch_id=env.batch.batch_id, action_id="A1")
    assert env.backup.list_ids() == ()


def test_bind_has_no_write_side_effects(env):
    approve(env)
    b = bind(env)
    assert b.target == env.target and b.project == PROJECT
    assert b.expected_sha256 == sha256(OLD.encode()).hexdigest()
    assert b.proposed_sha256 == sha256(NEW.encode()).hexdigest()
    assert b.grants_general_write_access is False
    assert env.d.general_studio_writes_enabled is False
    assert env.journal.audit() == [] and env.backup.list_ids() == ()
    assert env.coordinator.status().state == "idle"


@pytest.mark.parametrize("kind", ["preview", "batch", "action", "blank"])
def test_bind_wrong_registry_reference_fails(env, kind):
    approve(env)
    kw = {"preview_id": env.preview.preview_id,
          "batch_id": env.batch.batch_id, "action_id": "A1"}
    field = {"preview": "preview_id", "batch": "batch_id",
             "action": "action_id", "blank": "preview_id"}[kind]
    kw[field] = "" if kind == "blank" else "other"
    with pytest.raises(Exception):
        env.d.bind(**kw)
    assert env.journal.audit() == []


def test_one_binding_per_dispatcher(env):
    approve(env)
    bind(env)
    with pytest.raises(ScopedDispatchError, match="one_dispatch"):
        bind(env)


def test_wrong_dispatch_id_rejected(env):
    approve(env)
    b = bind(env)
    with pytest.raises(ScopedDispatchError, match="unknown_or"):
        env.d.prepare("not-the-actual-id", confirmation=b.confirmation_phrase)
    assert env.journal.audit() == []


def test_wrong_human_dispatch_phrase_rejected_before_backup(env):
    approve(env)
    b = bind(env)
    with pytest.raises(ScopedDispatchError, match="exact_local"):
        env.d.prepare(b.dispatch_id, confirmation="DISPATCH WRONG")
    assert env.backup.list_ids() == ()
    assert env.journal.audit() == []


def test_policy_change_after_binding_blocks_preparation(env):
    approve(env)
    b = bind(env)
    env.gate._policy_fingerprint = "f" * 64
    with pytest.raises(Exception):
        env.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)
    assert env.journal.audit() == []


def test_discarded_preview_blocks_preparation(env):
    approve(env)
    b = bind(env)
    env.previews.discard(env.preview.preview_id)
    with pytest.raises(Exception):
        env.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)
    assert env.journal.audit() == []


def test_exact_source_registry_tamper_blocks(env):
    approve(env)
    b = bind(env)
    env.previews._previews[b.preview_id] = replace(env.preview,
                proposed_source="-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn {value=777}")
    with pytest.raises(Exception):
        env.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)
    assert env.journal.audit() == []


def test_wrong_scope_preview_rejected(env):
    approve(env)
    env.previews._previews[env.preview.preview_id] = replace(
        env.preview, target=("ServerStorage", "ProductionScript"))
    with pytest.raises(Exception):
        bind(env)


def test_prepare_creates_real_backup_journal_policy_receipt_and_holds_lock(env):
    approve(env)
    b, row = prepare(env)
    entries = env.journal.history(row.transaction_id)
    assert [x["state"] for x in entries] == ["prepared"]
    receipt_row = env.receipts.load(row.transaction_id)
    assert receipt_row.preview_id == b.preview_id
    assert receipt_row.target == env.target
    assert env.backup.load(entries[0]["backup_id"]).original_source == OLD
    assert env.coordinator.status().state == "idle"
    assert env.d.general_studio_writes_enabled is False


def test_wrong_queue_phrase_still_no_delivery(env):
    approve(env)
    b, _ = prepare(env)
    with pytest.raises(ScopedDispatchError, match="exact_queue"):
        env.d.queue(b.dispatch_id, confirmation="QUEUE WRONG")
    assert env.coordinator.status().state == "idle"
    assert env.journal.history(env.d._lab.txid)[-1]["state"] == "prepared"


def test_fully_reviewed_registered_action_executes_once_and_readback_verified(env):
    approve(env)
    b, prepared = prepare(env)
    state = finish(env, b)
    assert state.state == "verified" and not state.lock_held
    assert env.current["reads"] >= 4
    assert [x["state"] for x in env.journal.history(prepared.transaction_id)] == [
        "prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "verified"]
    with pytest.raises(ScopedDispatchError):
        env.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    with pytest.raises(ScopedDispatchError):
        env.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)


def test_revoked_action_after_prepare_quarantines_before_delivery(env):
    approve(env)
    b, row = prepare(env)
    env.auth._decisions.clear()
    with pytest.raises(Exception):
        env.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    assert env.coordinator.status().state == "idle"
    assert env.journal.history(row.transaction_id)[-1]["state"] == "unknown"
    assert not env.d._lab.lock.held


def test_missing_receipt_fails_closed_at_queue(env):
    approve(env)
    b, row = prepare(env)
    (env.receipts.root / (row.transaction_id + ".json")).unlink()
    with pytest.raises(Exception):
        env.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    assert env.coordinator.status().state == "idle"
    assert env.journal.history(row.transaction_id)[-1]["state"] == "unknown"


def test_source_changed_before_queue_quarantines(env):
    approve(env)
    b, row = prepare(env)
    env.current["source"] = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value=999 }"
    with pytest.raises(Exception):
        env.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    assert env.coordinator.status().state == "idle"
    assert env.journal.history(row.transaction_id)[-1]["state"] == "unknown"


def test_spoofed_report_not_sufficient_for_verified_without_readback(env):
    approve(env)
    b, _ = prepare(env)
    rid = env.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    env.coordinator.poll(env.pair["session"], 1)
    env.coordinator.report(env.pair["session"], 2, request_id=rid, outcome="succeeded",
                           code="written", observed_sha256=b.proposed_sha256)
    state = env.d.progress(b.dispatch_id)
    assert state.state == "unknown" and state.lock_held


def test_close_prepared_marks_unknown_and_releases_lock(env):
    approve(env)
    b, row = prepare(env)
    env.d.close()
    assert env.journal.history(row.transaction_id)[-1]["state"] == "unknown"
    assert not env.d._lab.lock.held
    with pytest.raises(ScopedDispatchError):
        env.d.progress(b.dispatch_id)


def test_close_before_bind_is_safe(env):
    env.d.close()
    env.d.close()
    with pytest.raises(ScopedDispatchError):
        bind(env)


def test_constructor_rejects_registry_mismatch(env):
    with pytest.raises(ScopedDispatchError):
        TrustedScopedDispatchAdapter(
            gate=env.gate, previews=env.previews, inspector=StudioInspector(StudioBridge()),
            coordinator=ScopedCASCoordinator(), backup=BackupVault(env.dirs["backup"] / "other"),
            journal=env.journal, receipts=env.receipts, lock_dir=env.dirs["locks"],
            enable_disposable_lab=True)


def test_empty_or_non_bool_optin_refused(env):
    with pytest.raises(TypeError):
        env.adapter("yes")
    with pytest.raises(ScopedDispatchError):
        TrustedScopedDispatchAdapter(gate=env.gate, previews=env.previews,
            inspector=env.d._inspector, coordinator=env.coordinator, backup=env.backup,
            journal=env.journal, receipts=env.receipts, lock_dir="", enable_disposable_lab=True)


def test_expired_binding_refused_before_backup(env):
    from datetime import timedelta
    approve(env)
    b = bind(env)
    env.d._binding = replace(b, expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    with pytest.raises(ScopedDispatchError, match="expired"):
        env.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)
    assert env.journal.audit() == []


def test_prepared_transaction_holds_exact_os_target_lock(env):
    from app.services.write_target_lock import StudioTargetLock, TargetLockError
    approve(env)
    b, _ = prepare(env)
    competing = StudioTargetLock(env.dirs["locks"], project=PROJECT, target=env.target)
    with pytest.raises(TargetLockError):
        competing.acquire()
    # A second target is independent, but never authorized by this binding.
    other_target = next(t for t in ALLOWED_TARGETS if t != env.target)
    independent = StudioTargetLock(env.dirs["locks"], project=PROJECT, target=other_target)
    independent.acquire()
    assert independent.held
    independent.release()
    assert env.d.lock_held
    assert env.d.transaction_id is not None
    assert env.d.history(b.dispatch_id) == ((0, "prepared"),)


def test_foreign_dispatch_cannot_read_history_or_result(env):
    approve(env)
    b, _ = prepare(env)
    with pytest.raises(ScopedDispatchError):
        env.d.history("foreign")
    with pytest.raises(ScopedDispatchError):
        env.d.progress("foreign")


def test_pending_other_action_review_prevents_binding(env):
    # The same real policy gate denies an unauthorized action request.
    req = env.orch.request_review(env.proposal.proposal_id, step_id="S2")
    shown = env.orch.preview_review(env.proposal.proposal_id, req.request_id)
    env.orch.approve_review(env.proposal.proposal_id, req.request_id,
                            confirmation=shown.approve_phrase, reviewed_fingerprint=req.fingerprint)
    env.auth.request_action(env.batch.batch_id, "A1")
    with pytest.raises(ScopedDispatchError, match="authorization"):
        bind(env)
    assert env.journal.audit() == []


def test_conflicting_plugin_report_never_verifies(env):
    approve(env)
    b, row = prepare(env)
    rid = env.d.queue(b.dispatch_id, confirmation="QUEUE " + b.proposed_sha256[:12].upper())
    env.coordinator.poll(env.pair["session"], 1)
    env.coordinator.report(env.pair["session"], 2, request_id=rid,
                           outcome="conflict", code="conflict", observed_sha256=b.expected_sha256)
    result = env.d.progress(b.dispatch_id)
    assert result.state == "unknown" and result.lock_held
    assert "verified" not in [x["state"] for x in env.journal.history(row.transaction_id)]
    env.d.close()
    with pytest.raises(Exception):
        env.journal.assert_clear("/".join(env.target))


def test_spent_dispatch_cannot_bind_another_action_even_after_success(env):
    approve(env)
    b, _ = prepare(env)
    assert finish(env, b).state == "verified"
    with pytest.raises(ScopedDispatchError):
        bind(env)


def test_second_adapter_rejects_prepared_same_target_from_journal(env):
    from app.services.write_target_lock import TargetLockError
    approve(env)
    b, _ = prepare(env)
    other = env.adapter(True)
    try:
        registered = other.bind(preview_id=b.preview_id,
                                batch_id=b.batch_id, action_id=b.action_id)
        with pytest.raises(TargetLockError):
            other.prepare(registered.dispatch_id,
                          confirmation=registered.confirmation_phrase)
        assert env.d.lock_held
    finally:
        other.close()


def test_dispatch_binding_cannot_authorize_a_different_target(env):
    approve(env)
    b = bind(env)
    other_target = next(t for t in ALLOWED_TARGETS if t != env.target)
    env.d._binding = replace(b, target=other_target)
    with pytest.raises(Exception):
        env.d.prepare(b.dispatch_id, confirmation=b.confirmation_phrase)
    assert env.journal.audit() == []
