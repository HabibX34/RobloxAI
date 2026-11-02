# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 SOURCE-FREE WATCHDOG EVIDENCE ASSESSMENT
# File: server/app/services/watchdog_timing_evidence.py
# Version: 0.1.0
# Purpose: Assess manually copied fixed-format Studio timing events offline.
# Security: No Studio access or files modified; only sanitized event fields.
#           Not cryptographic attestation of plugin, worker or wall clock.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re

EVENTS = frozenset({"pending_received", "expired_before_probe", "expired_during_probe",
                    "pending_session_invalid", "pending_probe_failed"})
# Exactly the one-line generated trace format. Do not accept generic Studio
# logs because they could contain private pairing credentials or source text.
LINE = re.compile(r"\AROBLOXAI_H22_TIMING event=([a-z_]+) utc=(\S+) "
                  r"pending_age_ms=(-?\d+) remaining_ms=(-?\d+)\Z", re.ASCII)
MAX_LOG_BYTES = 16_384
MAX_LATENCY_MS = 30_000


class WatchdogTimingError(ValueError):
    """Input is not a small, source-free timing trace with explicit stop times."""


@dataclass(frozen=True)
class TimingEvent:
    name: str
    utc: datetime
    age_ms: int
    remaining_ms: int


@dataclass(frozen=True)
class TimingAssessment:
    status: str
    reason: str
    pending_age_at_probe_ms: int | None
    remaining_at_probe_ms: int | None
    worker_stop_to_probe_ms: int | None
    event_count: int
    trusted_attestation: bool = False
    writer_permissions: bool = False
    source_modified: bool = False


def _timestamp(value: str) -> datetime:
    if type(value) is not str or len(value) > 64:
        raise WatchdogTimingError("invalid_timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as e:
        raise WatchdogTimingError("invalid_timestamp") from e
    if result.tzinfo is None or result.utcoffset() is None:
        raise WatchdogTimingError("timezone_offset_required")
    return result.astimezone(timezone.utc)


def parse_timing_lines(raw: str) -> tuple[TimingEvent, ...]:
    if type(raw) is not str or not raw or len(raw.encode("utf-8")) > MAX_LOG_BYTES:
        raise WatchdogTimingError("invalid_trace_size")
    rows = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        match = LINE.fullmatch(line)
        if match is None or match[1] not in EVENTS:
            raise WatchdogTimingError("non_source_free_trace_line_refused")
        age, remaining = int(match[3]), int(match[4])
        if not (-1 <= age <= 1_000_000 and -1 <= remaining <= 150_000):
            raise WatchdogTimingError("trace_time_outside_bounds")
        rows.append(TimingEvent(match[1], _timestamp(match[2]), age, remaining))
    if not rows or len(rows) > 20:
        raise WatchdogTimingError("invalid_event_count")
    return tuple(rows)


def assess_timing(raw: str, *, stop_before: str, stop_after: str) -> TimingAssessment:
    """Conservatively correlate telemetry with user-observed stop interval.

    Not a transport/Studio identity proof, not evidence of editor callback
    execution, and never clears or modifies a quarantined journal transaction.
    """
    events = parse_timing_lines(raw)
    before, after = _timestamp(stop_before), _timestamp(stop_after)
    if after < before:
        raise WatchdogTimingError("stop_interval_reversed")
    if (after - before).total_seconds() > 120:
        return TimingAssessment("inconclusive", "stop_confirmation_interval_too_wide", None, None, None, len(events))
    received = [e for e in events if e.name == "pending_received"]
    failures = [e for e in events if e.name == "pending_probe_failed"]
    expired = [e for e in events if e.name.startswith("expired_")]
    if len(received) != 1 or len(failures) != 1:
        return TimingAssessment("inconclusive", "missing_or_ambiguous_pending_or_failure_event", None, None, None, len(events))
    start, failure = received[0], failures[0]
    delta = int((failure.utc - after).total_seconds() * 1000)
    if not (start.utc <= before and failure.utc >= after and failure.utc > start.utc):
        reason = "events_not_ordered_around_confirmed_worker_stop"
    elif expired:
        reason = "expiry_event_present_cannot_disambiguate"
    elif failure.remaining_ms <= 0 or failure.age_ms >= 150_000:
        reason = "probe_failure_not_before_pending_deadline"
    elif failure.age_ms < 0 or start.age_ms < 0 or start.remaining_ms < 0:
        reason = "pending_age_unavailable"
    elif delta > MAX_LATENCY_MS:
        reason = "failure_not_promptly_observed_after_stop"
    else:
        return TimingAssessment("correlated_early_probe_failure", "time_bounded_observational_correlation_only",
                                failure.age_ms, failure.remaining_ms, delta, len(events))
    return TimingAssessment("inconclusive", reason, failure.age_ms, failure.remaining_ms, delta, len(events))
