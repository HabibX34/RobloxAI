# ============================================================================
# ROBLOXAI | STEP 18.5I3C OFFLINE SHADOW SESSION / FRAME BINDING PILOT
# File: server/app/services/scoped_v2_shadow_binding.py
# Version: 0.1.0
# Purpose: Check a synthetic reviewed-v2 frame against an in-process I3B
#          shadow session and exercise I3A's non-executing callback model.
# Security: NO listener, plugin, source writer, trusted read generation, lock,
#           durable journal, queue, retry or authorization. This cannot attest
#           Roblox Studio or guarantee an atomic crash-to-editor fence.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Callable

from app.services.scoped_v2_wire_contract import (
    OfflineV2ReviewHarness, V2WireDesignError,
)
from app.tools.scoped_v2_shadow_transport import (
    PROTOCOL as SHADOW_PROTOCOL, V2ShadowCoordinator, V2ShadowError,
)


class ShadowBindingError(ValueError):
    """Invalid local test configuration; never include secrets in errors."""


@dataclass(frozen=True)
class ShadowBindingResult:
    """Redacted and non-authorizing by construction."""
    status: str
    reason: str
    local_checks_matched: bool = False
    independently_attested: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False
    source_modified: bool = False
    command_delivered: bool = False


class ScopedV2ShadowBindingPilot:
    """Explicit *in-process* dry run, with real I3B generation rotation.

    `read_epoch` is a synthetic caller-supplied label. It is NOT obtained from
    the live read-only Bridge, and cannot certify Studio place/session identity.
    The shadow peer can only answer 'idle'; passing the model checks does NOT
    authorize or arrange command delivery. Pair tokens and session secrets
    remain private; they never appear in outputs or repr.
    """

    def __init__(self, *, coordinator: V2ShadowCoordinator,
                 hypothetical_read_epoch: int,
                 clock: Callable[[], float] | None = None) -> None:
        if type(coordinator) is not V2ShadowCoordinator:
            raise ShadowBindingError("exact_shadow_coordinator_required")
        if not coordinator.status().enabled or coordinator.status().closed:
            raise ShadowBindingError("explicit_enabled_shadow_coordinator_required")
        if (type(hypothetical_read_epoch) is not int
                or not 1 <= hypothetical_read_epoch < 2**63):
            raise ShadowBindingError("invalid_hypothetical_read_generation")
        if clock is not None and not callable(clock):
            raise ShadowBindingError("clock_must_be_callable")
        self._coordinator = coordinator
        self._clock = clock or time.monotonic
        self._read_epoch = hypothetical_read_epoch
        self._scoped_epoch: int | None = None
        self._session: str | None = None
        self._model: OfflineV2ReviewHarness | None = None
        self._seq = 0
        self._last_ms: int | None = None
        self._state = "new"
        self._pair_attempted = False
        self._bind_attempted = False

    def __repr__(self) -> str:
        return "ScopedV2ShadowBindingPilot(<private session and frame redacted>)"

    @property
    def state(self) -> str:
        return self._state

    @property
    def scoped_generation_for_local_test(self) -> int | None:
        """Synthetic test frame needs this value; it is not an attestation."""
        return self._scoped_epoch if self._state == "paired" else None

    def _now_ms(self) -> int:
        try:
            value = self._clock()
            if type(value) not in (float, int) or not 0 <= value < (2**63 - 150_000) / 1000:
                raise ValueError("bad_clock")
            ms = int(value * 1000)
            if self._last_ms is not None and ms < self._last_ms:
                raise ValueError("clock_reversed")
            self._last_ms = ms
            return ms
        except (ValueError, TypeError, OverflowError) as exc:
            raise ShadowBindingError("invalid_or_reversed_monotonic_clock") from exc

    def _quarantine(self) -> None:
        self._state = "unknown"
        if self._model is not None:
            self._model.disconnect()
        self._session = None

    def pair_local_shadow(self, private_token: str) -> ShadowBindingResult:
        """Pair coordinator in memory. This does NOT pair any Studio plugin."""
        if self._state != "new" or self._pair_attempted:
            return ShadowBindingResult("blocked", "one_pair_attempt_only")
        self._pair_attempted = True
        try:
            reply = self._coordinator.pair(token=private_token, protocol=SHADOW_PROTOCOL)
            if (type(reply) is not dict or reply.get("type") != "paired"
                    or reply.get("protocol") != SHADOW_PROTOCOL
                    or reply.get("commands_enabled") is not False
                    or type(reply.get("session")) is not str
                    or len(reply["session"]) < 30
                    or type(reply.get("scoped_generation")) is not int
                    or not 1 <= reply["scoped_generation"] < 2**63):
                raise ShadowBindingError("unexpected_shadow_pair_reply")
        except (V2ShadowError, ShadowBindingError, TypeError, KeyError):
            self._quarantine()
            return ShadowBindingResult("blocked", "synthetic_shadow_pair_failed")
        self._session = reply["session"]
        self._scoped_epoch = reply["scoped_generation"]
        self._state = "paired"
        return ShadowBindingResult("observed_shadow_pair", "in_process_only_no_studio_identity", True)

    def bind_local_draft_frame(self, raw: bytes) -> ShadowBindingResult:
        """Consume one frame. Never posts/delivers it to the shadow listener."""
        if self._state != "paired" or self._bind_attempted:
            return ShadowBindingResult("blocked", "unpaired_or_binding_already_attempted")
        self._bind_attempted = True
        try:
            model = OfflineV2ReviewHarness(
                expected_read_epoch=self._read_epoch,
                expected_scoped_epoch=self._scoped_epoch,
            )
            result = model.receive(raw, now_ms=self._now_ms())
            if result.status != "observed_delivery" or not result.local_checks_matched:
                raise ShadowBindingError("offline_v2_frame_binding_mismatch")
        except (ShadowBindingError, V2WireDesignError, TypeError, ValueError):
            self._quarantine()
            return ShadowBindingResult("blocked", "synthetic_frame_refused_or_mismatched")
        self._model = model
        self._state = "bound"
        return ShadowBindingResult("observed_offline_binding", "no_packet_delivered_to_studio", True)

    def _idle_probe(self) -> str | None:
        """Authenticate a real in-process I3B *idle* reply; never a command."""
        if self._session is None or self._scoped_epoch is None:
            return "shadow_session_absent"
        candidate = self._seq + 1
        try:
            result = self._coordinator.poll(
                session=self._session, generation=self._scoped_epoch,
                sequence=candidate,
            )
        except (V2ShadowError, TypeError, ValueError):
            return "shadow_session_lost_or_replaced"
        self._seq = candidate
        if (type(result) is not dict or set(result) !=
                {"type", "protocol", "scoped_generation", "commands_enabled"}
                or result["type"] != "idle" or result["protocol"] != SHADOW_PROTOCOL
                or result["commands_enabled"] is not False
                or type(result["scoped_generation"]) is not int
                or result["scoped_generation"] != self._scoped_epoch):
            return "non_idle_or_mismatched_shadow_reply"
        return None

    def _model_probe(self) -> ShadowBindingResult | None:
        problem = self._idle_probe()
        if problem is not None:
            self._quarantine()
            return ShadowBindingResult("blocked", problem)
        return None

    def probe(self) -> ShadowBindingResult:
        if self._state != "bound" or self._model is None:
            return ShadowBindingResult("blocked", "no_bound_pending_draft")
        denied = self._model_probe()
        if denied is not None:
            return denied
        try:
            output = self._model.probe(
                now_ms=self._now_ms(), sequence=self._seq,
                authenticated_idle=True, read_epoch=self._read_epoch,
                scoped_epoch=self._scoped_epoch,
            )
        except (ShadowBindingError, ValueError, TypeError):
            self._quarantine()
            return ShadowBindingResult("blocked", "invalid_probe_clock")
        if output.status != "observed_guard_match":
            self._quarantine()
            return ShadowBindingResult("blocked", output.reason)
        return ShadowBindingResult("observed_idle_probe", "in_process_shadow_only", True)

    def simulate_review(self, *, typed_confirmation: str,
                        transaction_id: str, request_id: str,
                        read_epoch: int, scoped_epoch: int,
                        target: str, current_source: str) -> ShadowBindingResult:
        """Offline reviewer path, NOT a real Studio approval or authorization."""
        if self._state != "bound" or self._model is None:
            return ShadowBindingResult("blocked", "no_bound_pending_draft")
        fresh = self.probe()
        if fresh.status != "observed_idle_probe":
            return fresh
        try:
            output = self._model.approve(
                typed_confirmation=typed_confirmation, now_ms=self._now_ms(),
                read_epoch=read_epoch, scoped_epoch=scoped_epoch,
                transaction_id=transaction_id, request_id=request_id,
                target=target, current_source=current_source,
            )
        except (ValueError, TypeError, ShadowBindingError):
            self._quarantine()
            return ShadowBindingResult("blocked", "invalid_offline_review_input")
        if output.status != "observed_guard_match":
            self._quarantine()
            return ShadowBindingResult("blocked", "offline_review_guard_refused")
        self._state = "review_simulated"
        return ShadowBindingResult("simulated_guard_match", "no_actual_studio_approval_or_write", True)

    def simulate_callback(self, *, transaction_id: str, request_id: str,
                          read_epoch: int, scoped_epoch: int, target: str,
                          current_source: str) -> ShadowBindingResult:
        """Every synthetic callback re-probes the shadow then rechecks source."""
        if self._state != "review_simulated" or self._model is None:
            return ShadowBindingResult("blocked", "no_simulated_review_or_uncertain")
        denied = self._model_probe()
        if denied is not None:
            return denied
        try:
            output = self._model.callback(
                now_ms=self._now_ms(), read_epoch=read_epoch,
                scoped_epoch=scoped_epoch, transaction_id=transaction_id,
                request_id=request_id, target=target,
                current_source=current_source,
            )
        except (ShadowBindingError, ValueError, TypeError):
            self._quarantine()
            return ShadowBindingResult("blocked", "invalid_simulated_callback")
        if output.status != "observed_guard_match":
            self._quarantine()
            return ShadowBindingResult("blocked", "offline_callback_guard_refused")
        return ShadowBindingResult("simulated_guard_match", "last_probe_is_not_atomic_crash_fence", True)

    def note_read_generation_changed(self) -> None:
        """Manual simulation of read-only peer turnover; never auto-rebind."""
        self._quarantine()

    def disconnect(self) -> None:
        """One-way revocation, no transport retries on ambiguity."""
        self._quarantine()

    def close(self) -> None:
        self._quarantine()
        self._coordinator.close()
        self._state = "closed"
