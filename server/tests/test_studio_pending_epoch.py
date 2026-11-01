# ============================================================================
# ROBLOXAI | STEP 18.5H1 PENDING SESSION EPOCH CONTRACT TESTS
# File: server/tests/test_studio_pending_epoch.py
# Version: 0.1.0
# Purpose: Test fail-closed session invalidation, exact command binding and
#          model-only/no-write safety characteristics under synthetic time.
# ============================================================================
from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from uuid import uuid4
from hashlib import sha256
import pytest

from app.services.studio_pending_epoch import (
    PendingEpochGuard, SessionEpochError, CommandGateAssessment, SessionEpoch,
    PendingCommand,
)

A = ("ServerStorage", "RobloxAI_Scoped_Test_A")
B = ("ServerStorage", "RobloxAI_Scoped_Test_B")
OLD = sha256(b"-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }").hexdigest()
NEW = sha256(b"-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 8 }").hexdigest()


def setup(target=A, lifetime=60, pending=30):
    tick = [1000.0]
    guard = PendingEpochGuard(expected_universe_id=123, expected_place_id=456,
                             clock=lambda: tick[0],
                             max_session_seconds=lifetime,
                             max_pending_seconds=pending)
    session = guard.pair(session_label="disposable_session_01", universe_id=123, place_id=456)
    rid = str(uuid4())
    p = guard.queue(request_id=rid, target=target, expected_sha256=OLD,
                    proposed_sha256=NEW, session_label=session.session_label,
                    epoch_id=session.epoch_id)
    return tick, guard, session, rid, p


def deliver(g, s, rid):
    return g.delivered(request_id=rid, session_label=s.session_label, epoch_id=s.epoch_id)


_DEFAULT = object()
def inspect(g, s, rid, *, target=A, expected_sha256=OLD, proposed_sha256=NEW,
            session_label=_DEFAULT, epoch_id=_DEFAULT, request_id=_DEFAULT):
    return g.inspect_pending(request_id=rid if request_id is _DEFAULT else request_id,
                             target=target, expected_sha256=expected_sha256,
                             proposed_sha256=proposed_sha256,
                             session_label=s.session_label if session_label is _DEFAULT else session_label,
                             epoch_id=s.epoch_id if epoch_id is _DEFAULT else epoch_id)


def test_matching_claim_is_explicitly_not_execution():
    _, g, s, rid, _ = setup()
    deliver(g,s,rid)
    v=inspect(g,s,rid)
    assert type(v) is CommandGateAssessment
    assert v.status == 'contract_only' and v.continuity_matches
    assert v.command_consumed and not v.grants_execution
    assert not v.studio_mutation_authorized and not v.production_writes_enabled
    assert not v.permits_requeue and not v.permits_reconciliation
    assert not v.independently_attested and g.no_execution_capability

@pytest.mark.parametrize('target',[A,B])
def test_exact_disposable_targets(target):
    _,g,s,rid,p = setup(target)
    assert p.target==target
    deliver(g,s,rid)
    assert inspect(g,s,rid,target=target).continuity_matches

@pytest.mark.parametrize('bad',[
    ('ServerStorage','Other'),('Workspace','RobloxAI_Scoped_Test_A'),
    ('ServerScriptService','RobloxAI_Scoped_Test_A'),
    ('ServerStorage','RobloxAI_Scoped_Test_A','Nested'),
    ['ServerStorage','RobloxAI_Scoped_Test_A'],
    'ServerStorage/RobloxAI_Scoped_Test_A',[],None,
])
def test_queue_rejects_non_allowlisted_target(bad):
    _,g,s,_,_ = setup()
    with pytest.raises(SessionEpochError):
        g.queue(request_id=str(uuid4()),target=bad,expected_sha256=OLD,
                proposed_sha256=NEW,session_label=s.session_label,epoch_id=s.epoch_id)

@pytest.mark.parametrize('bad',[-1,0,True,False,2**63,1.1,None,'123',[],{}])
def test_expected_identity_rejects_invalid_values(bad):
    with pytest.raises(SessionEpochError):
        PendingEpochGuard(expected_universe_id=bad,expected_place_id=456)
    with pytest.raises(SessionEpochError):
        PendingEpochGuard(expected_universe_id=123,expected_place_id=bad)

@pytest.mark.parametrize('universe,place',[(999,456),(123,999), (0,456), (123,-1),
                                          (True,456),(123,False),(2**63,456), (123,'456')])
def test_claims_invalid_or_mismatched(universe,place):
    g=PendingEpochGuard(expected_universe_id=123,expected_place_id=456)
    with pytest.raises(SessionEpochError):
        g.pair(session_label='disposable_session_01',universe_id=universe,place_id=place)
    with pytest.raises(SessionEpochError):
        g.pair(session_label='disposable_session_01',universe_id=123,place_id=456)

