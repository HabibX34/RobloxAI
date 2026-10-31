# ============================================================================
# ROBLOXAI | STEP 18.5E2 FAIL-CLOSED TRANSACTION FAILURE MATRIX
# File: server/app/services/scoped_failure_matrix.py
# Version: 0.1.0
# Purpose: Classify simulated failures and immutable post-restart journal state.
# Security: INERT; never calls a transport, creates receipts, replays or writes.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from app.services.scoped_transaction_audit import ScopedTransactionAuditor, BoundaryAuditError


class FailurePoint(str, Enum):
    PREPARE_INTERRUPTED = "prepare_interrupted"
    BEFORE_QUEUE_INTENT = "before_queue_intent"
    AFTER_QUEUE_INTENT = "after_queue_intent"
    QUEUED_ACK_LOST = "queued_ack_lost"
    DELIVERED_RESULT_LOST = "delivered_result_lost"
    PLUGIN_FAILED = "plugin_failed"
    PLUGIN_SUCCESS_READBACK_LOST = "plugin_success_readback_lost"
    SOURCE_CONFLICT = "source_conflict"
    STUDIO_DISCONNECTED = "studio_disconnected"


_ALLOWED = {
    FailurePoint.PREPARE_INTERRUPTED: frozenset({"prepared", "unknown"}),
    FailurePoint.BEFORE_QUEUE_INTENT: frozenset({"prepared", "unknown"}),
    FailurePoint.AFTER_QUEUE_INTENT: frozenset({"queue_intent", "unknown"}),
    FailurePoint.QUEUED_ACK_LOST: frozenset({"queued", "unknown"}),
    FailurePoint.DELIVERED_RESULT_LOST: frozenset({"delivered", "unknown"}),
    FailurePoint.PLUGIN_FAILED: frozenset({"plugin_failed", "unknown"}),
    FailurePoint.PLUGIN_SUCCESS_READBACK_LOST: frozenset({"plugin_succeeded", "unknown"}),
    FailurePoint.SOURCE_CONFLICT: frozenset({"observed_other", "unknown"}),
    FailurePoint.STUDIO_DISCONNECTED: frozenset({"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "plugin_failed", "unknown"}),
}


@dataclass(frozen=True)
class FailureAssessment:
    transaction_id: str
    failure_point: str
    journal_state: str
    decision: str
    reason: str
    seconds_remaining: int
    requires_fresh_studio_read: bool
    independently_attested: bool = False
    permits_retry: bool = False
    permits_rollback: bool = False
    permits_mutation: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


def assess_injected_failure(*, auditor: ScopedTransactionAuditor,
                            transaction_id: str, failure_point: FailurePoint,
                            old_session_stopped: bool, now: datetime | None = None) -> FailureAssessment:
    """Pure offline classification; failure point MUST be a test harness input.

    The matrix does not inject into an actual Studio transaction or change
    the journal. An unknown result is NOT evidence the Studio write failed.
    """
    if type(auditor) is not ScopedTransactionAuditor or type(failure_point) is not FailurePoint:
        raise TypeError("concrete_auditor_and_explicit_failure_point_required")
    state = auditor.audit(transaction_id)
    if state.last_state not in _ALLOWED[failure_point]:
        raise BoundaryAuditError("failure_scenario_not_compatible_with_durable_journal")
    readiness = auditor.recovery_assessment(
        transaction_id, old_session_stopped=old_session_stopped, now=now)
    return FailureAssessment(
        transaction_id, failure_point.value, state.last_state,
        "blocked" if readiness.status in {"blocked", "quarantined"} else "inspection_only",
        readiness.reason, readiness.seconds_remaining,
        readiness.status == "read_only_assessment_only",
    )
