# ============================================================================
# ROBLOXAI | STEP 18.5F1 SESSION CONTINUITY CONTRACT TESTS
# File: server/tests/test_studio_session_continuity.py
# Version: 0.1.0
# Purpose: Reject stale/cross-place/replayed nonce echoes without any writer.
# ============================================================================
from dataclasses import replace
from datetime import datetime, timezone, timedelta
import pytest

from app.services.studio_session_continuity import (
    SessionClaim, SessionContinuityError, SessionContinuityGuard,
)

NOW = datetime(2026, 10, 31, 17, 0, tzinfo=timezone.utc)


def make_guard(*, now=NOW, lifetime=30):
    return SessionContinuityGuard(expected_universe_id=123, expected_place_id=456,
                                  lifetime_seconds=lifetime, clock=lambda: now)


def pair(token, *, at=NOW):
    return (SessionClaim('readonly', 123, 456, 'readonly-session-1', token, at),
            SessionClaim('scoped_cas_lab', 123, 456, 'writer-session-2', token, at))


def test_issue_uses_random_64_character_nonce():
    one, two = make_guard(), make_guard()
    a, b = one.issue(), two.issue()
    assert len(a) == len(b) == 64 and a != b
    assert set(a) <= set('0123456789abcdef')


def test_matching_claims_still_deny_production():
    g = make_guard(); token = g.issue()
    d = g.review(pair(token))
    assert d.status == 'blocked' and d.matches_expected_place
    assert d.challenge_echoed_by_both and d.roles_distinct
    assert not d.grants_execution and not d.production_writes_enabled
    assert not d.independently_attested and not d.permits_studio_mutation


@pytest.mark.parametrize('part', ['universe', 'place'])
def test_mismatched_report_denied(part):
    g = make_guard(); token = g.issue(); claims = list(pair(token))
    claims[1] = replace(claims[1], **({'universe_id': 999} if part=='universe' else {'place_id': 777}))
    r = g.review(tuple(claims))
    assert r.status == 'blocked' and not r.matches_expected_place
    assert r.reason == 'plugin_reported_place_mismatch'


def test_duplicate_role_rejected():
    g=make_guard(); token=g.issue(); a,b=pair(token)
    with pytest.raises(SessionContinuityError,match='distinct'):
        g.review((a,replace(b,role='readonly')))


def test_duplicate_session_rejected():
    g=make_guard(); token=g.issue(); a,b=pair(token)
    with pytest.raises(SessionContinuityError,match='distinct'):
        g.review((a,replace(b,session_id=a.session_id)))


def test_wrong_nonce_rejected_and_consumed():
    g=make_guard(); token=g.issue(); a,b=pair(token)
    with pytest.raises(SessionContinuityError,match='nonce'):
        g.review((a,replace(b,challenge='0'*64)))
    with pytest.raises(SessionContinuityError,match='spent'):
        g.review(pair(token))


def test_wrong_tuple_type_consumes_challenge():
    g=make_guard(); t=g.issue()
    with pytest.raises(SessionContinuityError,match='exact_two'):
        g.review([*pair(t)])
    with pytest.raises(SessionContinuityError,match='spent'):
        g.review(pair(t))


@pytest.mark.parametrize('role', ['model', 'read_only', '', 1, None])
def test_invalid_role(role):
    with pytest.raises(SessionContinuityError):
        SessionClaim(role,123,456,'session-foo','0'*64,NOW)


@pytest.mark.parametrize('bad', [0, -1, 2**63, True, '123'])
def test_invalid_expected_universe(bad):
    with pytest.raises(SessionContinuityError):
        SessionContinuityGuard(expected_universe_id=bad,expected_place_id=456)


@pytest.mark.parametrize('bad', [0, -1, 2**63, True, '456'])
def test_invalid_expected_place(bad):
    with pytest.raises(SessionContinuityError):
        SessionContinuityGuard(expected_universe_id=123,expected_place_id=bad)


@pytest.mark.parametrize('bad', [0, -1, 61, 1.0, True, '30'])
def test_invalid_challenge_ttl(bad):
    with pytest.raises(SessionContinuityError):
        make_guard(lifetime=bad)


def test_two_issues_refused():
    g=make_guard();g.issue()
    with pytest.raises(SessionContinuityError,match='one_challenge'):
        g.issue()


def test_expired_nonce_rejected():
    now=[NOW]
    g=SessionContinuityGuard(expected_universe_id=123,expected_place_id=456,
                              lifetime_seconds=1,clock=lambda:now[0])
    token=g.issue();now[0]+=timedelta(seconds=2)
    with pytest.raises(SessionContinuityError,match='expired'):
        g.review(pair(token))


def test_timestamp_from_before_issue_rejected():
    g=make_guard(); token=g.issue()
    with pytest.raises(SessionContinuityError,match='stale'):
        g.review(pair(token,at=NOW-timedelta(seconds=1)))


def test_timestamp_from_future_rejected():
    g=make_guard(); token=g.issue()
    with pytest.raises(SessionContinuityError,match='stale'):
        g.review(pair(token,at=NOW+timedelta(milliseconds=100)))


def test_cannot_override_plugin_provenance():
    with pytest.raises(SessionContinuityError):
        SessionClaim('readonly',123,456,'session-foo','0'*64,NOW,origin='independently_attested')


def test_nonce_not_a_plugin_authorization_or_bearer_write():
    g=make_guard(); token=g.issue()
    report=g.review(pair(token))
    assert not hasattr(g,'queue') and not hasattr(g,'write')
    assert not hasattr(report,'authorization_token')


def test_issue_and_review_require_timezone_aware_clock():
    g=SessionContinuityGuard(expected_universe_id=123,expected_place_id=456,
                              clock=lambda:NOW.replace(tzinfo=None))
    with pytest.raises(SessionContinuityError,match='timezone'):
        g.issue()


def test_claim_requires_timezone_aware_time():
    with pytest.raises(SessionContinuityError,match='timezone'):
        SessionClaim('readonly',123,456,'session-foo','0'*64,NOW.replace(tzinfo=None))
