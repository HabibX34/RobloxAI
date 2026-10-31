# ============================================================================
# ROBLOXAI | STEP 18.5F2 LIVE INTERRUPTION READ-ONLY GUARD TESTS
# File: server/tests/test_live_interruption_guard.py
# Version: 0.1.0
# Purpose: Adversarial incident evidence, quarantine, replay and fresh reads.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.live_interruption_guard import LiveInterruptionGuard, LiveInterruptionError, LiveInterruptionAssessment
from app.services.scoped_transaction_audit import ScopedTransactionAuditor, BoundaryAuditError
from app.services.scoped_cas_lab_journal import ScopedJournalError
from app.services.write_target_lock import StudioTargetLock

PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'
OLD_SOURCE = '-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }'
OLD = sha256(OLD_SOURCE.encode()).hexdigest()
NEW = sha256(b'-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 9 }').hexdigest()
A = 'ServerStorage/RobloxAI_Scoped_Test_A'
B = 'ServerStorage/RobloxAI_Scoped_Test_B'
STAGES = ('prepared','queue_intent','queued','delivered','plugin_succeeded','verified')


class Journal:
    def __init__(self, rows, *, quarantine=True):
        self.rows=rows
        self.quarantine=quarantine
        self.changed_on_check=False
        self.custom_error=None
    def history(self,txid):
        if not self.rows or txid!=self.rows[0]['txid']:
            raise RuntimeError('missing')
        return [dict(r) for r in self.rows]
    def assert_clear(self,target):
        if target!=self.rows[0]['target']:
            raise RuntimeError('wrong target')
        if self.custom_error:
            raise ScopedJournalError(self.custom_error)
        if self.quarantine:
            raise ScopedJournalError('unresolved_prior_scoped_write')


class Store:
    def __init__(self,record):self.record=record
    def load(self,key):
        if isinstance(self.record,Exception):raise self.record
        return self.record


@pytest.fixture(params=(A,B))
def env(request,tmp_path):
    target=request.param
    txid,backup_id,reqid=str(uuid4()),str(uuid4()),str(uuid4())
    when=(datetime.now(timezone.utc)-timedelta(seconds=300)).isoformat()
    rows=[dict(txid=txid,seq=i,project=PROJECT,target=target,expected=OLD,proposed=NEW,
               backup_id=backup_id,state=state,time=when,
               request_id=reqid if state in {'queued','delivered','plugin_succeeded'} else '')
          for i,state in enumerate(STAGES)]
    j=Journal(rows)
    backup=Store(SimpleNamespace(backup_id=backup_id,target=tuple(target.split('/')),
                                  project_name=PROJECT,script_class='ModuleScript',
                                  expected_sha256=OLD,proposed_sha256=NEW,original_source=OLD_SOURCE))
    policy=Store(SimpleNamespace(transaction_id=txid,backup_id=backup_id,project=PROJECT,
                                 target=tuple(target.split('/')),script_class='ModuleScript',
                                 review_status='authorized',expected_sha256=OLD,proposed_sha256=NEW,
                                 plan_fingerprint=OLD,action_fingerprint=NEW,
                                 policy_fingerprint=sha256(b'policy').hexdigest()))
    audit=ScopedTransactionAuditor(journal=j,backup=backup,policy_receipts=policy)
    root=tmp_path/'locks';root.mkdir()
    lock=StudioTargetLock(root,project=PROJECT,target=tuple(target.split('/')))
    guard=LiveInterruptionGuard(auditor=audit,lock=lock,txid=txid,target=tuple(target.split('/')))
    return SimpleNamespace(txid=txid,target=target,rows=rows,j=j,b=backup,p=policy,a=audit,
                           lock=lock,guard=guard)


