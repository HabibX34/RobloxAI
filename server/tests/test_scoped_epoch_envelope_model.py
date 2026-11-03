# ============================================================================
# ROBLOXAI | STEP 18.5I2 OFFLINE EPOCH-BOUND ENVELOPE SECURITY TESTS
# File: server/tests/test_scoped_epoch_envelope_model.py
# Version: 0.1.0
# Purpose: Adversarial tests for independent epochs and callback boundaries.
# Security: No Studio, HTTP, journal, filesystem mutations or live credentials.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
import pytest

from app.services.scoped_epoch_envelope_model import (
    EpochEnvelopeError, EpochBoundEnvelope, ScopedEpochEnvelopeModel,
)

TX = "2f5403b5-446c-441d-80cf-5362dbe30220"
REQ = "b44e419e-9dd6-43f7-b992-826d9ec51bb0"
TARGET = ("ServerStorage", "RobloxAI_Scoped_Test_A")
BASELINE = "ffe3b078cea2bd08f07eb4a6a66859dc964838a468f1b490cbafcdcd88b09d62"
PROPOSED = "fe4d0f29fd79a3c9ed0bb3066bcf2018146e7e6c430c6318b56b9b66daf7eacf"


def ticket():
    return EpochBoundEnvelope(TX, REQ, TARGET, BASELINE, PROPOSED,
                              read_epoch=4, scoped_epoch=9, delivered_ms=1_000,
                              deadline_ms=151_000)


def probe(**updates):
    p = dict(now_ms=10_000, read_epoch=4, scoped_epoch=9,
             transaction_id=TX, request_id=REQ, sequence=1,
             authenticated_idle=True)
    p.update(updates)
    return p


def guard(**updates):
    p = dict(now_ms=10_500, read_epoch=4, scoped_epoch=9,
             transaction_id=TX, request_id=REQ, target=TARGET,
             current_sha256=BASELINE)
    p.update(updates)
    return p


def invariant(result):
    assert result.independent_studio_attestation is False
    assert result.permits_studio_mutation is False
    assert result.production_writes_enabled is False
    assert result.journal_modified is False


def active():
    m = ScopedEpochEnvelopeModel(ticket())
    result = m.probe(**probe())
    assert result.status == "observed_guard_match"
    invariant(result)
    return m


def test_probe_approval_repeated_callback_no_grant():
    m = active()
    approved = m.consume_approval(**guard())
    first = m.callback(**guard(now_ms=11_000))
    second = m.callback(**guard(now_ms=11_500))
    assert [x.status for x in (approved, first, second)] == ["observed_guard_match"] * 3
    assert m.callback_attempts == 2
    assert m.phase == "approval_consumed"
    for x in (approved, first, second): invariant(x)


def test_approval_without_authenticated_probe_blocked_and_uncertain():
    m = ScopedEpochEnvelopeModel(ticket())
    result = m.consume_approval(**guard())
    assert result.reason == "fresh_probe_required"
    assert m.phase == "unknown"
    invariant(result)


def test_duplicate_approval_and_absent_callback():
    m = active()
    m.consume_approval(**guard())
    assert m.consume_approval(**guard()).status == "blocked"
    m2 = active()
    assert m2.callback(**guard()).status == "blocked"


def test_disconnect_after_probe_before_approval():
    m = active()
    m.disconnect()
    assert m.phase == "unknown"
    assert m.consume_approval(**guard()).status == "blocked"


def test_disconnect_after_approval_before_editor_callback():
    m = active()
    m.consume_approval(**guard())
    m.disconnect()
    assert m.callback(**guard()).status == "blocked"
    assert m.callback_attempts == 0


def test_reconnected_session_cannot_reuse_delivered_command():
    m = active()
    m.replace_session()
    assert m.probe(**probe(sequence=2)).status == "blocked"
    assert m.phase == "unknown"


@pytest.mark.parametrize('changes,reason', [
    ({'read_epoch': 3}, 'session_generation_mismatch'),
    ({'read_epoch': 5}, 'session_generation_mismatch'),
    ({'scoped_epoch': 8}, 'session_generation_mismatch'),
    ({'scoped_epoch': 10}, 'session_generation_mismatch'),
    ({'transaction_id': REQ}, 'transaction_or_request_mismatch'),
    ({'request_id': TX}, 'transaction_or_request_mismatch'),
    ({'sequence': 0}, 'invalid_sequence'),
    ({'sequence': 2}, 'invalid_sequence'),
    ({'sequence': True}, 'invalid_sequence'),
    ({'sequence': 1_000_001}, 'invalid_sequence'),
    ({'authenticated_idle': False}, 'fresh_authenticated_idle_probe_missing'),
    ({'authenticated_idle': 'true'}, 'fresh_authenticated_idle_probe_missing'),
    ({'now_ms': 999}, 'pending_deadline_expired_or_clock_reversed'),
    ({'now_ms': 151_000}, 'pending_deadline_expired_or_clock_reversed'),
    ({'now_ms': True}, 'malformed_epoch_or_clock'),
    ({'read_epoch': True}, 'malformed_epoch_or_clock'),
])
def test_bad_probe_quarantines_delivered_transaction(changes, reason):
    m = ScopedEpochEnvelopeModel(ticket())
    result = m.probe(**probe(**changes))
    assert result.status == 'blocked' and result.reason == reason
    assert m.phase == 'unknown'
    assert m.probe(**probe()).status == 'blocked'
    invariant(result)


