# ============================================================================
# ROBLOXAI | STEP 18.5F2 SUPERVISED LIVE INTERRUPTION GUARD
# File: server/app/services/live_interruption_guard.py
# Version: 0.1.0
# Purpose: Inspect ONE already-interrupted real scoped transaction under its
#          existing exact-target lock; optionally observe through E2 readback.
# Security: READ ONLY; no writer, retries, rollback or journal reconciliation.
#          Studio plugin receipts remain plugin-reported, never attested.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from threading import RLock
from uuid import UUID

from app.services.scoped_transaction_audit import ScopedTransactionAuditor
from app.services.write_target_lock import StudioTargetLock


class LiveInterruptionError(RuntimeError):
    """Fail-closed incident observation rejected; never clears a transaction."""


_INCIDENT_STATES = frozenset({
    'prepared', 'queue_intent', 'queued', 'delivered', 'plugin_succeeded',
    'plugin_failed', 'unknown',
})
_TARGETS = frozenset({
    ('ServerStorage', 'RobloxAI_Scoped_Test_A'),
    ('ServerStorage', 'RobloxAI_Scoped_Test_B'),
})
_PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'


@dataclass(frozen=True)
class LiveInterruptionAssessment:
    transaction_id: str
    target: tuple[str, ...]
    durable_state: str
    evidence: str
    status: str
    reason: str
    wait_seconds: int
    expected_sha256: str
    proposed_sha256: str
    evidence_fingerprint: str
    lock_held: bool
    reentry_quarantined: bool
    independently_attested: bool = False
    permits_mutation: bool = False
    production_writes_enabled: bool = False
    journal_modified: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


@dataclass(frozen=True)
class LiveInterruptionObservation:
    incident: LiveInterruptionAssessment
    observed_state: str
    observed_sha256: str
    request_id: str
    evidence_fingerprint: str
    independently_attested: bool = False
    permits_mutation: bool = False
    journal_modified: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


def _evidence_fingerprint(audit) -> str:
    """Source-free, informational fingerprint, NOT authentication."""
    payload = {
        'txid': audit.transaction_id,
        'target': audit.target,
        'state': audit.last_state,
        'evidence': audit.evidence,
        'expected': audit.expected_sha256,
        'proposed': audit.proposed_sha256,
        'policy': audit.has_matching_policy_receipt,
        'backup': audit.has_matching_backup,
    }
    return sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest()


