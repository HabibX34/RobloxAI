# ============================================================================
# ROBLOXAI | STEP 18.5I2 OFFLINE EPOCH-BOUND ENVELOPE MODEL
# File: server/app/services/scoped_epoch_envelope_model.py
# Version: 0.1.0
# Purpose: Fail-closed, deterministic model of session/command binding.
# Security: NO Studio, HTTP, filesystem, journal, source writes or credentials.
#           A matching model check is NEVER a Studio mutation authorization.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
import re
from uuid import UUID


class EpochEnvelopeError(ValueError):
    """Malformed offline contract input; never means any live session is safe."""


HEX64 = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
TARGETS = frozenset({
    ("ServerStorage", "RobloxAI_Scoped_Test_A"),
    ("ServerStorage", "RobloxAI_Scoped_Test_B"),
})
MAX_MS = 2**63 - 1
LEASE_MS = 2_000
PENDING_MS = 150_000


def _millis(value: object) -> int:
    if type(value) is not int or not 0 <= value <= MAX_MS:
        raise EpochEnvelopeError("invalid_monotonic_milliseconds")
    return value


def _uuid4(value: object, name: str) -> str:
    if type(value) is not str:
        raise EpochEnvelopeError("invalid_" + name)
    try:
        parsed = UUID(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise EpochEnvelopeError("invalid_" + name) from exc
    if parsed.version != 4 or str(parsed) != value:
        raise EpochEnvelopeError("uuid4_required_" + name)
    return value


def _generation(value: object) -> int:
    if type(value) is not int or not 1 <= value < 2**63:
        raise EpochEnvelopeError("invalid_generation")
    return value


@dataclass(frozen=True)
class EpochBoundEnvelope:
    """Synthetic metadata, not a session credential or independently attested ID.

    Epochs are deliberately separate for read-only and scoped transports.
    The current live RobloxAI protocols DO NOT exchange this envelope.
    """
    transaction_id: str
    request_id: str
    target: tuple[str, str]
    expected_sha256: str
    proposed_sha256: str
    read_epoch: int
    scoped_epoch: int
    delivered_ms: int
    deadline_ms: int

    def __post_init__(self) -> None:
        _uuid4(self.transaction_id, "transaction_id")
        _uuid4(self.request_id, "request_id")
        if self.transaction_id == self.request_id:
            raise EpochEnvelopeError("journal_and_transport_ids_must_differ")
        if type(self.target) is not tuple or self.target not in TARGETS:
            raise EpochEnvelopeError("only_two_disposable_targets")
        if (type(self.expected_sha256) is not str or type(self.proposed_sha256) is not str
                or not HEX64.fullmatch(self.expected_sha256)
                or not HEX64.fullmatch(self.proposed_sha256)
                or self.expected_sha256 == self.proposed_sha256):
            raise EpochEnvelopeError("distinct_canonical_sha256_required")
        _generation(self.read_epoch)
        _generation(self.scoped_epoch)
        start, end = _millis(self.delivered_ms), _millis(self.deadline_ms)
        if end - start != PENDING_MS:
            raise EpochEnvelopeError("immutable_pending_deadline_required")


@dataclass(frozen=True)
class EnvelopeDecision:
    status: str  # observed_guard_match | blocked; no other success state.
    reason: str
    local_checks_matched: bool = False
    independent_studio_attestation: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False


class ScopedEpochEnvelopeModel:
    """One-shot offline delivery -> probe -> consumption -> callback model.

    The two epoch values are synthetic, not actual bearer session IDs.
    Never requeue. After delivery, any interruption is uncertain, even if
    local checks returned a match. Repeated editor callbacks must recheck.
    """

    def __init__(self, envelope: EpochBoundEnvelope) -> None:
        if type(envelope) is not EpochBoundEnvelope:
            raise EpochEnvelopeError("exact_envelope_type_required")
        self._envelope = envelope
        self._phase = "delivered"
        self._last_seq = 0
        self._last_probe_ms: int | None = None
        self._attempts = 0

    @property
    def phase(self) -> str:
        return self._phase

    @property
    def probe_sequence(self) -> int:
        return self._last_seq

    @property
    def callback_attempts(self) -> int:
        return self._attempts

    def _revoke(self) -> None:
        # Queue/delivery was already attempted; do not infer non-delivery.
        self._phase = "unknown"
        self._last_probe_ms = None

    def disconnect(self) -> None:
        self._revoke()

    def replace_session(self) -> None:
        self._revoke()

    def _base_check(self, *, now_ms: int, read_epoch: int, scoped_epoch: int,
                    transaction_id: str, request_id: str) -> str | None:
        now = _millis(now_ms)
        e = self._envelope
        if (_generation(read_epoch) != e.read_epoch
                or _generation(scoped_epoch) != e.scoped_epoch):
            return "session_generation_mismatch"
        if transaction_id != e.transaction_id or request_id != e.request_id:
            return "transaction_or_request_mismatch"
        if now < e.delivered_ms or now >= e.deadline_ms:
            return "pending_deadline_expired_or_clock_reversed"
        return None

    def probe(self, *, now_ms: int, read_epoch: int, scoped_epoch: int,
              transaction_id: str, request_id: str, sequence: int,
              authenticated_idle: bool) -> EnvelopeDecision:
        if self._phase != "delivered":
            return EnvelopeDecision("blocked", "not_an_active_pending_command")
        try:
            reason = self._base_check(now_ms=now_ms, read_epoch=read_epoch,
                                      scoped_epoch=scoped_epoch,
                                      transaction_id=transaction_id, request_id=request_id)
        except EpochEnvelopeError:
            reason = "malformed_epoch_or_clock"
        if reason is None and (type(sequence) is not int or sequence != self._last_seq + 1
                               or sequence > 1_000_000):
            reason = "invalid_sequence"
        if reason is None and authenticated_idle is not True:
            reason = "fresh_authenticated_idle_probe_missing"
        if reason is None and self._last_probe_ms is not None and now_ms < self._last_probe_ms:
            reason = "probe_clock_reversed"
        if reason is not None:
            self._revoke()
            return EnvelopeDecision("blocked", reason)
        self._last_seq = sequence
        self._last_probe_ms = now_ms
        return EnvelopeDecision("observed_guard_match", "synthetic_probe_not_identity_attestation", True)

    def _callback_check(self, *, now_ms: int, read_epoch: int, scoped_epoch: int,
                        transaction_id: str, request_id: str,
                        target: tuple[str, str], current_sha256: str) -> str | None:
        reason = self._base_check(now_ms=now_ms, read_epoch=read_epoch,
                                  scoped_epoch=scoped_epoch,
                                  transaction_id=transaction_id, request_id=request_id)
        if reason is not None:
            return reason
        if self._last_probe_ms is None:
            return "fresh_probe_required"
        if now_ms < self._last_probe_ms or now_ms - self._last_probe_ms > LEASE_MS:
            return "fresh_probe_expired_or_future"
        if type(target) is not tuple or target != self._envelope.target:
            return "target_mismatch"
        if type(current_sha256) is not str or current_sha256 != self._envelope.expected_sha256:
            return "exact_baseline_source_conflict"
        return None

    def consume_approval(self, **check: object) -> EnvelopeDecision:
        if self._phase != "delivered":
            return EnvelopeDecision("blocked", "approval_already_consumed_or_revoked")
        return self._check_and_transition(check, approve=True)

    def callback(self, **check: object) -> EnvelopeDecision:
        if self._phase != "approval_consumed":
            return EnvelopeDecision("blocked", "no_consumed_approval_or_uncertain")
        self._attempts += 1
        return self._check_and_transition(check, approve=False)

    def _check_and_transition(self, check: dict[str, object], *, approve: bool) -> EnvelopeDecision:
        try:
            reason = self._callback_check(**check)
        except (EpochEnvelopeError, TypeError):
            reason = "malformed_callback_boundary"
        if reason is not None:
            self._revoke()
            return EnvelopeDecision("blocked", reason)
        if approve:
            self._phase = "approval_consumed"
        # No transition to verified, committed, or safe-to-retry is possible.
        return EnvelopeDecision("observed_guard_match",
                                "local_callback_guards_only_crash_race_unresolved", True)
