# ============================================================================
# ROBLOXAI | SCOPED CAS TRANSPORT LAB (STEP 18.5C / PHASE 1)
# File: server/app/tools/scoped_cas_transport.py
# Version: 0.1.0
# Purpose: One-shot authenticated localhost delivery of a reviewed exact-source
#          CAS proposal to a SEPARATE disposable Studio test plugin.
# Security: Local human only, two explicit confirmations, no HTTP queue endpoint,
#          NO general model/tool writer, production authorization or rollback.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import hmac
import re
from typing import Any
from uuid import UUID, uuid4

from app.tools.studio_sandbox_cas_transport import (
    SandboxCASCoordinator, LocalSandboxCASTransport, SandboxTransportError,
    SandboxStatus, _Transaction, QUEUE_TTL_SECONDS, DELIVERED_TTL_SECONDS,
    HEX64,
)

SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"
PORT = 8767
PROJECT = "DISPOSABLE_SCOPED_LAB_ONLY"
MAX_SOURCE_BYTES = 4096
SOURCE_HEADER = "-- ROBLOXAI SCOPED LAB TEST ONLY\n"
ALLOWED_TARGETS = (
    ("ServerStorage", "RobloxAI_Scoped_Test_A"),
    ("ServerStorage", "RobloxAI_Scoped_Test_B"),
)
ALLOWED_TARGET_STRINGS = frozenset("/".join(t) for t in ALLOWED_TARGETS)


class ScopedCASLabError(SandboxTransportError):
    """An invalid, unauthenticated, ambiguous or uncertain lab request."""


def _check_source(value: str) -> tuple[str, int]:
    if type(value) is not str or not value.startswith(SOURCE_HEADER):
        raise ScopedCASLabError("source_requires_exact_test_header")
    try:
        raw = value.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ScopedCASLabError("source_not_valid_utf8") from exc
    if not 1 <= len(raw) <= MAX_SOURCE_BYTES or b"\x00" in raw:
        raise ScopedCASLabError("source_outside_test_byte_limit")
    return sha256(raw).hexdigest(), len(raw)


@dataclass(frozen=True)
class ScopedCASIntent:
    """Frozen, in-memory demonstration intent, NOT trusted policy evidence.

    The production controller must obtain the exact two source bodies from a
    currently authorized Step17 preview, not from any network client or model.
    This phase 1 lab intentionally has no model-accessible entry point.
    """
    project: str
    target: tuple[str, ...]
    expected_source: str
    proposed_source: str
    expected_sha256: str
    proposed_sha256: str

    @classmethod
    def for_disposable_test(cls, target: tuple[str, ...], expected_source: str,
                            proposed_source: str) -> "ScopedCASIntent":
        if type(target) is not tuple or target not in ALLOWED_TARGETS:
            raise ScopedCASLabError("target_not_in_disposable_allowlist")
        old_hash, _ = _check_source(expected_source)
        new_hash, _ = _check_source(proposed_source)
        if old_hash == new_hash:
            raise ScopedCASLabError("no_source_change")
        return cls(PROJECT, target, expected_source, proposed_source, old_hash, new_hash)

    def validate(self) -> None:
        if type(self) is not ScopedCASIntent or self.project != PROJECT:
            raise ScopedCASLabError("wrong_disposable_project")
        if type(self.target) is not tuple or self.target not in ALLOWED_TARGETS:
            raise ScopedCASLabError("target_not_in_disposable_allowlist")
        if (_check_source(self.expected_source)[0] != self.expected_sha256
                or _check_source(self.proposed_source)[0] != self.proposed_sha256
                or self.expected_sha256 == self.proposed_sha256):
            raise ScopedCASLabError("source_fingerprint_mismatch")

    @property
    def can_execute_general_studio_writes(self) -> bool:
        return False

    @property
    def studio_confirmation(self) -> str:
        return "WRITE " + self.proposed_sha256[:12].upper()

    @property
    def console_confirmation(self) -> str:
        return "QUEUE " + self.proposed_sha256[:12].upper()


@dataclass
class _ScopedTransaction(_Transaction):
    intent: ScopedCASIntent | None = None