@pytest.mark.parametrize('label',[None,1,'short',' space included ','','a'*129,'a'*15,'invalid/slash','a\n'*16])
def test_invalid_session_label_rejected(label):
    g=PendingEpochGuard(expected_universe_id=123,expected_place_id=456)
    with pytest.raises(SessionEpochError):
        g.pair(session_label=label,universe_id=123,place_id=456)

@pytest.mark.parametrize('bad',['readonly','production','scoped-cas',None,17,''])
def test_invalid_session_role_rejected(bad):
    g=PendingEpochGuard(expected_universe_id=123,expected_place_id=456)
    with pytest.raises(SessionEpochError):
        g.pair(session_label='disposable_session_01',universe_id=123,place_id=456,role=bad)

@pytest.mark.parametrize('session_secs,pending_secs',[(0,1),(61,1),(5,6),(15,0),(30,31),(True,1),(60,False),('60',30)])
def test_bounded_lifetime_required(session_secs,pending_secs):
    with pytest.raises(SessionEpochError):
        PendingEpochGuard(expected_universe_id=123,expected_place_id=456,
                          max_session_seconds=session_secs,max_pending_seconds=pending_secs)

@pytest.mark.parametrize('bad', [None, True, float('nan'), float('inf'), -1, '10', [], {}])
def test_untrusted_clock_rejected_on_pair(bad):
    g=PendingEpochGuard(expected_universe_id=123,expected_place_id=456,clock=lambda:bad)
    with pytest.raises(SessionEpochError):
        g.pair(session_label='disposable_session_01',universe_id=123,place_id=456)

@pytest.mark.parametrize('reason',["user_disconnect", "server_stopped", "plugin_disabled",
                                   "session_replaced", "session_expired", "pending_expired",
                                   "pending_command_binding_mismatch", "transport_unavailable",
                                   "untrusted_identity", "unexpected_shutdown"])
def test_every_revocation_blocks_old_command(reason):
    _,g,s,rid,_=setup()
    deliver(g,s,rid)
    g.revoke(reason)
    assert not g.pending
    with pytest.raises(SessionEpochError): inspect(g,s,rid)
    with pytest.raises(SessionEpochError): deliver(g,s,rid)
    with pytest.raises(SessionEpochError):
        g.queue(request_id=str(uuid4()),target=A,expected_sha256=OLD,proposed_sha256=NEW,
                session_label=s.session_label,epoch_id=s.epoch_id)

@pytest.mark.parametrize('bad',["",'close','server_restart',None,True,10])
def test_revocation_requires_known_reason(bad):
    _,g,s,rid,_=setup()
    with pytest.raises(SessionEpochError):g.revoke(bad)
    deliver(g,s,rid)
    assert inspect(g,s,rid).continuity_matches

@pytest.mark.parametrize('elapsed',[30, 31, 50, 60, 90])
def test_expired_command_or_session_never_valid(elapsed):
    clock,g,s,rid,_=setup()
    deliver(g,s,rid)
    clock[0]+=elapsed
    with pytest.raises(SessionEpochError): inspect(g,s,rid)
    assert not g.pending

@pytest.mark.parametrize('elapsed',[0,0.1,29.999])
def test_time_before_expiry_is_candidate_only(elapsed):
    clock,g,s,rid,_=setup()
    deliver(g,s,rid)
    clock[0]+=elapsed
    assert inspect(g,s,rid).status=='contract_only'


def test_clock_rollback_is_rejected():
    clock,g,s,rid,_=setup()
    deliver(g,s,rid)
    clock[0]=999
    with pytest.raises(SessionEpochError):inspect(g,s,rid)


def test_session_expires_before_longer_pending():
    clock,g,s,rid,_=setup(lifetime=10,pending=10)
    deliver(g,s,rid)
    clock[0]+=10
    with pytest.raises(SessionEpochError):inspect(g,s,rid)


def test_delivery_must_precede_gate():
    _,g,s,rid,_=setup()
    with pytest.raises(SessionEpochError):inspect(g,s,rid)
    deliver(g,s,rid)
    assert inspect(g,s,rid).status=='contract_only'


def test_second_delivery_rejected():
    _,g,s,rid,_=setup()
    deliver(g,s,rid)
    with pytest.raises(SessionEpochError):deliver(g,s,rid)


def test_gate_consumed_prevents_replay():
    _,g,s,rid,_=setup()
    deliver(g,s,rid)
    inspect(g,s,rid)
    with pytest.raises(SessionEpochError,match='replay'):inspect(g,s,rid)

@pytest.mark.parametrize('field,bad',[('request_id',str(uuid4())),('target',B),('expected_sha256','c'*64),
                                    ('proposed_sha256','d'*64),('request_id','x'),
                                    ('expected_sha256','not-sha'),('proposed_sha256',None),
                                    ('target',list(A))])
