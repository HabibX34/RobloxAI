# ============================================================================
# ROBLOXAI | STEP 18.4 POLICY-BOUND SANDBOX CONTROLLER TESTS
# File: server/tests/test_policy_bound_sandbox.py
# Version: 0.1.2 (fresh approved-preview renewal tests)
# Purpose: End-to-end trusted plan/action approval, fixed CAS scope, backup,
#          revocation, readback, no retry and refusal of general writes.
# ============================================================================
from __future__ import annotations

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
from app.services.policy_bound_sandbox import PolicyBoundSandboxSession, SandboxPolicyError
from app.services.sandbox_policy_receipts import SandboxPolicyReceiptStore, PolicyReceiptError
from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxWriteSession
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.studio_bridge import StudioBridge
from app.tools import studio_contract as studio_contract
from app.tools.studio_inspection import StudioInspector, InspectionReceipt
from app.tools.studio_sandbox_cas_transport import SandboxCASCoordinator, PROTOCOL
from app.tools.studio_cas_lab_contract import (
    APPLY_CONFIRMATION, RESTORE_CONFIRMATION, ORIGINAL_SOURCE, PROPOSED_SOURCE,
    ORIGINAL_SHA256, PROPOSED_SHA256, SANDBOX_TARGET,
)


def receipt(source, *, target=SANDBOX_TARGET, cls='ModuleScript'):
    """Construct a genuine read receipt without importing another test module.

    Other test files are not required to be top-level importable under every
    pytest import mode or Python installation (including Python 3.15).
    """
    request = studio_contract.make_request('studio.read_script', target)
    response = studio_contract.decode_response(json.dumps({
        'type': 'response',
        'version': 1,
        'request_id': request.request_id,
        'operation': 'studio.read_script',
        'status': 'ok',
        'error': None,
        'result': {
            'target': list(target),
            'class_name': cls,
            'source': source,
            'sha256': hashlib.sha256(source.encode('utf-8')).hexdigest(),
        },
    }), expected_request=request)
    return InspectionReceipt(request, response, datetime.now(timezone.utc))


@pytest.fixture
def env(tmp_path):
    backup = tmp_path / "private-backup"; backup.mkdir()
    journal_root = tmp_path / "private-journal"; journal_root.mkdir()
    vault = BackupVault(backup)
    journal = SandboxTransactionJournal(journal_root)
    policy_root = tmp_path / 'private-policy'; policy_root.mkdir()
    receipts = SandboxPolicyReceiptStore(policy_root)
    bridge = StudioBridge()
    inspector = StudioInspector(bridge)
    source = {'value': ORIGINAL_SOURCE, 'class_name': 'ModuleScript', 'reads': 0}

    def read(target, *, timeout=20):
        source['reads'] += 1
        return receipt(source['value'], target=target, cls=source['class_name'])
    inspector.read_script = read
    transport = SandboxCASCoordinator()
    paired = transport.pair(transport.pairing_token_for_local_console_only, PROTOCOL)
    lab = SandboxWriteSession(inspector, transport, vault, journal)
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(1, 'Disposable lab policy verification', (), (), (
        PlanStep('S1', 'Design', 'Exact source fixture', 'design', ()),
        PlanStep('S2', 'Implement', 'Exact source fixture CAS', 'implement', ()),
    ))
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose('Fixed source lab', project_name='DISPOSABLE_SANDBOX_LAB_ONLY')
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch)
    auth = ActionAuthorizationService(actions, orch)
    policy_cfg = {'assistant': {'require_approval': True, 'autonomy': {
        'enabled_operations': sorted(DEFAULT_ENABLED_OPERATIONS | {'studio.replace_script_source'}),
        'writable_projects': ['DISPOSABLE_SANDBOX_LAB_ONLY'],
    }}}
    policy = AutonomyPolicy(policy_from_config(policy_cfg))
    gate = TrustedWriteDispatcher(previews, actions, orch, policy, auth, vault)
    return SimpleNamespace(source=source, lab=lab, transport=transport, paired=paired, receipts=receipts,
                           vault=vault, journal=journal, inspector=inspector,
                           gate=gate, policy=policy, previews=previews, auth=auth,
                           actions=actions, orch=orch, approvals=approvals, proposal=proposal,
                           batch=None, preview=None, wrapper=None)