class ScopedCASCoordinator(SandboxCASCoordinator):
    """One fixed local human-reviewed intent per ephemeral server lifetime.

    Inherits the Step18.2 verified pairing and strict sequence checks. Only
    queue_reviewed_from_local_cli can create a command. HTTP has /pair, /poll,
    /result, no /write, /queue, /execute or /cancel route. Unlike production,
    this class does not grant trusted plan/action permission on its own.
    """

    def pair(self, token: str, protocol: str) -> dict[str, str]:
        if type(protocol) is not str or protocol != SCOPED_PROTOCOL:
            raise ScopedCASLabError("unsupported_protocol")
        # Parent handles ephemeral secret and one-session pairing.
        from app.tools.studio_sandbox_cas_transport import PROTOCOL
        result = super().pair(token, PROTOCOL)
        return {"type": "paired", "protocol": SCOPED_PROTOCOL, "session": result["session"]}

    def queue_reviewed_from_local_cli(self, intent: ScopedCASIntent,
                                      console_confirmation: str) -> str:
        if type(intent) is not ScopedCASIntent:
            raise ScopedCASLabError("real_scoped_intent_required")
        intent.validate()
        with self._lock:
            if self._closed or self._session is None:
                raise ScopedCASLabError("not_paired")
            if self._ever_queued:
                raise ScopedCASLabError("one_transaction_per_process")
            if type(console_confirmation) is not str or console_confirmation != intent.console_confirmation:
                raise ScopedCASLabError("exact_local_human_confirmation_required")
            t = _ScopedTransaction(str(uuid4()), "scoped_cas", intent.expected_sha256,
                                   intent.proposed_sha256, "queued", self._clock(), intent=intent)
            self._transaction = t
            self._ever_queued = True
            return t.request_id

    def poll(self, session: str, seq: Any) -> dict[str, Any]:
        with self._lock:
            self._authenticate(session, seq)
            self._expire()
            t = self._transaction
            if t is None or t.state != "queued":
                return {"type": "idle"}
            if type(t) is not _ScopedTransaction or type(t.intent) is not ScopedCASIntent:
                raise ScopedCASLabError("transaction_intent_unavailable")
            t.state = "delivered"
            t.delivered_at = self._clock()
            intent = t.intent
            return {
                "type": "command", "protocol": SCOPED_PROTOCOL,
                "request_id": t.request_id, "operation": "scoped_cas",
                "target": "/".join(intent.target), "script_class": "ModuleScript",
                "expected_source": intent.expected_source,
                "proposed_source": intent.proposed_source,
                "expected_sha256": t.expected_sha256,
                "proposed_sha256": t.proposed_sha256,
                "studio_confirmation": intent.studio_confirmation,
                "confirmation_required_in_studio": True,
                "expires_after_delivery_seconds": int(DELIVERED_TTL_SECONDS),
            }

    def report(self, session: str, seq: Any, *, request_id: Any, outcome: Any,
               code: Any, observed_sha256: Any) -> dict[str, str]:
        with self._lock:
            self._authenticate(session, seq)
            self._expire()
            t = self._transaction
            if t is None or t.state != "delivered":
                raise ScopedCASLabError("no_outstanding_delivered_command")
            if type(request_id) is not str or not hmac.compare_digest(t.request_id, request_id):
                raise ScopedCASLabError("request_mismatch")
            if type(outcome) is not str or outcome not in {"succeeded", "blocked", "conflict", "failed", "unknown"}:
                raise ScopedCASLabError("invalid_outcome")
            if type(code) is not str or code not in {
                "written", "conflict", "rejected", "user_denied", "timeout", "read_error", "update_error", "uncertain"
            }:
                raise ScopedCASLabError("invalid_error_code")
            if observed_sha256 == "":
                observed_sha256 = None
            if observed_sha256 is not None and (type(observed_sha256) is not str or not HEX64.fullmatch(observed_sha256)):
                raise ScopedCASLabError("invalid_digest")
            if outcome == "succeeded" and (code != "written" or observed_sha256 != t.proposed_sha256):
                t.state = "unknown"
                t.outcome = "unknown"
                t.error_code = "inconsistent_success_report"
            else:
                t.state = "unknown" if outcome == "unknown" else "finished"
                t.outcome = outcome
                t.error_code = code
            t.observed_sha256 = observed_sha256
            # The client must independently re-read source using the separate
            # read-only Bridge before concluding success. This is plugin-reported.
            return {"type": "acknowledged", "result": t.state}


class LocalScopedCASTransport(LocalSandboxCASTransport):
    """Dedicated third localhost port; never aliases normal read or CAS lab."""

    def __init__(self, *, port: int = PORT, coordinator: ScopedCASCoordinator | None = None) -> None:
        if coordinator is not None and type(coordinator) is not ScopedCASCoordinator:
            raise TypeError("real_scoped_coordinator_required")
        super().__init__(coordinator=coordinator or ScopedCASCoordinator(), port=port)
