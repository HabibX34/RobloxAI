# ============================================================================
# ROBLOXAI | STEP 18.5G2 SUPERVISED QUEUED LIVE SAFETY TESTS
# File: server/tests/test_queued_live_supervision.py
# Version: 0.1.0
# Purpose: Fail closed on stale journal, lock loss, unauthorized source claims,
#          and false inference from queued/delivered plugin ACK evidence.
# Notes: Self-contained; do not depend on importing sibling pytest modules.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4
import copy

import pytest

from app.services.scoped_cas_lab_journal import ScopedJournalError
from app.services.write_target_lock import StudioTargetLock
from app.services.queued_interruption_guard import QueuedInterruptionAssessment, QueuedInterruptionObservation
from app.services import queued_live_supervision as q

T_A = ('ServerStorage', 'RobloxAI_Scoped_Test_A')
T_B = ('ServerStorage', 'RobloxAI_Scoped_Test_B')
PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'
EXP = 'a'*64
PRO = 'b'*64
OTHER = 'f'*64


class FakeJournal:
    def __init__(self, root, rows=None):
        self.root = root
        self.rows = list(rows or ())
        self.failure = None
        self.before_second = None
        self.calls = 0

    def audit(self):
        self.calls += 1
        if self.before_second and self.calls == 2:
            self.before_second()
        return copy.deepcopy(self.rows)

    def assert_clear(self, target):
        if self.failure:
            raise ScopedJournalError(self.failure)
        if any(r['target']==target and r['state'] in q._UNRESOLVED for r in self.rows):
            raise ScopedJournalError('unresolved_prior_scoped_write')


def row(target=T_A, state='verified'):
    return {'txid':str(uuid4()), 'target':'/'.join(target), 'state':state,
            'digest':sha256(str(uuid4()).encode()).hexdigest()}


@pytest.fixture(params=(T_A,T_B))
def env(tmp_path, monkeypatch, request):
    target=request.param
    path=tmp_path/'locks'; path.mkdir()
    lock=StudioTargetLock(path,project=PROJECT,target=target)
    j=FakeJournal(tmp_path/'journal', [row(target),row(T_A if target == T_B else T_B)])
    monkeypatch.setattr(q,'ScopedLabJournal',FakeJournal)
    supervisor=q.QueuedLiveSupervisor(journal=j,lock=lock,target=target)
    return SimpleNamespace(target=target,lock=lock,journal=j,supervisor=supervisor)


def assessment(**kwargs):
    base=QueuedInterruptionAssessment(
        transaction_id=str(uuid4()),target=T_A,durable_state='queued',last_queue_event='queued',
        ambiguity='queued_does_not_prove_undelivered',status='read_only_ready',reason='fresh_read_required',
        wait_seconds=0,transport_request_id=str(uuid4()),journal_events=3,
        expected_sha256=EXP,proposed_sha256=PRO,evidence_fingerprint='c'*64,
    )
    return replace(base,**kwargs)


def observation(a=None, state='observed_expected', observed=EXP, **kwargs):
    a=a or assessment()
    o=QueuedInterruptionObservation(a,state,observed,str(uuid4()),'no_causation_proven')
    return replace(o,**kwargs)


def test_preflight_reports_manual_setup_only_and_never_authorizes(env):
    original=copy.deepcopy(env.journal.rows)
    with env.lock:
        r=env.supervisor.preflight(disposable_place_acknowledged=True)
    assert r.target == env.target and r.transaction_count==2 and r.settled_target_count==1
    assert r.status=='manual_setup_only' and r.unresolved_target_count==0
    assert len(r.informational_fingerprint)==64
    assert not any((r.independently_attested,r.source_inspected,r.studio_cas_plugin_shutdown_verified,
                    r.permits_queue,r.permits_mutation,r.permits_retry,r.permits_reconciliation,
                    r.journal_modified,r.production_writes_enabled))
    assert env.journal.rows==original


