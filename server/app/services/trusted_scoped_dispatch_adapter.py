# ============================================================================
# ROBLOXAI | STEP 18.5D TRUSTED SCOPED DISPATCH ADAPTER
# File: server/app/services/trusted_scoped_dispatch_adapter.py
# Version: 0.1.0
# Purpose: Bridge Step 17's registered, human-authorized exact action into the
#          Step 18.5C2 policy-bound CAS transaction without a raw write API.
# Security: EXPLICIT DISPOSABLE LAB ONLY. Model/general Studio writes disabled.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangePreviewService
from app.services.policy_bound_scoped_cas import PolicyBoundScopedCASSession
from app.services.scoped_cas_lab_journal import ScopedLabJournal
from app.services.scoped_cas_lab_session import ScopedCASLabSession, ScopedLabState
from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.write_target_lock import StudioTargetLock
from app.tools.scoped_cas_transport import (
    ALLOWED_TARGETS, PROJECT, ScopedCASCoordinator, ScopedCASIntent,
)
from app.tools.studio_inspection import StudioInspector


class ScopedDispatchError(RuntimeError):
    """A trusted registered action is not eligible for lab dispatch."""


@dataclass(frozen=True)
class ScopedDispatchBinding:
    """Source-free UX descriptor, NOT a token or general execution grant."""
    dispatch_id: str
    preview_id: str
    batch_id: str
    action_id: str
    authorization_request_id: str
    project: str
    target: tuple[str, ...]
    expected_sha256: str
    proposed_sha256: str
    plan_fingerprint: str
    action_fingerprint: str
    policy_fingerprint: str
    expires_at: datetime

    @property
    def confirmation_phrase(self) -> str:
        return "DISPATCH " + self.proposed_sha256[:12].upper()

    @property
    def grants_general_write_access(self) -> bool:
        return False


