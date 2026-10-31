# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 2 TRUSTED SCOPED CAS CONTROLLER TESTS
# File: server/tests/test_policy_bound_scoped_cas.py
# Version: 0.1.0
# Purpose: Exact human approval, scoped source identity, private backing,
#          policy receipt integrity, no replay, CAS and readback controls.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone, timedelta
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
from app.services.change_preview_service import ChangePreviewService, PreviewExpiredError
from app.services.policy_bound_scoped_cas import PolicyBoundScopedCASSession, ScopedPolicyError
from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore, ScopedPolicyReceiptError
from app.services.scoped_cas_lab_journal import ScopedLabJournal
from app.services.scoped_cas_lab_session import ScopedCASLabSession
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.write_target_lock import StudioTargetLock
from app.tools.scoped_cas_transport import ScopedCASCoordinator, ScopedCASIntent, SCOPED_PROTOCOL, PROJECT, ALLOWED_TARGETS
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector, InspectionReceipt
from app.tools import studio_contract

OLD = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }"
NEW = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 2, tag = 'policy' }"


def receipt(source, target, cls="ModuleScript"):
    request = studio_contract.make_request("studio.read_script", target)
    response = studio_contract.decode_response(json.dumps({
        "type":"response", "version":1, "request_id":request.request_id,
        "operation":"studio.read_script", "status":"ok", "error":None,
        "result":{"target":list(target), "class_name":cls, "source":source,
                  "sha256":sha256(source.encode()).hexdigest()},
    }), expected_request=request)
    return InspectionReceipt(request, response, datetime.now(timezone.utc))


@pytest.fixture(params=ALLOWED_TARGETS)
def env(tmp_path, request):
    roots = {}
    for name in ("backup", "journal", "receipts", "locks"):
        roots[name] = tmp_path / name; roots[name].mkdir()
    vault = BackupVault(roots["backup"])
    journal = ScopedLabJournal(roots["journal"])
    policy_receipts = ScopedPolicyReceiptStore(roots["receipts"])
    target = request.param
    current = {"source": OLD, "target": target, "klass": "ModuleScript", "reads":0}
    inspector = StudioInspector(StudioBridge())
    def read(target_, *, timeout=20):
        current["reads"] += 1
        return receipt(current["source"], target_, cls=current["klass"])
    inspector.read_script = read
    co = ScopedCASCoordinator()
    paired = co.pair(co.pairing_token_for_local_console_only, SCOPED_PROTOCOL)
    intent = ScopedCASIntent.for_disposable_test(target, OLD, NEW)
    lock = StudioTargetLock(roots["locks"], project=PROJECT, target=target)
    lab = ScopedCASLabSession(inspector=inspector, coordinator=co, backup=vault, journal=journal,
                              lock=lock, intent=intent)
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(1,"Scoped reviewed test", (), (), (
        PlanStep("S1", "Design", "Check exact disposable source", "design", ()),
        PlanStep("S2", "Implement", "Approve exact CAS", "implement", ()),
    ))
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch); orch.attach_approval_service(approvals)
    proposal = orch.propose("Local human review only", project_name=PROJECT)
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch)
    auth = ActionAuthorizationService(actions, orch)
    cfg = {"assistant":{"require_approval":True,"autonomy":{
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | {"studio.replace_script_source"}),
        "writable_projects": [PROJECT],
    }}}
    policy = AutonomyPolicy(policy_from_config(cfg))
    gate = TrustedWriteDispatcher(previews, actions, orch, policy, auth, vault)
    payload = {"schema_version":1, "proposal_id":proposal.proposal_id, "step_id":"S2",
               "actions":[{"id":"A1", "kind":"studio.replace_script_source", "target":list(target),
                           "parameters":{"source":NEW,"expected_sha256":sha256(OLD.encode()).hexdigest()}}]}
    batch = actions.propose_actions(json.dumps(payload), proposal_id=proposal.proposal_id, step_id="S2")
    preview = previews.prepare(batch.batch_id, "A1", receipt(OLD, target))
    wrapper = PolicyBoundScopedCASSession(gate, previews, lab, policy_receipts, preview.preview_id)
    row = SimpleNamespace(roots=roots, current=current, inspector=inspector, co=co, paired=paired,
                          intent=intent, target=target, lab=lab, journal=journal, vault=vault,
                          lock=lock, policy_receipts=policy_receipts, actions=actions, previews=previews,
                          auth=auth, policy=policy, gate=gate, orch=orch, proposal=proposal,
                          batch=batch, preview=preview, wrapper=wrapper)
    yield row
    lab.close()


def approve_plan(e):
    req = e.orch.request_review(e.proposal.proposal_id, step_id="S2")
    shown = e.orch.preview_review(e.proposal.proposal_id, req.request_id)
    e.orch.approve_review(e.proposal.proposal_id, req.request_id,
                          confirmation=shown.approve_phrase, reviewed_fingerprint=req.fingerprint)


