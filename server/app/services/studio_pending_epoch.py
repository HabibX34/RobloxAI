# ============================================================================
# ROBLOXAI | STEP 18.5H1 STUDIO SESSION EPOCH AND PENDING COMMAND CONTRACT
# File: server/app/services/studio_pending_epoch.py
# Version: 0.1.0
# Purpose: Offline, fail-closed model of old-session invalidation, replay
#          refusal, exact queued-command binding and bounded lease lifetime.
# Security: NOT integrated into the existing Studio plugin or CAS listener.
#          No source access, network, token persistence, approval or write API.
#          Plugin-reported place IDs are NOT independent platform attestation.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from secrets import token_hex
from threading import RLock
from time import monotonic
from uuid import UUID
import hmac
import re
from typing import Callable


class SessionEpochError(ValueError):
    """Reject a missing, expired, revoked, replayed or mismatched session."""


_TARGETS = frozenset({
    ("ServerStorage", "RobloxAI_Scoped_Test_A"),
    ("ServerStorage", "RobloxAI_Scoped_Test_B"),
})
_DIGEST = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
_LABEL = re.compile(r"[a-zA-Z0-9_-]{16,128}\Z", re.ASCII)
_MAX_LEASE = 60
_MAX_PENDING = 30


def _uuid(value: object) -> bool:
    if type(value) is not str:
        return False
    try:
        return str(UUID(value)) == value
    except (TypeError, ValueError, AttributeError):
        return False


def _digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _positive_id(value: object) -> bool:
    return type(value) is int and 1 <= value < 2**63


def _clock_read(clock: Callable[[], float]) -> float:
    now = clock()
    if type(now) not in (int, float) or not 0 <= now < float("inf"):
        raise SessionEpochError("trusted_monotonic_clock_required")
    return float(now)


@dataclass(frozen=True)
class SessionEpoch:
    """Opaque per-process session label; not a platform-authenticated identity."""
    role: str
    session_label: str
    universe_id: int
    place_id: int
    epoch_id: str
    issued_at: float
    expires_at: float
    origin: str = "plugin_reported"
    independently_attested: bool = False
    grants_execution: bool = False


@dataclass(frozen=True)
class PendingCommand:
    request_id: str
    target: tuple[str, str]
    expected_sha256: str
    proposed_sha256: str
    epoch_id: str
    session_label: str
    issued_at: float
    expires_at: float
    delivered: bool = False


@dataclass(frozen=True)
class CommandGateAssessment:
    status: str
    reason: str
    continuity_matches: bool
    command_consumed: bool
    independently_attested: bool = False
    studio_mutation_authorized: bool = False
    permits_requeue: bool = False
    permits_reconciliation: bool = False
    production_writes_enabled: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


