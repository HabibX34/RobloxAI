# ============================================================================
# ROBLOXAI | STEP 18.5E1 SCOPED RECOVERY EVIDENCE AUDIT TESTS
# File: server/tests/test_scoped_transaction_audit.py
# Version: 0.1.0
# Purpose: Source-free consistency, crash/timeout quarantine, conditional
#          rollback candidate-only and no executable recovery permission.
# ============================================================================
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.scoped_transaction_audit import (
    BoundaryAuditError, ScopedTransactionAuditor,
)

ORIGINAL = '-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }'
DESIRED = '-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 5 }'
OLD = sha256(ORIGINAL.encode()).hexdigest()
NEW = sha256(DESIRED.encode()).hexdigest()
PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'
PATH_A = 'ServerStorage/RobloxAI_Scoped_Test_A'
PATH_B = 'ServerStorage/RobloxAI_Scoped_Test_B'
VERIFIED = ['prepared','queue_intent','queued','delivered','plugin_succeeded','verified']


class FakeJournal:
    def __init__(self, rows):self.rows = rows
    def history(self, txid):
        if not self.rows: raise ValueError('missing')
        if self.rows[0]['txid'] != txid: raise ValueError('wrong')
        return [dict(row) for row in self.rows]


class FakeStore:
    def __init__(self, value): self.value = value
    def load(self, ident):
        if isinstance(self.value, Exception): raise self.value
        return self.value


@pytest.fixture

def e():
    txid = str(uuid4())
    backup_id = str(uuid4())
    request_id = str(uuid4())
    now = datetime.now(timezone.utc)
    rows = []
    for index,state in enumerate(VERIFIED):
        rows.append(dict(txid=txid, seq=index, project=PROJECT, target=PATH_A,
                         expected=OLD, proposed=NEW, backup_id=backup_id,
                         request_id=request_id if state in {'queued','delivered','plugin_succeeded'} else '',
                         state=state, time=(now - timedelta(seconds=250)).isoformat()))
    backup = SimpleNamespace(backup_id=backup_id, target=tuple(PATH_A.split('/')),
                             project_name=PROJECT, script_class='ModuleScript',
                             expected_sha256=OLD, proposed_sha256=NEW,
                             original_source=ORIGINAL)
    policy = SimpleNamespace(transaction_id=txid, backup_id=backup_id, project=PROJECT,
                             target=tuple(PATH_A.split('/')), script_class='ModuleScript',
                             review_status='authorized', expected_sha256=OLD,
                             proposed_sha256=NEW, plan_fingerprint=OLD,
                             action_fingerprint=NEW, policy_fingerprint=sha256(b'policy').hexdigest())
    j = FakeJournal(rows)
    b = FakeStore(backup)
    p = FakeStore(policy)
    a = ScopedTransactionAuditor(journal=j, backup=b, policy_receipts=p)
    return SimpleNamespace(txid=txid, rows=rows, j=j, b=b, p=p, a=a)


def test_verified_read_only_report(e):
    x = e.a.audit(e.txid)
    assert x.last_state=='verified'
    assert x.evidence=='consistent_plugin_reported'
    assert x.rollback=='candidate_assessment_only'
    assert x.has_matching_backup and x.has_matching_policy_receipt
    assert not x.independently_attested and not x.production_writes_enabled and not x.grants_execution
    assert not hasattr(x, 'original_source')


def test_target_b_supported(e):
    for row in e.rows: row['target']=PATH_B
    e.b.value.target=tuple(PATH_B.split('/'))
    e.p.value.target=tuple(PATH_B.split('/'))
    assert e.a.audit(e.txid).target==PATH_B


def test_policy_missing_is_never_treated_as_authorization(e):
    e.p.value=RuntimeError('missing_or_linked_policy_receipt')
    result=e.a.audit(e.txid)
    assert result.evidence=='missing_policy_evidence'
    assert result.rollback=='blocked' and not result.has_matching_policy_receipt


@pytest.mark.parametrize('error', ['corrupt_receipt','invalid_json','wrong_hmac','duplicate_policy_field'])
def test_corrupt_policy_never_falls_back_to_legacy(e,error):
    e.p.value=RuntimeError(error)
    with pytest.raises(BoundaryAuditError,match='policy_receipt_missing_or_integrity_invalid'):
        e.a.audit(e.txid)


@pytest.mark.parametrize('field, value', [
    ('backup_id',str(uuid4())),('target',('ServerStorage','Other')),
    ('project_name','REAL_PROJECT'),('script_class','Script'),
    ('expected_sha256','0'*64),('proposed_sha256','0'*64),
    ('original_source',DESIRED),
])
def test_backup_mismatch_blocks(e,field,value):
    e.b.value=SimpleNamespace(**{**vars(e.b.value),field:value})
    with pytest.raises(BoundaryAuditError):e.a.audit(e.txid)