def approve_action(e):
    req = e.auth.request_action(e.batch.batch_id, "A1")
    shown = e.auth.preview(req.request_id)
    e.auth.authorize(req.request_id, confirmation=shown.authorize_phrase,
                     reviewed_action_fingerprint=req.action_fingerprint,
                     reviewed_plan_fingerprint=req.plan_fingerprint)
    return req


def review(e):
    approve_plan(e)
    return approve_action(e)


def complete(e):
    txid = e.lab.txid
    request_id = e.wrapper.queue(e.intent.console_confirmation)
    packet = e.co.poll(e.paired["session"], 1)
    assert packet["request_id"] == request_id
    e.current["source"] = NEW
    reply = e.co.report(e.paired["session"], 2, request_id=request_id,
                        outcome="succeeded", code="written", observed_sha256=e.intent.proposed_sha256)
    assert reply["result"] == "finished"
    result = e.wrapper.progress()
    assert result.state == "verified" and not result.lock_held
    return txid


def test_default_without_any_approval_is_denied(env):
    with pytest.raises(ScopedPolicyError): env.wrapper.prepare()
    assert env.journal.audit() == []


def test_plan_review_without_action_denied(env):
    approve_plan(env)
    with pytest.raises(ScopedPolicyError): env.wrapper.prepare()


def test_action_review_without_plan_denied(env):
    with pytest.raises(Exception): approve_action(env)
    with pytest.raises(Exception): env.wrapper.prepare()


def test_real_two_human_reviews_make_gate_eligible(env):
    review(env)
    status = env.wrapper.status()
    assert status.outcome == "eligible" and not status.general_studio_writes_enabled
    assert not env.wrapper.general_studio_writes_enabled
    assert env.vault.list_ids() == () and env.journal.audit() == []


def test_preparation_writes_backup_journal_receipt_under_os_lock(env):
    review(env)
    status = env.wrapper.prepare()
    assert status.lock_held and status.state == "prepared"
    assert env.lab.txid == status.transaction_id
    row = env.journal.history(status.transaction_id)[0]
    record = env.policy_receipts.load(status.transaction_id)
    assert row["state"] == "prepared"
    assert record.preview_id == env.preview.preview_id
    assert record.action_fingerprint == env.preview.action_fingerprint
    assert record.target == env.target
    assert env.vault.load(row["backup_id"]).original_source == OLD
    assert env.co.status().state == "idle"


def test_approved_cas_end_to_end_with_independent_readback(env):
    review(env)
    env.wrapper.prepare()
    txid = complete(env)
    states = [x["state"] for x in env.journal.history(txid)]
    assert states == ["prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "verified"]
    assert env.current["reads"] >= 5


def test_wrong_queue_phrase_does_not_deliver_or_release_lock(env):
    review(env); env.wrapper.prepare()
    with pytest.raises(Exception): env.wrapper.queue("QUEUE WRONG")
    assert env.co.status().state == "idle"
    assert env.lock.held


def test_replay_refused_after_verified(env):
    review(env); env.wrapper.prepare(); complete(env)
    with pytest.raises(ScopedPolicyError): env.wrapper.queue(env.intent.console_confirmation)


def test_missing_policy_receipt_blocks_before_delivery(env):
    review(env); status = env.wrapper.prepare()
    (env.policy_receipts.root / (status.transaction_id + ".json")).unlink()
    with pytest.raises(ScopedPolicyError, match="revoked"):
        env.wrapper.queue(env.intent.console_confirmation)
    assert not env.lock.held
    assert env.co.status().state == "idle"
    assert env.journal.history(status.transaction_id)[-1]["state"] == "unknown"


def test_receipt_tampering_blocks_without_write(env):
    review(env); status = env.wrapper.prepare()
    path = env.policy_receipts.root / (status.transaction_id + ".json")
    path.write_bytes(path.read_bytes().replace(b"authorized", b"unauthoriz"))
    with pytest.raises(ScopedPolicyError): env.wrapper.queue(env.intent.console_confirmation)
    assert env.co.status().state == "idle"


def test_policy_revocation_before_queue_blocks(env):
    review(env); env.wrapper.prepare()
    # Revoke the trusted policy after the durable preparation.
    env.policy.settings = replace(env.policy.settings, enabled_operations=frozenset())
    with pytest.raises(ScopedPolicyError): env.wrapper.queue(env.intent.console_confirmation)
    assert env.co.status().state == "idle"


def test_source_edit_between_prepare_and_queue_blocks(env):
    review(env); env.wrapper.prepare()
    env.current["source"] = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 99 }"
    with pytest.raises(ScopedPolicyError): env.wrapper.queue(env.intent.console_confirmation)
    assert env.co.status().state == "idle"


def test_class_mismatch_blocks_before_backup(env):
    review(env)
    env.current["klass"] = "Script"
    with pytest.raises(Exception): env.wrapper.prepare()
    assert env.journal.audit() == []


