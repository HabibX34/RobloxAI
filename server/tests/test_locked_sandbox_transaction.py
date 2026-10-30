# ============================================================================
# ROBLOXAI | STEP 18.5B TRANSACTION-LIFETIME LOCK TESTS
# File: server/tests/test_locked_sandbox_transaction.py
# Version: 0.1.0
# Purpose: Ensure kernel lock persists across backup/queue/readback, and
#          interrupted transactions remain quarantined after OS lock release.
# ============================================================================
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone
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
from app.services.locked_sandbox_transaction import LockedSandboxTransaction, LockedTransactionError
from app.services.policy_bound_sandbox import PolicyBoundSandboxSession
from app.services.sandbox_policy_receipts import SandboxPolicyReceiptStore
from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxWriteSession
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.write_target_lock import StudioTargetLock, TargetLockError
from app.tools.studio_bridge import StudioBridge
from app.tools import studio_contract
from app.tools.studio_inspection import StudioInspector, InspectionReceipt
from app.tools.studio_sandbox_cas_transport import SandboxCASCoordinator, PROTOCOL
from app.tools.studio_cas_lab_contract import (
    APPLY_CONFIRMATION, RESTORE_CONFIRMATION, ORIGINAL_SOURCE, PROPOSED_SOURCE,
    ORIGINAL_SHA256, PROPOSED_SHA256, SANDBOX_TARGET,
)

SERVER = Path(__file__).resolve().parents[1]
PROJECT = 'DISPOSABLE_SANDBOX_LAB_ONLY'


def receipt(source):
    req = studio_contract.make_request('studio.read_script', SANDBOX_TARGET)
    resp = studio_contract.decode_response(json.dumps({
        'type': 'response', 'version': 1, 'request_id': req.request_id,
        'operation': 'studio.read_script', 'status': 'ok', 'error': None,
        'result': {'target': list(SANDBOX_TARGET), 'class_name': 'ModuleScript',
                   'source': source, 'sha256': hashlib.sha256(source.encode()).hexdigest()},
    }), expected_request=req)
    return InspectionReceipt(req, resp, datetime.now(timezone.utc))


@pytest.fixture
def env(tmp_path):
    for part in ('backup', 'journal', 'policy', 'locks'):
        (tmp_path / part).mkdir()
    vault = BackupVault(tmp_path / 'backup')
    journal = SandboxTransactionJournal(tmp_path / 'journal')
    receipts = SandboxPolicyReceiptStore(tmp_path / 'policy')
    inspector = StudioInspector(StudioBridge())
    source = {'value': ORIGINAL_SOURCE, 'reads': 0}

    def read(target, *, timeout=20):
        assert target == SANDBOX_TARGET
        source['reads'] += 1
        return receipt(source['value'])
    inspector.read_script = read
    transport = SandboxCASCoordinator()
    paired = transport.pair(transport.pairing_token_for_local_console_only, PROTOCOL)
    lab = SandboxWriteSession(inspector, transport, vault, journal)
    planner = Mock()
    planner.create_plan.return_value = DevelopmentPlan(1, 'Fixed sandbox', (), (), (
        PlanStep('S1', 'Design', 'Fixture', 'design', ()),
        PlanStep('S2', 'Implement', 'Fixture CAS', 'implement', ()),
    ))
    orch = Orchestrator(planner)
    approvals = ApprovalService(orch)
    orch.attach_approval_service(approvals)
    proposal = orch.propose('Fixed source lab', project_name=PROJECT)
    actions = ActionService(orch)
    previews = ChangePreviewService(actions, orch)
    auth = ActionAuthorizationService(actions, orch)
    cfg = {'assistant': {'require_approval': True, 'autonomy': {
        'enabled_operations': sorted(DEFAULT_ENABLED_OPERATIONS | {'studio.replace_script_source'}),
        'writable_projects': [PROJECT],
    }}}
    gate = TrustedWriteDispatcher(previews, actions, orch, AutonomyPolicy(policy_from_config(cfg)), auth, vault)
    return SimpleNamespace(root=tmp_path, source=source, inspector=inspector, transport=transport,
                           paired=paired, lab=lab, journal=journal, receipts=receipts,
                           gate=gate, previews=previews, auth=auth, actions=actions,
                           orch=orch, proposal=proposal, vault=vault)