@pytest.mark.parametrize('state',['prepared','queue_intent','queued','delivered','plugin_succeeded',
                                   'plugin_failed','unknown','observed_other'])
def test_unresolved_target_blocks_preflight(env,state):
    env.journal.rows.append(row(env.target,state))
    with env.lock:
        r=env.supervisor.preflight(disposable_place_acknowledged=True)
    assert r.status=='blocked_existing_target_quarantine'
    assert r.unresolved_target_count==1
    assert not r.permits_queue


@pytest.mark.parametrize('state',['verified','observed_expected','observed_desired'])
def test_settled_target_allowed_for_manual_setup_only(env,state):
    env.journal.rows.append(row(env.target,state))
    with env.lock:
        r=env.supervisor.preflight(disposable_place_acknowledged=True)
    assert r.status=='manual_setup_only' and r.unresolved_target_count==0
    assert r.settled_target_count==2


def test_other_target_unresolved_does_not_override_own_lock(env):
    other=T_B if env.target==T_A else T_A
    env.journal.rows.append(row(other,'unknown'))
    with env.lock:
        r=env.supervisor.preflight(disposable_place_acknowledged=True)
    assert r.status=='manual_setup_only' and r.other_target_unresolved_count==1


@pytest.mark.parametrize('bad',[False,None,1,'True',0])
def test_requires_exact_human_acknowledgement(env,bad):
    with env.lock,pytest.raises(q.QueuedLiveSupervisionError,match='acknowledgment_required'):
        env.supervisor.preflight(disposable_place_acknowledged=bad)


def test_requires_acquired_kernel_lock(env):
    with pytest.raises(q.QueuedLiveSupervisionError,match='target_lock_must_be_held'):
        env.supervisor.preflight(disposable_place_acknowledged=True)


@pytest.mark.parametrize('bad',[('ServerScriptService','Script'), ('ServerStorage','Unapproved'),('ServerStorage',),'ServerStorage/RobloxAI_Scoped_Test_A',None])
def test_non_allowlisted_target_denied(env,bad):
    with pytest.raises(q.QueuedLiveSupervisionError,match='exact_disposable'):
        q.QueuedLiveSupervisor(journal=env.journal,lock=env.lock,target=bad)


def test_fake_journal_denied(env):
    with pytest.raises(TypeError,match='concrete_journal'):
        q.QueuedLiveSupervisor(journal=SimpleNamespace(audit=lambda:[]),lock=env.lock,target=env.target)


def test_fake_lock_denied(env):
    with pytest.raises(TypeError,match='concrete_journal'):
        q.QueuedLiveSupervisor(journal=env.journal,lock=SimpleNamespace(held=True),target=env.target)


def test_wrong_project_lock_denied(env,tmp_path):
    # Constructor's lock.project contract has to fail before ANY journal IO.
    original=env.lock.project
    env.lock.project='ANOTHER_PROJECT'
    try:
        with pytest.raises(q.QueuedLiveSupervisionError,match='exact_disposable'):
            q.QueuedLiveSupervisor(journal=env.journal,lock=env.lock,target=env.target)
    finally:
        env.lock.project=original


@pytest.mark.parametrize('tamper',[
    lambda r: r.update(state='nonsense'),
    lambda r: r.update(digest='short'),
    lambda r: r.update(txid='not-a-uuid'),
    lambda r: r.update(target='ServerScriptService/Important'),
])
def test_invalid_journal_row_denied(env,tamper):
    tamper(env.journal.rows[0])
    with env.lock,pytest.raises(q.QueuedLiveSupervisionError,match='invalid_journal_audit_record'):
        env.supervisor.preflight(disposable_place_acknowledged=True)


def test_journal_changes_during_preflight_refused(env):
    env.journal.before_second=lambda:env.journal.rows.append(row(env.target))
    with env.lock,pytest.raises(q.QueuedLiveSupervisionError,match='journal_changed'):
        env.supervisor.preflight(disposable_place_acknowledged=True)


