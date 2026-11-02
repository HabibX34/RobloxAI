# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 READ-ONLY TIMING CORRELATION TESTS
# File: server/tests/test_watchdog_timing_evidence.py
# Version: 0.1.0
# Purpose: Conservative offline evaluation of source-free event evidence.
# ============================================================================
from __future__ import annotations

import pytest
from app.services.watchdog_timing_evidence import (
    WatchdogTimingError, parse_timing_lines, assess_timing,
)


def trace(*rows):return '\n'.join('ROBLOXAI_H22_TIMING event=%s utc=%s pending_age_ms=%d remaining_ms=%d'%row for row in rows)
START=('pending_received','2026-11-02T18:00:00Z',0,150000)
EARLY=('pending_probe_failed','2026-11-02T18:00:10Z',10000,140000)
BEFORE='2026-11-02T20:00:06+02:00'
AFTER='2026-11-02T20:00:08+02:00'


def test_correlated_early_failure():
    assessment=assess_timing(trace(START,EARLY),stop_before=BEFORE,stop_after=AFTER)
    assert assessment.status=='correlated_early_probe_failure'
    assert assessment.worker_stop_to_probe_ms==2000
    assert assessment.remaining_at_probe_ms==140000
    assert assessment.trusted_attestation is False
    assert assessment.writer_permissions is False


@pytest.mark.parametrize('rows,reason',[
    ([START], 'missing_or_ambiguous_pending_or_failure_event'),
    ([EARLY], 'missing_or_ambiguous_pending_or_failure_event'),
    ([START,EARLY,EARLY], 'missing_or_ambiguous_pending_or_failure_event'),
    ([START,('expired_before_probe','2026-11-02T18:00:09Z',150000,0),EARLY], 'expiry_event_present_cannot_disambiguate'),
    ([START,('pending_probe_failed','2026-11-02T18:00:10Z',151000,0)], 'probe_failure_not_before_pending_deadline'),
    ([START,('pending_probe_failed','2026-11-02T18:01:01Z',61000,89000)], 'failure_not_promptly_observed_after_stop'),
])
def test_inconclusive_scenarios(rows,reason):
    assessment=assess_timing(trace(*rows),stop_before=BEFORE,stop_after=AFTER)
    assert assessment.status=='inconclusive' and assessment.reason==reason


def test_failure_before_confirmed_stop_is_inconclusive():
    status=assess_timing(trace(START,('pending_probe_failed','2026-11-02T18:00:07Z',7000,143000)),
        stop_before=BEFORE,stop_after=AFTER)
    assert status.status=='inconclusive'
    assert status.reason=='events_not_ordered_around_confirmed_worker_stop'


@pytest.mark.parametrize('bad',[
    'Private token from Python: SECRET',
    'ROBLOXAI_H22_TIMING event=pending_probe_failed utc=2026-11-02T18:00:10Z pending_age_ms=5 remaining_ms=140000 token=SECRET',
    'ROBLOXAI_H22_TIMING event=evil utc=2026-11-02T18:00:10Z pending_age_ms=5 remaining_ms=140000',
    'ROBLOXAI_H22_TIMING event=pending_received utc=2026-11-02T18:00:00 pending_age_ms=0 remaining_ms=150000',
    '',
    'x'*16_385,
])
def test_non_source_free_or_ambiguous_log_refused(bad):
    with pytest.raises(WatchdogTimingError):parse_timing_lines(bad)


def test_wrong_stop_time_order_refused():
    with pytest.raises(WatchdogTimingError,match='stop_interval_reversed'):
        assess_timing(trace(START,EARLY),stop_before=AFTER,stop_after=BEFORE)


def test_missing_time_zone_refused():
    with pytest.raises(WatchdogTimingError,match='timezone_offset_required'):
        assess_timing(trace(START,EARLY),stop_before='2026-11-02T18:00:06',stop_after=AFTER)


def test_wide_stop_confirmation_interval_is_inconclusive():
    result=assess_timing(trace(START,EARLY),stop_before='2026-11-02T17:50:00Z',stop_after=AFTER)
    assert result.status=='inconclusive'


def test_no_automatic_permission_or_inferred_attestation():
    result=assess_timing(trace(START,EARLY),stop_before=BEFORE,stop_after=AFTER)
    assert result.source_modified is False and result.writer_permissions is False
    assert result.trusted_attestation is False