@pytest.mark.parametrize('field,value', [
    ('transaction_id',str(uuid4())),('backup_id',str(uuid4())),
    ('target',('ServerStorage','Other')),('project','REAL_PROJECT'),
    ('script_class','Script'),('review_status','denied'),
    ('expected_sha256','0'*64),('proposed_sha256','0'*64),
    ('plan_fingerprint','not-a-hash'),('action_fingerprint','0'),('policy_fingerprint','a'),
])
def test_policy_metadata_mismatch_blocks(e,field,value):
    e.p.value=SimpleNamespace(**{**vars(e.p.value),field:value})
    with pytest.raises(BoundaryAuditError):e.a.audit(e.txid)


def test_journal_missing_is_not_hidden(e):
    e.j.rows=[]
    with pytest.raises(BoundaryAuditError,match='journal_missing_or_integrity_invalid'):
        e.a.audit(e.txid)


def test_verified_requires_complete_delivery_chain(e):
    e.rows.pop(-2)
    e.rows[-1]['seq']=len(e.rows)-1
    with pytest.raises(BoundaryAuditError,match='verified_without_required_delivery_chain'):
        e.a.audit(e.txid)


def test_request_id_must_stay_identical(e):
    e.rows[3]['request_id']=str(uuid4())
    with pytest.raises(BoundaryAuditError,match='transport_request_identity_mismatch'):
        e.a.audit(e.txid)


@pytest.mark.parametrize('field,value', [('target','ServerScriptService/Game'),('project','NORMAL_GAME'),
                                        ('expected','not-hash'),('proposed',OLD)])
def test_origin_outside_scope_blocks(e,field,value):
    for row in e.rows:row[field]=value
    with pytest.raises(BoundaryAuditError):e.a.audit(e.txid)


def test_cross_record_identity_mismatch_blocks(e):
    e.rows[-1]['backup_id']=str(uuid4())
    with pytest.raises(BoundaryAuditError,match='inconsistent_transaction_identity'):
        e.a.audit(e.txid)


@pytest.mark.parametrize('last', ['prepared','queue_intent','queued','delivered','plugin_succeeded','unknown','plugin_failed','observed_other'])
def test_interrupted_states_no_rollback(e,last):
    if last in VERIFIED:
        e.j.rows=e.rows[:VERIFIED.index(last)+1]
    else:
        e.j.rows=e.rows[:4]+[dict(e.rows[4],seq=4,state=last)]
    result=e.a.audit(e.txid)
    assert result.rollback=='blocked'
    assert not result.grants_execution


def test_recovery_requires_explicit_stopped_session(e):
    e.j.rows=e.rows[:4]
    x=e.a.recovery_assessment(e.txid,old_session_stopped=False)
    assert x.status=='blocked' and not x.permits_mutation


def test_recovery_waits_out_old_confirmation_window(e):
    e.j.rows=e.rows[:4]
    e.j.rows[-1]['time']=datetime.now(timezone.utc).isoformat()
    x=e.a.recovery_assessment(e.txid,old_session_stopped=True)
    assert x.status=='blocked' and x.seconds_remaining>=190


def test_recovery_after_expiry_is_still_read_only(e):
    e.j.rows=e.rows[:4]
    x=e.a.recovery_assessment(e.txid,old_session_stopped=True)
    assert x.status=='read_only_assessment_only' and not x.permits_mutation


def test_recovery_does_not_clear_verified_record(e):
    x=e.a.recovery_assessment(e.txid,old_session_stopped=True)
    assert x.status=='settled' and not x.permits_mutation


def test_recovery_conflict_stays_quarantined(e):
    e.j.rows=e.rows[:4]+[dict(e.rows[4],seq=4,state='observed_other')]
    x=e.a.recovery_assessment(e.txid,old_session_stopped=True)
    assert x.status=='quarantined' and not x.permits_mutation


@pytest.mark.parametrize('sha,phrase,status', [
    (NEW,'ASSESS '+NEW[:12].upper(),'candidate_only'),
    (OLD,'ASSESS '+NEW[:12].upper(),'blocked'),
    ('0'*64,'ASSESS '+NEW[:12].upper(),'blocked'),
])
def test_rollback_candidate_is_nonexecuting(e,sha,phrase,status):
    x=e.a.rollback_assessment(e.txid,observed_sha256=sha,human_confirmation=phrase)
    assert x.status==status and not x.permits_mutation
    assert x.restore_sha256==OLD


@pytest.mark.parametrize('phrase',['','YES','ASSESS '+OLD[:12].upper(),'assess '+NEW[:12],None])
def test_rollback_exact_local_human_phrase_required(e,phrase):
    with pytest.raises(BoundaryAuditError,match='exact_manual_assessment_phrase_required'):
        e.a.rollback_assessment(e.txid,observed_sha256=NEW,human_confirmation=phrase)


def test_rollback_for_unverified_transaction_blocked(e):
    e.j.rows=e.rows[:4]
    x=e.a.rollback_assessment(e.txid,observed_sha256=NEW,
                               human_confirmation='ASSESS '+NEW[:12].upper())
    assert x.status=='blocked' and not x.permits_mutation


def test_observation_is_not_trusted_studio_attestation(e):
    x=e.a.rollback_assessment(e.txid,observed_sha256=NEW,
                               human_confirmation='ASSESS '+NEW[:12].upper())
    assert 'fresh_authenticated_studio_read' in x.reason
    assert not hasattr(x,'restore_source')
