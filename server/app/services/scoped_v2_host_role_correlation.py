# ============================================================================
# ROBLOXAI | STEP 18.5I3E HOST-BOUND READ/SHADOW CORRELATION (OFFLINE)
# File: server/app/services/scoped_v2_host_role_correlation.py
# Version: 0.1.0
# Purpose: Correlate I3D's host-observed read-only Bridge session with an
#          independently paired, in-process I3B shadow idle-only session.
# Security: NO Studio access, network listener, source, queue, write, journal,
#           recovery, retry, authorization, or independent place attestation.
#           No result can enable delivery or mutate Roblox Studio.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any

from app.services.readonly_bridge_snapshot import (
    ReadonlyBridgeSnapshotAdapter,
    ReadonlySessionSnapshot,
    SnapshotDecision,
)
from app.tools.scoped_v2_shadow_transport import (
    PROTOCOL as SHADOW_PROTOCOL,
    V2ShadowCoordinator,
    V2ShadowError,
)


class HostRoleCorrelationError(ValueError):
    """Invalid local configuration; never embeds secret or source data."""


@dataclass(frozen=True)
class HostRoleCorrelationDecision:
    """Source-free, nonauthorizing diagnostic with fixed reason strings."""

    status: str  # observational_match | blocked
    reason: str
    local_checks_matched: bool = False
    independently_attested: bool = False
    studio_identity_verified: bool = False
    can_deliver_commands: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    source_modified: bool = False
    journal_modified: bool = False