class LiveInterruptionGuard:
    """Requires a *real, already-held* cooperating exact-target OS lock.

    The earlier write process MUST be stopped by a human before this object is
    created. We can check lock availability, but we cannot prove an external
    editor or plugin is stopped. Journal state and policy evidence are read
    again after the network request. This API never reconciles the journal.
    """

    def __init__(self, *, auditor: ScopedTransactionAuditor,
                 lock: StudioTargetLock, txid: str, target: tuple[str, ...]):
        if type(auditor) is not ScopedTransactionAuditor or type(lock) is not StudioTargetLock:
            raise TypeError('concrete_scoped_auditor_and_kernel_lock_required')
        if (type(txid) is not str or not txid or type(target) is not tuple
                or target not in _TARGETS or lock.project != _PROJECT or lock.target != target):
            raise LiveInterruptionError('exact_disposable_target_and_lock_required')
        self.auditor, self.lock, self.txid, self.target = auditor, lock, txid, target
        self._mutex = RLock()
        self._observed = False

    def _snapshot(self, *, old_session_stopped: bool):
        if old_session_stopped is not True:
            raise LiveInterruptionError('explicit_old_session_shutdown_required')
        if self.lock.held is not True:
            raise LiveInterruptionError('kernel_lock_not_held')
        audit = self.auditor.audit(self.txid)
        if tuple(audit.target.split('/')) != self.target:
            raise LiveInterruptionError('audited_target_does_not_match_held_lock')
        if audit.last_state not in _INCIDENT_STATES:
            raise LiveInterruptionError('not_an_unresolved_live_interruption')
        if audit.evidence != 'consistent_plugin_reported' or not audit.has_matching_policy_receipt:
            raise LiveInterruptionError('no_matching_trusted_policy_evidence')
        # We need to prove journal reentry is blocked even though the process
        # lock is reusable after the interrupted writer has stopped.
        # Do not treat any other unexpected journal exception as success.
        from app.services.scoped_cas_lab_journal import ScopedJournalError
        try:
            self.auditor.journal.assert_clear(audit.target)
        except ScopedJournalError as exc:
            if str(exc) != 'unresolved_prior_scoped_write':
                raise LiveInterruptionError('journal_quarantine_integrity_error') from exc
        else:
            raise LiveInterruptionError('dangerous_reentry_not_quarantined')
        return audit

    def assess(self, *, old_session_stopped: bool) -> LiveInterruptionAssessment:
        with self._mutex:
            audit = self._snapshot(old_session_stopped=old_session_stopped)
            readiness = self.auditor.recovery_assessment(self.txid, old_session_stopped=True)
            if self.auditor.audit(self.txid) != audit:
                raise LiveInterruptionError('durable_evidence_changed_during_assessment')
            if readiness.status == 'read_only_assessment_only':
                status = 'read_only_ready'
            elif readiness.status == 'blocked' and readiness.reason == 'old_studio_confirmation_window_not_expired':
                status = 'wait_old_confirmation_window'
            else:
                status = 'quarantined'
            return LiveInterruptionAssessment(
                transaction_id=self.txid, target=self.target, durable_state=audit.last_state,
                evidence=audit.evidence, status=status, reason=readiness.reason,
                wait_seconds=readiness.seconds_remaining,
                expected_sha256=audit.expected_sha256,
                proposed_sha256=audit.proposed_sha256,
                evidence_fingerprint=_evidence_fingerprint(audit), lock_held=True,
                reentry_quarantined=True,
            )

    def observe(self, *, reader, old_session_stopped: bool,
                confirmation: str) -> LiveInterruptionObservation:
        """One fresh E2 read, explicit REVIEW phrase; NO finalization or retry."""
        with self._mutex:
            if self._observed:
                raise LiveInterruptionError('one_live_observation_attempt_per_guard')
            assessment = self.assess(old_session_stopped=old_session_stopped)
            if assessment.status != 'read_only_ready':
                raise LiveInterruptionError('old_confirmation_window_or_recovery_quarantine')
            phrase = 'OBSERVE ' + assessment.proposed_sha256[:12].upper()
            if type(confirmation) is not str or confirmation != phrase:
                raise LiveInterruptionError('exact_readonly_observation_phrase_required')
            from app.services.scoped_recovery_readback import ScopedRecoveryReadback
            if (type(reader) is not ScopedRecoveryReadback or reader.auditor is not self.auditor
                    or reader.lock is not self.lock):
                raise LiveInterruptionError('actual_E2_locked_readback_required')
            self._observed = True  # consume even on bridge failure
            current = reader.observe_uncertain(self.txid, old_session_stopped=True)
            after = self._snapshot(old_session_stopped=True)
            allowed_classification = (
                'observed_expected' if current.observed_sha256 == assessment.expected_sha256 else
                'observed_desired' if current.observed_sha256 == assessment.proposed_sha256 else
                'observed_other'
            )
            try:
                valid_read_id = (type(current.request_id) is str and
                                 str(UUID(current.request_id)) == current.request_id)
            except (TypeError, ValueError, AttributeError):
                valid_read_id = False
            if (_evidence_fingerprint(after) != assessment.evidence_fingerprint
                    or current.transaction_id != self.txid
                    or current.target != '/'.join(self.target)
                    or current.journal_state != assessment.durable_state
                    or current.evidence != assessment.evidence
                    or current.observation != allowed_classification
                    or type(current.observed_sha256) is not str
                    or len(current.observed_sha256) != 64
                    or any(c not in '0123456789abcdef' for c in current.observed_sha256)
                    or not valid_read_id
                    or current.independently_attested is not False
                    or current.permits_mutation is not False
                    or current.journal_modified is not False):
                raise LiveInterruptionError('fresh_read_did_not_match_durable_incident')
            return LiveInterruptionObservation(
                incident=assessment, observed_state=current.observation,
                observed_sha256=current.observed_sha256, request_id=current.request_id,
                evidence_fingerprint=assessment.evidence_fingerprint,
            )
