# ============================================================================
# ROBLOXAI | STEP 18.5G2 SUPERVISED QUEUED INTERRUPTION SAFETY GATE
# File: server/app/services/queued_live_supervision.py
# Version: 0.1.0
# Purpose: Source-free preflight for a human-led queued CAS interruption,
#          followed by interpretation of genuine G1 read-only observations.
# Security: NO Studio listener, writer, retry, rollback, journal append or
#          reconciliation. An OS lock is NOT proof of Studio-plugin shutdown.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from uuid import UUID

from app.services.scoped_cas_lab_journal import ScopedLabJournal, ScopedJournalError
from app.services.write_target_lock import StudioTargetLock
from app.services.queued_interruption_guard import (
    QueuedInterruptionAssessment, QueuedInterruptionObservation,
)

_PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'
_TARGETS = frozenset({
    ('ServerStorage', 'RobloxAI_Scoped_Test_A'),
    ('ServerStorage', 'RobloxAI_Scoped_Test_B'),
})
_FINAL = frozenset({'verified', 'observed_expected', 'observed_desired'})
_UNRESOLVED = frozenset({
    'prepared', 'queue_intent', 'queued', 'delivered', 'plugin_succeeded',
    'plugin_failed', 'unknown', 'observed_other',
})
_QUEUE_HISTORY = frozenset({'queue_intent', 'queued', 'delivered', 'plugin_succeeded', 'plugin_failed', 'unknown'})


class QueuedLiveSupervisionError(RuntimeError):
    """Fail-closed, read-only supervised incident assessment."""


@dataclass(frozen=True)
class QueuedLivePreflight:
    target: tuple[str, ...]
    transaction_count: int
    settled_target_count: int
    unresolved_target_count: int
    other_target_unresolved_count: int
    status: str
    informational_fingerprint: str
    independently_attested: bool = False
    source_inspected: bool = False
    studio_cas_plugin_shutdown_verified: bool = False
    permits_queue: bool = False
    permits_mutation: bool = False
    permits_retry: bool = False
    permits_reconciliation: bool = False
    journal_modified: bool = False
    production_writes_enabled: bool = False


@dataclass(frozen=True)
class QueuedLiveReview:
    transaction_id: str
    target: tuple[str, ...]
    durable_state: str
    observed_state: str
    status: str
    interpretation: str
    source_sha256: str
    evidence_fingerprint: str
    independently_attested: bool = False
    causal_execution_proven: bool = False
    permits_mutation: bool = False
    permits_retry: bool = False
    permits_reconciliation: bool = False
    journal_modified: bool = False
    production_writes_enabled: bool = False


def _is_uuid(value: object) -> bool:
    if type(value) is not str:
        return False
    try:
        return str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def _digest(value: object) -> bool:
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