def draft(env, *, operation='apply', target=SANDBOX_TARGET, source=None, project=None):
    if operation == 'restore':
        env.source['value'] = PROPOSED_SOURCE
        old, new, digest = PROPOSED_SOURCE, ORIGINAL_SOURCE, PROPOSED_SHA256
    else:
        old, new, digest = ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256
    if source is not None:
        new = source
    payload = {'schema_version': 1, 'proposal_id': env.proposal.proposal_id,
               'step_id': 'S2', 'actions': [{
                   'id': 'A1', 'kind': 'studio.replace_script_source',
                   'target': list(target),
                   'parameters': {'source': new, 'expected_sha256': digest},
               }]}
    env.batch = env.actions.propose_actions(json.dumps(payload), proposal_id=env.proposal.proposal_id, step_id='S2')
    env.preview = env.previews.prepare(env.batch.batch_id, 'A1', receipt(old, target=target))
    env.wrapper = PolicyBoundSandboxSession(env.gate, env.previews, env.lab, env.receipts, env.preview.preview_id, operation)
    return env.wrapper


def review(env):
    req = env.orch.request_review(env.proposal.proposal_id, step_id='S2')
    visible = env.orch.preview_review(env.proposal.proposal_id, req.request_id)
    env.orch.approve_review(env.proposal.proposal_id, req.request_id,
                            confirmation=visible.approve_phrase,
                            reviewed_fingerprint=visible.request.fingerprint)
    req2 = env.auth.request_action(env.batch.batch_id, 'A1')
    show = env.auth.preview(req2.request_id)
    env.auth.authorize(req2.request_id,
                       confirmation=show.authorize_phrase,
                       reviewed_action_fingerprint=show.request.action_fingerprint,
                       reviewed_plan_fingerprint=show.request.plan_fingerprint)
    return req2


def finished(env, op='apply'):
    req = env.wrapper.queue(APPLY_CONFIRMATION if op == 'apply' else RESTORE_CONFIRMATION)
    packet = env.transport.poll(env.paired['session'], 1)
    assert packet['request_id'] == req
    env.source['value'] = PROPOSED_SOURCE if op == 'apply' else ORIGINAL_SOURCE
    result = env.transport.report(env.paired['session'], 2, request_id=req,
                                  outcome='succeeded', code='applied' if op == 'apply' else 'restored',
                                  observed_sha256=PROPOSED_SHA256 if op == 'apply' else ORIGINAL_SHA256)
    return env.wrapper.progress()


def test_new_lab_disabled_until_explicit_action_review(env):
    ctrl = draft(env)
    with pytest.raises(Exception):
        ctrl.prepare()
    assert env.journal.list_ids() == ()
    assert env.vault.list_ids() == ()


def test_trusted_plan_review_alone_not_sufficient(env):
    ctrl = draft(env)
    req = env.orch.request_review(env.proposal.proposal_id, step_id='S2')
    shown = env.orch.preview_review(env.proposal.proposal_id, req.request_id)
    env.orch.approve_review(env.proposal.proposal_id, req.request_id, confirmation=shown.approve_phrase, reviewed_fingerprint=shown.request.fingerprint)
    with pytest.raises(Exception):
        ctrl.prepare()


def test_action_consent_and_exact_preview_eligibility(env):
    ctrl = draft(env)
    review(env)
    status = ctrl.status()
    assert status.outcome == 'eligible' and status.authorized
    assert status.target == SANDBOX_TARGET
    assert not status.can_execute_general_studio_writes
    assert not ctrl.can_execute_general_studio_writes


def test_preflight_creates_no_backup_or_journal(env):
    ctrl = draft(env)
    review(env)
    ctrl.status()
    assert env.vault.list_ids() == ()
    assert env.journal.list_ids() == ()
    assert env.transport.status().state == 'idle'


def test_backup_first_then_fixed_queue_and_readback(env):
    ctrl = draft(env)
    review(env)
    prepared = ctrl.prepare()
    assert env.journal.load(prepared.transaction_id).state == 'prepared'
    assert env.vault.load(prepared.backup_id).original_source == ORIGINAL_SOURCE
    assert env.transport.status().state == 'idle'
    policy_receipt = env.receipts.load(prepared.transaction_id)
    assert policy_receipt.action_fingerprint == env.preview.action_fingerprint
    assert policy_receipt.review_status == 'authorized'
    res = finished(env)
    assert res.state == 'verified'
    assert res.observed_sha256 == PROPOSED_SHA256
    assert [row.state for row in env.journal.history(prepared.transaction_id)] == [
        'prepared', 'queue_intent', 'queued', 'delivered', 'plugin_succeeded', 'verified']
    assert env.source['reads'] >= 5


