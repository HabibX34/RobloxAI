# ============================================================================
# ROBLOXAI | STEP 18.5E1 STUDIO IDENTITY BOUNDARY TESTS
# File: server/tests/test_studio_identity_boundary.py
# Version: 0.1.0
# Purpose: Never promote local plugin identity claims to production authority.
# ============================================================================
import pytest
from app.services.studio_identity_boundary import (
    StudioIdentityClaim, StudioIdentityBoundaryError, assess_production_identity,
)


def claim(u=111, p=222):
    return StudioIdentityClaim(u, p, 'local-session')


def test_one_matching_claim_remains_blocked():
    d = assess_production_identity(expected_universe_id=111, expected_place_id=222, claims=(claim(),))
    assert d.status == 'blocked'
    assert d.reason == 'no_independent_studio_platform_attestation'
    assert d.claims_match is True and not d.grants_execution and not d.production_writes_enabled


def test_two_agreeing_plugin_claims_are_not_independent():
    d = assess_production_identity(expected_universe_id=111, expected_place_id=222, claims=(claim(), claim()))
    assert d.status == 'blocked' and d.claims_match
    assert not d.independently_attested


def test_mismatched_plugin_claim_rejected():
    for others in ((claim(999, 222),), (claim(), claim(111, 333)), (claim(222, 111),)):
        d = assess_production_identity(expected_universe_id=111, expected_place_id=222, claims=others)
        assert d.status == 'blocked' and d.reason == 'studio_identity_claim_mismatch'


def test_missing_claim_blocked():
    d = assess_production_identity(expected_universe_id=111, expected_place_id=222, claims=())
    assert d.reason == 'no_studio_identity_observation' and not d.grants_execution


@pytest.mark.parametrize('u,p', [(0,1),(1,0),(-1,1),(1,-1),(True,3),(2,False),(2**63,1),(1,2**63),('1',2)])
def test_invalid_expected_identity_rejected(u,p):
    with pytest.raises(StudioIdentityBoundaryError):
        assess_production_identity(expected_universe_id=u, expected_place_id=p, claims=())


@pytest.mark.parametrize('u,p', [(True,2),(2,False),(-1,2),(1,-2),(2**63,2),(1,2**63),('5',4)])
def test_invalid_claim_identity_rejected(u,p):
    with pytest.raises(StudioIdentityBoundaryError): StudioIdentityClaim(u, p, 'session')


@pytest.mark.parametrize('claims', [None, [], [claim()], (claim(),)*3, ('string',), (None,)])
def test_invalid_claim_list_rejected(claims):
    with pytest.raises(StudioIdentityBoundaryError):
        assess_production_identity(expected_universe_id=111, expected_place_id=222, claims=claims)


@pytest.mark.parametrize('label', ['', 'a'*129, 1, None])
def test_invalid_session_label_rejected(label):
    with pytest.raises(StudioIdentityBoundaryError): StudioIdentityClaim(111, 222, label)


def test_provenance_cannot_be_overridden():
    with pytest.raises(StudioIdentityBoundaryError):
        StudioIdentityClaim(111, 222, 'label', origin='independently_attested')
    assert not claim().independently_attested
    assert not claim().grants_write_access