def test_wrong_command_identity_revokes(field,bad):
    _,g,s,rid,_=setup()
    deliver(g,s,rid)
    kwargs={field:bad}
    with pytest.raises(SessionEpochError,match='pending_command_binding_mismatch'):
        inspect(g,s,rid,**kwargs)
    assert not g.pending
    with pytest.raises(SessionEpochError):inspect(g,s,rid)

@pytest.mark.parametrize('bad',['wrong_session',123,None,''])
def test_wrong_session_refused(bad):
    _,g,s,rid,_=setup()
    with pytest.raises(SessionEpochError):
        g.queue(request_id=str(uuid4()),target=A,expected_sha256=OLD,proposed_sha256=NEW,
                session_label=bad,epoch_id=s.epoch_id)
    deliver(g,s,rid)
    with pytest.raises(SessionEpochError):inspect(g,s,rid,session_label=bad)

@pytest.mark.parametrize('bad',['wrong_epoch','',None,123,'0'*64])
def test_old_epoch_refused(bad):
    _,g,s,rid,_=setup()
    deliver(g,s,rid)
    with pytest.raises(SessionEpochError):inspect(g,s,rid,epoch_id=bad)


def test_real_restart_cannot_reuse_old_epoch():
    clock,g,s,rid,_=setup()
    deliver(g,s,rid)
    restarted=PendingEpochGuard(expected_universe_id=123,expected_place_id=456,clock=lambda:clock[0])
    news=restarted.pair(session_label='disposable_session_02',universe_id=123,place_id=456)
    assert news.epoch_id != s.epoch_id
    with pytest.raises(SessionEpochError):inspect(restarted,s,rid)
    with pytest.raises(SessionEpochError):
        restarted.queue(request_id=str(uuid4()),target=A,expected_sha256=OLD,
                        proposed_sha256=NEW,session_label=s.session_label,epoch_id=s.epoch_id)
    with pytest.raises(SessionEpochError):inspect(restarted,news,rid)

@pytest.mark.parametrize('bad', ['bad','0'*63,'Z'*64,2**255,False,None,'a'*65,'A'*64])
def test_invalid_queue_hashes_refused(bad):
    _,g,s,_,_=setup()
    with pytest.raises(SessionEpochError):
        g.queue(request_id=str(uuid4()),target=A,expected_sha256=bad,proposed_sha256=NEW,
                session_label=s.session_label,epoch_id=s.epoch_id)


def test_repeated_queue_refused_even_with_new_request_id():
    _,g,s,_,_=setup()
    with pytest.raises(SessionEpochError):
        g.queue(request_id=str(uuid4()),target=A,expected_sha256=OLD,proposed_sha256=NEW,
                session_label=s.session_label,epoch_id=s.epoch_id)


def test_same_hash_refused():
    _,g,s,_,_=setup()
    with pytest.raises(SessionEpochError):
        g.queue(request_id=str(uuid4()),target=A,expected_sha256=OLD,proposed_sha256=OLD,
                session_label=s.session_label,epoch_id=s.epoch_id)

@pytest.mark.parametrize('bad',['','bad',None,1,'a'*36,'00000000-0000-0000-0000-00000000000Z'])
def test_invalid_request_ids_refused(bad):
    _,g,s,_,_=setup()
    with pytest.raises(SessionEpochError):
        g.queue(request_id=bad,target=A,expected_sha256=OLD,proposed_sha256=NEW,
                session_label=s.session_label,epoch_id=s.epoch_id)


def test_evidence_is_source_free_and_non_authoritative():
    _,g,s,rid,p=setup()
    fingerprint=g.evidence_fingerprint()
    assert len(fingerprint)==64 and fingerprint!=s.epoch_id
    assert g.independently_attested is False
    assert p.proposed_sha256==NEW
    assert repr(g.evidence_fingerprint())!=repr(s.epoch_id)
    g.revoke('user_disconnect')
    assert g.evidence_fingerprint()!=fingerprint


def test_frozen_model_records():
    _,g,s,rid,p=setup()
    with pytest.raises(FrozenInstanceError):s.epoch_id='x'
    with pytest.raises(FrozenInstanceError):p.target=B
    with pytest.raises(FrozenInstanceError):CommandGateAssessment('contract_only','offline',True,True).status='approved'


def test_pair_claim_is_not_production_attestation():
    _,g,s,rid,p=setup()
    assert type(s) is SessionEpoch and type(p) is PendingCommand
    assert s.origin=='plugin_reported' and s.independently_attested is False
    assert s.grants_execution is False


def test_pair_once_even_after_revocation():
    _,g,s,rid,_=setup()
    g.revoke('session_replaced')
    with pytest.raises(SessionEpochError):
        g.pair(session_label='disposable_session_02',universe_id=123,place_id=456)
