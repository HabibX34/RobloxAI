# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 2 TRUSTED SCOPED CAS POLICY CONTROLLER
# File: server/app/services/policy_bound_scoped_cas.py
# Version: 0.1.0
# Purpose: Require current trusted plan/action approval and exact Step17
#          source preview before using the Step18.5C1 locked scoped CAS lab.
# Security: TWO disposal-only ModuleScripts; NO general/model write tool,
#           no automatic retries/rollback or unsigned bearer authority.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, replace
from threading import RLock

from app.services.change_preview_service import ChangePreviewService, PreviewExpiredError
from app.services.scoped_cas_lab_session import ScopedCASLabSession, ScopedLabState
from app.services.scoped_policy_receipts import ScopedPolicyReceipt, ScopedPolicyReceiptStore
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.scoped_cas_transport import PROJECT, ALLOWED_TARGETS


class ScopedPolicyError(RuntimeError):
    """Trusted approval, exact source, scope or policy is missing or stale."""


@dataclass(frozen=True)
class ScopedPolicyState:
    preview_id: str
    target: tuple[str, ...]
    outcome: str
    plan_fingerprint: str
    action_fingerprint: str
    policy_fingerprint: str
    general_studio_writes_enabled: bool = False


class PolicyBoundScopedCASSession:
    """Single-use security wrapper around the existing disposable lab session.

    A trusted ActionService registry must supply the exact source and target;
    the local CLI's source file is used ONLY to propose that action, never to
    substitute source bytes after human authorization. The underlying lab
    must continue to enforce OS locking, durable backups/journal, Studio CAS,
    two local confirmations and separate readback. This controller itself has
    no general-purpose Studio mutation endpoint.
    """

    def __init__(self, gate: TrustedWriteDispatcher, previews: ChangePreviewService,
                 lab: ScopedCASLabSession, receipts: ScopedPolicyReceiptStore,
                 preview_id: str):
        if (type(gate) is not TrustedWriteDispatcher or type(previews) is not ChangePreviewService
                or type(lab) is not ScopedCASLabSession or type(receipts) is not ScopedPolicyReceiptStore):
            raise TypeError("real_trusted_policy_and_scoped_components_required")
        if gate._previews is not previews or gate._vault is not lab.backup:
            raise ScopedPolicyError("trusted_preview_or_vault_graph_mismatch")
        if receipts.root in {lab.backup.root, lab.journal.root, lab.lock.root}:
            raise ScopedPolicyError("policy_receipts_must_have_distinct_private_directory")
        if type(preview_id) is not str or not preview_id:
            raise ScopedPolicyError("exact_registered_preview_required")
        self.gate, self.previews, self.lab, self.receipts = gate, previews, lab, receipts
        self.preview_id = preview_id
        self.reviewed_preview = previews.get(preview_id)
        self._prepared: str | None = None
        self._queued = False
        self._mutex = RLock()
        self._validate_exact(self.reviewed_preview)

    @property
    def general_studio_writes_enabled(self) -> bool:
        return False

    def _validate_exact(self, preview):
        intent = self.lab.intent
        if (preview.project_name != PROJECT or preview.target not in ALLOWED_TARGETS
                or preview.target != intent.target or preview.script_class != "ModuleScript"
                or preview.original_source != intent.expected_source
                or preview.proposed_source != intent.proposed_source
                or preview.expected_sha256 != intent.expected_sha256
                or preview.proposed_sha256 != intent.proposed_sha256
                or not preview.has_change or preview.diff_truncated
                or max(preview.original_bytes, preview.proposed_bytes) > 4096):
            raise ScopedPolicyError("reviewed_action_must_equal_exact_scoped_intent")
        intent.validate()

    def ensure_fresh_preview(self) -> bool:
        """Renew only an EXPIRED, unprepared, byte-identical reviewed action.

        Approval itself is not renewed: every fresh preview is checked against
        the live trusted action/plan review and current policy again.
        """
        with self._mutex:
            if self._prepared is not None or self._queued or self.lab.txid is not None:
                raise ScopedPolicyError("no_preview_renewal_after_preparation")
            try:
                self.previews.get(self.preview_id)
                return False
            except PreviewExpiredError:
                pass
            old = self.reviewed_preview
            if self.previews._previews.get(self.preview_id) != old:
                raise ScopedPolicyError("expired_reviewed_preview_was_replaced")
            read = self.lab.inspector.read_script(old.target, timeout=20)
            updated = self.previews.prepare(old.batch_id, old.action_id, read)
            equivalent = replace(updated,
                                 preview_id=old.preview_id,
                                 observation_request_id=old.observation_request_id,
                                 observed_at=old.observed_at,
                                 prepared_at=old.prepared_at,
                                 expires_at=old.expires_at)
            if (equivalent != old or updated.observation_request_id == old.observation_request_id
                    or updated.observed_at < old.prepared_at):
                raise ScopedPolicyError("source_target_or_reviewed_action_changed_during_renewal")
            self._validate_exact(updated)
            decision = self.gate.preflight(updated.preview_id, scope_id=None)
            if (decision.outcome != "eligible" or decision.review_status != "authorized"
                    or decision.action_fingerprint != old.action_fingerprint
                    or decision.policy_fingerprint != self.gate._policy.policy_fingerprint):
                raise ScopedPolicyError("renewed_preview_not_trusted_and_authorized")
            self.preview_id = updated.preview_id
            self.reviewed_preview = updated
            return True

    def _check(self) -> ScopedPolicyState:
        preview = self.previews.get(self.preview_id)
        self._validate_exact(preview)
        decision = self.gate.preflight(self.preview_id, scope_id=None)
        if (decision.outcome != "eligible" or decision.review_status != "authorized"
                or decision.preview_id != self.preview_id
                or decision.operation != "studio.replace_script_source"
                or decision.target != preview.target
                or decision.action_fingerprint != preview.action_fingerprint
                or decision.policy_fingerprint != self.gate._policy.policy_fingerprint):
            raise ScopedPolicyError("policy_or_explicit_action_review_not_authorized")
        return ScopedPolicyState(self.preview_id, preview.target, decision.outcome,
                                 preview.plan_fingerprint, preview.action_fingerprint,
                                 decision.policy_fingerprint)

    def status(self) -> ScopedPolicyState:
        with self._mutex:
            return self._check()

    def _fresh_read(self) -> None:
        preview = self.previews.get(self.preview_id)
        receipt = self.lab.inspector.read_script(preview.target, timeout=20)
        self.previews.dry_run_check(self.preview_id, receipt)
        self._check()

    def prepare(self) -> ScopedLabState:
        with self._mutex:
            if self._prepared is not None or self.lab.txid is not None:
                raise ScopedPolicyError("one_transaction_per_scoped_policy_session")
            self.ensure_fresh_preview()
            self._check()
            self._fresh_read()
            state = self.lab.prepare()  # Acquires OS lock, saves vault backup, journals BEFORE queue.
            self._prepared = state.transaction_id
            try:
                check = self._check()
                row = self.lab.journal.history(self._prepared)[-1]
                if row["state"] != "prepared" or row["target"] != "/".join(check.target):
                    raise ScopedPolicyError("prepared_transaction_identity_changed")
                receipt = self.receipts.save(
                    transaction_id=self._prepared, backup_id=row["backup_id"],
                    preview_id=self.preview_id, target=check.target,
                    expected_sha256=row["expected"], proposed_sha256=row["proposed"],
                    plan_fingerprint=check.plan_fingerprint,
                    action_fingerprint=check.action_fingerprint,
                    policy_fingerprint=check.policy_fingerprint,
                )
                self._verify_receipt(receipt)
                return state
            except BaseException:
                # Never produce a queued write without durable review evidence.
                # The existing journal has no 'prequeue-blocked' terminal state;
                # conservatively mark unknown and require read-only recovery.
                self.lab.close()
                raise

    def _verify_receipt(self, receipt: ScopedPolicyReceipt) -> None:
        if self._prepared is None or receipt.transaction_id != self._prepared:
            raise ScopedPolicyError("policy_receipt_does_not_match_transaction")
        preview = self.previews.get(self.preview_id)
        check = self._check()
        last = self.lab.journal.history(self._prepared)[-1]
        if (receipt.preview_id != self.preview_id or receipt.target != check.target
                or receipt.project != PROJECT or receipt.script_class != "ModuleScript"
                or receipt.backup_id != last["backup_id"]
                or receipt.expected_sha256 != preview.expected_sha256
                or receipt.proposed_sha256 != preview.proposed_sha256
                or receipt.expected_sha256 != last["expected"]
                or receipt.proposed_sha256 != last["proposed"]
                or receipt.plan_fingerprint != check.plan_fingerprint
                or receipt.action_fingerprint != check.action_fingerprint
                or receipt.policy_fingerprint != check.policy_fingerprint
                or receipt.review_status != "authorized"):
            raise ScopedPolicyError("durable_policy_receipt_does_not_match_current_trust")
        # This receipt binds to an actual existing independently loaded backup.
        loaded = self.lab.backup.load(last["backup_id"])
        if (loaded.original_source != self.lab.intent.expected_source
                or loaded.target != self.lab.intent.target
                or loaded.expected_sha256 != self.lab.intent.expected_sha256
                or loaded.proposed_sha256 != self.lab.intent.proposed_sha256):
            raise ScopedPolicyError("durable_backup_does_not_match_exact_source_change")

    def queue(self, confirmation: str) -> str:
        with self._mutex:
            if self._prepared is None or self._queued:
                raise ScopedPolicyError("prepared_one_shot_transaction_required")
            if not self.lab.lock.held or self.lab.txid != self._prepared:
                raise ScopedPolicyError("target_lock_or_transaction_mismatch")
            if self.lab.journal.history(self._prepared)[-1]["state"] != "prepared":
                raise ScopedPolicyError("transaction_no_longer_prepared")
            try:
                self._check()
                self._verify_receipt(self.receipts.load(self._prepared))
                self._fresh_read()
                self._check()
            except Exception as exc:
                self._queued = True
                self.lab.close()  # Journal UNKNOWN, NO command sent.
                raise ScopedPolicyError("authorization_or_source_revoked_before_queue") from exc
            request_id = self.lab.queue(confirmation)  # one-shot after another source read
            self._queued = True
            return request_id

    def progress(self) -> ScopedLabState:
        with self._mutex:
            if self._prepared is None:
                raise ScopedPolicyError("no_prepared_scoped_transaction")
            # Even after policy revocation, permit result reconciliation; never retry.
            return self.lab.progress()

    def close(self) -> None:
        with self._mutex:
            self.lab.close()