class ScopedV2HostRoleCorrelation:
    """One-use, host-only observation of two independently managed roles.

    The I3D adapter already owns a real host-held StudioBridge object; the
    shadow coordinator must be a dedicated in-memory object for this pilot.
    The pilot takes exclusive ownership of both for the duration of the test:
    any mismatch closes/revokes both. Its shadow session is NOT a Studio
    plugin, and its read snapshot is NOT Roblox platform attestation.

    Every check validates the read Bridge *before and after* a strictly
    authenticated idle-only shadow poll. The observations are necessarily
    sequential, not an atomic cross-process snapshot or crash fence.
    """

    def __init__(self, *, readonly: ReadonlyBridgeSnapshotAdapter,
                 shadow: V2ShadowCoordinator) -> None:
        if type(readonly) is not ReadonlyBridgeSnapshotAdapter:
            raise HostRoleCorrelationError("exact_readonly_snapshot_adapter_required")
        if type(shadow) is not V2ShadowCoordinator:
            raise HostRoleCorrelationError("exact_shadow_coordinator_required")
        st = shadow.status()
        if not st.enabled or st.closed or st.paired:
            raise HostRoleCorrelationError("exclusive_unpaired_enabled_shadow_required")
        if readonly.state != "new":
            raise HostRoleCorrelationError("fresh_uncaptured_readonly_adapter_required")
        self._readonly = readonly
        self._shadow = shadow
        self._lock = RLock()
        self._read_snapshot: ReadonlySessionSnapshot | None = None
        self._shadow_session: str | None = None
        self._shadow_generation: int | None = None
        self._sequence = 0
        self._state = "new"
        self._pair_attempted = False

    def __repr__(self) -> str:
        return "ScopedV2HostRoleCorrelation(<private sessions redacted; no authority>)"

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    def _revoke(self) -> None:
        """Terminal quarantine on uncertainty; no re-pair or retry."""
        if self._state == "closed":
            return
        self._state = "revoked"
        self._shadow_session = None
        self._shadow_generation = None
        self._read_snapshot = None
        self._readonly.revoke()
        self._shadow.close()

    def capture_readonly(self) -> HostRoleCorrelationDecision:
        """Capture the actual host-held Bridge state via the existing I3D API."""
        with self._lock:
            if self._state != "new":
                return HostRoleCorrelationDecision("blocked", "capture_already_attempted_or_revoked")
            try:
                result = self._readonly.capture()
                if (type(result) is not SnapshotDecision or
                        result.status != "observational_match" or
                        type(result.snapshot) is not ReadonlySessionSnapshot or
                        result.independently_attested is not False or
                        result.permits_studio_mutation is not False or
                        result.can_deliver_commands is not False):
                    self._revoke()
                    return HostRoleCorrelationDecision("blocked", "fresh_readonly_snapshot_unavailable")
                self._read_snapshot = result.snapshot
                self._state = "read_observed"
                return HostRoleCorrelationDecision(
                    "observational_match", "read_only_host_session_observed_not_studio_identity", True,
                )
            except Exception:
                # Do not propagate Bridge errors that could inadvertently
                # include private session IDs from a future implementation.
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "read_snapshot_failure")

    def _check_read(self) -> bool:
        if self._read_snapshot is None:
            return False
        try:
            check = self._readonly.check_current(self._read_snapshot)
            return (type(check) is SnapshotDecision and
                    check.status == "observational_match" and
                    type(check.snapshot) is ReadonlySessionSnapshot and
                    check.snapshot == self._read_snapshot and
                    check.independently_attested is False and
                    check.permits_studio_mutation is False and
                    check.can_deliver_commands is False)
        except Exception:
            return False

    def pair_shadow(self, *, private_token: str) -> HostRoleCorrelationDecision:
        """Pair in process only, using a token not returned in any decision."""
        with self._lock:
            if self._state != "read_observed" or self._pair_attempted:
                return HostRoleCorrelationDecision("blocked", "shadow_pair_not_available")
            self._pair_attempted = True
            if not self._check_read():
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "read_snapshot_expired_before_shadow_pair")
            try:
                data = self._shadow.pair(token=private_token, protocol=SHADOW_PROTOCOL)
                if (type(data) is not dict or set(data) !=
                        {"type", "protocol", "session", "scoped_generation", "commands_enabled"}
                        or data["type"] != "paired" or data["protocol"] != SHADOW_PROTOCOL
                        or data["commands_enabled"] is not False
                        or type(data["session"]) is not str or len(data["session"]) < 30
                        or type(data["scoped_generation"]) is not int
                        or not 1 <= data["scoped_generation"] < 2**63):
                    self._revoke()
                    return HostRoleCorrelationDecision("blocked", "shadow_pair_response_rejected")
                self._shadow_session = data["session"]
                self._shadow_generation = data["scoped_generation"]
            except Exception:
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "shadow_pair_failed")
            # Detect a read-only disconnect/replacement during pairing.
            if not self._check_read():
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "read_snapshot_changed_during_pair")
            self._state = "paired"
            return HostRoleCorrelationDecision(
                "observational_match", "in_process_shadow_pair_not_studio_attestation", True,
            )

    def observe(self) -> HostRoleCorrelationDecision:
        """Verify two host connections sequentially, never deliver a command."""
        with self._lock:
            if self._state not in {"paired", "correlated"}:
                return HostRoleCorrelationDecision("blocked", "no_live_two_role_observation")
            if not self._check_read():
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "read_session_expired_or_replaced")
            if self._shadow_session is None or self._shadow_generation is None:
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "shadow_session_unavailable")
            candidate = self._sequence + 1
            try:
                response: Any = self._shadow.poll(
                    session=self._shadow_session,
                    generation=self._shadow_generation,
                    sequence=candidate,
                )
            except (V2ShadowError, TypeError, ValueError):
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "shadow_session_expired_or_replaced")
            except Exception:
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "shadow_observation_failure")
            self._sequence = candidate
            if (type(response) is not dict or set(response) !=
                    {"type", "protocol", "scoped_generation", "commands_enabled"}
                    or response["type"] != "idle"
                    or response["protocol"] != SHADOW_PROTOCOL
                    or response["commands_enabled"] is not False
                    or type(response["scoped_generation"]) is not int
                    or response["scoped_generation"] != self._shadow_generation):
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "shadow_reply_not_idle_or_mismatched")
            if not self._check_read():
                self._revoke()
                return HostRoleCorrelationDecision("blocked", "read_session_changed_during_shadow_probe")
            self._state = "correlated"
            return HostRoleCorrelationDecision(
                "observational_match", "sequential_host_role_correlation_not_atomic_or_attested", True,
            )

    def revoke(self) -> None:
        with self._lock:
            self._revoke()

    def close(self) -> None:
        with self._lock:
            self._revoke()
            self._readonly.close()
            self._state = "closed"