class TrustedScopedDispatchAdapter:
    """One-use *trusted-process* bridge from action registry to scoped CAS.

    The sole source of proposed Luau bytes is the genuine Step17 registry.
    No `source` or target parameter is accepted by prepare/queue. Binding
    does not grant authority: live plan/action review, preview identity and
    policy are checked again before preparation and before command delivery.
    The underlying policy-bound session owns durable evidence and recovery.

    This adapter is deliberately not exposed to the model, HTTP, the normal
    assistant, or the simulation-only TrustedWriteDispatcher API.
    """

    def __init__(self, *, gate: TrustedWriteDispatcher,
                 previews: ChangePreviewService, inspector: StudioInspector,
                 coordinator: ScopedCASCoordinator, backup: BackupVault,
                 journal: ScopedLabJournal, receipts: ScopedPolicyReceiptStore,
                 lock_dir: str | Path, enable_disposable_lab: bool = False):
        if (type(gate) is not TrustedWriteDispatcher or
            type(previews) is not ChangePreviewService or
            type(inspector) is not StudioInspector or
            type(coordinator) is not ScopedCASCoordinator or
            type(backup) is not BackupVault or
            type(journal) is not ScopedLabJournal or
            type(receipts) is not ScopedPolicyReceiptStore):
            raise TypeError("real_trusted_scoped_components_required")
        if gate._previews is not previews or gate._vault is not backup:
            raise ScopedDispatchError("trusted_registry_and_backup_graph_mismatch")
        if not isinstance(lock_dir, (str, Path)) or not str(lock_dir).strip():
            raise ScopedDispatchError("explicit_private_lock_root_required")
        if type(enable_disposable_lab) is not bool:
            raise TypeError("disposable_lab_opt_in_must_be_boolean")
        self._gate, self._previews = gate, previews
        self._inspector, self._coordinator = inspector, coordinator
        self._backup, self._journal, self._receipts = backup, journal, receipts
        self._lock_dir = Path(lock_dir).expanduser().absolute()
        self._enabled = enable_disposable_lab
        self._binding: ScopedDispatchBinding | None = None
        self._controller: PolicyBoundScopedCASSession | None = None
        self._lab: ScopedCASLabSession | None = None
        self._spent = False
        self._queued = False
        self._closed = False
        self._mutex = RLock()

    @property
    def general_studio_writes_enabled(self) -> bool:
        return False

    def _guard(self, bound: ScopedDispatchBinding) -> None:
        """Reject stale, altered, expired or revoked trusted review records."""
        if not self._enabled:
            raise ScopedDispatchError("disposable_dispatch_opt_in_required")
        if self._closed:
            raise ScopedDispatchError("dispatch_session_closed")
        preview = self._previews.get(bound.preview_id)
        if (preview.preview_id != bound.preview_id or preview.batch_id != bound.batch_id
                or preview.action_id != bound.action_id or preview.project_name != PROJECT
                or preview.target != bound.target or preview.target not in ALLOWED_TARGETS
                or preview.script_class != "ModuleScript"
                or preview.expected_sha256 != bound.expected_sha256
                or preview.proposed_sha256 != bound.proposed_sha256
                or preview.plan_fingerprint != bound.plan_fingerprint
                or preview.action_fingerprint != bound.action_fingerprint
                or not preview.has_change or preview.diff_truncated):
            raise ScopedDispatchError("registered_preview_or_scope_changed")
        if datetime.now(timezone.utc) >= bound.expires_at:
            raise ScopedDispatchError("registered_dispatch_review_expired")
        # Recheck exact source against the actual registry, not client-supplied bytes.
        intent = ScopedCASIntent.for_disposable_test(
            preview.target, preview.original_source, preview.proposed_source)
        if (intent.expected_sha256 != bound.expected_sha256
                or intent.proposed_sha256 != bound.proposed_sha256):
            raise ScopedDispatchError("source_payload_digest_changed")
        auth = self._gate._authorizations
        if (auth.get_status(bound.authorization_request_id) != "authorized"
                or auth.action_status(bound.batch_id, bound.action_id) != "authorized"):
            raise ScopedDispatchError("exact_human_action_authorization_revoked")
        req = auth.get_request(bound.authorization_request_id)
        if (req.batch_id != bound.batch_id or req.action_id != bound.action_id
                or req.plan_fingerprint != bound.plan_fingerprint
                or req.action_fingerprint != bound.action_fingerprint
                or req.expires_at < bound.expires_at):
            raise ScopedDispatchError("review_request_identity_mismatch")
        gate = self._gate.preflight(bound.preview_id, scope_id=None)
        if (gate.outcome != "eligible" or gate.review_status != "authorized"
                or gate.operation != "studio.replace_script_source"
                or gate.target != bound.target
                or gate.action_fingerprint != bound.action_fingerprint
                or gate.policy_fingerprint != bound.policy_fingerprint
                or self._gate._policy.policy_fingerprint != bound.policy_fingerprint):
            raise ScopedDispatchError("trusted_policy_or_review_not_eligible")

    def bind(self, *, preview_id: str, batch_id: str,
             action_id: str) -> ScopedDispatchBinding:
        """Capture exact current authorized registry identity; no write yet."""
        with self._mutex:
            if self._binding is not None or self._spent or self._closed:
                raise ScopedDispatchError("one_dispatch_binding_per_process")
            if not self._enabled:
                raise ScopedDispatchError("disposable_dispatch_opt_in_required")
            if any(type(v) is not str or not v for v in (preview_id, batch_id, action_id)):
                raise ScopedDispatchError("registered_preview_batch_and_action_required")
            preview = self._previews.get(preview_id)
            if preview.batch_id != batch_id or preview.action_id != action_id:
                raise ScopedDispatchError("preview_action_identity_mismatch")
            auth = self._gate._authorizations
            matching = [r for r in auth.list_requests()
                        if r.batch_id == batch_id and r.action_id == action_id
                        and auth.get_status(r.request_id) == "authorized"]
            if len(matching) != 1:
                raise ScopedDispatchError("exactly_one_live_human_action_authorization_required")
            req = matching[0]
            # The later of the two lifetimes cannot extend either review.
            binding = ScopedDispatchBinding(
                dispatch_id=str(uuid4()), preview_id=preview_id, batch_id=batch_id,
                action_id=action_id, authorization_request_id=req.request_id,
                project=PROJECT, target=preview.target,
                expected_sha256=preview.expected_sha256, proposed_sha256=preview.proposed_sha256,
                plan_fingerprint=preview.plan_fingerprint,
                action_fingerprint=preview.action_fingerprint,
                policy_fingerprint=self._gate._policy.policy_fingerprint,
                expires_at=min(preview.expires_at, req.expires_at),
            )
            self._guard(binding)
            self._binding = binding
            return binding

    def prepare(self, dispatch_id: str, *, confirmation: str) -> ScopedLabState:
        """Prepare once after additional local human consent; still no write."""
        with self._mutex:
            binding = self._binding
            if binding is None or dispatch_id != binding.dispatch_id or self._spent or self._closed:
                raise ScopedDispatchError("unknown_or_already_attempted_dispatch")
            if type(confirmation) is not str or confirmation != binding.confirmation_phrase:
                raise ScopedDispatchError("exact_local_dispatch_review_confirmation_required")
            self._guard(binding)
            # After this point an interruption may leave an uncertain journal;
            # do not try a different transaction through this instance.
            self._spent = True
            preview = self._previews.get(binding.preview_id)
            intent = ScopedCASIntent.for_disposable_test(
                preview.target, preview.original_source, preview.proposed_source)
            lab = ScopedCASLabSession(
                inspector=self._inspector, coordinator=self._coordinator,
                backup=self._backup, journal=self._journal,
                lock=StudioTargetLock(self._lock_dir, project=PROJECT, target=preview.target),
                intent=intent,
            )
            self._lab = lab
            controller = PolicyBoundScopedCASSession(
                self._gate, self._previews, lab, self._receipts, binding.preview_id)
            self._controller = controller
            return controller.prepare()

    def queue(self, dispatch_id: str, *, confirmation: str) -> str:
        """One audited queue attempt, never a direct model/HTTP write method."""
        with self._mutex:
            b = self._binding
            if (b is None or dispatch_id != b.dispatch_id or self._controller is None
                    or self._lab is None or not self._spent or self._queued or self._closed):
                raise ScopedDispatchError("no_prepared_unqueued_dispatch")
            # A wrong phrase is rejected before any possible delivery.
            if type(confirmation) is not str or confirmation != self._lab.intent.console_confirmation:
                raise ScopedDispatchError("exact_queue_confirmation_required")
            try:
                self._guard(b)
            except Exception:
                self._queued = True
                self._controller.close()  # quarantine prepared journal as unknown
                raise
            # From the call onward, an unknown transport outcome is non-retryable.
            self._queued = True
            return self._controller.queue(confirmation)

    def progress(self, dispatch_id: str) -> ScopedLabState:
        with self._mutex:
            if (self._binding is None or dispatch_id != self._binding.dispatch_id
                    or self._controller is None or not self._spent or self._closed):
                raise ScopedDispatchError("no_current_dispatch_transaction")
            return self._controller.progress()

    @property
    def lock_held(self) -> bool:
        with self._mutex:
            return bool(self._lab is not None and self._lab.lock.held)

    @property
    def transaction_id(self) -> str | None:
        with self._mutex:
            return self._lab.txid if self._lab is not None else None

    def history(self, dispatch_id: str) -> tuple[tuple[int, str], ...]:
        """Source-free durable progress history, never authorizes requeue."""
        with self._mutex:
            if (self._binding is None or dispatch_id != self._binding.dispatch_id
                    or self._lab is None or self._lab.txid is None or self._closed):
                raise ScopedDispatchError("no_current_dispatch_history")
            return tuple((row["seq"], row["state"])
                         for row in self._journal.history(self._lab.txid))

    def close(self) -> None:
        with self._mutex:
            if self._closed:
                return
            self._closed = True
            if self._controller is not None:
                self._controller.close()
            elif self._lab is not None:
                self._lab.close()