def trim(e,stage,*,recent=False):
    if stage in STAGES:
        e.j.rows=e.rows[:STAGES.index(stage)+1]
    elif stage=='unknown':
        e.j.rows=e.rows[:2]+[dict(e.rows[2],seq=2,state='unknown',request_id='')]
    elif stage=='plugin_failed':
        e.j.rows=e.rows[:4]+[dict(e.rows[4],seq=4,state='plugin_failed',request_id='')]
    if recent:
        e.j.rows[-1]['time']=datetime.now(timezone.utc).isoformat()


@pytest.mark.parametrize('state',('prepared','queue_intent','queued','delivered','plugin_succeeded','unknown','plugin_failed'))
def test_seven_live_interruption_states_remain_inert(env,state):
    trim(env,state)
    before=[dict(x) for x in env.j.rows]
    with env.lock:
        out=env.guard.assess(old_session_stopped=True)
    assert out.status=='read_only_ready'
    assert out.durable_state==state
    assert out.target==tuple(env.target.split('/'))
    assert out.reentry_quarantined and out.lock_held
    assert out.evidence=='consistent_plugin_reported'
    assert len(out.evidence_fingerprint)==64
    assert not out.grants_execution and not out.permits_mutation
    assert not out.independently_attested and not out.production_writes_enabled
    assert not out.journal_modified
    assert env.j.rows==before


@pytest.mark.parametrize('state',('queue_intent','queued','delivered','plugin_succeeded'))
def test_old_confirmation_window_blocks(env,state):
    trim(env,state,recent=True)
    with env.lock:
        out=env.guard.assess(old_session_stopped=True)
    assert out.status=='wait_old_confirmation_window'
    assert out.wait_seconds>0


def test_recent_prepared_can_be_audited_without_queue_grace(env):
    trim(env,'prepared',recent=True)
    with env.lock:
        assert env.guard.assess(old_session_stopped=True).status=='read_only_ready'


def test_verified_transaction_is_not_an_incident(env):
    with env.lock,pytest.raises(LiveInterruptionError,match='not_an_unresolved'):
        env.guard.assess(old_session_stopped=True)


def test_old_session_must_be_stopped(env):
    trim(env,'prepared')
    with env.lock,pytest.raises(LiveInterruptionError,match='shutdown'):
        env.guard.assess(old_session_stopped=False)


def test_exact_real_lock_must_be_held(env):
    trim(env,'prepared')
    with pytest.raises(LiveInterruptionError,match='lock_not_held'):
        env.guard.assess(old_session_stopped=True)


def test_wrong_lock_target_fails_at_construction(env,tmp_path):
    wrong='B' if env.target==A else 'A'
    t=('ServerStorage','RobloxAI_Scoped_Test_'+wrong)
    root=tmp_path/'different';root.mkdir()
    lock=StudioTargetLock(root,project=PROJECT,target=t)
    with pytest.raises(LiveInterruptionError,match='exact_disposable'):
        LiveInterruptionGuard(auditor=env.a,lock=lock,txid=env.txid,target=tuple(env.target.split('/')))


def test_fake_lock_rejected(env):
    with pytest.raises(TypeError):
        LiveInterruptionGuard(auditor=env.a,lock=SimpleNamespace(held=True),
                              txid=env.txid,target=tuple(env.target.split('/')))


@pytest.mark.parametrize('bad_target',(('ServerScriptService','Important'),('ServerStorage','Other'),('ServerStorage',)))
def test_unallowlisted_targets_rejected(env,bad_target):
    with pytest.raises(LiveInterruptionError):
        LiveInterruptionGuard(auditor=env.a,lock=env.lock,txid=env.txid,target=bad_target)


def test_missing_policy_receipt_blocks(env):
    trim(env,'prepared')
    env.p.record=RuntimeError('missing_or_linked_policy_receipt')
    with env.lock,pytest.raises(LiveInterruptionError,match='trusted_policy'):
        env.guard.assess(old_session_stopped=True)


def test_tampered_backup_blocks(env):
    trim(env,'prepared')
    env.b.record.original_source='return { value = 100 }'
    with env.lock,pytest.raises(BoundaryAuditError):
        env.guard.assess(old_session_stopped=True)


