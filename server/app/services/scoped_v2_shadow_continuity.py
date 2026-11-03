# ============================================================================
# ROBLOXAI | STEP 18.5I3B PHASE 2 DUAL-ROLE CONTINUITY (OFFLINE ONLY)
# File: server/app/services/scoped_v2_shadow_continuity.py
# Version: 0.1.0
# Purpose: Model correlation of read-only Bridge and scoped v2 shadow peers.
# Security: SOURCE-FREE, NO IO, HTTP, Studio, JOURNAL, QUEUE OR WRITE METHODS.
#           Correlation is NOT independent Roblox Studio attestation.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from secrets import token_hex
from threading import RLock
import re

_HEX64 = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
_ROLES = frozenset({'readonly_bridge', 'scoped_v2_shadow'})
_MAX_MS = 2**63 - 1
_MAX_GENERATION = 2**63 - 1


class ShadowContinuityError(ValueError):
    """Sanitized denial; never contains peer tokens, tags, or user input."""


def _timestamp(value: object) -> int:
    if type(value) is not int or not 0 <= value <= _MAX_MS:
        raise ShadowContinuityError('invalid_host_monotonic_time')
    return value


def _generation(value: object) -> int:
    if type(value) is not int or not 1 <= value < _MAX_GENERATION:
        raise ShadowContinuityError('invalid_scoped_generation')
    return value


@dataclass(frozen=True, repr=False)
class PluginReportedPeer:
    """Untrusted correlated report, NOT proof of Roblox Studio identity.

    `session_tag` is a non-secret 256-bit digest of an observed connection ID,
    NOT the private bearer session itself. It is NOT verified by this model.
    The `received_ms` timestamp is assigned by the hypothetical local host,
    not the plugin; all comparison uses the same host monotonic clock.
    """
    role: str
    session_tag: str
    challenge: str
    received_ms: int
    reported_universe_id: int
    reported_place_id: int
    scoped_generation: int | None = None
    origin: str = 'plugin_reported'

    def __post_init__(self) -> None:
        if type(self.role) is not str or self.role not in _ROLES:
            raise ShadowContinuityError('unknown_role')
        if (type(self.session_tag) is not str or not _HEX64.fullmatch(self.session_tag)
                or type(self.challenge) is not str or not _HEX64.fullmatch(self.challenge)):
            raise ShadowContinuityError('invalid_session_tag_or_challenge')
        _timestamp(self.received_ms)
        if (type(self.reported_universe_id) is not int or
                type(self.reported_place_id) is not int or
                not 1 <= self.reported_universe_id < 2**63 or
                not 1 <= self.reported_place_id < 2**63):
            raise ShadowContinuityError('invalid_plugin_reported_place')
        if type(self.origin) is not str or self.origin != 'plugin_reported':
            raise ShadowContinuityError('independent_identity_claim_refused')
        if self.role == 'readonly_bridge':
            if self.scoped_generation is not None:
                raise ShadowContinuityError('readonly_generation_must_be_absent')
        else:
            _generation(self.scoped_generation)

    def __repr__(self) -> str:
        return 'PluginReportedPeer(<session and challenge redacted; unattested>)'


@dataclass(frozen=True)
class ContinuityAssessment:
    status: str
    reason: str
    roles_correlated: bool = False
    matching_reported_place: bool = False
    independently_attested: bool = False
    can_deliver_commands: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False


