# ============================================================================
# ROBLOXAI | STEP 18.5G1 QUEUED INCIDENT GUARD TESTS
# File: server/tests/test_queued_interruption_guard.py
# Version: 0.1.0
# Purpose: Verify durable ACK uncertainty and read-only fail-closed behavior.
# Notes: Self-contained fixtures; never import another test module on Windows.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4
import copy

import pytest

from app.services.live_interruption_guard import LiveInterruptionError
from app.services.queued_interruption_guard import (
    QueuedInterruptionGuard, QueuedInterruptionError,
    QueuedInterruptionAssessment, QueuedInterruptionObservation,
)
from app.services.scoped_recovery_readback import ScopedRecoveryReadback
from app.services.scoped_transaction_audit import ScopedTransactionAuditor, BoundaryAuditError
from app.services.scoped_cas_lab_journal import ScopedJournalError
from app.services.write_target_lock import StudioTargetLock

PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'
SOURCE = '-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }'
BASELINE = sha256(SOURCE.encode()).hexdigest()
PROPOSED = sha256(b'-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 7 }').hexdigest()
OTHER = 'f' * 64
T_A = ('ServerStorage', 'RobloxAI_Scoped_Test_A')
T_B = ('ServerStorage', 'RobloxAI_Scoped_Test_B')
STATES = ('prepared', 'queue_intent', 'queued', 'delivered', 'plugin_succeeded')


class Journal:
    def __init__(self, rows):
        self.rows = rows
        self.clear = False
        self.raise_error = None
        self.on_history = None
    def history(self, txid):
        if txid != self.rows[0]['txid']:
            raise RuntimeError('journal_missing')
        if self.on_history:
            self.on_history()
        return copy.deepcopy(self.rows)
    def assert_clear(self, target):
        if target != self.rows[0]['target']:
            raise ScopedJournalError('wrong_target')
        if self.raise_error:
            raise ScopedJournalError(self.raise_error)
        if not self.clear:
            raise ScopedJournalError('unresolved_prior_scoped_write')


class Store:
    def __init__(self, record):
        self.record = record
    def load(self, _):
        if isinstance(self.record, Exception):
            raise self.record
        return self.record


@pytest.fixture(params=(T_A, T_B))
def env(request, tmp_path):
    t = request.param
    tx, bid, rid = str(uuid4()), str(uuid4()), str(uuid4())
    stamp = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    rows = [dict(txid=tx, seq=i, target='/'.join(t), project=PROJECT,
                 expected=BASELINE, proposed=PROPOSED, state=state,
                 backup_id=bid, request_id=rid if state in {'queued','delivered','plugin_succeeded'} else '',
                 time=stamp, digest=sha256((str(i)+state).encode()).hexdigest())
            for i, state in enumerate(STATES)]
    journal = Journal(rows)
    backup = Store(SimpleNamespace(backup_id=bid, target=t, project_name=PROJECT,
                                   script_class='ModuleScript', expected_sha256=BASELINE,
                                   proposed_sha256=PROPOSED, original_source=SOURCE))
    policy = Store(SimpleNamespace(transaction_id=tx, backup_id=bid, project=PROJECT,
                                   target=t, script_class='ModuleScript', review_status='authorized',
                                   expected_sha256=BASELINE, proposed_sha256=PROPOSED,
                                   plan_fingerprint=BASELINE, action_fingerprint=PROPOSED,
                                   policy_fingerprint=sha256(b'policy').hexdigest()))
    auditor = ScopedTransactionAuditor(journal=journal, backup=backup, policy_receipts=policy)
    root = tmp_path/'locks'; root.mkdir()
    lock = StudioTargetLock(root, project=PROJECT, target=t)
    guard = QueuedInterruptionGuard(auditor=auditor, lock=lock, txid=tx, target=t)
    return SimpleNamespace(t=t, tx=tx, bid=bid, rid=rid, rows=rows,
                           journal=journal, backup=backup, policy=policy,
                           auditor=auditor, lock=lock, guard=guard)