def test_quarantine_must_exist(env):
    trim(env,'prepared');env.j.quarantine=False
    with env.lock,pytest.raises(LiveInterruptionError,match='dangerous_reentry'):
        env.guard.assess(old_session_stopped=True)


def test_unexpected_quarantine_error_not_considered_success(env):
    trim(env,'prepared');env.j.custom_error='broken_file'
    with env.lock,pytest.raises(LiveInterruptionError,match='quarantine_integrity'):
        env.guard.assess(old_session_stopped=True)


def test_incident_reports_change_if_state_changes(env):
    trim(env,'prepared')
    with env.lock:
        a=env.guard.assess(old_session_stopped=True)
        trim(env,'queued')
        b=env.guard.assess(old_session_stopped=True)
    assert a.evidence_fingerprint!=b.evidence_fingerprint


@pytest.mark.parametrize('bad',('','OBSERVE '+OLD[:12].upper(),'observe '+NEW[:12].upper(),None))
def test_invalid_observe_phrase_fails_before_read(env,bad):
    trim(env,'prepared')
    with env.lock,pytest.raises(LiveInterruptionError,match='observation_phrase'):
        env.guard.observe(reader=object(),old_session_stopped=True,confirmation=bad)


def test_observation_not_allowed_with_pending_confirmation_window(env):
    trim(env,'queued',recent=True)
    with env.lock,pytest.raises(LiveInterruptionError,match='old_confirmation'):
        env.guard.observe(reader=object(),old_session_stopped=True,
                          confirmation='OBSERVE '+NEW[:12].upper())


def test_wrong_reader_rejected(env):
    trim(env,'prepared')
    with env.lock,pytest.raises(LiveInterruptionError,match='actual_E2'):
        env.guard.observe(reader=SimpleNamespace(auditor=env.a,lock=env.lock),
                          old_session_stopped=True,confirmation='OBSERVE '+NEW[:12].upper())


def test_mutation_methods_never_exist():
    assert all(not hasattr(LiveInterruptionGuard, method) for method in
               ('write','queue','reconcile','rollback','apply','restore'))
    assert all(not hasattr(LiveInterruptionAssessment, method) for method in
               ('write','queue','reconcile','rollback'))


def _reader(env,monkeypatch,*,observation='observed_expected',hash_value=OLD,
            journal_state='prepared',modify_journal=False,throws=False):
    # Directly use real E2 class identity, not a duck-typed fake writer.
    # Its actual read method is separately covered by the E2 integration suite.
    from app.services.scoped_recovery_readback import ScopedRecoveryReadback
    reader=object.__new__(ScopedRecoveryReadback)
    reader.auditor=env.a
    reader.lock=env.lock
    calls=[]
    def read(txid,*,old_session_stopped):
        calls.append(txid)
        if throws:
            raise RuntimeError('bridge_lost')
        if modify_journal:
            env.j.rows[-1]['state']='unknown'
        return SimpleNamespace(transaction_id=txid,target=env.target,
                               journal_state=journal_state,evidence='consistent_plugin_reported',
                               observation=observation,observed_sha256=hash_value,
                               request_id=str(uuid4()),independently_attested=False,
                               permits_mutation=False,journal_modified=False)
    monkeypatch.setattr(reader,'observe_uncertain',read)
    return reader,calls


@pytest.mark.parametrize('observed,hash_value',[
    ('observed_expected',OLD), ('observed_desired',NEW),('observed_other','f'*64),
])
def test_one_shot_live_read_only_observation(env,monkeypatch,observed,hash_value):
    trim(env,'prepared')
    reader,calls=_reader(env,monkeypatch,observation=observed,hash_value=hash_value)
    original=[dict(x) for x in env.j.rows]
    with env.lock:
        out=env.guard.observe(reader=reader,old_session_stopped=True,
                              confirmation='OBSERVE '+NEW[:12].upper())
        with pytest.raises(LiveInterruptionError,match='one_live_observation'):
            env.guard.observe(reader=reader,old_session_stopped=True,
                              confirmation='OBSERVE '+NEW[:12].upper())
    assert out.observed_state==observed
    assert out.observed_sha256==hash_value
    assert not out.journal_modified and not out.permits_mutation
    assert out.incident.reentry_quarantined
    assert env.j.rows==original and calls==[env.txid]


