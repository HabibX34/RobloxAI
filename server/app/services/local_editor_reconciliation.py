# ============================================================================
# ROBLOXAI | REVIEWED OBSERVATION OF UNCERTAIN LOCAL EDITS
# File: server/app/services/local_editor_reconciliation.py
# Purpose: Fresh, exact operator reconciliation without replay or mutation.
# Security: Read-only host; two fresh reads, pinned context and exact review.
# ============================================================================
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
from threading import RLock
import time
from uuid import uuid4

from app.services.autonomy_policy import AutonomyPolicy, AutonomyRunBudget, PolicyRequest, policy_from_config
from app.services.change_preview_service import validate_script_receipt
from app.services.local_editor_session import LocalEditorSession
from app.services.write_target_lock import StudioTargetLock
from app.storage.local_editor_journal import intent_digest, observed_classification, reconciliation_phrase
from app.tools.local_editor_contract import EditorError, canonical, identifier, source_digest
from app.tools.studio_inspection import StudioInspector


@dataclass(frozen=True)
class ReconciliationPreview:
    review_id: str
    transaction_id: str
    project: str
    target: tuple
    original_state: str
    observed_sha256: str
    classification: str
    current_source: str = field(repr=False)
    confirmation: str
    can_execute: bool = False


@dataclass(frozen=True)
class ReconciliationResult:
    transaction_id: str
    original_state: str
    observed_sha256: str
    classification: str
    read_request_id: str
    operator_acknowledged: bool = True
    original_command_verified: bool = False
    can_execute: bool = False


@dataclass(frozen=True, repr=False)
class _OwnedReview:
    preview: ReconciliationPreview
    intent_sha256: str
    context_json: str
    instance_nonce: str
    first_read_request_id: str
    policy_fingerprint: str
    expires: float