class OfflineDualRoleContinuity:
    """One challenge, two role reports, no authority and no live integration.

    Live read-only Bridge does not currently expose authenticated generations
    to the v2 shadow transport. This model may *not* fill that gap by trusting
    a plugin's claimed role or place. It can only specify rejection behavior.
    """

    def __init__(self, *, expected_universe_id: int, expected_place_id: int,
                 challenge_lifetime_ms: int = 30_000,
                 max_observation_skew_ms: int = 2_000) -> None:
        if any(type(x) is not int or not 1 <= x < 2**63 for x in
               (expected_universe_id, expected_place_id)):
            raise ShadowContinuityError('positive_expected_place_required')
        if type(challenge_lifetime_ms) is not int or not 100 <= challenge_lifetime_ms <= 60_000:
            raise ShadowContinuityError('invalid_challenge_lifetime')
        if type(max_observation_skew_ms) is not int or not 0 <= max_observation_skew_ms <= 10_000:
            raise ShadowContinuityError('invalid_observation_skew_limit')
        self._expected_universe = expected_universe_id
        self._expected_place = expected_place_id
        self._lifetime = challenge_lifetime_ms
        self._skew = max_observation_skew_ms
        self._lock = RLock()
        self._challenge: str | None = None
        self._issued: int | None = None
        self._spent = False
        self._revoked = False
        self._tags: tuple[str, str] | None = None
        self._generation: int | None = None
        self._oldest_receipt: int | None = None
        self._newest_receipt: int | None = None

    @property
    def state(self) -> str:
        with self._lock:
            if self._revoked:
                return 'revoked'
            if self._spent:
                return 'observational_only'
            return 'new' if self._challenge is None else 'challenged'

    def issue(self, *, now_ms: int) -> str:
        with self._lock:
            now = _timestamp(now_ms)
            if self._challenge is not None or self._spent or self._revoked:
                raise ShadowContinuityError('one_challenge_only')
            if now > _MAX_MS - self._lifetime:
                raise ShadowContinuityError('challenge_deadline_overflow')
            self._challenge = token_hex(32)
            self._issued = now
            return self._challenge

    def compare(self, *, readonly: PluginReportedPeer,
                scoped: PluginReportedPeer, now_ms: int) -> ContinuityAssessment:
        with self._lock:
            if self._challenge is None or self._issued is None:
                raise ShadowContinuityError('challenge_not_issued')
            if self._spent or self._revoked:
                raise ShadowContinuityError('challenge_already_consumed')
            self._spent = True  # Never re-use even after invalid/malformed claims.
            try:
                now = _timestamp(now_ms)
                if type(readonly) is not PluginReportedPeer or type(scoped) is not PluginReportedPeer:
                    raise ShadowContinuityError('exact_two_peer_reports_required')
                if readonly.role != 'readonly_bridge' or scoped.role != 'scoped_v2_shadow':
                    raise ShadowContinuityError('mismatched_peer_roles')
                if readonly.session_tag == scoped.session_tag:
                    raise ShadowContinuityError('distinct_peer_sessions_required')
                if readonly.challenge != self._challenge or scoped.challenge != self._challenge:
                    raise ShadowContinuityError('challenge_mismatch')
                deadline = self._issued + self._lifetime
                if not self._issued <= now <= deadline:
                    raise ShadowContinuityError('challenge_expired_or_clock_reversed')
                if not all(self._issued <= c.received_ms <= now for c in (readonly, scoped)):
                    raise ShadowContinuityError('invalid_host_receipt_time')
                if now - min(readonly.received_ms, scoped.received_ms) > self._skew:
                    raise ShadowContinuityError('stale_role_observation')
                matches = all(
                    c.reported_universe_id == self._expected_universe and
                    c.reported_place_id == self._expected_place
                    for c in (readonly, scoped)
                )
                if not matches:
                    raise ShadowContinuityError('plugin_reported_place_mismatch')
                self._tags = (readonly.session_tag, scoped.session_tag)
                self._generation = scoped.scoped_generation
                self._oldest_receipt = min(readonly.received_ms, scoped.received_ms)
                self._newest_receipt = max(readonly.received_ms, scoped.received_ms)
            except ShadowContinuityError as error:
                self._revoked = True
                return ContinuityAssessment('blocked', str(error))
            return ContinuityAssessment('observational_match',
                                        'two_matching_plugin_reports_not_attestation',
                                        roles_correlated=True, matching_reported_place=True)

    def check_current(self, *, readonly_tag: str, scoped_tag: str,
                      scoped_generation: int, now_ms: int) -> ContinuityAssessment:
        with self._lock:
            if not self._spent or self._revoked or self._tags is None:
                return ContinuityAssessment('blocked', 'no_usable_observational_snapshot')
            try:
                _generation(scoped_generation)
                now = _timestamp(now_ms)
            except ShadowContinuityError:
                self._revoked = True
                return ContinuityAssessment('blocked', 'invalid_generation_or_clock')
            if (self._oldest_receipt is None or self._newest_receipt is None
                    or self._issued is None or now < self._newest_receipt
                    or now - self._oldest_receipt > self._skew
                    or now > self._issued + self._lifetime):
                self._revoked = True
                return ContinuityAssessment('blocked', 'observation_stale_or_clock_reversed')
            if (type(readonly_tag) is not str or type(scoped_tag) is not str or
                    not _HEX64.fullmatch(readonly_tag) or not _HEX64.fullmatch(scoped_tag)
                    or (readonly_tag, scoped_tag) != self._tags or
                    scoped_generation != self._generation):
                self._revoked = True
                return ContinuityAssessment('blocked', 'peer_or_epoch_replaced')
            return ContinuityAssessment('observational_match',
                                        'stored_labels_match_not_live_verified',
                                        roles_correlated=True, matching_reported_place=True)

    def disconnect(self) -> None:
        with self._lock:
            self._revoked = True
            self._tags = None
            self._generation = None
            self._oldest_receipt = None
            self._newest_receipt = None