def test_bridge_failure_consumes_one_attempt(env,monkeypatch):
    trim(env,'prepared')
    reader,calls=_reader(env,monkeypatch,throws=True)
    with env.lock:
        with pytest.raises(RuntimeError,match='bridge_lost'):
            env.guard.observe(reader=reader,old_session_stopped=True,
                              confirmation='OBSERVE '+NEW[:12].upper())
        with pytest.raises(LiveInterruptionError,match='one_live_observation'):
            env.guard.observe(reader=reader,old_session_stopped=True,
                              confirmation='OBSERVE '+NEW[:12].upper())
    assert calls==[env.txid]


@pytest.mark.parametrize('broken',('wrong_target','wrong_txid','wrong_evidence','bad_reported_status'))
def test_inconsistent_readback_is_rejected(env,monkeypatch,broken):
    trim(env,'prepared')
    reader,calls=_reader(env,monkeypatch)
    def invalid(txid,*,old_session_stopped):
        values=dict(transaction_id=txid,target=env.target,journal_state='prepared',
                    evidence='consistent_plugin_reported',observation='observed_expected',
                    observed_sha256=OLD,request_id=str(uuid4()),
                    independently_attested=False,permits_mutation=False,journal_modified=False)
        if broken=='wrong_target':values['target']=B if env.target==A else A
        if broken=='wrong_txid':values['transaction_id']=str(uuid4())
        if broken=='wrong_evidence':values['evidence']='missing_policy_evidence'
        if broken=='bad_reported_status':values['observation']='verified'
        return SimpleNamespace(**values)
    monkeypatch.setattr(reader,'observe_uncertain',invalid)
    with env.lock,pytest.raises((LiveInterruptionError, BoundaryAuditError)):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          confirmation='OBSERVE '+NEW[:12].upper())


def test_journal_change_during_network_read_detected(env,monkeypatch):
    trim(env,'prepared')
    reader,_=_reader(env,monkeypatch,modify_journal=True)
    with env.lock,pytest.raises((LiveInterruptionError, BoundaryAuditError)):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          confirmation='OBSERVE '+NEW[:12].upper())


@pytest.mark.parametrize('observed,hash_value',[
    ('observed_desired',OLD), ('observed_expected',NEW),
    ('observed_other',OLD), ('observed_expected','not-a-sha'),
])
def test_inconsistent_hash_classification_fails_closed(env,monkeypatch,observed,hash_value):
    trim(env,'prepared')
    reader,_=_reader(env,monkeypatch,observation=observed,hash_value=hash_value)
    with env.lock,pytest.raises(LiveInterruptionError,match='fresh_read_did_not_match'):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          confirmation='OBSERVE '+NEW[:12].upper())


def test_noncanonical_read_request_id_rejected(env,monkeypatch):
    trim(env,'prepared')
    reader,_=_reader(env,monkeypatch)
    def invalid(txid,*,old_session_stopped):
        return SimpleNamespace(transaction_id=txid,target=env.target,
                               journal_state='prepared',evidence='consistent_plugin_reported',
                               observation='observed_expected',observed_sha256=OLD,
                               request_id='not-a-uuid',independently_attested=False,
                               permits_mutation=False,journal_modified=False)
    monkeypatch.setattr(reader,'observe_uncertain',invalid)
    with env.lock,pytest.raises(LiveInterruptionError,match='fresh_read_did_not_match'):
        env.guard.observe(reader=reader,old_session_stopped=True,
                          confirmation='OBSERVE '+NEW[:12].upper())