class LocalEditorReconciler:
    """Observe and acknowledge an uncertain target; never replay an action.

    Choice A permits the trusted operator to select the current local place.
    Baseline/proposal/divergence describe observed bytes, not who wrote them.
    A resolution is append-only provenance. A future edit requires an entirely
    new source preview, policy/review, backup and normal editor session.
    """
    def __init__(self, session, policy_config, *, clock=time.monotonic):
        if type(session) is not LocalEditorSession or not session.reconcile_only or session.channel.allow_commands:
            raise EditorError("read_only_reconciliation_session_required")
        self.session = session
        self.policy = AutonomyPolicy(policy_from_config(policy_config))
        self.budget = AutonomyRunBudget(self.policy.settings, clock=clock)
        self.inspector = StudioInspector(session.bridge)
        self._clock, self._lock, self._reviews = clock, RLock(), {}

    def __repr__(self):
        return "LocalEditorReconciler(<private fresh observations; no mutation>)"

    def _intent(self, transaction_id):
        identifier(transaction_id)
        rows = [r for r in self.session.journal.unresolved() if r["transaction_id"] == transaction_id]
        if len(rows) != 1:
            raise EditorError("unresolved_intent_required")
        row = rows[0]
        target = tuple(json.loads(row["target"]))
        kind = dict(self.session.scope.targets).get(target)
        if kind is None or row["project"] != self.session.scope.project_name:
            raise EditorError("reconciliation_selected_scope_required")
        backup = self.session.vault.load(row["backup_id"])
        if (backup.project_name != row["project"] or backup.target != target or backup.script_class != kind
                or backup.expected_sha256 != row["expected_sha256"] or backup.proposed_sha256 != row["proposed_sha256"]
                or backup.plan_fingerprint != row["plan_fingerprint"] or backup.action_fingerprint != row["action_fingerprint"]
                or backup.preview_id != row["preview_id"]):
            raise EditorError("reconciliation_backup_intent_mismatch")
        return row, target, kind

    def _guard(self, target, kind, context, nonce):
        self.budget._check_live()
        if (not self.session.reconcile_only or self.session.channel.allow_commands
                or not self.session.scope.permits(self.session.scope.project_name, target, kind)):
            raise EditorError("read_only_reconciliation_scope_required")
        if (self.session.channel.binding() != context
                or self.session.channel.bound_instance(target, kind) != nonce):
            raise EditorError("reconciliation_session_or_instance_changed")
        if self.policy.evaluate(PolicyRequest("studio.read_script", self.session.scope.project_name, target)).outcome != "unattended":
            raise EditorError("policy_blocks_reconciliation_read")

    def _read(self, target, kind, context, nonce):
        self._guard(target, kind, context, nonce)
        self.budget.reserve_actions(1)
        receipt = self.inspector.read_script(target, timeout=3,
            check_live=lambda: self._guard(target, kind, context, nonce))
        text, observed, actual_kind, _ = validate_script_receipt(receipt, target,
            clock=lambda: datetime.now(timezone.utc), max_age_seconds=10)
        if actual_kind != kind or source_digest(text) != observed:
            raise EditorError("reconciliation_current_source_required")
        self._guard(target, kind, context, nonce)
        return receipt, text, observed

    def inspect(self, transaction_id):
        with self._lock:
            if len(self._reviews) >= 25:
                raise EditorError("reconciliation_review_limit")
            row, target, kind = self._intent(transaction_id)
            context = self.session.channel.binding()
            nonce = self.session.channel.bound_instance(target, kind)
            with StudioTargetLock(self.session.root / "locks", project=row["project"], target=target):
                receipt, text, observed = self._read(target, kind, context, nonce)
            classification = observed_classification(row, observed)
            preview = ReconciliationPreview(str(uuid4()), transaction_id, row["project"], target, row["state"],
                observed, classification, text, reconciliation_phrase(transaction_id, observed, classification))
            self._reviews[preview.review_id] = _OwnedReview(preview, intent_digest(row), canonical(context), nonce,
                receipt.request.request_id, self.policy.policy_fingerprint, self._clock()+120)
            return preview

    def confirm(self, review_id, *, confirmation):
        """Trusted operator ingress only; always requires the displayed phrase.

        This exceptional uncertainty decision is required in both approval
        modes. It does not approve the old write or any new source action.
        """
        with self._lock:
            owned = self._reviews.get(review_id)
            if owned is None:
                raise EditorError("current_owned_reconciliation_review_required")
            preview = owned.preview
            if type(confirmation) is not str or confirmation != preview.confirmation:
                raise EditorError("exact_reconciliation_confirmation_required")
            if self._clock() >= owned.expires:
                raise EditorError("reconciliation_review_expired")
            row, target, kind = self._intent(preview.transaction_id)
            if (intent_digest(row) != owned.intent_sha256 or row["state"] != preview.original_state
                    or self.policy.policy_fingerprint != owned.policy_fingerprint):
                raise EditorError("reconciliation_review_context_changed")
            context = json.loads(owned.context_json)
            with StudioTargetLock(self.session.root / "locks", project=row["project"], target=target):
                receipt, text, observed = self._read(target, kind, context, owned.instance_nonce)
                if (observed != preview.observed_sha256 or text != preview.current_source
                        or receipt.request.request_id == owned.first_read_request_id):
                    raise EditorError("source_changed_since_reconciliation_review")
                # Spend the review before the commit: a lost commit reply
                # requires a fresh inspection, never automatic repetition.
                del self._reviews[review_id]
                self._guard(target, kind, context, owned.instance_nonce)
                self.session.journal.acknowledge_resolution({
                    "transaction_id": row["transaction_id"], "intent_sha256": owned.intent_sha256,
                    "prior_state": row["state"], "observed_sha256": observed,
                    "classification": preview.classification,
                    "context_sha256": sha256(owned.context_json.encode("ascii")).hexdigest(),
                    "instance_nonce": owned.instance_nonce, "read_request_id": receipt.request.request_id,
                    "receipt_observed_at": receipt.received_at.isoformat(),
                    "policy_fingerprint": owned.policy_fingerprint,
                    "operator_reviewed_at": datetime.now(timezone.utc).isoformat(),
                    "confirmation_sha256": sha256(confirmation.encode("ascii")).hexdigest(),
                })
            return ReconciliationResult(row["transaction_id"], row["state"], observed,
                                        preview.classification, receipt.request.request_id)

    def cancel(self):
        self.budget.cancel()
        with self._lock:
            self._reviews.clear()