def make(env, operation='apply', *, reviewed=True):
    if operation == 'restore':
        env.source['value'] = PROPOSED_SOURCE
        old, new, digest = PROPOSED_SOURCE, ORIGINAL_SOURCE, PROPOSED_SHA256
    else:
        old, new, digest = ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256
    payload = {'schema_version': 1, 'proposal_id': env.proposal.proposal_id,
               'step_id': 'S2', 'actions': [{'id': 'A1', 'kind': 'studio.replace_script_source',
               'target': list(SANDBOX_TARGET), 'parameters': {'source': new, 'expected_sha256': digest}}]}
    batch = env.actions.propose_actions(json.dumps(payload), proposal_id=env.proposal.proposal_id, step_id='S2')
    preview = env.previews.prepare(batch.batch_id, 'A1', receipt(old))
    policy_ctrl = PolicyBoundSandboxSession(env.gate, env.previews, env.lab, env.receipts, preview.preview_id, operation)
    lock = StudioTargetLock(env.root/'locks', project=PROJECT, target=SANDBOX_TARGET)
    wrapped = LockedSandboxTransaction(policy_ctrl, lock, env.journal)
    if reviewed:
        request = env.orch.request_review(env.proposal.proposal_id, step_id='S2')
        shown = env.orch.preview_review(env.proposal.proposal_id, request.request_id)
        env.orch.approve_review(env.proposal.proposal_id, request.request_id,
                                confirmation=shown.approve_phrase, reviewed_fingerprint=request.fingerprint)
        ar = env.auth.request_action(batch.batch_id, 'A1')
        shown_action = env.auth.preview(ar.request_id)
        env.auth.authorize(ar.request_id, confirmation=shown_action.authorize_phrase,
                           reviewed_action_fingerprint=ar.action_fingerprint,
                           reviewed_plan_fingerprint=ar.plan_fingerprint)
    return wrapped


def separate_process_lock(root):
    script = SERVER / 'try_write_boundary_lock.py'
    return subprocess.run([sys.executable, str(script), '--lock-dir', str(root)],
                          cwd=SERVER, capture_output=True, text=True, timeout=15)


def finish(env, wrapper, operation='apply'):
    ident = wrapper.queue(APPLY_CONFIRMATION if operation == 'apply' else RESTORE_CONFIRMATION)
    packet = env.transport.poll(env.paired['session'], 1)
    assert packet['request_id'] == ident
    env.source['value'] = PROPOSED_SOURCE if operation == 'apply' else ORIGINAL_SOURCE
    env.transport.report(env.paired['session'], 2, request_id=ident, outcome='succeeded',
                         code='applied' if operation == 'apply' else 'restored',
                         observed_sha256=PROPOSED_SHA256 if operation == 'apply' else ORIGINAL_SHA256)
    return wrapper.progress()


def test_constructor_requires_exact_scope(env):
    ctr = make(env)
    with pytest.raises(LockedTransactionError, match='exact_disposable'):
        LockedSandboxTransaction(ctr._policy, StudioTargetLock(env.root/'locks',
            project='OtherProject', target=SANDBOX_TARGET), env.journal)
    with pytest.raises(LockedTransactionError, match='journal_must_match'):
        other = env.root/'other';other.mkdir()
        LockedSandboxTransaction(ctr._policy, ctr._target_lock, SandboxTransactionJournal(other))


def test_no_lock_before_prepare_and_inert_status(env):
    tx=make(env)
    assert tx.locked is False and tx.transaction_id is None
    assert tx.status().authorized
    assert tx.locked is False
    assert env.journal.list_ids()==()
    assert tx.can_execute_general_studio_writes is False
    assert tx.close() is None


def test_lock_before_backup_until_verified(env, monkeypatch):
    tx=make(env)
    original=env.lab.prepare
    def observed_prepare(operation):
        assert tx.locked
        assert separate_process_lock(env.root/'locks').returncode == 2
        return original(operation)
    monkeypatch.setattr(env.lab, 'prepare', observed_prepare)
    p=tx.prepare()
    assert p.state == 'prepared' and tx.transaction_id == p.transaction_id
    assert tx.locked
    assert separate_process_lock(env.root/'locks').returncode == 2
    out=finish(env, tx)
    assert out.state=='verified' and out.observed_sha256==PROPOSED_SHA256
    assert tx.locked is False
    assert separate_process_lock(env.root/'locks').returncode==0
    assert [x.state for x in env.journal.history(p.transaction_id)]==[
        'prepared','queue_intent','queued','delivered','plugin_succeeded','verified']


def test_wrong_confirmation_keeps_lock_and_allows_correct_phrase(env):
    tx=make(env)
    tx.prepare()
    with pytest.raises(Exception):
        tx.queue('WRONG')
    assert tx.locked and env.transport.status().state=='idle'
    assert env.journal.load(tx.transaction_id).state=='prepared'
    assert finish(env, tx).state=='verified'


