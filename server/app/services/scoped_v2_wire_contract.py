# ============================================================================
# ROBLOXAI | STEP 18.5I3A VERSIONED SCOPED CAS WIRE DESIGN (OFFLINE ONLY)
# File: server/app/services/scoped_v2_wire_contract.py
# Version: 0.1.0
# Purpose: Strictly parse a proposed v2 command frame and evaluate a simulated
#          delivery, pending lease, human review, and repeated callback flow.
# Security: NO listening HTTP server, Studio, credential management, queues,
#           OS locks, journaling, writes, retries, rollback or authorization.
#           This is NOT the deployed v1 protocol and cannot attest Studio.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
from typing import Any

from app.services.scoped_epoch_envelope_model import (
    EpochBoundEnvelope, EpochEnvelopeError, EnvelopeDecision,
    ScopedEpochEnvelopeModel,
)

PROTOCOL = "robloxai-scoped-cas-lab-v2-design-only"
FRAME_TYPE = "review_command"
OPERATION = "scoped_cas"
TARGETS = frozenset((
    "ServerStorage/RobloxAI_Scoped_Test_A",
    "ServerStorage/RobloxAI_Scoped_Test_B",
))
SOURCE_HEADER = "-- ROBLOXAI SCOPED LAB TEST ONLY\n"
MAX_SOURCE_BYTES = 4096
MAX_FRAME_BYTES = 12_288
PENDING_MS = 150_000
PENDING_SECONDS = 150
FIELDS = frozenset({
    "type", "protocol", "operation", "transaction_id", "request_id",
    "read_epoch", "scoped_epoch", "target", "script_class",
    "expected_source", "proposed_source", "expected_sha256", "proposed_sha256",
    "expires_after_delivery_seconds", "confirmation_required_in_studio",
    "studio_confirmation",
})


class V2WireDesignError(ValueError):
    """Sanitized offline design error; never includes source or credentials."""