def test_restore_policy_bound_to_reverse_fixture(env):
    ctrl = draft(env, operation='restore')
    review(env)
    row = ctrl.prepare()
    assert row.expected_sha256 == PROPOSED_SHA256
    assert env.vault.load(row.backup_id).original_source == PROPOSED_SOURCE
    result = finished(env, op='restore')
    assert result.state == 'verified'
    assert result.observed_sha256 == ORIGINAL_SHA256


def test_wrong_source_proposal_refused_before_backup(env):
    ctrl = draft(env, source='return {evil=true}')
    review(env)
    with pytest.raises(SandboxPolicyError, match='unrecognized'):
        ctrl.prepare()
    assert env.vault.list_ids() == ()


def test_modified_preview_source_refused_even_if_preflight_agrees(env):
    ctrl = draft(env)
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, proposed_source='return {value=3}')
    with pytest.raises((SandboxPolicyError, Exception)):
        ctrl.prepare()


def test_wrong_target_refused(env):
    ctrl = draft(env, target=('ServerStorage', 'SomeOtherSandbox'))
    review(env)
    with pytest.raises(Exception):
        ctrl.prepare()


def test_wrong_class_refused(env):
    ctrl = draft(env)
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, script_class='Script')
    with pytest.raises(Exception):
        ctrl.prepare()


def test_unexpected_project_refused(env):
    ctrl = draft(env)
    review(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, project_name='Production')
    with pytest.raises(Exception):
        ctrl.prepare()


def test_missing_writable_project_blocks(env):
    ctrl = draft(env)
    review(env)
    cfg={'assistant': {'require_approval': True,'autonomy': {
        'enabled_operations':sorted(DEFAULT_ENABLED_OPERATIONS | {'studio.replace_script_source'}),
        'writable_projects': []}}}
    env.gate._policy=AutonomyPolicy(policy_from_config(cfg))
    with pytest.raises(Exception):
        ctrl.prepare()


def test_disabled_operation_blocks(env):
    ctrl = draft(env)
    review(env)
    cfg={'assistant': {'require_approval': True,'autonomy': {
        'enabled_operations':sorted(DEFAULT_ENABLED_OPERATIONS),
        'writable_projects': ['DISPOSABLE_SANDBOX_LAB_ONLY']}}}
    env.gate._policy=AutonomyPolicy(policy_from_config(cfg))
    with pytest.raises(Exception):
        ctrl.prepare()


def test_action_registry_discard_blocks_preparation(env):
    ctrl = draft(env)
    review(env)
    env.actions.discard_batch(env.batch.batch_id)
    with pytest.raises(Exception):
        ctrl.prepare()
    assert env.journal.list_ids() == ()


def test_mismatched_real_vault_refused(env, tmp_path):
    ctrl = draft(env)
    review(env)
    another = tmp_path/'another';another.mkdir()
    lab = SandboxWriteSession(env.inspector, env.transport, BackupVault(another), env.journal)
    with pytest.raises(SandboxPolicyError):
        PolicyBoundSandboxSession(env.gate, env.previews, lab, env.receipts, env.preview.preview_id, 'apply')


@pytest.mark.parametrize('bad', [None, object(), True, {}, '', 'delete', 'Apply'])
def test_unknown_operation_rejected(env, bad):
    ctrl = draft(env)
    with pytest.raises((SandboxPolicyError, TypeError)):
        PolicyBoundSandboxSession(env.gate, env.previews, env.lab, env.receipts, env.preview.preview_id, bad)


@pytest.mark.parametrize('bad', [None, True, object(), 'unknown', ''])
def test_unknown_preview_rejected(env, bad):
    draft(env)
    with pytest.raises((SandboxPolicyError, TypeError)):
        PolicyBoundSandboxSession(env.gate, env.previews, env.lab, env.receipts, bad, 'apply')


def test_concurrent_source_change_before_prepare(env):
    ctrl = draft(env)
    review(env)
    env.source['value'] = 'return {human=true}'
    with pytest.raises(Exception):
        ctrl.prepare()
    assert env.vault.list_ids() == ()