def test_early_exit_marks_unknown_before_releasing(env):
    tx=make(env);p=tx.prepare()
    closed=tx.close()
    assert closed.state=='unknown'
    assert env.journal.load(p.transaction_id).state=='unknown'
    assert not tx.locked
    assert separate_process_lock(env.root/'locks').returncode==0
    with pytest.raises(LockedTransactionError, match='one_locked'):
        tx.prepare()


def test_delivered_without_report_remains_locked_and_exit_quarantines(env):
    tx=make(env);p=tx.prepare()
    tx.queue(APPLY_CONFIRMATION)
    env.transport.poll(env.paired['session'],1)
    observed=tx.progress()
    assert observed.state=='delivered'
    assert tx.locked
    assert separate_process_lock(env.root/'locks').returncode==2
    done=tx.close()
    assert done.state=='unknown' and not tx.locked
    assert env.journal.load(p.transaction_id).state=='unknown'


def test_clean_process_crash_lock_freed_but_journal_refuses_new_prepare(env):
    tx=make(env);tx.prepare();tx.queue(APPLY_CONFIRMATION)
    # Simulate kernel release after abrupt death, with no cleanup callback.
    tx._target_lock.release()
    assert separate_process_lock(env.root/'locks').returncode==0
    # A second process could grab the OS lock but must still reject earlier
    # durable queue_intent/queued rather than interpreting it as clearance.
    with StudioTargetLock(env.root/'locks',project=PROJECT,target=SANDBOX_TARGET):
        for token in env.journal.list_ids():
            assert env.journal.load(token).state in ('queued','unknown')
    assert env.journal.needs_human_reconciliation(tx.transaction_id)


def test_prior_unknown_rejected_before_any_backup_creation(env):
    tx=make(env);p=tx.prepare();tx.close()
    assert env.journal.load(p.transaction_id).state=='unknown'
    # Use a separately approved controller with the exact same scope and
    # same journal, simulating another command after a process exit.
    with StudioTargetLock(env.root/'locks',project=PROJECT,target=SANDBOX_TARGET) as alt:
        tx._target_lock=alt  # model a fresh process scanning under its own lock
        with pytest.raises(LockedTransactionError, match='prior_transaction'):
            tx._reject_prior_unknown()
    assert len(env.vault.list_ids())==1


def test_blocked_policy_no_backup_and_releases(env):
    tx=make(env,reviewed=False)
    with pytest.raises(Exception):
        tx.prepare()
    assert not tx.locked
    assert env.journal.list_ids()==()
    assert env.vault.list_ids()==()


def test_release_on_blocked_queue_and_not_replay(env):
    tx=make(env);p=tx.prepare()
    # Simulate revocation before queue: the policy-bound layer journals blocked
    # without ever using Studio CAS.
    original=tx._policy._check
    def reject(): raise RuntimeError('review_revoked')
    tx._policy._check=reject
    with pytest.raises(Exception): tx.queue(APPLY_CONFIRMATION)
    assert env.journal.load(p.transaction_id).state=='blocked'
    assert env.transport.status().state=='idle'
    assert tx.locked  # lock held until finalization/progress or close
    tx.close()
    assert not tx.locked


def test_unprepared_queue_and_invalid_progress(env):
    tx=make(env)
    with pytest.raises(LockedTransactionError):tx.queue(APPLY_CONFIRMATION)
    with pytest.raises(LockedTransactionError):tx.progress()


def test_first_prepare_cannot_be_repeated(env):
    tx=make(env);tx.prepare()
    with pytest.raises(LockedTransactionError,match='one_locked'):
        tx.prepare()
    tx.close()


def test_second_in_process_lock_busy_while_prepared(env):
    tx=make(env);tx.prepare()
    second=StudioTargetLock(env.root/'locks',project=PROJECT,target=SANDBOX_TARGET)
    with pytest.raises(TargetLockError):second.acquire()
    tx.close()
    second.acquire();second.release()


def test_exit_no_mutation_without_prepared_transaction(env):
    tx=make(env)
    tx.close()
    assert env.transport.status().state=='idle'
    assert env.journal.list_ids()==()


def test_fails_closed_on_corrupt_older_journal(env):
    tx=make(env);p=tx.prepare();tx.close()
    folder=env.root/'journal'/p.transaction_id
    (folder/'0000.json').write_text('{broken')
    with StudioTargetLock(env.root/'locks',project=PROJECT,target=SANDBOX_TARGET) as alt:
        tx._target_lock=alt
        with pytest.raises(Exception):tx._reject_prior_unknown()


# Use no imports from neighboring test modules: isolated test collection must
# work under Python 3.15 / pytest importlib mode on Windows.
