# ============================================================================
# ROBLOXAI | STEP 18.5I1 OFFLINE ADVERSARIAL BOUNDARY TESTS
# File: server/tests/test_scoped_session_boundary_model.py
# Version: 0.1.0
# Purpose: Exercise session replacement, deadline, replay and callback races.
# Security: Pure Python, no Studio, HTTP, journal, mutable source or write API.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
import pytest
from app.services.scoped_session_boundary_model import (
    BoundaryModelError, LocalBoundaryTicket, ScopedSessionBoundaryModel,
)

TX = "2f5403b5-446c-441d-80cf-5362dbe30220"
TARGET = ("ServerStorage", "RobloxAI_Scoped_Test_A")
BEFORE = "ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62"
AFTER = "fe4d0f29fd79a3c9ed0bb3066bcf2018146e7e6c430c6318b56b9b66daf7eacf"


def ticket():
    return LocalBoundaryTicket(TX, TARGET, BEFORE, AFTER, epoch=5,
                               received_ms=10_000, deadline_ms=160_000)


def fields(**kw):
    x = dict(now_ms=20_000, presented_epoch=5, target=TARGET,
             source_sha256=BEFORE, last_successful_probe_ms=19_000)
    x.update(kw)
    return x


def safe(result):
    assert result.permits_studio_mutation is False
    assert result.production_writes_enabled is False
    assert result.independently_attested is False
    assert result.journal_modified is False


def test_baseline_local_approval_and_callback_never_grant_write():
    m = ScopedSessionBoundaryModel(ticket())
    a = m.approve(**fields())
    b = m.callback(**fields(now_ms=20_800))
    assert a.status == b.status == "simulated_guard_match"
    assert m.phase == "approval_consumed" and m.callback_attempts == 1
    safe(a); safe(b)


def test_duplicate_approval_rejected_without_second_command():
    m = ScopedSessionBoundaryModel(ticket())
    m.approve(**fields())
    r = m.approve(**fields())
    assert r.status == "blocked" and "already_consumed" in r.reason
    safe(r)


def test_callback_without_consumed_approval_blocked():
    r = ScopedSessionBoundaryModel(ticket()).callback(**fields())
    assert r.status == "blocked"
    safe(r)


def test_callback_may_repeat_but_every_invocation_rechecks():
    m = ScopedSessionBoundaryModel(ticket())
    m.approve(**fields())
    safe(m.callback(**fields(now_ms=20_001)))
    denied = m.callback(**fields(now_ms=22_001, last_successful_probe_ms=19_000))
    assert denied.status == "blocked" and m.callback_attempts == 2
    assert m.callback(**fields()).status == "blocked"
    safe(denied)


def test_disconnect_before_approval_invalidates_ticket():
    m = ScopedSessionBoundaryModel(ticket())
    m.disconnect()
    assert m.approve(**fields()).status == "blocked"


def test_disconnect_between_approval_and_callback_blocks():
    m = ScopedSessionBoundaryModel(ticket())
    m.approve(**fields())
    m.disconnect()
    assert m.callback(**fields()).status == "blocked"


def test_reconnect_cannot_resurrect_approval_even_old_epoch():
    m = ScopedSessionBoundaryModel(ticket())
    m.approve(**fields())
    m.reconnect()
    assert m.callback(**fields(presented_epoch=5)).status == "blocked"
    assert m.callback(**fields(presented_epoch=6)).status == "blocked"


@pytest.mark.parametrize('overrides,reason', [
    ({'presented_epoch':4}, 'session_epoch_changed'),
    ({'presented_epoch':6}, 'session_epoch_changed'),
    ({'now_ms':160_000, 'last_successful_probe_ms':159_999}, 'original_pending_deadline'),
    ({'now_ms':160_001, 'last_successful_probe_ms':160_000}, 'original_pending_deadline'),
    ({'now_ms':9_999, 'last_successful_probe_ms':9_998}, 'original_pending_deadline'),
    ({'last_successful_probe_ms':17_999}, 'expired_liveness_probe'),
    ({'last_successful_probe_ms':20_001}, 'future_or_expired_liveness_probe'),
    ({'last_successful_probe_ms':9_999}, 'missing_future'),
    ({'target':('ServerStorage','RobloxAI_Scoped_Test_B')}, 'target_changed'),
    ({'source_sha256':AFTER}, 'source_conflict'),
    ({'source_sha256':'0'*64}, 'source_conflict'),
])
def test_adversarial_approval_revoked(overrides,reason):
    m = ScopedSessionBoundaryModel(ticket())
    out = m.approve(**fields(**overrides))
    assert out.status == 'blocked' and reason in out.reason
    assert m.phase == 'revoked'
    safe(out)


@pytest.mark.parametrize('overrides,reason', [
    ({'presented_epoch':6}, 'session_epoch_changed'),
    ({'now_ms':160_000, 'last_successful_probe_ms':159_999}, 'original_pending_deadline'),
    ({'last_successful_probe_ms':17_000}, 'expired_liveness_probe'),
    ({'target':('ServerStorage','RobloxAI_Scoped_Test_B')}, 'target_changed'),
    ({'source_sha256':AFTER}, 'source_conflict'),
])
def test_callback_rechecks_after_valid_approval(overrides,reason):
    m = ScopedSessionBoundaryModel(ticket())
    assert m.approve(**fields()).local_checks_matched
    out = m.callback(**fields(**overrides))
    assert out.status == 'blocked' and reason in out.reason
    assert m.phase == 'revoked'
    safe(out)


@pytest.mark.parametrize('field,bad', [
    ('transaction_id', 'incorrect'),
    ('target', ('Workspace','Other')),
    ('target', ('ServerStorage','Other')),
    ('expected_sha256', 'X'*64),
    ('proposed_sha256', BEFORE),
    ('epoch', 0),
    ('epoch', True),
    ('deadline_ms', 159_999),
    ('deadline_ms', 160_001),
    ('received_ms', -1),
])
def test_invalid_ticket_refused(field,bad):
    with pytest.raises(BoundaryModelError):
        replace(ticket(), **{field:bad})


def test_liveness_window_boundary_inclusive():
    m=ScopedSessionBoundaryModel(ticket())
    result=m.approve(**fields(last_successful_probe_ms=18_000))
    assert result.local_checks_matched
    safe(result)


def test_future_probe_and_bool_clock_fail_closed():
    m=ScopedSessionBoundaryModel(ticket())
    # A malformed local time consumes and revokes the bad pending candidate.
    result = m.approve(**fields(now_ms=True))
    assert result.status == 'blocked' and result.reason == 'invalid_boundary_input'
    assert m.phase == 'revoked'
    safe(result)


def test_source_free_immutable_review_result():
    m=ScopedSessionBoundaryModel(ticket())
    result=m.approve(**fields())
    assert 'token' not in repr(result).lower()
    assert 'source' not in repr(result).lower()
    safe(result)