def test_policy_revoked_after_preparation_blocks_queue_and_journals(env):
    ctrl = draft(env)
    review(env)
    first = ctrl.prepare()
    env.previews.discard(env.preview.preview_id)
    with pytest.raises(SandboxPolicyError, match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.journal.load(first.transaction_id).state == 'blocked'
    assert env.transport.status().state == 'idle'
    assert env.wrapper._queued is True


def test_source_edit_after_backup_blocks_queue(env):
    ctrl = draft(env)
    review(env)
    first = ctrl.prepare()
    env.source['value'] = 'return {changed=true}'
    with pytest.raises(SandboxPolicyError, match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.journal.load(first.transaction_id).state == 'blocked'
    assert env.transport.status().state == 'idle'


def test_queue_without_prepare_refused(env):
    ctrl = draft(env)
    review(env)
    with pytest.raises(SandboxPolicyError, match='prepare'):
        ctrl.queue(APPLY_CONFIRMATION)


def test_wrong_local_confirmation_refused_but_no_queue(env):
    ctrl = draft(env)
    review(env)
    first = ctrl.prepare()
    with pytest.raises(Exception):
        ctrl.queue('APPLY SANDBOX ')
    assert env.journal.load(first.transaction_id).state == 'prepared'
    assert env.transport.status().state == 'idle'


def test_duplicate_delivery_rejected(env):
    ctrl = draft(env)
    review(env)
    ctrl.prepare()
    finished(env)
    with pytest.raises(SandboxPolicyError, match='one_shot'):
        ctrl.queue(APPLY_CONFIRMATION)


def test_policy_changes_after_delivery_do_not_disable_readback(env):
    ctrl = draft(env)
    review(env)
    ctrl.prepare()
    req = ctrl.queue(APPLY_CONFIRMATION)
    env.transport.poll(env.paired['session'], 1)
    env.previews.discard(env.preview.preview_id)
    env.source['value'] = PROPOSED_SOURCE
    env.transport.report(env.paired['session'],2,request_id=req,
                         outcome='succeeded',code='applied',observed_sha256=PROPOSED_SHA256)
    assert ctrl.progress().state == 'verified'


def test_missing_studio_readback_is_unknown(env):
    ctrl = draft(env)
    review(env)
    ctrl.prepare()
    req = ctrl.queue(APPLY_CONFIRMATION)
    env.transport.poll(env.paired['session'], 1)
    env.transport.report(env.paired['session'], 2, request_id=req,
                         outcome='succeeded', code='applied', observed_sha256=PROPOSED_SHA256)
    result = ctrl.progress()
    assert result.state == 'unknown'
    assert env.journal.load(result.transaction_id).state == 'unknown'


def test_exit_without_result_remains_unknown(env):
    ctrl = draft(env)
    review(env)
    ctrl.prepare()
    ctrl.queue(APPLY_CONFIRMATION)
    res = ctrl.close_unfinished()
    assert res.state == 'unknown'
    assert env.transport.status().state == 'idle' or env.transport.status().state == 'queued'


def test_cannot_execute_general_studio_writes_even_if_enabled(env):
    ctrl = draft(env)
    review(env)
    assert ctrl.can_execute_general_studio_writes is False
    assert not hasattr(ctrl, 'execute_arbitrary')
    assert not hasattr(ctrl, 'replace_script_source')
    assert not hasattr(ctrl, 'rollback')


def test_policy_evidence_required_before_transport_queue(env):
    ctrl = draft(env)
    review(env)
    prepared = ctrl.prepare()
    (env.receipts.root / (prepared.transaction_id + '.json')).unlink()
    with pytest.raises(SandboxPolicyError, match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.transport.status().state == 'idle'
    assert env.journal.load(prepared.transaction_id).state == 'blocked'


def test_policy_evidence_corrupted_before_queue(env):
    ctrl = draft(env)
    review(env)
    prepared = ctrl.prepare()
    path = env.receipts.root / (prepared.transaction_id + '.json')
    data = json.loads(path.read_text())
    data['policy_fingerprint'] = '0'*64
    path.write_text(json.dumps(data))
    with pytest.raises(SandboxPolicyError, match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.journal.load(prepared.transaction_id).state == 'blocked'
    assert env.transport.status().state == 'idle'


def test_receipt_is_saved_before_queue_intent(env):
    ctrl = draft(env)
    review(env)
    prepared = ctrl.prepare()
    assert env.receipts.load(prepared.transaction_id).action_fingerprint == env.preview.action_fingerprint
    assert [r.state for r in env.journal.history(prepared.transaction_id)] == ['prepared']
    assert env.transport.status().state == 'idle'


def test_missing_receipt_directory_blocks_and_does_not_dispatch(env):
    ctrl = draft(env)
    review(env)
    env.receipts.root.rmdir()
    with pytest.raises(SandboxPolicyError, match='not_durable'):
        ctrl.prepare()
    assert env.transport.status().state == 'idle'
    tx = env.lab._transaction_id
    assert tx is not None
    assert env.journal.load(tx).state == 'blocked'


def test_policy_fingerprint_change_before_queue_refused(env):
    ctrl = draft(env)
    review(env)
    row = ctrl.prepare()
    cfg={'assistant': {'require_approval': True, 'autonomy': {
        'enabled_operations': sorted(DEFAULT_ENABLED_OPERATIONS),
        'writable_projects': ['DISPOSABLE_SANDBOX_LAB_ONLY']}}}
    env.gate._policy = AutonomyPolicy(policy_from_config(cfg))
    with pytest.raises(SandboxPolicyError,match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.journal.load(row.transaction_id).state == 'blocked'


def test_action_review_stale_after_prepare_refused(env):
    ctrl = draft(env)
    review(env)
    row = ctrl.prepare()
    env.actions.discard_batch(env.batch.batch_id)
    with pytest.raises(SandboxPolicyError,match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.journal.load(row.transaction_id).state == 'blocked'


def test_foreign_policy_receipts_directory_rejected(env):
    draft(env)
    with pytest.raises(SandboxPolicyError, match='separate'):
        PolicyBoundSandboxSession(env.gate, env.previews, env.lab,
                                  SandboxPolicyReceiptStore(env.journal.root),
                                  env.preview.preview_id, 'apply')


def test_existing_unresolved_journal_does_not_get_new_write(env):
    ctrl = draft(env)
    review(env)
    old = env.journal.create(operation='apply', backup_id=str(__import__('uuid').uuid4()))
    with pytest.raises(Exception):
        ctrl.prepare()
    assert env.journal.list_ids() == (old.transaction_id,)
    assert env.transport.status().state == 'idle'


def test_policy_receipt_does_not_contain_source_or_pair_tokens(env):
    ctrl = draft(env)
    review(env)
    row = ctrl.prepare()
    raw = (env.receipts.root / (row.transaction_id+'.json')).read_text()
    assert ORIGINAL_SOURCE not in raw and PROPOSED_SOURCE not in raw
    assert env.transport.pairing_token_for_local_console_only not in raw
    assert env.vault.load(row.backup_id).original_source == ORIGINAL_SOURCE


# ================================================================
# Step 18.4 v0.1.2: expiring previews during deliberate human review
# ================================================================

def _advance_preview_clock_and_fresh_read(env, *, seconds=150):
    """Avoid wall-clock sleeps while preserving a genuine fresh receipt."""
    env.previews._clock = lambda: datetime.now(timezone.utc) + timedelta(seconds=seconds)
    env.inspector.read_script = lambda target, *, timeout=20: replace(
        receipt(env.source['value'], target=target, cls=env.source['class_name']),
        received_at=datetime.now(timezone.utc) + timedelta(seconds=seconds),
    )


def test_expired_preview_renewed_with_same_exact_reviewed_action(env):
    ctrl = draft(env)
    review(env)
    old_preview = env.preview
    _advance_preview_clock_and_fresh_read(env)
    assert ctrl.ensure_fresh_preview() is True
    assert ctrl.preview_id != old_preview.preview_id
    assert ctrl.ensure_fresh_preview() is False
    fresh = env.previews.get(ctrl.preview_id)
    assert fresh.original_source == old_preview.original_source
    assert fresh.proposed_source == old_preview.proposed_source
    assert fresh.plan_fingerprint == old_preview.plan_fingerprint
    assert fresh.action_fingerprint == old_preview.action_fingerprint
    assert ctrl.status().authorized
    assert env.journal.list_ids() == ()
    assert env.vault.list_ids() == ()
    assert env.transport.status().state == 'idle'


def test_prepare_renews_expired_preview_and_binds_policy_receipt(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    # Step 18.3 source validation intentionally uses the ACTUAL UTC clock,
    # while this test advances only the Step 17 preview clock. Feed current
    # receipts to that independent validation boundary.
    fresh_read = env.inspector.read_script
    calls = {'n': 0}
    def read_with_independent_clock(target, *, timeout=20):
        calls['n'] += 1
        if calls['n'] >= 3:  # Step 18.3 lab.prepare(), not Step 17 preview.
            return receipt(env.source['value'], target=target)
        return fresh_read(target, timeout=timeout)
    env.inspector.read_script = read_with_independent_clock
    row = ctrl.prepare()
    assert env.journal.load(row.transaction_id).state == 'prepared'
    policy = env.receipts.load(row.transaction_id)
    assert policy.preview_id == ctrl.preview_id
    assert policy.preview_id != env.preview.preview_id
    assert policy.action_fingerprint == env.preview.action_fingerprint
    assert env.vault.load(row.backup_id).original_source == ORIGINAL_SOURCE
    assert env.transport.status().state == 'idle'


def test_no_renewal_before_both_human_reviews(env):
    ctrl = draft(env)
    _advance_preview_clock_and_fresh_read(env)
    with pytest.raises(Exception):
        ctrl.ensure_fresh_preview()
    assert ctrl.preview_id == env.preview.preview_id
    assert env.journal.list_ids() == ()
    assert env.vault.list_ids() == ()


def test_renewal_refuses_source_that_changed_during_review(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    env.source['value'] = '-- other script changed source'
    with pytest.raises(Exception):
        ctrl.ensure_fresh_preview()
    assert ctrl.preview_id == env.preview.preview_id
    assert env.journal.list_ids() == ()
    assert env.transport.status().state == 'idle'


def test_renewal_refuses_class_change(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    env.source['class_name'] = 'Script'
    with pytest.raises(SandboxPolicyError, match='fresh_source_or_reviewed_action_changed'):
        ctrl.ensure_fresh_preview()
    assert ctrl.preview_id == env.preview.preview_id
    assert env.journal.list_ids() == ()


def test_renewal_refuses_stale_action_registry(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    env.actions.discard_batch(env.batch.batch_id)
    with pytest.raises(Exception):
        ctrl.ensure_fresh_preview()
    assert ctrl.preview_id == env.preview.preview_id
    assert env.transport.status().state == 'idle'


def test_renewal_refuses_policy_revocation(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    cfg={'assistant': {'require_approval': True, 'autonomy': {
        'enabled_operations': sorted(DEFAULT_ENABLED_OPERATIONS),
        'writable_projects': ['DISPOSABLE_SANDBOX_LAB_ONLY']}}}
    env.gate._policy = AutonomyPolicy(policy_from_config(cfg))
    with pytest.raises(Exception):
        ctrl.ensure_fresh_preview()
    assert ctrl.preview_id == env.preview.preview_id
    assert env.journal.list_ids() == ()


def test_renewal_refuses_replaced_reviewed_preview(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    env.previews._previews[env.preview.preview_id] = replace(env.preview, proposed_source='-- counterfeit')
    with pytest.raises(SandboxPolicyError, match='reviewed_preview_was_replaced'):
        ctrl.ensure_fresh_preview()
    assert env.transport.status().state == 'idle'


def test_renewal_rejects_replay_of_old_inspection_request(env):
    ctrl = draft(env)
    review(env)
    _advance_preview_clock_and_fresh_read(env)
    def replay(target, *, timeout=20):
        fresh = receipt(env.source['value'], target=target)
        oldid = env.preview.observation_request_id
        return replace(fresh,
            request=replace(fresh.request, request_id=oldid),
            response=replace(fresh.response, request_id=oldid),
            received_at=datetime.now(timezone.utc) + timedelta(seconds=150))
    env.inspector.read_script = replay
    with pytest.raises(SandboxPolicyError, match='fresh_source_or_reviewed_action_changed'):
        ctrl.ensure_fresh_preview()
    assert env.journal.list_ids() == ()


def test_cannot_renew_after_durable_prepare_or_queue(env):
    ctrl = draft(env)
    review(env)
    row = ctrl.prepare()
    _advance_preview_clock_and_fresh_read(env)
    with pytest.raises(SandboxPolicyError, match='cannot_renew_prepared_or_queued_transaction'):
        ctrl.ensure_fresh_preview()
    with pytest.raises(SandboxPolicyError, match='invalidated'):
        ctrl.queue(APPLY_CONFIRMATION)
    assert env.journal.load(row.transaction_id).state == 'blocked'
    assert env.transport.status().state == 'idle'
