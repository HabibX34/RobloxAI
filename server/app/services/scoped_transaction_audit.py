# ============================================================================
# ROBLOXAI | STEP 18.5E1 SCOPED WRITE EVIDENCE AND RECOVERY AUDIT
# File: server/app/services/scoped_transaction_audit.py
# Version: 0.1.0
# Purpose: Cross-check existing source-free journal, private original backup,
#          and exact Step18.5C2 policy receipt before recovery decisions.
# Security: READ ONLY. No Studio connector, queue, mutation or auto rollback.
#          Caller holds cooperating OS target lock for stable disk snapshot.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import re
from uuid import UUID


class BoundaryAuditError(RuntimeError):
    """Corrupt/unreadable evidence must stop review, never allow a write."""


_PROJECT = "DISPOSABLE_SCOPED_LAB_ONLY"
_TARGETS = frozenset({"ServerStorage/RobloxAI_Scoped_Test_A", "ServerStorage/RobloxAI_Scoped_Test_B"})
_DIGEST = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)
_IN_FLIGHT = frozenset({"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "unknown", "plugin_failed"})
_SETTLED = frozenset({"verified", "observed_expected", "observed_desired"})
_DELIVERY_STATES = frozenset({"queue_intent", "queued", "delivered", "plugin_succeeded"})


def _id(value: str) -> None:
    try:
        if type(value) is not str or str(UUID(value)) != value:
            raise ValueError("noncanonical_uuid")
    except (TypeError, ValueError, AttributeError) as exc:
        raise BoundaryAuditError("invalid_transaction_uuid") from exc


def _digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


@dataclass(frozen=True)
class TransactionAudit:
    transaction_id: str
    target: str
    last_state: str
    evidence: str
    recovery: str
    rollback: str
    expected_sha256: str
    proposed_sha256: str
    has_matching_policy_receipt: bool
    has_matching_backup: bool
    independently_attested: bool = False
    production_writes_enabled: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


@dataclass(frozen=True)
class RecoveryAssessment:
    transaction_id: str
    status: str
    reason: str
    seconds_remaining: int
    permits_mutation: bool = False


@dataclass(frozen=True)
class RollbackAssessment:
    transaction_id: str
    status: str
    reason: str
    expected_current_sha256: str
    restore_sha256: str
    permits_mutation: bool = False


class ScopedTransactionAuditor:
    """No write path: injected existing journal/vault/policy read-only APIs.

    This checks integrity and metadata consistency; SHA256 is NOT a MAC.
    Existing Step18.5C1 historical transactions have no policy receipt, so
    their status is `missing_policy_evidence`, not automatically authorized.
    """

    def __init__(self, *, journal, backup, policy_receipts) -> None:
        if any(obj is None for obj in (journal, backup, policy_receipts)):
            raise BoundaryAuditError("all_three_durable_readers_required")
        for obj, fn in ((journal, "history"), (backup, "load"), (policy_receipts, "load")):
            if not callable(getattr(obj, fn, None)):
                raise BoundaryAuditError("concrete_read_only_evidence_readers_required")
        self.journal, self.backup, self.policy_receipts = journal, backup, policy_receipts

    def _rows(self, txid: str) -> list[dict]:
        _id(txid)
        try:
            rows = self.journal.history(txid)
        except Exception as exc:
            raise BoundaryAuditError("journal_missing_or_integrity_invalid") from exc
        if type(rows) is not list or not rows or any(type(r) is not dict for r in rows):
            raise BoundaryAuditError("journal_history_invalid")
        original, last = rows[0], rows[-1]
        if (original.get("txid") != txid or original.get("state") != "prepared"
                or original.get("target") not in _TARGETS
                or original.get("project") != _PROJECT
                or not _digest(original.get("expected")) or not _digest(original.get("proposed"))
                or original["expected"] == original["proposed"]):
            raise BoundaryAuditError("journal_origin_outside_exact_scoped_policy")
        for i, row in enumerate(rows):
            if (row.get("txid") != txid or type(row.get("seq")) is not int or row["seq"] != i
                    or row.get("target") != original["target"] or row.get("project") != original["project"]
                    or row.get("expected") != original["expected"] or row.get("proposed") != original["proposed"]
                    or row.get("backup_id") != original.get("backup_id")):
                raise BoundaryAuditError("journal_inconsistent_transaction_identity")
        if last["state"] == "verified":
            if not all(x in [r["state"] for r in rows] for x in
                       ("queue_intent", "queued", "delivered", "plugin_succeeded")):
                raise BoundaryAuditError("verified_without_required_delivery_chain")
        queue_ids = [r.get("request_id") for r in rows if r["state"] in {"queued", "delivered", "plugin_succeeded"}]
        if queue_ids and (any(type(x) is not str or len(x) != 36 for x in queue_ids)
                          or len(set(queue_ids)) != 1):
            raise BoundaryAuditError("transport_request_identity_mismatch")
        return rows

    def audit(self, txid: str) -> TransactionAudit:
        rows = self._rows(txid)
        first, last = rows[0], rows[-1]
        source_ok = False
        try:
            b = self.backup.load(first["backup_id"])
        except Exception as exc:
            raise BoundaryAuditError("backup_missing_or_integrity_invalid") from exc
        if (getattr(b, "backup_id", None) != first["backup_id"]
                or getattr(b, "target", None) != tuple(first["target"].split("/"))
                or getattr(b, "project_name", None) != _PROJECT
                or getattr(b, "script_class", None) != "ModuleScript"
                or getattr(b, "expected_sha256", None) != first["expected"]
                or getattr(b, "proposed_sha256", None) != first["proposed"]
                or type(getattr(b, "original_source", None)) is not str):
            raise BoundaryAuditError("backup_does_not_match_exact_journal_transaction")
        try:
            source_ok = sha256(b.original_source.encode("utf-8")).hexdigest() == first["expected"]
        except UnicodeError as exc:
            raise BoundaryAuditError("backup_non_utf8_source") from exc
        if not source_ok:
            raise BoundaryAuditError("backup_source_fingerprint_mismatch")
        try:
            r = self.policy_receipts.load(txid)
        except Exception as exc:
            if str(exc) in {"missing_or_linked_policy_receipt", "missing_policy_receipt"}:
                return TransactionAudit(txid, first["target"], last["state"],
                                        "missing_policy_evidence", "read_only_only", "blocked",
                                        first["expected"], first["proposed"], False, True)
            raise BoundaryAuditError("policy_receipt_missing_or_integrity_invalid") from exc
        if (getattr(r, "transaction_id", None) != txid or getattr(r, "backup_id", None) != first["backup_id"]
                or getattr(r, "project", None) != _PROJECT
                or getattr(r, "target", None) != tuple(first["target"].split("/"))
                or getattr(r, "script_class", None) != "ModuleScript"
                or getattr(r, "review_status", None) != "authorized"
                or getattr(r, "expected_sha256", None) != first["expected"]
                or getattr(r, "proposed_sha256", None) != first["proposed"]
                or not all(_digest(getattr(r, name, None)) for name in
                           ("plan_fingerprint", "action_fingerprint", "policy_fingerprint"))):
            raise BoundaryAuditError("policy_receipt_not_bound_to_exact_journal_and_backup")
        state = last["state"]
        recovery = ("reconciled_read_only" if state in _SETTLED else
                    "quarantined_source_conflict" if state == "observed_other" else
                    "pending_read_only_reconciliation")
        rollback = "candidate_assessment_only" if state == "verified" else "blocked"
        return TransactionAudit(txid, first["target"], state, "consistent_plugin_reported",
                                recovery, rollback, first["expected"], first["proposed"], True, True)

    def recovery_assessment(self, txid: str, *, old_session_stopped: bool,
                            now: datetime | None = None) -> RecoveryAssessment:
        audit = self.audit(txid)
        rows = self._rows(txid)
        if audit.last_state in _SETTLED:
            return RecoveryAssessment(txid, "settled", "no_reconciliation_needed", 0)
        if audit.last_state == "observed_other":
            return RecoveryAssessment(txid, "quarantined", "source_conflict_requires_manual_investigation", 0)
        if old_session_stopped is not True:
            return RecoveryAssessment(txid, "blocked", "explicit_old_session_shutdown_required", 0)
        moment = now if now is not None else datetime.now(timezone.utc)
        if not isinstance(moment, datetime) or moment.tzinfo is None or moment.utcoffset() is None:
            raise BoundaryAuditError("timezone_aware_recovery_clock_required")
        last_delivery = [r for r in rows if r["state"] in _DELIVERY_STATES]
        if last_delivery:
            try:
                latest = max(datetime.fromisoformat(r["time"]) for r in last_delivery)
            except (TypeError, ValueError) as exc:
                raise BoundaryAuditError("invalid_journal_timestamp") from exc
            if latest.tzinfo is None or latest.utcoffset() is None:
                raise BoundaryAuditError("timezone_aware_journal_timestamp_required")
            if moment < latest + timedelta(seconds=190):
                remaining = int((latest + timedelta(seconds=190) - moment).total_seconds()) + 1
                return RecoveryAssessment(txid, "blocked", "old_studio_confirmation_window_not_expired", remaining)
        return RecoveryAssessment(txid, "read_only_assessment_only", "fresh_authenticated_source_read_required", 0)

    def rollback_assessment(self, txid: str, *, observed_sha256: str,
                            human_confirmation: str) -> RollbackAssessment:
        audit = self.audit(txid)
        if not _digest(observed_sha256):
            raise BoundaryAuditError("invalid_observed_source_hash_claim")
        expected = "ASSESS " + audit.proposed_sha256[:12].upper()
        if type(human_confirmation) is not str or human_confirmation != expected:
            raise BoundaryAuditError("exact_manual_assessment_phrase_required")
        if audit.last_state != "verified" or not audit.has_matching_policy_receipt:
            return RollbackAssessment(txid, "blocked", "not_a_fully_verified_policy_transaction",
                                      audit.proposed_sha256, audit.expected_sha256)
        if observed_sha256 != audit.proposed_sha256:
            return RollbackAssessment(txid, "blocked", "source_has_diverged_or_reported_hash_conflict",
                                      audit.proposed_sha256, audit.expected_sha256)
        return RollbackAssessment(txid, "candidate_only", "hash_claim_requires_fresh_authenticated_studio_read_and_new_human_approval",
                                  audit.proposed_sha256, audit.expected_sha256)
