# ============================================================================
# ROBLOXAI | STEP 18.5I3D HOST-BOUND READ-ONLY BRIDGE SESSION SNAPSHOT
# File: server/app/services/readonly_bridge_snapshot.py
# Version: 0.1.0
# Purpose: Provide a bounded, source-free, locally-derived observation of the
#          existing in-memory read-only StudioBridge session for offline tests.
# Security: NO listener, Studio, queue, journal, source read/write, or authority.
#           Authenticated Bridge session presence != Studio place attestation.
#           Requires review if StudioBridge private state semantics change.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import hmac
import math
import secrets
import threading

from app.tools.studio_bridge import StudioBridge

MAX_MS = 2**63 - 1
MAX_EPOCH = 2**63 - 1


class ReadonlySnapshotError(ValueError):
    """Fixed, source-free local state error; never echo session identifiers."""


def _ms(seconds: object) -> int:
    if type(seconds) not in (float, int) or not math.isfinite(seconds):
        raise ReadonlySnapshotError("invalid_host_monotonic_clock")
    if not 0 <= seconds < MAX_MS / 1000:
        raise ReadonlySnapshotError("invalid_host_monotonic_clock")
    return int(seconds * 1000)


@dataclass(frozen=True, repr=False)
class ReadonlySessionSnapshot:
    """Opaque host-session observation; NOT a credential or identity proof.

    The tag is HMAC-SHA256 of the internal Bridge's random session ID using
    a fresh local-only adapter secret. It must not be used as an auth token.
    The epoch is locally allocated per adapter instance, not transmitted by
    the Roblox read-only plugin and not shared with the shadow coordinator.
    """
    read_epoch: int
    session_tag: str
    observed_ms: int
    expires_ms: int
    origin: str = "host_observed_readonly_bridge"
    independently_attested: bool = False
    permits_studio_mutation: bool = False
    can_deliver_commands: bool = False

    def __repr__(self) -> str:
        return "ReadonlySessionSnapshot(<opaque session tag redacted; no authority>)"


@dataclass(frozen=True)
class SnapshotDecision:
    status: str  # observational_match | blocked
    reason: str
    snapshot: ReadonlySessionSnapshot | None = None
    independently_attested: bool = False
    permits_studio_mutation: bool = False
    can_deliver_commands: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False
    source_modified: bool = False

    def __repr__(self) -> str:
        return ("SnapshotDecision(status=" + repr(self.status) + ", reason=" +
                repr(self.reason) + ", snapshot=<redacted>, no authority)")


class ReadonlyBridgeSnapshotAdapter:
    """One-shot, read-only adapter over a *real in-memory* StudioBridge.

    This deliberately reads private Bridge state under its existing RLock,
    alongside the Bridge's public connected check which expires idle sessions.
    It adds NO HTTP endpoints, changes no source, and issues no read requests.
    Missing/unexpected Bridge internals fail closed. This adapter MUST NOT be
    wired to a Studio editor write authority or general model executor.
    """

    def __init__(self, *, bridge: StudioBridge,
                 ttl_ms: int = 2_000, max_activity_age_ms: int = 2_000) -> None:
        if type(bridge) is not StudioBridge:
            raise ReadonlySnapshotError("exact_studiobridge_required")
        for name, value in (("ttl", ttl_ms), ("activity", max_activity_age_ms)):
            if type(value) is not int or not 100 <= value <= 30_000:
                raise ReadonlySnapshotError("invalid_" + name + "_window")
        self._bridge = bridge
        self._ttl_ms = ttl_ms
        self._max_activity_ms = max_activity_age_ms
        self._local_key = secrets.token_bytes(32)
        self._lock = threading.RLock()
        self._generation = secrets.randbelow(2**62 - 1) + 1
        self._snapshot: ReadonlySessionSnapshot | None = None
        self._status = "new"

    def __repr__(self) -> str:
        return "ReadonlyBridgeSnapshotAdapter(<private bridge and key redacted>)"

    @property
    def state(self) -> str:
        with self._lock:
            return self._status

    def _observe_locked(self) -> tuple[str, int, int] | None:
        """Call only under both adapter and Bridge locks (same lock order)."""
        bridge = self._bridge
        if not bridge.connected:  # normal Bridge idle expiry; may drop an old read session
            return None
        session_id = bridge._session_id  # explicitly reviewed private-state dependency
        last_seen = bridge._last_seen
        clock = bridge._clock
        if type(session_id) is not str or len(session_id) < 32:
            raise ReadonlySnapshotError("invalid_bridge_session_state")
        now = _ms(clock())
        activity = _ms(last_seen)
        if activity > now:
            raise ReadonlySnapshotError("snapshot_expired_or_clock_reversed")
        if now - activity > self._max_activity_ms:
            return None
        tag = hmac.new(self._local_key, session_id.encode("ascii"), sha256).hexdigest()
        return tag, now, activity

    def capture(self) -> SnapshotDecision:
        with self._lock:
            if self._status != "new":
                return SnapshotDecision("blocked", "single_snapshot_capture_only")
            # Consume on first attempt, including if the Bridge is unpaired.
            self._status = "revoked"
            try:
                with self._bridge._lock:
                    state = self._observe_locked()
                if state is None:
                    return SnapshotDecision("blocked", "no_fresh_host_bridge_session")
                tag, now, _ = state
                if now > MAX_MS - self._ttl_ms or self._generation >= MAX_EPOCH:
                    return SnapshotDecision("blocked", "snapshot_range_exhausted")
                snap = ReadonlySessionSnapshot(self._generation, tag,
                                               now, now + self._ttl_ms)
                self._snapshot = snap
                self._status = "observational_only"
                return SnapshotDecision("observational_match",
                                        "host_bound_bridge_session_not_studio_attestation",
                                        snap)
            except (ReadonlySnapshotError, AttributeError, TypeError, UnicodeError, OverflowError):
                return SnapshotDecision("blocked", "bridge_snapshot_unavailable")

    def check_current(self, snapshot: ReadonlySessionSnapshot) -> SnapshotDecision:
        with self._lock:
            if self._status != "observational_only" or self._snapshot is None:
                return SnapshotDecision("blocked", "no_usable_snapshot")
            try:
                if type(snapshot) is not ReadonlySessionSnapshot or snapshot != self._snapshot:
                    raise ReadonlySnapshotError("snapshot_mismatch")
                with self._bridge._lock:
                    current = self._observe_locked()
                if current is None:
                    raise ReadonlySnapshotError("bridge_disconnected_or_stale")
                tag, now, _ = current
                if now < self._snapshot.observed_ms or now >= self._snapshot.expires_ms:
                    raise ReadonlySnapshotError("snapshot_expired_or_clock_reversed")
                if not hmac.compare_digest(tag, self._snapshot.session_tag):
                    raise ReadonlySnapshotError("bridge_session_replaced")
            except (ReadonlySnapshotError, AttributeError, TypeError, UnicodeError, OverflowError) as error:
                self._status = "revoked"
                self._snapshot = None
                return SnapshotDecision("blocked", str(error) if type(error) is ReadonlySnapshotError
                                        else "bridge_snapshot_unavailable")
            return SnapshotDecision("observational_match",
                                    "current_host_session_match_not_place_attestation",
                                    self._snapshot)

    def revoke(self) -> None:
        with self._lock:
            self._snapshot = None
            self._status = "revoked"

    def close(self) -> None:
        with self._lock:
            self._snapshot = None
            self._local_key = b""  # discard local tag-key reference
            self._status = "closed"
