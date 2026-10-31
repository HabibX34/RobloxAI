# ============================================================================
# ROBLOXAI | STEP 18.5F1 STUDIO SESSION CLAIM CONTINUITY
# File: server/app/services/studio_session_continuity.py
# Version: 0.1.0
# Purpose: Single-use challenge/claim contract for a FUTURE plugin update.
# Security: A nonce echo is NOT independent Roblox platform attestation and
#           never grants write permissions, even if both plugins agree.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
from secrets import token_hex
from threading import RLock


class SessionContinuityError(ValueError):
    """Untrusted/malformed/replayed/stale plugin session claim."""

_HEX = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
_ROLE = frozenset({'readonly', 'scoped_cas_lab'})


@dataclass(frozen=True)
class SessionClaim:
    role: str
    universe_id: int
    place_id: int
    session_id: str
    challenge: str
    reported_at: datetime
    origin: str = 'plugin_reported'

    def __post_init__(self):
        if type(self.role) is not str or self.role not in _ROLE:
            raise SessionContinuityError('unrecognized_plugin_role')
        if (type(self.universe_id) is not int or type(self.place_id) is not int
                or not 0 <= self.universe_id < 2**63 or not 0 <= self.place_id < 2**63):
            raise SessionContinuityError('invalid_reported_place_identity')
        if type(self.session_id) is not str or not 8 <= len(self.session_id) <= 128:
            raise SessionContinuityError('invalid_plugin_session_label')
        if type(self.challenge) is not str or _HEX.fullmatch(self.challenge) is None:
            raise SessionContinuityError('invalid_challenge_echo')
        if (type(self.reported_at) is not datetime or self.reported_at.tzinfo is None
                or self.reported_at.utcoffset() is None):
            raise SessionContinuityError('timezone_aware_report_required')
        if type(self.origin) is not str or self.origin != 'plugin_reported':
            raise SessionContinuityError('plugin_claim_cannot_assert_independent_attestation')

    @property
    def independently_attested(self):
        return False


@dataclass(frozen=True)
class SessionContinuityReport:
    status: str
    reason: str
    matches_expected_place: bool
    challenge_echoed_by_both: bool
    roles_distinct: bool
    independently_attested: bool = False
    production_writes_enabled: bool = False
    permits_studio_mutation: bool = False

    @property
    def grants_execution(self):
        return False


class SessionContinuityGuard:
    """Inert local challenge validator, deliberately NOT wired to old plugins.

    The current Studio Bridge has no required identity challenge field. This
    contract may be used in a future plugin revision only after the exchange
    is implemented, with explicit opt-in and review. It cannot attest a place.
    """
    def __init__(self, *, expected_universe_id: int, expected_place_id: int,
                 lifetime_seconds: int = 30, clock=None):
        if (type(expected_universe_id) is not int or type(expected_place_id) is not int
                or not 1 <= expected_universe_id < 2**63
                or not 1 <= expected_place_id < 2**63):
            raise SessionContinuityError('published_expected_place_required')
        if type(lifetime_seconds) is not int or not 1 <= lifetime_seconds <= 60:
            raise SessionContinuityError('bounded_challenge_lifetime_required')
        if clock is not None and not callable(clock):
            raise TypeError('clock_must_be_callable')
        self.expected_universe_id = expected_universe_id
        self.expected_place_id = expected_place_id
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lifetime = lifetime_seconds
        self._lock = RLock()
        self._challenge: str | None = None
        self._issued_at: datetime | None = None
        self._used = False

    def issue(self) -> str:
        with self._lock:
            if self._challenge is not None:
                raise SessionContinuityError('one_challenge_per_guard')
            now = self._clock()
            if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
                raise SessionContinuityError('timezone_aware_trusted_clock_required')
            self._challenge = token_hex(32)
            self._issued_at = now
            return self._challenge

    def review(self, claims: tuple[SessionClaim, SessionClaim]) -> SessionContinuityReport:
        with self._lock:
            if self._challenge is None or self._issued_at is None:
                raise SessionContinuityError('challenge_not_issued')
            if self._used:
                raise SessionContinuityError('one_time_challenge_already_spent')
            self._used = True   # consume even malformed reports; no replay
            if (type(claims) is not tuple or len(claims) != 2 or
                    any(type(c) is not SessionClaim for c in claims)):
                raise SessionContinuityError('exact_two_distinct_plugin_claims_required')
            a, b = claims
            if {a.role, b.role} != _ROLE or a.session_id == b.session_id:
                raise SessionContinuityError('roles_or_session_ids_not_distinct')
            now = self._clock()
            if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
                raise SessionContinuityError('invalid_trusted_clock')
            if not self._issued_at <= now <= self._issued_at + timedelta(seconds=self._lifetime):
                raise SessionContinuityError('challenge_expired_or_clock_reversed')
            for claim in claims:
                if (not self._issued_at <= claim.reported_at <= now
                        or claim.challenge != self._challenge):
                    raise SessionContinuityError('stale_or_wrong_nonce_echo')
            matches = all(c.universe_id == self.expected_universe_id
                          and c.place_id == self.expected_place_id for c in claims)
            return SessionContinuityReport('blocked',
                                          'no_independent_studio_platform_attestation' if matches
                                          else 'plugin_reported_place_mismatch', matches, True, True)
