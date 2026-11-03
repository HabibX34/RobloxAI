# ============================================================================
# ROBLOXAI | STEP 18.5I3B PHASE 2 OFFLINE DUAL-ROLE CONTINUITY TESTS
# File: server/tests/test_scoped_v2_shadow_continuity.py
# Version: 0.1.0
# Purpose: Validate observed read + shadow roles without granting authority.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
import pytest
from app.services.scoped_v2_shadow_continuity import (
    ContinuityAssessment, OfflineDualRoleContinuity,
    PluginReportedPeer, ShadowContinuityError,
)

READ = '1' * 64
SCOPED = '2' * 64
OTHER = '3' * 64


def guard():
    return OfflineDualRoleContinuity(expected_universe_id=123, expected_place_id=456)


def claims(challenge):
    return (
        PluginReportedPeer('readonly_bridge', READ, challenge,
                           received_ms=1010, reported_universe_id=123,
                           reported_place_id=456),
        PluginReportedPeer('scoped_v2_shadow', SCOPED, challenge,
                           received_ms=1020, reported_universe_id=123,
                           reported_place_id=456, scoped_generation=7),
    )


def assert_no_authority(a: ContinuityAssessment):
    assert a.independently_attested is False
    assert a.can_deliver_commands is False
    assert a.permits_studio_mutation is False
    assert a.production_writes_enabled is False
    assert a.journal_modified is False


def completed():
    g=guard()
    nonce=g.issue(now_ms=1000)
    a,b=claims(nonce)
    result=g.compare(readonly=a, scoped=b, now_ms=1020)
    assert result.status == 'observational_match'
    assert result.roles_correlated and result.matching_reported_place
    assert_no_authority(result)
    return g,nonce


def test_valid_claims_are_never_an_execution_grant():
    g,_=completed()
    a=g.check_current(readonly_tag=READ, scoped_tag=SCOPED, scoped_generation=7,now_ms=1020)
    assert a.status == 'observational_match'
    assert a.reason == 'stored_labels_match_not_live_verified'
    assert_no_authority(a)
    assert g.state == 'observational_only'
    for name in ('pair','poll','queue','write','apply','retry','rollback',
                 'send','commit','source','connect','deliver','report_success'):
        assert not hasattr(g, name)


def test_requires_prior_challenge():
    g=guard()
    with pytest.raises(ShadowContinuityError, match='challenge_not_issued'):
        g.compare(readonly=None,scoped=None,now_ms=1000)


def test_challenge_is_unique_and_single_use():
    g=guard()
    nonce=g.issue(now_ms=1000)
    with pytest.raises(ShadowContinuityError,match='one_challenge_only'):
        g.issue(now_ms=1001)
    a,b=claims(nonce)
    g.compare(readonly=a,scoped=b,now_ms=1020)
    with pytest.raises(ShadowContinuityError,match='challenge_already_consumed'):
        g.compare(readonly=a,scoped=b,now_ms=1020)
    with pytest.raises(ShadowContinuityError,match='one_challenge_only'):
        g.issue(now_ms=1030)


def test_disconnect_revokes_observational_match():
    g,_=completed()
    g.disconnect()
    result=g.check_current(readonly_tag=READ,scoped_tag=SCOPED,scoped_generation=7,now_ms=1020)
    assert result.status=='blocked' and g.state=='revoked'
    assert_no_authority(result)


@pytest.mark.parametrize('field,wrong,reason', [
    ('session_tag',SCOPED,'distinct_peer_sessions_required'),
    ('challenge',OTHER,'challenge_mismatch'),
    ('received_ms',999,'invalid_host_receipt_time'),
    ('received_ms',1021,'invalid_host_receipt_time'),
    ('received_ms',800,'invalid_host_receipt_time'),
    ('reported_universe_id',124,'plugin_reported_place_mismatch'),
    ('reported_place_id',457,'plugin_reported_place_mismatch'),
])
def test_invalid_readonly_claim_spends_challenge(field,wrong,reason):
    g=guard();n=g.issue(now_ms=1000);a,b=claims(n)
    result=g.compare(readonly=replace(a,**{field:wrong}),scoped=b,now_ms=1020)
    assert result.status=='blocked' and result.reason==reason
    assert g.state=='revoked'
    assert_no_authority(result)


@pytest.mark.parametrize('field,wrong,reason', [
    ('session_tag',READ,'distinct_peer_sessions_required'),
    ('challenge',OTHER,'challenge_mismatch'),
    ('received_ms',999,'invalid_host_receipt_time'),
    ('received_ms',1021,'invalid_host_receipt_time'),
    ('reported_universe_id',124,'plugin_reported_place_mismatch'),
    ('reported_place_id',457,'plugin_reported_place_mismatch'),
])
def test_invalid_scoped_claim_spends_challenge(field,wrong,reason):
    g=guard();n=g.issue(now_ms=1000);a,b=claims(n)
    result=g.compare(readonly=a,scoped=replace(b,**{field:wrong}),now_ms=1020)
    assert result.status=='blocked' and result.reason==reason
    assert g.state=='revoked'
    assert_no_authority(result)


