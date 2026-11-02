# ============================================================================
# ROBLOXAI | STEP 18.5I1 OFFLINE SESSION EPOCH / CALLBACK BOUNDARY MODEL
# File: server/app/services/scoped_session_boundary_model.py
# Version: 0.1.0
# Purpose: Reproduce fail-closed boundary requirements in an INERT Python model.
# Security: No Studio/HTTP/filesystem/JOURNAL integration; no authorization.
#           A local guard match is NEVER a production or lab write grant.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
import re
from uuid import UUID


class BoundaryModelError(ValueError):
    """Malformed reviewer input; this model has no mutation capability."""


_HASH = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
TARGETS = frozenset({
    ("ServerStorage", "RobloxAI_Scoped_Test_A"),
    ("ServerStorage", "RobloxAI_Scoped_Test_B"),
})
LEASE_MS = 2_000  # Existing H2.2 best-effort lease; NOT a crash fence.


def _ms(value: object, *, label: str) -> int:
    if type(value) is not int or not 0 <= value <= 2**63 - 1:
        raise BoundaryModelError("invalid_" + label)
    return value


@dataclass(frozen=True)
class LocalBoundaryTicket:
    """Reviewer-supplied hypothetical state; NOT an authenticated credential.

    Epoch is an offline counter representing Python's requested session
    generation. No current plugin cryptographically binds to this counter.
    """
    transaction_id: str
    target: tuple[str, str]
    expected_sha256: str
    proposed_sha256: str
    epoch: int
    received_ms: int
    deadline_ms: int

    def __post_init__(self) -> None:
        try:
            parsed = UUID(self.transaction_id)
        except (ValueError, AttributeError, TypeError) as exc:
            raise BoundaryModelError("invalid_transaction_id") from exc
        if (type(self.transaction_id) is not str or str(parsed) != self.transaction_id
                or parsed.version != 4):
            raise BoundaryModelError("transaction_uuid4_required")
        if type(self.target) is not tuple or self.target not in TARGETS:
            raise BoundaryModelError("disposable_scoped_target_only")
        if (type(self.expected_sha256) is not str or _HASH.fullmatch(self.expected_sha256) is None
                or type(self.proposed_sha256) is not str or _HASH.fullmatch(self.proposed_sha256) is None
                or self.proposed_sha256 == self.expected_sha256):
            raise BoundaryModelError("distinct_lowercase_sha256_required")
        if type(self.epoch) is not int or not 1 <= self.epoch < 2**63:
            raise BoundaryModelError("invalid_epoch")
        start = _ms(self.received_ms, label="receipt_time")
        end = _ms(self.deadline_ms, label="deadline")
        if end - start != 150_000:
            raise BoundaryModelError("immutable_150_second_deadline_required")


@dataclass(frozen=True)
class BoundaryDecision:
    status: str  # simulated_guard_match | blocked
    reason: str
    local_checks_matched: bool
    # All of these MUST remain false regardless of test success:
    independently_attested: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False


class ScopedSessionBoundaryModel:
    """Single-command reviewer-only state machine for race/interruption tests.

    This object cannot pair with a plugin or issue a write. On a simulated
    approval, the pending command is consumed once. Each potential editor
    callback independently rechecks the snapshot. Disconnection revokes the
    epoch and all further callbacks are blocked, including after reconnect.
    Even a successful check is a *local observation*, not a promise that an
    actual edit is atomic with the remote worker's liveness.
    """

    def __init__(self, ticket: LocalBoundaryTicket) -> None:
        if type(ticket) is not LocalBoundaryTicket:
            raise BoundaryModelError("exact_local_boundary_ticket_required")
        self._ticket = ticket
        self._epoch = ticket.epoch
        self._phase = "pending"
        self._attempts = 0

    @property
    def phase(self) -> str:
        return self._phase

    @property
    def callback_attempts(self) -> int:
        return self._attempts

    def disconnect(self) -> None:
        # Never resurrect any approval after loss of the old session.
        self._phase = "revoked"
        self._epoch += 1

    def reconnect(self) -> None:
        # A new session is a different epoch; the old ticket stays revoked.
        self.disconnect()

    def _check(self, *, now_ms: int, presented_epoch: int,
               target: tuple[str, str], source_sha256: str,
               last_successful_probe_ms: int) -> str | None:
        now = _ms(now_ms, label="now")
        probe = _ms(last_successful_probe_ms, label="probe_time")
        if type(presented_epoch) is not int or presented_epoch != self._epoch or self._epoch != self._ticket.epoch:
            return "session_epoch_changed"
        if now < self._ticket.received_ms or now >= self._ticket.deadline_ms:
            return "original_pending_deadline_expired_or_clock_reversed"
        if probe < self._ticket.received_ms or probe > now or now - probe > LEASE_MS:
            return "missing_future_or_expired_liveness_probe"
        if type(target) is not tuple or target != self._ticket.target:
            return "target_changed"
        if type(source_sha256) is not str or source_sha256 != self._ticket.expected_sha256:
            return "source_conflict"
        return None

    def approve(self, *, now_ms: int, presented_epoch: int,
                target: tuple[str, str], source_sha256: str,
                last_successful_probe_ms: int) -> BoundaryDecision:
        if self._phase != "pending":
            return BoundaryDecision("blocked", "pending_already_consumed_or_revoked", False)
        # Invalid/uncertain conditions conservatively revoke the pending ticket.
        try:
            reason = self._check(now_ms=now_ms, presented_epoch=presented_epoch,
                                 target=target, source_sha256=source_sha256,
                                 last_successful_probe_ms=last_successful_probe_ms)
        except BoundaryModelError:
            reason = "invalid_boundary_input"
        if reason:
            self._phase = "revoked"
            return BoundaryDecision("blocked", reason, False)
        self._phase = "approval_consumed"
        return BoundaryDecision("simulated_guard_match", "pre_callback_local_checks_only", True)

    def callback(self, *, now_ms: int, presented_epoch: int,
                 target: tuple[str, str], source_sha256: str,
                 last_successful_probe_ms: int) -> BoundaryDecision:
        if self._phase != "approval_consumed":
            return BoundaryDecision("blocked", "no_consumed_live_approval", False)
        self._attempts += 1
        try:
            reason = self._check(now_ms=now_ms, presented_epoch=presented_epoch,
                                 target=target, source_sha256=source_sha256,
                                 last_successful_probe_ms=last_successful_probe_ms)
        except BoundaryModelError:
            reason = "invalid_boundary_input"
        if reason:
            self._phase = "revoked"
            return BoundaryDecision("blocked", reason, False)
        # A *second callback* may be evaluated; this is not a second command.
        # There is deliberately NO commit, write, retry or success report.
        return BoundaryDecision("simulated_guard_match", "callback_local_checks_only_not_atomic", True)