def stage(env, state, *, recent=False):
    if state in STATES:
        env.journal.rows = copy.deepcopy(env.rows[:STATES.index(state) + 1])
    elif state == 'plugin_failed':
        env.journal.rows = copy.deepcopy(env.rows[:4])
        r = copy.deepcopy(env.rows[4]); r.update(state='plugin_failed', request_id='')
        env.journal.rows.append(r)
    elif state == 'unknown_after_intent':
        env.journal.rows = copy.deepcopy(env.rows[:2])
        r = copy.deepcopy(env.rows[2]); r.update(state='unknown', request_id='')
        env.journal.rows.append(r)
    elif state == 'unknown_after_queued':
        env.journal.rows = copy.deepcopy(env.rows[:3])
        r = copy.deepcopy(env.rows[3]); r.update(state='unknown', request_id='')
        env.journal.rows.append(r)
    elif state == 'unknown_after_delivered':
        env.journal.rows = copy.deepcopy(env.rows[:4])
        r = copy.deepcopy(env.rows[4]); r.update(state='unknown', request_id='')
        env.journal.rows.append(r)
    else:
        raise AssertionError(state)
    if recent:
        env.journal.rows[1]['time'] = datetime.now(timezone.utc).isoformat()


CASES = [
    ('queue_intent','queue_invocation_or_acknowledgement_unknown','queue_intent'),
    ('queued','queued_does_not_prove_undelivered','queued'),
    ('delivered','plugin_delivery_reported_execution_unknown','delivered'),
    ('plugin_succeeded','plugin_reported_success_without_verified_readback','plugin_succeeded'),
    ('plugin_failed','plugin_reported_failure_source_still_unverified','plugin_failed'),
    ('unknown_after_intent','unknown_after_queue_intent','queue_intent'),
    ('unknown_after_queued','unknown_after_queued','queued'),
    ('unknown_after_delivered','unknown_after_delivered','delivered'),
]


@pytest.mark.parametrize('state,ambiguous,last', CASES)
def test_queued_states_are_all_information_only(env, state, ambiguous, last):
    stage(env, state)
    original = copy.deepcopy(env.journal.rows)
    with env.lock:
        result = env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)
    assert result.ambiguity == ambiguous
    assert result.last_queue_event == last
    assert result.status == 'read_only_ready'
    assert result.durable_state == env.journal.rows[-1]['state']
    assert result.transport_request_id == (None if last == 'queue_intent' else env.rid)
    assert result.reentry_quarantined and result.lock_held
    assert len(result.evidence_fingerprint) == 64
    assert not any((result.independently_attested, result.grants_execution,
                    result.permits_mutation, result.permits_retry,
                    result.permits_reconciliation, result.journal_modified,
                    result.production_writes_enabled))
    assert env.journal.rows == original


@pytest.mark.parametrize('state', ('queue_intent','queued','delivered','plugin_succeeded','unknown_after_queued'))
def test_recent_queue_intent_blocks_readback(env,state):
    stage(env,state,recent=True)
    with env.lock:
        result = env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)
    assert result.status == 'wait_old_confirmation_window'
    assert result.wait_seconds > 0


@pytest.mark.parametrize('writer,plugin', [(False,True),(True,False),(False,False),(None,True),(True,None),(1,True),(True,1)])
def test_both_shutdown_acknowledgements_required(env,writer,plugin):
    stage(env,'queued')
    with env.lock, pytest.raises(QueuedInterruptionError,match='acknowledgements_required'):
        env.guard.assess(old_session_stopped=writer, old_cas_plugin_disabled=plugin)