@pytest.mark.parametrize('now_ms,reason', [
    (999,'challenge_expired_or_clock_reversed'),
    (30000,'stale_role_observation'),
    (31002,'challenge_expired_or_clock_reversed'),
    (True,'invalid_host_monotonic_time'),
    (-1,'invalid_host_monotonic_time'),
])
def test_time_rejection(now_ms,reason):
    g=guard();n=g.issue(now_ms=1000);a,b=claims(n)
    result=g.compare(readonly=a,scoped=b,now_ms=now_ms)
    assert result.status=='blocked' and result.reason==reason
    assert_no_authority(result)


@pytest.mark.parametrize('field,wrong', [
    ('role','other'), ('role','scoped_cas_lab'),
    ('session_tag','not64'), ('session_tag','A'*64),
    ('challenge','X'*64),('challenge',None),
    ('received_ms',True),('received_ms',-1),
    ('reported_universe_id',0),('reported_universe_id',True),
    ('reported_place_id',False), ('reported_place_id',2**63),
    ('origin','independently_attested'),
    ('scoped_generation',7),
])
def test_invalid_readonly_claim_construction(field,wrong):
    g=guard();nonce=g.issue(now_ms=1000);a,_=claims(nonce)
    with pytest.raises(ShadowContinuityError):
        replace(a,**{field:wrong})


@pytest.mark.parametrize('wrong', [None,0,True,2**63,-1,'7',7.0])
def test_invalid_scoped_generation_on_claim(wrong):
    g=guard();n=g.issue(now_ms=1000);_,b=claims(n)
    with pytest.raises(ShadowContinuityError):replace(b,scoped_generation=wrong)


@pytest.mark.parametrize('changed,reason', [
    ({'readonly_tag':OTHER},'peer_or_epoch_replaced'),
    ({'scoped_tag':OTHER},'peer_or_epoch_replaced'),
    ({'scoped_generation':6},'peer_or_epoch_replaced'),
    ({'scoped_generation':8},'peer_or_epoch_replaced'),
    ({'scoped_generation':True},'invalid_generation_or_clock'),
    ({'readonly_tag':'bad'},'peer_or_epoch_replaced'),
    ({'scoped_tag':None},'peer_or_epoch_replaced'),
])
def test_observed_peer_replacement_revokes(changed,reason):
    g,_=completed()
    params=dict(readonly_tag=READ,scoped_tag=SCOPED,scoped_generation=7,now_ms=1020)
    params.update(changed)
    result=g.check_current(**params)
    assert result.status=='blocked' and result.reason==reason
    assert g.state=='revoked'
    assert_no_authority(result)
    assert g.check_current(readonly_tag=READ,scoped_tag=SCOPED,scoped_generation=7,now_ms=1020).status=='blocked'


def test_one_bad_claim_consumes_challenge_even_if_retry_is_valid():
    g=guard();n=g.issue(now_ms=1000);a,b=claims(n)
    out=g.compare(readonly=a,scoped=replace(b,challenge=OTHER),now_ms=1020)
    assert out.status=='blocked'
    with pytest.raises(ShadowContinuityError,match='challenge_already_consumed'):
        g.compare(readonly=a,scoped=b,now_ms=1020)


def test_observation_skew_is_bounded():
    g=OfflineDualRoleContinuity(expected_universe_id=123,expected_place_id=456,
                                max_observation_skew_ms=100)
    n=g.issue(now_ms=1000);a,b=claims(n)
    out=g.compare(readonly=a,scoped=b,now_ms=1200)
    assert out.status=='blocked' and out.reason=='stale_role_observation'


@pytest.mark.parametrize('arg,bad', [
    ('expected_universe_id',True),('expected_universe_id',0),
    ('expected_place_id',-1),('expected_place_id',2**63),
    ('challenge_lifetime_ms',0),('challenge_lifetime_ms',True),
    ('challenge_lifetime_ms',60_001),
    ('max_observation_skew_ms',-1),('max_observation_skew_ms',False),
    ('max_observation_skew_ms',10_001),
])
def test_invalid_guard_initialization(arg,bad):
    params=dict(expected_universe_id=123,expected_place_id=456)
    params[arg]=bad
    with pytest.raises(ShadowContinuityError): OfflineDualRoleContinuity(**params)


def test_report_never_leaks_ids_or_nonce():
    g=guard();n=g.issue(now_ms=1000);a,b=claims(n)
    assert n not in repr(a) and READ not in repr(a)
    assert n not in repr(b) and SCOPED not in repr(b)
    out=g.compare(readonly=a,scoped=b,now_ms=1020)
    for value in (n,READ,SCOPED):assert value not in repr(out)
    assert_no_authority(out)


def test_swapping_well_formed_roles_is_rejected():
    g=guard();n=g.issue(now_ms=1000);a,b=claims(n)
    result=g.compare(readonly=b,scoped=a,now_ms=1020)
    assert result.status=='blocked' and result.reason=='mismatched_peer_roles'
    assert_no_authority(result)


@pytest.mark.parametrize('when,reason', [
    (999,'observation_stale_or_clock_reversed'),
    (1020+2000,'observation_stale_or_clock_reversed'),
    (True,'invalid_generation_or_clock'),
])
def test_successful_observation_cannot_be_reused_forever(when,reason):
    g,_=completed()
    out=g.check_current(readonly_tag=READ,scoped_tag=SCOPED,scoped_generation=7,now_ms=when)
    assert out.status=='blocked' and out.reason==reason and g.state=='revoked'
    assert_no_authority(out)
