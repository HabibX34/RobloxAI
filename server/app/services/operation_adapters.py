# ============================================================================
# ROBLOXAI | TRUSTED READ AND REPORT-REVIEW ADAPTERS
# File: server/app/services/operation_adapters.py
# Purpose: Bind explicit application adapters to current receipts and reviews.
# Notes: Report review is not action authorization or a Studio capability.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Callable

from app.services.approval_service import ApprovalError, ApprovalPreview, ApprovalService
from app.services.dependency_scheduler import is_digest


class OperationReviewError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class OperationCompletion:
    proposal_id: str
    step_id: str
    kind: str
    plan_fingerprint: str
    manifest_fingerprint: str
    recorded_at: datetime


@dataclass(frozen=True)
class ReportReviewPreview:
    approval: ApprovalPreview
    subject_sha256: str
    policy_fingerprint: str
    observations: tuple[tuple[str, str, tuple[str, ...], str], ...] = ()

    @property
    def can_authorize_execution(self):
        return False


class ReadOperationAdapter:
    kind = 'inspect'

    def __init__(self, executor):
        from app.services.read_only_executor import TrustedReadOnlyExecutor
        if not isinstance(executor, TrustedReadOnlyExecutor):
            raise TypeError('Read adapter requires the existing trusted executor')
        self.executor = executor

    def execute(self, batch_id, action_id, **options):
        return self.executor.execute(batch_id, action_id, **options)

    def evidence(self, proposal_id, step_id):
        if self.executor.step_completed(proposal_id, step_id):
            return self.executor._completions[(proposal_id, step_id)].manifest_fingerprint
        return None


class ReportReviewAdapter:
    """An explicit review of an observed read prefix, terminal or mid-run.

    ApprovalService remains the only decision lifecycle implementation. This
    adapter persists its provenance and rechecks the observed subject before
    and after the trusted UI callback. It never imports saved approvals into
    a new process. The subject is an observed report, not current write state.
    """

    kind = 'review'

    def __init__(self, approvals: ApprovalService, callback: Callable[[ReportReviewPreview], str]):
        if not isinstance(approvals, ApprovalService) or not callable(callback):
            raise TypeError('Review needs the existing approval service and a trusted UI callback')
        self.approvals, self.callback = approvals, callback
        self._records = {}

    def execute(self, proposal_id, step_id, *, store, run_id, budget, subject, policy_fingerprint, observations=()):
        budget.remaining_seconds()
        before = subject()
        if not is_digest(before) or not is_digest(policy_fingerprint):
            raise OperationReviewError('review_evidence_unavailable')
        try:
            request = self.approvals.create_request(proposal_id, step_id=step_id)
        except ApprovalError as exc:
            raise OperationReviewError('review_request_refused') from exc
        store.record_operation_review_request(run_id, request, before, policy_fingerprint)
        preview = self.approvals.review(request.request_id)
        # Only the host console/UI can provide this callback. No model prompt
        # or action JSON is parsed as an approval phrase.
        confirmation = self.callback(ReportReviewPreview(preview, before, policy_fingerprint, observations))
        budget.remaining_seconds()
        if subject() != before:
            raise OperationReviewError('review_evidence_changed')
        try:
            if confirmation == preview.reject_phrase:
                decision = self.approvals.reject(request.request_id, confirmation=confirmation)
            else:
                decision = self.approvals.approve(request.request_id, confirmation=confirmation,
                                                  reviewed_fingerprint=request.fingerprint)
        except ApprovalError as exc:
            raise OperationReviewError('review_confirmation_refused') from exc
        budget.remaining_seconds()
        if subject() != before:
            raise OperationReviewError('review_evidence_changed')
        manifest = store.save_operation_review_decision(run_id, decision)
        if decision.status != 'approved':
            raise OperationReviewError('operator_rejected_review')
        completion = OperationCompletion(proposal_id, step_id, 'review', request.fingerprint,
                                         manifest, decision.decided_at)
        self._records[(proposal_id, step_id)] = (completion, request.request_id, before, subject)
        return completion

    def evidence(self, proposal_id, step_id):
        record = self._records.get((proposal_id, step_id))
        if record is None:
            return None
        completion, request_id, before, subject = record
        try:
            if self.approvals.get_status(request_id) != 'approved' or subject() != before:
                return None
        except (ApprovalError, OperationReviewError):
            return None
        return completion.manifest_fingerprint


class OperationAdapters:
    """Fixed application-owned registry; model text cannot register handlers."""

    def __init__(self, read: ReadOperationAdapter, review: ReportReviewAdapter | None = None):
        if type(read) is not ReadOperationAdapter or review is not None and type(review) is not ReportReviewAdapter:
            raise TypeError('Use concrete trusted operation adapters')
        self._adapters = MappingProxyType({'inspect': read, **({'review': review} if review else {})})

    @property
    def supported_kinds(self):
        return frozenset(self._adapters)

    def require(self, kind):
        if kind not in self._adapters:
            raise OperationReviewError('unsupported_step')
        return self._adapters[kind]

    def evidence(self, kind, proposal_id, step_id):
        return self.require(kind).evidence(proposal_id, step_id)