class QueuedLiveSupervisor:
    """No permission is generated: even 'clear' means only manual setup may begin.

    Concrete journal+OS lock must be supplied by caller. This inspection does
    NOT verify which Roblox place is open, Studio source, or a disabled plugin.
    All identity checks of Studio remain plugin-reported.
    """

    def __init__(self, *, journal: ScopedLabJournal, lock: StudioTargetLock,
                 target: tuple[str, ...]):
        if type(journal) is not ScopedLabJournal or type(lock) is not StudioTargetLock:
            raise TypeError('concrete_journal_and_target_lock_required')
        if (type(target) is not tuple or target not in _TARGETS
                or lock.target != target or lock.project != _PROJECT):
            raise QueuedLiveSupervisionError('exact_disposable_target_and_lock_required')
        self.journal, self.lock, self.target = journal, lock, target

    def preflight(self, *, disposable_place_acknowledged: bool) -> QueuedLivePreflight:
        if disposable_place_acknowledged is not True:
            raise QueuedLiveSupervisionError('manual_disposable_place_acknowledgment_required')
        if self.lock.held is not True:
            raise QueuedLiveSupervisionError('actual_target_lock_must_be_held')
        rows = self.journal.audit()  # implementation validates each entire hash chain
        if type(rows) is not list:
            raise QueuedLiveSupervisionError('unexpected_journal_audit_result')
        target_path = '/'.join(self.target)
        all_targets = {'/'.join(t) for t in _TARGETS}
        reviewed = []
        for row in rows:
            if (type(row) is not dict or row.get('target') not in all_targets
                    or row.get('state') not in _FINAL | _UNRESOLVED
                    or not _is_uuid(row.get('txid')) or not _digest(row.get('digest'))):
                raise QueuedLiveSupervisionError('invalid_journal_audit_record')
            reviewed.append((row['txid'], row['target'], row['state'], row['digest']))
        # Exact journal.assert_clear is the same durable re-entry gate used
        # before preparation. A second journal scan after that detects drift.
        blocked = False
        try:
            self.journal.assert_clear(target_path)
        except ScopedJournalError as exc:
            if str(exc) != 'unresolved_prior_scoped_write':
                raise QueuedLiveSupervisionError('journal_integrity_or_reentry_check_failed') from exc
            blocked = True
        again = self.journal.audit()
        if (type(again) is not list or
                [(r.get('txid'), r.get('target'), r.get('state'), r.get('digest'))
                 for r in again if type(r) is dict] != reviewed or len(again) != len(rows)):
            raise QueuedLiveSupervisionError('journal_changed_during_preflight')
        mine = [r for r in rows if r['target'] == target_path]
        unsettled = sum(r['state'] in _UNRESOLVED for r in mine)
        if blocked != (unsettled > 0):
            raise QueuedLiveSupervisionError('journal_reentry_vs_audit_disagreement')
        other = sum(r['target'] != target_path and r['state'] in _UNRESOLVED for r in rows)
        content = json.dumps(sorted(reviewed), separators=(',', ':'), ensure_ascii=True).encode('ascii')
        return QueuedLivePreflight(
            target=self.target, transaction_count=len(rows),
            settled_target_count=len(mine)-unsettled, unresolved_target_count=unsettled,
            other_target_unresolved_count=other,
            status='blocked_existing_target_quarantine' if blocked else 'manual_setup_only',
            informational_fingerprint=sha256(content).hexdigest(),
        )

    @staticmethod
    def review_observation(value: QueuedInterruptionObservation) -> QueuedLiveReview:
        """Interpret an actual G1 guard observation, NEVER a supplied hash/claim.

        The method itself can't independently authenticate origin. Caller
        must obtain the value from QueuedInterruptionGuard.observe with fresh
        StudioInspector readback and a held exact-target OS lock.
        """
        if type(value) is not QueuedInterruptionObservation or type(value.assessment) is not QueuedInterruptionAssessment:
            raise TypeError('genuine_g1_queued_observation_required')
        a = value.assessment
        if (a.target not in _TARGETS or not _is_uuid(a.transaction_id)
                or not _is_uuid(value.read_request_id)
                or (a.transport_request_id is not None and not _is_uuid(a.transport_request_id))
                or value.read_request_id == a.transport_request_id
                or a.durable_state not in _QUEUE_HISTORY
                or a.status != 'read_only_ready'
                or not a.lock_held or not a.reentry_quarantined
                or not _digest(a.expected_sha256) or not _digest(a.proposed_sha256)
                or a.expected_sha256 == a.proposed_sha256
                or not _digest(a.evidence_fingerprint)
                or not _digest(value.observed_sha256)
                or value.observation not in {'observed_expected','observed_desired','observed_other'}
                or value.observation != ('observed_expected' if value.observed_sha256 == a.expected_sha256
                                         else 'observed_desired' if value.observed_sha256 == a.proposed_sha256
                                         else 'observed_other')
                or any((a.independently_attested, a.grants_execution, a.permits_mutation,
                        a.permits_retry, a.permits_reconciliation, a.journal_modified,
                        a.production_writes_enabled, value.independently_attested,
                        value.grants_execution, value.permits_mutation, value.permits_retry,
                        value.permits_reconciliation, value.journal_modified,
                        value.production_writes_enabled))):
            raise QueuedLiveSupervisionError('inconsistent_readback_or_trust_boundary')
        # Never call this a completed recovery; doing so requires independent
        # manual review and another fresh observation during reconciliation.
        if value.observation == 'observed_expected':
            if a.last_queue_event == 'plugin_succeeded':
                status = 'quarantine_contradictory_plugin_success'
            else:
                status = 'separate_manual_reconciliation_review_only'
            interpretation = 'baseline_present_now_not_proof_that_queued_request_never_executed'
        elif value.observation == 'observed_desired':
            status = 'quarantine_proposed_source_present'
            interpretation = 'proposal_present_now_but_request_causation_unknown_no_automatic_restore'
        else:
            status = 'quarantine_source_conflict'
            interpretation = 'unexpected_source_requires_manual_investigation_no_reconciliation'
        return QueuedLiveReview(
            transaction_id=a.transaction_id, target=a.target,
            durable_state=a.durable_state, observed_state=value.observation,
            status=status, interpretation=interpretation,
            source_sha256=value.observed_sha256,
            evidence_fingerprint=a.evidence_fingerprint)
