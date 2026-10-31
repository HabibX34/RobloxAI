# ============================================================================
# ROBLOXAI | STEP 18.5G1 QUEUED ACKNOWLEDGEMENT-LOSS INCIDENT GUARD
# File: server/app/services/queued_interruption_guard.py
# Version: 0.1.0
# Purpose: Interpret existing scoped queued/delivered journal evidence after
#          a stopped writer, without mistaking queue/ack state for Studio truth.
# Security: Source-free and READ ONLY. No CAS, replay, mutation, rollback,
#          new journal events, model access or independent Studio attestation.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from threading import RLock
from uuid import UUID

from app.services.live_interruption_guard import LiveInterruptionGuard
from app.services.scoped_transaction_audit import ScopedTransactionAuditor
from app.services.write_target_lock import StudioTargetLock


class QueuedInterruptionError(RuntimeError):
    """An ambiguous incident cannot be silently settled or replayed."""


_TARGETS = frozenset({
    ('ServerStorage', 'RobloxAI_Scoped_Test_A'),
    ('ServerStorage', 'RobloxAI_Scoped_Test_B'),
})
_QUEUED_EVENTS = frozenset({
    'queue_intent', 'queued', 'delivered', 'plugin_succeeded', 'plugin_failed', 'unknown',
})
_CLASSIFICATIONS = {
    'queue_intent': 'queue_invocation_or_acknowledgement_unknown',
    'queued': 'queued_does_not_prove_undelivered',
    'delivered': 'plugin_delivery_reported_execution_unknown',
    'plugin_succeeded': 'plugin_reported_success_without_verified_readback',
    'plugin_failed': 'plugin_reported_failure_source_still_unverified',
    'unknown': 'durable_outcome_unknown',
}


@dataclass(frozen=True)
class QueuedInterruptionAssessment:
    transaction_id: str
    target: tuple[str, ...]
    durable_state: str
    last_queue_event: str
    ambiguity: str
    status: str
    reason: str
    wait_seconds: int
    transport_request_id: str | None
    journal_events: int
    expected_sha256: str
    proposed_sha256: str
    evidence_fingerprint: str
    lock_held: bool = True
    reentry_quarantined: bool = True
    independently_attested: bool = False
    grants_execution: bool = False
    permits_mutation: bool = False
    permits_retry: bool = False
    permits_reconciliation: bool = False
    journal_modified: bool = False
    production_writes_enabled: bool = False


@dataclass(frozen=True)
class QueuedInterruptionObservation:
    assessment: QueuedInterruptionAssessment
    observation: str
    observed_sha256: str
    read_request_id: str
    interpretation: str
    independently_attested: bool = False
    grants_execution: bool = False
    permits_mutation: bool = False
    permits_retry: bool = False
    permits_reconciliation: bool = False
    journal_modified: bool = False
    production_writes_enabled: bool = False


def _canonical_uuid(value: object) -> bool:
    if type(value) is not str:
        return False
    try:
        return str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def _trace(rows: list[dict]) -> tuple[str, str, str | None]:
    """Only already-integrity-checked rows. Never derive execution from ACKs."""
    states = [r['state'] for r in rows]
    if 'queue_intent' not in states or states[0] != 'prepared' or states[-1] not in _QUEUED_EVENTS:
        raise QueuedInterruptionError('not_an_unresolved_queued_incident')
    # The upstream journal verifies legal state transitions; the following
    # is intentionally stricter about the one-time transport request identity.
    ids = [r['request_id'] for r in rows if r['state'] in
           {'queued', 'delivered', 'plugin_succeeded'}]
    if ids and (any(not _canonical_uuid(v) for v in ids) or len(set(ids)) != 1):
        raise QueuedInterruptionError('transport_request_identity_invalid')
    if ('queued' in states or 'delivered' in states or 'plugin_succeeded' in states) and not ids:
        raise QueuedInterruptionError('missing_queued_request_id')
    if any(r['state'] == 'queue_intent' and r['request_id'] != '' for r in rows):
        raise QueuedInterruptionError('queue_intent_must_not_claim_request_id')
    last_queue_event = next(s for s in reversed(states) if s != 'unknown')
    if last_queue_event not in _CLASSIFICATIONS:
        raise QueuedInterruptionError('queued_trace_state_invalid')
    state = states[-1]
    if state == 'unknown':
        ambiguity = 'unknown_after_' + last_queue_event
    else:
        ambiguity = _CLASSIFICATIONS[state]
    return last_queue_event, ambiguity, ids[0] if ids else None


def _fingerprint(base_fingerprint: str, rows: list[dict]) -> str:
    # SHA256 of metadata is ONLY an informational evidence comparison hash,
    # NOT an authenticated origin or an authorization mechanism.
    data = {
        'base': base_fingerprint,
        'events': [(r['seq'], r['state'], r['digest']) for r in rows],
    }
    return sha256(json.dumps(data, separators=(',', ':'), sort_keys=True).encode('ascii')).hexdigest()