def test_reviewed_preview_source_swap_denied(env):
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, proposed_source=OLD)
    with pytest.raises(Exception): env.wrapper.prepare()


def test_wrong_project_denied(env):
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, project_name="PRODUCTION")
    with pytest.raises(Exception): env.wrapper.prepare()


def test_wrong_script_path_denied(env):
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, target=("ServerStorage", "Other"))
    with pytest.raises(Exception): env.wrapper.prepare()


def test_wrong_script_class_denied(env):
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, script_class="Script")
    with pytest.raises(Exception): env.wrapper.prepare()


def test_cannot_renew_after_prepare(env):
    review(env); env.wrapper.prepare()
    with pytest.raises(ScopedPolicyError): env.wrapper.ensure_fresh_preview()


def test_policy_receipt_is_inert_even_when_authorized(env):
    review(env); row = env.wrapper.prepare()
    assert env.policy_receipts.load(row.transaction_id).grants_execution is False


def test_unknown_plugin_result_retains_uncertain_journal(env):
    review(env); env.wrapper.prepare()
    req = env.wrapper.queue(env.intent.console_confirmation)
    env.co.poll(env.paired["session"], 1)
    env.co.report(env.paired["session"], 2, request_id=req, outcome="unknown", code="uncertain", observed_sha256=None)
    state = env.wrapper.progress()
    assert state.state == "unknown" and state.lock_held
    env.wrapper.close()
    assert not env.lock.held


def test_close_unprepared_is_noop(env):
    env.wrapper.close()
    assert env.journal.audit() == []


def _advance_clock(env, *, seconds=150):
    env.previews._clock = lambda: datetime.now(timezone.utc) + timedelta(seconds=seconds)
    original_read = env.inspector.read_script
    env.inspector.read_script = lambda target, *, timeout=20: replace(
        original_read(target, timeout=timeout),
        received_at=datetime.now(timezone.utc) + timedelta(seconds=seconds))


def test_expired_reviewed_preview_renews_only_identical_source(env):
    review(env)
    old_id = env.wrapper.preview_id
    _advance_clock(env)
    assert env.wrapper.ensure_fresh_preview() is True
    assert env.wrapper.preview_id != old_id
    assert env.wrapper.status().outcome == 'eligible'
    assert env.journal.audit() == []
    assert env.vault.list_ids() == ()
    assert env.co.status().state == 'idle'


def test_expired_preview_refuses_modified_studio_source(env):
    review(env)
    _advance_clock(env)
    env.current['source'] = '-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn {value=7}'
    with pytest.raises(Exception):env.wrapper.ensure_fresh_preview()
    assert env.journal.audit() == []


def test_expired_preview_refuses_policy_revocation(env):
    review(env)
    _advance_clock(env)
    env.gate._policy = AutonomyPolicy(policy_from_config({'assistant': {
        'require_approval': True, 'autonomy': {'enabled_operations': [], 'writable_projects': [PROJECT]},
    }}))
    with pytest.raises(Exception):env.wrapper.ensure_fresh_preview()
    assert env.journal.audit() == []


def test_expired_preview_refuses_replayed_read_id(env):
    review(env)
    _advance_clock(env)
    old_id = env.preview.observation_request_id
    def replay(target, *, timeout=20):
        got = receipt(OLD, target)
        return replace(got, request=replace(got.request, request_id=old_id),
                       response=replace(got.response, request_id=old_id),
                       received_at=datetime.now(timezone.utc) + timedelta(seconds=150))
    env.inspector.read_script = replay
    with pytest.raises(ScopedPolicyError,match='changed_during_renewal'):
        env.wrapper.ensure_fresh_preview()


def test_rejected_new_approval_does_not_autodispatch(env):
    review(env); env.wrapper.prepare()
    env.actions.discard_batch(env.batch.batch_id)
    with pytest.raises(ScopedPolicyError):env.wrapper.queue(env.intent.console_confirmation)
    assert env.co.status().state == 'idle'
    assert env.journal.history(env.lab.txid)[-1]['state'] == 'unknown'


def test_same_source_but_new_request_never_bypasses_one_shot(env):
    review(env); env.wrapper.prepare(); complete(env)
    with pytest.raises(ScopedPolicyError):env.wrapper.prepare()
    assert not env.lab.lock.held


def test_receipt_contains_no_source_or_pairing_token(env):
    review(env); state=env.wrapper.prepare()
    text=(env.policy_receipts.root/(state.transaction_id+'.json')).read_text()
    assert OLD not in text and NEW not in text
    assert env.co.pairing_token_for_local_console_only not in text


def test_policy_store_mismatch_rejected_at_constructor(env, tmp_path):
    with pytest.raises(ScopedPolicyError,match='distinct'):
        PolicyBoundScopedCASSession(env.gate, env.previews, env.lab,
                                    ScopedPolicyReceiptStore(env.lab.journal.root),
                                    env.preview.preview_id)