def test_unknown_journal_error_is_not_considered_normal_quarantine(env):
    env.journal.failure='corrupt_source_free_chain'
    with env.lock,pytest.raises(q.QueuedLiveSupervisionError,match='journal_integrity'):
        env.supervisor.preflight(disposable_place_acknowledged=True)


def test_assert_clear_disagreement_refused(env):
    env.journal.rows.append(row(env.target,'queued'))
    env.journal.assert_clear=lambda _:None
    with env.lock,pytest.raises(q.QueuedLiveSupervisionError,match='reentry_vs_audit'):
        env.supervisor.preflight(disposable_place_acknowledged=True)


def test_no_journal_changes_on_block(env):
    env.journal.rows.append(row(env.target,'queued'))
    before=copy.deepcopy(env.journal.rows)
    with env.lock:
        env.supervisor.preflight(disposable_place_acknowledged=True)
    assert env.journal.rows==before


@pytest.mark.parametrize('state,expected_status',[
    ('observed_expected','separate_manual_reconciliation_review_only'),
    ('observed_desired','quarantine_proposed_source_present'),
    ('observed_other','quarantine_source_conflict'),
])
def test_review_is_always_nonexecuting(state,expected_status):
    dig={'observed_expected':EXP,'observed_desired':PRO,'observed_other':OTHER}[state]
    r=q.QueuedLiveSupervisor.review_observation(observation(state=state,observed=dig))
    assert r.status==expected_status and r.source_sha256==dig
    assert not any((r.independently_attested,r.causal_execution_proven,r.permits_mutation,
                    r.permits_retry,r.permits_reconciliation,r.journal_modified,r.production_writes_enabled))


def test_success_report_with_baseline_requires_investigation():
    r=q.QueuedLiveSupervisor.review_observation(observation(
        assessment(last_queue_event='plugin_succeeded',durable_state='plugin_succeeded')))
    assert r.status=='quarantine_contradictory_plugin_success'


@pytest.mark.parametrize('mutate',[
    lambda x: replace(x,observation='observed_desired'),
    lambda x: replace(x,observed_sha256='0'*64),
    lambda x: replace(x,read_request_id=x.assessment.transport_request_id),
    lambda x: replace(x,read_request_id='not-uuid'),
    lambda x: replace(x,independently_attested=True),
    lambda x: replace(x,permits_reconciliation=True),
    lambda x: replace(x,journal_modified=True),
    lambda x: replace(x,assessment=replace(x.assessment,permits_mutation=True)),
    lambda x: replace(x,assessment=replace(x.assessment,permits_retry=True)),
    lambda x: replace(x,assessment=replace(x.assessment,production_writes_enabled=True)),
    lambda x: replace(x,assessment=replace(x.assessment,status='wait_old_confirmation_window')),
    lambda x: replace(x,assessment=replace(x.assessment,lock_held=False)),
    lambda x: replace(x,assessment=replace(x.assessment,reentry_quarantined=False)),
    lambda x: replace(x,assessment=replace(x.assessment,target=('ServerScriptService','Important'))),
    lambda x: replace(x,assessment=replace(x.assessment,durable_state='verified')),
    lambda x: replace(x,assessment=replace(x.assessment,evidence_fingerprint='bad')),
    lambda x: replace(x,assessment=replace(x.assessment,expected_sha256=PRO)),
])
def test_inconsistent_review_evidence_refused(mutate):
    with pytest.raises(q.QueuedLiveSupervisionError,match='inconsistent_readback'):
        q.QueuedLiveSupervisor.review_observation(mutate(observation()))


def test_user_entered_dict_cannot_impersonate_g1_receipt():
    with pytest.raises(TypeError,match='genuine_g1'):
        q.QueuedLiveSupervisor.review_observation({'observed_sha256':EXP})


def test_other_object_cannot_impersonate_g1_receipt():
    with pytest.raises(TypeError,match='genuine_g1'):
        q.QueuedLiveSupervisor.review_observation(SimpleNamespace(**observation().__dict__))