def test_must_hold_real_lock(env):
    stage(env,'queued')
    with pytest.raises(LiveInterruptionError,match='kernel_lock_not_held'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


@pytest.mark.parametrize('bad',('', 'garbage',str(uuid4()).upper(),None,42))
def test_requires_canonical_uuid(env,bad):
    with pytest.raises(QueuedInterruptionError,match='transaction_required'):
        QueuedInterruptionGuard(auditor=env.auditor,lock=env.lock,txid=bad,target=env.t)


def test_rejects_fake_lock(env):
    with pytest.raises(TypeError):
        QueuedInterruptionGuard(auditor=env.auditor,lock=SimpleNamespace(held=True),txid=env.tx,target=env.t)


def test_rejects_fake_auditor(env):
    with pytest.raises(TypeError):
        QueuedInterruptionGuard(auditor=SimpleNamespace(),lock=env.lock,txid=env.tx,target=env.t)


@pytest.mark.parametrize('target', [('ServerScriptService','Important'), ('ServerStorage','Elsewhere'), ('ServerStorage',), 'ServerStorage/RobloxAI_Scoped_Test_A'])
def test_rejects_wrong_target(env,target):
    with pytest.raises(QueuedInterruptionError):
        QueuedInterruptionGuard(auditor=env.auditor,lock=env.lock,txid=env.tx,target=target)


def test_prepared_not_a_queued_incident(env):
    stage(env,'prepared')
    with env.lock,pytest.raises(QueuedInterruptionError,match='not_an_unresolved_queued_incident'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_verified_not_unresolved_incident(env):
    env.journal.rows.append(dict(env.rows[-1], seq=5, state='verified', request_id=''))
    with env.lock, pytest.raises(LiveInterruptionError,match='not_an_unresolved_live_interruption'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_missing_policy_is_blocked(env):
    stage(env,'queued'); env.policy.record=RuntimeError('missing_or_linked_policy_receipt')
    with env.lock,pytest.raises(LiveInterruptionError,match='no_matching_trusted_policy_evidence'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_corrupt_backup_blocked(env):
    stage(env,'queued'); env.backup.record.original_source='changed'
    with env.lock,pytest.raises(BoundaryAuditError):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_quarantine_must_block_reentry(env):
    stage(env,'queued'); env.journal.clear=True
    with env.lock,pytest.raises(LiveInterruptionError,match='dangerous_reentry_not_quarantined'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_unexpected_lockout_error_does_not_count(env):
    stage(env,'queued'); env.journal.raise_error='broken_journal'
    with env.lock,pytest.raises(LiveInterruptionError,match='journal_quarantine_integrity_error'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


@pytest.mark.parametrize('badid', ('', 'not_uuid',str(uuid4()).upper(),None))
def test_bad_queued_request_id_fail_closed(env,badid):
    stage(env,'queued'); env.journal.rows[2]['request_id']=badid
    with env.lock,pytest.raises((QueuedInterruptionError, BoundaryAuditError)):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_request_id_cannot_change_between_queued_and_delivered(env):
    stage(env,'delivered'); env.journal.rows[3]['request_id']=str(uuid4())
    with env.lock,pytest.raises((QueuedInterruptionError,BoundaryAuditError)):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_queue_intent_must_not_claim_transport_id(env):
    stage(env,'queue_intent'); env.journal.rows[1]['request_id']=str(uuid4())
    with env.lock,pytest.raises(QueuedInterruptionError,match='queue_intent_must_not_claim_request_id'):
        env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)


def test_queued_transaction_assessment_does_not_reconcile(env):
    stage(env,'queued')
    with env.lock:
        for _ in range(3):
            env.guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)
    assert all(r['state']!='observed_expected' for r in env.journal.rows)
    assert not any(hasattr(env.guard,n) for n in ('queue','apply','write','retry','reconcile','restore'))
    assert not any(hasattr(QueuedInterruptionAssessment,n) for n in ('write','apply','queue','reconcile','restore'))


def _reader(env, monkeypatch, *, digest=BASELINE, modify=None, raise_error=False,
            replay=False):
    reader = object.__new__(ScopedRecoveryReadback)
    reader.auditor = env.auditor
    reader.lock = env.lock
    calls = []
    def read(txid,*,old_session_stopped):
        calls.append(txid)
        if raise_error:
            raise RuntimeError('bridge_disconnected')
        if modify:
            modify()
        classification=('observed_expected' if digest==BASELINE else
                        'observed_desired' if digest==PROPOSED else 'observed_other')
        return SimpleNamespace(transaction_id=txid,target='/'.join(env.t),
                               journal_state=env.journal.rows[-1]['state'],
                               evidence='consistent_plugin_reported',observation=classification,
                               observed_sha256=digest,request_id=('same-id' if replay else str(uuid4())),
                               independently_attested=False,permits_mutation=False,
                               journal_modified=False)
    monkeypatch.setattr(reader,'observe_uncertain',read)
    return reader,calls


@pytest.mark.parametrize('digest,classification,interpretation',[ 
    (BASELINE,'observed_expected','baseline_observed_does_not_prove_command_undelivered'),
    (PROPOSED,'observed_desired','proposed_observed_does_not_prove_this_request_applied_it'),
    (OTHER,'observed_other','source_conflict_quarantine_and_manual_investigation'),
])
def test_readback_is_not_causal_proof(env,monkeypatch,digest,classification,interpretation):
    stage(env,'queued')
    reader,calls = _reader(env,monkeypatch,digest=digest)
    with env.lock:
        result=env.guard.observe(reader=reader,old_session_stopped=True,
                                 old_cas_plugin_disabled=True,
                                 confirmation='OBSERVE '+PROPOSED[:12].upper())
    assert result.observation==classification
    assert result.interpretation==interpretation
    assert result.observed_sha256==digest
    assert len(calls)==1
    assert not any((result.grants_execution,result.permits_mutation,result.permits_retry,
                    result.permits_reconciliation,result.independently_attested,
                    result.journal_modified,result.production_writes_enabled))
    assert env.journal.rows[-1]['state']=='queued'


@pytest.mark.parametrize('bad', ('', 'OBSERVE '+BASELINE[:12].upper(), 'observe '+PROPOSED[:12].upper(), None))
def test_bad_phrase_prevents_readback(env,monkeypatch,bad):
    stage(env,'queued')
    reader,calls=_reader(env,monkeypatch)
    with env.lock,pytest.raises(QueuedInterruptionError,match='exact_human_observation_phrase_required'):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          old_cas_plugin_disabled=True,confirmation=bad)
    assert calls==[]


def test_confirmation_window_blocks_network_read(env,monkeypatch):
    stage(env,'queued',recent=True)
    reader,calls=_reader(env,monkeypatch)
    with env.lock, pytest.raises(QueuedInterruptionError,match='read_only_confirmation_window'):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          old_cas_plugin_disabled=True,
                          confirmation='OBSERVE '+PROPOSED[:12].upper())
    assert not calls


def test_failure_consumes_one_read_attempt(env,monkeypatch):
    stage(env,'queued')
    reader,calls=_reader(env,monkeypatch,raise_error=True)
    with env.lock:
        with pytest.raises(RuntimeError,match='bridge_disconnected'):
            env.guard.observe(reader=reader,old_session_stopped=True,
                              old_cas_plugin_disabled=True,
                              confirmation='OBSERVE '+PROPOSED[:12].upper())
        with pytest.raises(QueuedInterruptionError,match='one_read_attempt'):
            env.guard.observe(reader=reader,old_session_stopped=True,
                              old_cas_plugin_disabled=True,
                              confirmation='OBSERVE '+PROPOSED[:12].upper())
    assert len(calls)==1


def test_evidence_change_while_bridge_busy_fails_closed(env,monkeypatch):
    stage(env,'queued')
    def alter():
        env.journal.rows[2]['digest']='a'*64
    reader,calls=_reader(env,monkeypatch,modify=alter)
    with env.lock,pytest.raises((QueuedInterruptionError,LiveInterruptionError)):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          old_cas_plugin_disabled=True,
                          confirmation='OBSERVE '+PROPOSED[:12].upper())
    assert len(calls)==1


def test_fake_reader_rejected(env):
    stage(env,'queued')
    with env.lock,pytest.raises(LiveInterruptionError,match='actual_E2_locked_readback_required'):
        env.guard.observe(reader=SimpleNamespace(),old_session_stopped=True,
                          old_cas_plugin_disabled=True,
                          confirmation='OBSERVE '+PROPOSED[:12].upper())


def test_observation_does_not_change_journal(env,monkeypatch):
    stage(env,'unknown_after_delivered')
    before=copy.deepcopy(env.journal.rows)
    reader,calls=_reader(env,monkeypatch)
    with env.lock:
        env.guard.observe(reader=reader,old_session_stopped=True,
                          old_cas_plugin_disabled=True,
                          confirmation='OBSERVE '+PROPOSED[:12].upper())
    assert env.journal.rows==before