def _pairs(rows: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in rows:
        if key in result:
            raise V2WireDesignError("duplicate_json_key")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise V2WireDesignError("invalid_json_constant")


def _source_hash(source: object) -> str:
    if type(source) is not str or not source.startswith(SOURCE_HEADER):
        raise V2WireDesignError("disposable_lua_header_required")
    try:
        raw = source.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise V2WireDesignError("invalid_source_utf8") from error
    if not 1 <= len(raw) <= MAX_SOURCE_BYTES or b"\x00" in raw:
        raise V2WireDesignError("source_size_or_null_rejected")
    return sha256(raw).hexdigest()


@dataclass(frozen=True, repr=False)
class DraftReviewCommand:
    # Source exists only in memory, and no result or error embeds the body.
    transaction_id: str
    request_id: str
    read_epoch: int
    scoped_epoch: int
    target: tuple[str, str]
    expected_source: str = field(repr=False)
    proposed_source: str = field(repr=False)
    expected_sha256: str
    proposed_sha256: str
    studio_confirmation: str = field(repr=False)

    def __repr__(self) -> str:
        return "DraftReviewCommand(<source and identifiers redacted>)"


def decode_draft_command(raw: bytes) -> DraftReviewCommand:
    """Parse a hypothetical v2 frame; does not authenticate its sender.

    No file/network operations. Explicit known fields prevent accidental
    fallback to the existing legacy v1 command format or privilege widening.
    """
    if type(raw) is not bytes or not 2 <= len(raw) <= MAX_FRAME_BYTES:
        raise V2WireDesignError("invalid_frame_size")
    try:
        obj = json.loads(raw.decode("utf-8", errors="strict"),
                         object_pairs_hook=_pairs, parse_constant=_reject_constant)
    except V2WireDesignError:
        raise
    except (UnicodeError, ValueError) as error:
        raise V2WireDesignError("invalid_json") from error
    if type(obj) is not dict or set(obj) != FIELDS:
        raise V2WireDesignError("unexpected_frame_shape")
    if (obj["protocol"] != PROTOCOL or obj["type"] != FRAME_TYPE
            or obj["operation"] != OPERATION or obj["script_class"] != "ModuleScript"):
        raise V2WireDesignError("invalid_protocol_operation_or_class")
    if (type(obj["target"]) is not str or obj["target"] not in TARGETS):
        raise V2WireDesignError("target_not_disposable_allowlisted")
    if (type(obj["expires_after_delivery_seconds"]) is not int
            or obj["expires_after_delivery_seconds"] != PENDING_SECONDS
            or obj["confirmation_required_in_studio"] is not True):
        raise V2WireDesignError("human_approval_and_local_deadline_required")
    before = _source_hash(obj["expected_source"])
    after = _source_hash(obj["proposed_source"])
    if (before == after or obj["expected_sha256"] != before
            or obj["proposed_sha256"] != after):
        raise V2WireDesignError("source_hash_mismatch_or_no_change")
    confirmation = "WRITE " + after[:12].upper()
    if type(obj["studio_confirmation"]) is not str or obj["studio_confirmation"] != confirmation:
        raise V2WireDesignError("invalid_studio_confirmation")
    # Reuse I2's strict UUID4/epoch validator. Only the source parser is new.
    try:
        envelope = EpochBoundEnvelope(
            obj["transaction_id"], obj["request_id"],
            tuple(obj["target"].split("/")), before, after,
            obj["read_epoch"], obj["scoped_epoch"], 0, PENDING_MS,
        )
    except EpochEnvelopeError as error:
        raise V2WireDesignError("invalid_envelope_identity_or_generation") from error
    return DraftReviewCommand(
        envelope.transaction_id, envelope.request_id,
        envelope.read_epoch, envelope.scoped_epoch, envelope.target,
        obj["expected_source"], obj["proposed_source"], before, after,
        confirmation,
    )


@dataclass(frozen=True)
class OfflineV2Decision:
    status: str
    reason: str
    local_checks_matched: bool = False
    # A parsed wire format or positive local check NEVER grants authority.
    independently_attested: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False


def _decision(x: EnvelopeDecision) -> OfflineV2Decision:
    return OfflineV2Decision(x.status, x.reason, x.local_checks_matched)


class OfflineV2ReviewHarness:
    """One-time offline command receipt and hypothetical callback checks.

    `authenticated_idle` is supplied by a test, not proven by this model.
    A real live v2 transport would need a separate reviewed implementation.
    `now_ms` MUST be the hypothetical plugin's monotonic clock, not the
    Python server clock; the local 150s deadline is bound at receipt.
    """

    def __init__(self, *, expected_read_epoch: int, expected_scoped_epoch: int):
        # Validate epochs without creating a live pairing credential.
        if (type(expected_read_epoch) is not int or not 1 <= expected_read_epoch < 2**63
                or type(expected_scoped_epoch) is not int or not 1 <= expected_scoped_epoch < 2**63):
            raise V2WireDesignError("invalid_expected_session_generation")
        self._read_epoch = expected_read_epoch
        self._scoped_epoch = expected_scoped_epoch
        self._cmd: DraftReviewCommand | None = None
        self._model: ScopedEpochEnvelopeModel | None = None
        self._spent = False

    @property
    def phase(self) -> str:
        if self._model is None:
            return "unknown" if self._spent else "new"
        return self._model.phase

    def receive(self, raw: bytes, *, now_ms: int) -> OfflineV2Decision:
        if self._spent:
            if self._model is not None:
                self._model.disconnect()
            return OfflineV2Decision("blocked", "single_delivery_attempt_only")
        # An invalid first packet is consumed; never silently retry or parse
        # another version as a fallback.
        self._spent = True
        try:
            cmd = decode_draft_command(raw)
            if cmd.read_epoch != self._read_epoch or cmd.scoped_epoch != self._scoped_epoch:
                raise V2WireDesignError("session_generation_replaced_or_mismatched")
            if type(now_ms) is not int or not 0 <= now_ms <= 2**63 - 1 - PENDING_MS:
                raise V2WireDesignError("invalid_local_receipt_time")
            envelope = EpochBoundEnvelope(
                cmd.transaction_id, cmd.request_id, cmd.target,
                cmd.expected_sha256, cmd.proposed_sha256, cmd.read_epoch,
                cmd.scoped_epoch, now_ms, now_ms + PENDING_MS,
            )
        except (V2WireDesignError, EpochEnvelopeError) as error:
            return OfflineV2Decision("blocked", str(error))
        self._cmd = cmd
        self._model = ScopedEpochEnvelopeModel(envelope)
        return OfflineV2Decision("observed_delivery", "hypothetical_v2_frame_only", True)

    def probe(self, *, now_ms: int, sequence: int,
              authenticated_idle: bool, read_epoch: int, scoped_epoch: int) -> OfflineV2Decision:
        if self._model is None or self._cmd is None:
            return OfflineV2Decision("blocked", "no_pending_received_command")
        return _decision(self._model.probe(
            now_ms=now_ms, sequence=sequence,
            authenticated_idle=authenticated_idle, read_epoch=read_epoch,
            scoped_epoch=scoped_epoch, transaction_id=self._cmd.transaction_id,
            request_id=self._cmd.request_id,
        ))

    def _check(self, *, now_ms: int, read_epoch: int, scoped_epoch: int,
               request_id: str, transaction_id: str,
               target: str, current_source: str) -> dict[str, object] | None:
        if self._cmd is None or self._model is None:
            return None
        if (type(current_source) is not str or current_source != self._cmd.expected_source
                or type(target) is not str or target not in TARGETS):
            self._model.disconnect()
            return None
        digest = _source_hash(current_source)
        return dict(
            now_ms=now_ms, read_epoch=read_epoch, scoped_epoch=scoped_epoch,
            request_id=request_id, transaction_id=transaction_id,
            target=tuple(target.split("/")), current_sha256=digest,
        )

    def approve(self, *, typed_confirmation: str, now_ms: int, read_epoch: int,
                scoped_epoch: int, request_id: str, transaction_id: str,
                target: str, current_source: str) -> OfflineV2Decision:
        if self._model is None or self._cmd is None or self._model.phase != "delivered":
            return OfflineV2Decision("blocked", "no_live_unconsumed_approval")
        if type(typed_confirmation) is not str or typed_confirmation != self._cmd.studio_confirmation:
            self._model.disconnect()
            return OfflineV2Decision("blocked", "incorrect_human_confirmation")
        check = self._check(now_ms=now_ms, read_epoch=read_epoch,
                            scoped_epoch=scoped_epoch, request_id=request_id,
                            transaction_id=transaction_id, target=target,
                            current_source=current_source)
        if check is None:
            return OfflineV2Decision("blocked", "source_or_target_mismatch")
        return _decision(self._model.consume_approval(**check))

    def callback(self, *, now_ms: int, read_epoch: int, scoped_epoch: int,
                 request_id: str, transaction_id: str, target: str,
                 current_source: str) -> OfflineV2Decision:
        if self._model is None or self._cmd is None or self._model.phase != "approval_consumed":
            return OfflineV2Decision("blocked", "no_consumed_live_approval")
        check = self._check(now_ms=now_ms, read_epoch=read_epoch,
                            scoped_epoch=scoped_epoch, request_id=request_id,
                            transaction_id=transaction_id, target=target,
                            current_source=current_source)
        if check is None:
            return OfflineV2Decision("blocked", "source_or_target_mismatch")
        return _decision(self._model.callback(**check))

    def disconnect(self) -> None:
        if self._model is not None:
            self._model.disconnect()
        self._spent = True

    def replace_session(self) -> None:
        self.disconnect()