class QueuedInterruptionGuard:
    """Exact-target, locked, source-free review of a stopped queued writer.

    The caller must ensure the earlier Python writer is gone AND that the
    previous scoped CAS plugin cannot still approve an outstanding command.
    Both are operator attestations; this service cannot independently prove
    the Roblox plugin was disabled. The 190-second gate is a *minimum* grace
    interval, NOT proof that old Studio UI requests have been destroyed.
    """

    def __init__(self, *, auditor: ScopedTransactionAuditor, lock: StudioTargetLock,
                 txid: str, target: tuple[str, ...]):
        if type(auditor) is not ScopedTransactionAuditor or type(lock) is not StudioTargetLock:
            raise TypeError('real_auditor_and_os_lock_required')
        if type(target) is not tuple or target not in _TARGETS or not _canonical_uuid(txid):
            raise QueuedInterruptionError('exact_disposable_target_and_transaction_required')
        self._live = LiveInterruptionGuard(auditor=auditor, lock=lock, txid=txid, target=target)
        self.auditor, self.lock, self.txid, self.target = auditor, lock, txid, target
        self._mutex = RLock()
        self._attempted_observation = False

    def _snapshot(self, *, old_session_stopped: bool, old_cas_plugin_disabled: bool):
        if old_session_stopped is not True or old_cas_plugin_disabled is not True:
            raise QueuedInterruptionError('writer_shutdown_and_old_cas_plugin_disable_acknowledgements_required')
        base = self._live.assess(old_session_stopped=True)
        rows = self.auditor._rows(self.txid)
        last_queue_event, ambiguity, transport_id = _trace(rows)
        if (base.durable_state != rows[-1]['state'] or
                base.target != tuple(rows[0]['target'].split('/')) or
                base.expected_sha256 != rows[0]['expected'] or
                base.proposed_sha256 != rows[0]['proposed']):
            raise QueuedInterruptionError('incident_evidence_changed_during_trace')
        fingerprint = _fingerprint(base.evidence_fingerprint, rows)
        return base, rows, last_queue_event, ambiguity, transport_id, fingerprint

    def assess(self, *, old_session_stopped: bool,
               old_cas_plugin_disabled: bool) -> QueuedInterruptionAssessment:
        with self._mutex:
            base, rows, last_event, ambiguity, transport_id, fingerprint = self._snapshot(
                old_session_stopped=old_session_stopped,
                old_cas_plugin_disabled=old_cas_plugin_disabled)
            # Re-read original audit evidence to detect a journal append while
            # the incident view was being assembled. Refuse stale outputs.
            checked = self.auditor._rows(self.txid)
            if checked != rows or self.auditor.audit(self.txid).last_state != base.durable_state:
                raise QueuedInterruptionError('durable_evidence_changed_during_assessment')
            return QueuedInterruptionAssessment(
                transaction_id=self.txid, target=self.target, durable_state=base.durable_state,
                last_queue_event=last_event, ambiguity=ambiguity, status=base.status,
                reason=base.reason, wait_seconds=base.wait_seconds,
                transport_request_id=transport_id, journal_events=len(rows),
                expected_sha256=base.expected_sha256, proposed_sha256=base.proposed_sha256,
                evidence_fingerprint=fingerprint)

    def observe(self, *, reader, old_session_stopped: bool, old_cas_plugin_disabled: bool,
                confirmation: str) -> QueuedInterruptionObservation:
        with self._mutex:
            if self._attempted_observation:
                raise QueuedInterruptionError('one_read_attempt_per_incident_guard')
            report = self.assess(old_session_stopped=old_session_stopped,
                                 old_cas_plugin_disabled=old_cas_plugin_disabled)
            if report.status != 'read_only_ready':
                raise QueuedInterruptionError('read_only_confirmation_window_or_quarantine')
            phrase = 'OBSERVE ' + report.proposed_sha256[:12].upper()
            if type(confirmation) is not str or confirmation != phrase:
                raise QueuedInterruptionError('exact_human_observation_phrase_required')
            # Mark as spent before calling the Bridge; a failed read is not an
            # excuse to silently reissue it or replay a Studio command.
            self._attempted_observation = True
            observed = self._live.observe(reader=reader, old_session_stopped=True,
                                          confirmation=confirmation)
            after = self.assess(old_session_stopped=True, old_cas_plugin_disabled=True)
            if report != after or observed.incident.evidence_fingerprint != self._live.assess(
                    old_session_stopped=True).evidence_fingerprint:
                raise QueuedInterruptionError('incident_changed_during_studio_read')
            interpretation = {
                'observed_expected': 'baseline_observed_does_not_prove_command_undelivered',
                'observed_desired': 'proposed_observed_does_not_prove_this_request_applied_it',
                'observed_other': 'source_conflict_quarantine_and_manual_investigation',
            }.get(observed.observed_state)
            if interpretation is None:
                raise QueuedInterruptionError('unknown_readback_classification')
            return QueuedInterruptionObservation(report, observed.observed_state,
                                                 observed.observed_sha256, observed.request_id,
                                                 interpretation)