def test_strict_sequence_and_clock_across_probes():
    m = active()
    result = m.probe(**probe(sequence=2, now_ms=10_001))
    assert result.local_checks_matched and m.probe_sequence == 2
    result2 = m.probe(**probe(sequence=3, now_ms=9_999))
    assert result2.status == 'blocked' and result2.reason == 'probe_clock_reversed'
    assert m.phase == 'unknown'


@pytest.mark.parametrize('changes,reason', [
    ({'read_epoch': 5}, 'session_generation_mismatch'),
    ({'scoped_epoch': 10}, 'session_generation_mismatch'),
    ({'transaction_id': REQ}, 'transaction_or_request_mismatch'),
    ({'request_id': TX}, 'transaction_or_request_mismatch'),
    ({'now_ms': 151_000}, 'pending_deadline_expired_or_clock_reversed'),
    ({'now_ms': 9_999}, 'fresh_probe_expired_or_future'),
    ({'now_ms': 12_001}, 'fresh_probe_expired_or_future'),
    ({'target': ("ServerStorage", "RobloxAI_Scoped_Test_B")}, 'target_mismatch'),
    ({'target': ["ServerStorage", "RobloxAI_Scoped_Test_A"]}, 'target_mismatch'),
    ({'current_sha256': PROPOSED}, 'exact_baseline_source_conflict'),
    ({'current_sha256': '0' * 64}, 'exact_baseline_source_conflict'),
    ({'now_ms': False}, 'malformed_callback_boundary'),
])
def test_approval_mismatch_quarantines(changes, reason):
    m = active()
    result = m.consume_approval(**guard(**changes))
    assert result.status == "blocked" and result.reason == reason
    assert m.phase == 'unknown'
    invariant(result)


@pytest.mark.parametrize('changes,reason', [
    ({'read_epoch': 5}, 'session_generation_mismatch'),
    ({'scoped_epoch': 8}, 'session_generation_mismatch'),
    ({'request_id': TX}, 'transaction_or_request_mismatch'),
    ({'now_ms': 151_000}, 'pending_deadline_expired_or_clock_reversed'),
    ({'now_ms': 12_001}, 'fresh_probe_expired_or_future'),
    ({'target': ("ServerStorage", "RobloxAI_Scoped_Test_B")}, 'target_mismatch'),
    ({'current_sha256': PROPOSED}, 'exact_baseline_source_conflict'),
])
def test_each_callback_rechecks_current_guard(changes, reason):
    m = active()
    m.consume_approval(**guard())
    assert m.callback(**guard(now_ms=11_000)).local_checks_matched
    result = m.callback(**guard(**changes))
    assert result.status == 'blocked' and result.reason == reason
    assert m.phase == 'unknown'
    invariant(result)


def test_lease_window_is_inclusive_but_deadline_exclusive():
    m = active()
    assert m.consume_approval(**guard(now_ms=12_000)).local_checks_matched
    assert m.callback(**guard(now_ms=151_000)).status == 'blocked'


@pytest.mark.parametrize('key,bad', [
    ('transaction_id', REQ), ('transaction_id', 'bad'),
    ('request_id', 'bad'),
    ('target', ('Workspace', 'Unknown')), ('target', ['ServerStorage','RobloxAI_Scoped_Test_A']),
    ('expected_sha256', 'A' * 64), ('proposed_sha256', BASELINE),
    ('read_epoch', 0), ('read_epoch', True), ('scoped_epoch', -1),
    ('scoped_epoch', 2**63), ('delivered_ms', True),
    ('deadline_ms', 150_999), ('deadline_ms', 151_001),
])
def test_malformed_or_unsafe_envelope_fails_construction(key, bad):
    with pytest.raises(EpochEnvelopeError):
        replace(ticket(), **{key: bad})


def test_no_success_verification_or_requeue_api():
    m = active()
    assert not hasattr(m, 'queue')
    assert not hasattr(m, 'retry')
    assert not hasattr(m, 'write')
    assert not hasattr(m, 'verify')
    assert not hasattr(m, 'report_success')
    assert 'token' not in repr(m.consume_approval(**guard())).lower()