class PendingEpochGuard:
    """In-memory *simulation contract* for a future, upgraded Studio plugin.

    A session begins in a fresh process epoch. Pending commands bind to one
    paired plugin-reported Studio session, exact two-target scope, source
    fingerprints and a 30-second maximum local deadline. Once the session
    is disconnected, replaced, timed out or the process restarts, all old
    commands must be refused. This class provides no actual plugin invalidation
    and no authorization to mutate Studio source.

    ALL clock calls are local monotonic. Instance construction cannot recover
    an old session or pending command across process restart; the new instance
    rejects all stale old-epoch evidence. A plugin must eventually enforce
    the same rule locally before UpdateSourceAsync for this to matter live.
    """

    def __init__(self, *, expected_universe_id: int, expected_place_id: int,
                 clock: Callable[[], float] | None = None,
                 max_session_seconds: int = 60,
                 max_pending_seconds: int = 30):
        if not (_positive_id(expected_universe_id) and _positive_id(expected_place_id)):
            raise SessionEpochError("explicit_expected_place_ids_required")
        if (type(max_session_seconds) is not int or not 1 <= max_session_seconds <= _MAX_LEASE
                or type(max_pending_seconds) is not int or not 1 <= max_pending_seconds <= _MAX_PENDING
                or max_pending_seconds > max_session_seconds):
            raise SessionEpochError("bounded_session_and_pending_lifetimes_required")
        if clock is not None and not callable(clock):
            raise TypeError("clock_must_be_callable")
        self.expected_universe_id = expected_universe_id
        self.expected_place_id = expected_place_id
        self._clock = clock or monotonic
        self._max_session = max_session_seconds
        self._max_pending = max_pending_seconds
        self._process_epoch = token_hex(32)
        self._session: SessionEpoch | None = None
        self._pending: PendingCommand | None = None
        self._spent: set[str] = set()
        self._ever_opened = False
        self._closed = False
        self._lock = RLock()

    def pair(self, *, session_label: str, universe_id: int,
             place_id: int, role: str = "scoped_cas_lab") -> SessionEpoch:
        with self._lock:
            if self._closed or self._ever_opened:
                raise SessionEpochError("one_plugin_session_per_process_epoch")
            self._ever_opened = True  # consume even malformed claims
            if (role != "scoped_cas_lab" or type(role) is not str
                    or type(session_label) is not str or not _LABEL.fullmatch(session_label)
                    or not (_positive_id(universe_id) and _positive_id(place_id))):
                raise SessionEpochError("invalid_plugin_session_claim")
            if (universe_id != self.expected_universe_id
                    or place_id != self.expected_place_id):
                raise SessionEpochError("plugin_reported_place_mismatch")
            now = _clock_read(self._clock)
            self._session = SessionEpoch(role, session_label, universe_id, place_id,
                                         self._process_epoch, now, now+self._max_session)
            return self._session

    def queue(self, *, request_id: str, target: tuple[str, str],
              expected_sha256: str, proposed_sha256: str,
              session_label: str, epoch_id: str) -> PendingCommand:
        with self._lock:
            sess = self._live_session(session_label, epoch_id)
            if (self._pending is not None or self._spent or not _uuid(request_id)
                    or type(target) is not tuple or target not in _TARGETS
                    or not _digest(expected_sha256) or not _digest(proposed_sha256)
                    or hmac.compare_digest(expected_sha256, proposed_sha256)):
                raise SessionEpochError("one_exact_disposable_queued_command_required")
            now = _clock_read(self._clock)
            p = PendingCommand(request_id, target, expected_sha256, proposed_sha256,
                               sess.epoch_id, sess.session_label, now,
                               min(now+self._max_pending, sess.expires_at))
            self._pending = p
            return p

    def delivered(self, *, request_id: str, session_label: str,
                  epoch_id: str) -> PendingCommand:
        with self._lock:
            self._live_session(session_label, epoch_id)
            p = self._pending
            if p is None or not _uuid(request_id) or not hmac.compare_digest(p.request_id, request_id):
                raise SessionEpochError("missing_or_mismatched_command")
            self._require_pending_fresh(p)
            if p.delivered:
                raise SessionEpochError("duplicate_delivery_refused")
            from dataclasses import replace
            self._pending = replace(p, delivered=True)
            return self._pending

    def _live_session(self, label: str, epoch: str) -> SessionEpoch:
        sess = self._session
        if self._closed or sess is None:
            raise SessionEpochError("session_not_live_or_revoked")
        if (type(label) is not str or type(epoch) is not str
                or not hmac.compare_digest(label, sess.session_label)
                or not hmac.compare_digest(epoch, sess.epoch_id)):
            raise SessionEpochError("wrong_session_or_process_epoch")
        now = _clock_read(self._clock)
        if not sess.issued_at <= now < sess.expires_at:
            self.revoke("session_expired")
            raise SessionEpochError("session_expired")
        return sess

    def _require_pending_fresh(self, p: PendingCommand) -> None:
        now = _clock_read(self._clock)
        if not p.issued_at <= now < p.expires_at:
            self.revoke("pending_expired")
            raise SessionEpochError("pending_command_expired")

    def inspect_pending(self, *, request_id: str, session_label: str,
                        epoch_id: str, target: tuple[str, str],
                        expected_sha256: str, proposed_sha256: str) -> CommandGateAssessment:
        """Consume one observation permit; NEVER create a Studio write permit.

        This models a future plugin-side pre-commit check, but does not perform
        that check in the already-installed Roblox plugin. No external action
        may treat continuity_matches as permission to call UpdateSourceAsync.
        """
        with self._lock:
            self._live_session(session_label, epoch_id)
            p = self._pending
            if p is None or not p.delivered:
                raise SessionEpochError("no_delivered_pending_command")
            if p.request_id in self._spent:
                raise SessionEpochError("command_gate_replay")
            self._spent.add(p.request_id)  # consumed even on mismatch
            self._require_pending_fresh(p)
            if (not _uuid(request_id) or not hmac.compare_digest(p.request_id, request_id)
                    or type(target) is not tuple or target != p.target
                    or not _digest(expected_sha256) or not _digest(proposed_sha256)
                    or not hmac.compare_digest(expected_sha256, p.expected_sha256)
                    or not hmac.compare_digest(proposed_sha256, p.proposed_sha256)):
                self.revoke("pending_command_binding_mismatch")
                raise SessionEpochError("pending_command_binding_mismatch")
            return CommandGateAssessment(
                "contract_only", "plugin_and_server_wiring_not_implemented",
                True, True,
            )

    def revoke(self, reason: str) -> None:
        """Drop one process's session and pending command; no network side effect."""
        with self._lock:
            if type(reason) is not str or reason not in {
                    "user_disconnect", "server_stopped", "plugin_disabled",
                    "session_replaced", "session_expired", "pending_expired",
                    "pending_command_binding_mismatch", "transport_unavailable",
                    "untrusted_identity", "unexpected_shutdown"}:
                raise SessionEpochError("explicit_known_revocation_reason_required")
            self._session = None
            self._pending = None
            self._closed = True

    @property
    def no_execution_capability(self) -> bool:
        return True

    @property
    def independently_attested(self) -> bool:
        return False

    @property
    def pending(self) -> bool:
        return self._pending is not None and not self._closed

    def evidence_fingerprint(self) -> str:
        """A source-free fingerprint of non-secret command metadata only.

        Not cryptographic authentication; never export the raw epoch ID.
        """
        with self._lock:
            p = self._pending
            payload = ("revoked" if self._closed else "open",
                       p.request_id if p else "", p.target if p else (),
                       p.expected_sha256 if p else "", p.proposed_sha256 if p else "")
            return sha256(repr(payload).encode("ascii")).hexdigest()
