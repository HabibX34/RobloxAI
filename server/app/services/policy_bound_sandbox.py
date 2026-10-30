# ============================================================================
# ROBLOXAI | STEP 18.4 POLICY-BOUND SANDBOX WRITE CONTROLLER
# File: server/app/services/policy_bound_sandbox.py
# Version: 0.1.1
# Purpose: Bind exact trusted Step 18 action/plan/review/policy evidence to
#          Step 18.3's journaled, fixed-fixture CAS sandbox transaction.
# Security: DISPOSABLE SANDBOX ONLY. No model-accessible API, general Studio
#           write permission, variable target/source, automatic retry/rollback.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass, replace
from threading import RLock

from app.services.change_preview_service import ChangePreviewService, PreviewExpiredError
from app.services.sandbox_write_session import SandboxWriteSession, SandboxSessionResult
from app.services.sandbox_policy_receipts import SandboxPolicyReceiptStore
from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.tools.studio_cas_lab_contract import (
    ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256, PROPOSED_SHA256, SANDBOX_TARGET,
)


class SandboxPolicyError(RuntimeError):
    """A trusted plan, action, policy, identity or sandbox constraint failed."""


@dataclass(frozen=True)
class SandboxPolicyStatus:
    preview_id: str
    outcome: str
    reason: str
    authorized: bool
    target: tuple[str, ...]
    policy_fingerprint: str
    action_fingerprint: str
    can_execute_general_studio_writes: bool = False


class PolicyBoundSandboxSession:
    """Single-use, explicitly reviewed bridge from trusted gate to CAS lab.

    This *is not* a new general purpose Studio writer. The only side effect is
    the existing fixed-fixture lab's user-confirmed operation. Revalidate the
    exact immutable registry source, target, plan and human consent twice;
    the existing lab itself makes fresh Studio reads and performs atomic CAS.
    Never expose this session or its references as an LLM callable tool.
    """

    def __init__(self, gate: TrustedWriteDispatcher, previews: ChangePreviewService,
                 lab: SandboxWriteSession, receipts: SandboxPolicyReceiptStore,
                 preview_id: str, operation: str) -> None:
        if type(gate) is not TrustedWriteDispatcher or type(previews) is not ChangePreviewService or type(lab) is not SandboxWriteSession or type(receipts) is not SandboxPolicyReceiptStore:
            raise TypeError("real_trusted_gate_preview_and_sandbox_session_required")
        if gate._previews is not previews or gate._vault is not lab._vault:
            raise SandboxPolicyError("trusted_registry_or_private_backup_vault_mismatch")
        if type(preview_id) is not str or not preview_id:
            raise SandboxPolicyError("exact_registered_preview_id_required")
        if operation not in ("apply", "restore") or type(operation) is not str:
            raise SandboxPolicyError("only_fixed_sandbox_apply_or_restore")
        try:
            reviewed_preview = previews.get(preview_id)
        except Exception as exc:
            raise SandboxPolicyError("unknown_or_stale_preview_id") from exc
        self._gate = gate
        self._previews = previews
        if receipts.root in (lab._journal.root, lab._vault.root):
            raise SandboxPolicyError("policy_receipts_must_be_separate_from_journal_and_backup")
        self._receipts = receipts
        self._lab = lab
        self._preview_id = preview_id
        # Retain the exact immutable source/diff the human is asked to review.
        # Renewal must NOT swap in a different proposal, source or target.
        self._reviewed_preview = reviewed_preview
        self._operation = operation
        self._prepared: str | None = None
        self._queued = False
        self._lock = RLock()

    @property
    def preview_id(self) -> str:
        """Current fresh ID; only this ID may be used for policy preflight."""
        return self._preview_id

    def ensure_fresh_preview(self) -> bool:
        """Renew an *expired* human-reviewed preview, not an approval.

        The original preview TTL stays 120 seconds. A new authenticated
        read must prove exactly the same source, class, target, immutable
        action and plan fingerprints. This is only available BEFORE a
        durable transaction exists; a queued/prepared write cannot be
        refreshed or reissued. Existing explicit approval is re-evaluated.
        """
        with self._lock:
            if self._prepared is not None or self._queued:
                raise SandboxPolicyError("cannot_renew_prepared_or_queued_transaction")
            try:
                self._previews.get(self._preview_id)
                return False
            except PreviewExpiredError:
                pass  # Re-read the FIXED sandbox and prove reviewed identity.
            old = self._reviewed_preview
            if self._previews._previews.get(self._preview_id) != old:
                raise SandboxPolicyError("reviewed_preview_was_replaced")
            fresh = self._lab._inspector.read_script(SANDBOX_TARGET, timeout=20)
            renewed = self._previews.prepare(old.batch_id, old.action_id, fresh)
            # All fields that a reviewer saw or that gate/backup binds must
            # remain byte-for-byte identical. Only receipt and TTL metadata
            # may change. No acceptance of different editor source.
            equivalent = replace(
                renewed,
                preview_id=old.preview_id,
                observation_request_id=old.observation_request_id,
                observed_at=old.observed_at,
                prepared_at=old.prepared_at,
                expires_at=old.expires_at,
            )
            if (
                equivalent != old
                or renewed.observation_request_id == old.observation_request_id
                or renewed.observed_at < old.prepared_at
            ):
                raise SandboxPolicyError("fresh_source_or_reviewed_action_changed")
            decision = self._gate.preflight(renewed.preview_id, scope_id=None)
            if (decision.outcome != "eligible"
                    or decision.review_status != "authorized"
                    or decision.action_fingerprint != old.action_fingerprint
                    or decision.target != SANDBOX_TARGET
                    or decision.policy_fingerprint != self._gate._policy.policy_fingerprint):
                raise SandboxPolicyError("renewed_preview_not_currently_authorized")
            self._preview_id = renewed.preview_id
            self._reviewed_preview = renewed
            return True

    def _check(self) -> SandboxPolicyStatus:
        # Step 18 preflight resolves everything from trusted registries; it
        # must NOT be replaced with an LLM string, an in-band token or an
        # older cached preflight object.
        preview = self._previews.get(self._preview_id)
        old, new, expected, proposed, _ = self._lab._expected(self._operation)
        if (
            preview.target != SANDBOX_TARGET
            or preview.script_class != "ModuleScript"
            or preview.original_source != old
            or preview.proposed_source != new
            or preview.expected_sha256 != expected
            or preview.proposed_sha256 != proposed
            or preview.diff_truncated
            or not preview.has_change
        ):
            raise SandboxPolicyError("unrecognized_or_unbound_sandbox_preview")
        decision = self._gate.preflight(self._preview_id, scope_id=None)
        if (
            decision.outcome != "eligible"
            or decision.operation != "studio.replace_script_source"
            or decision.target != SANDBOX_TARGET
            or decision.review_status != "authorized"
            or decision.preview_id != self._preview_id
            or decision.policy_fingerprint != self._gate._policy.policy_fingerprint
            or decision.action_fingerprint != preview.action_fingerprint
        ):
            raise SandboxPolicyError("trusted_policy_or_explicit_action_approval_not_eligible")
        # Restrict this *lab* to a literal test project, not any user's real
        # project. Future production policy must not inherit this override.
        if preview.project_name != "DISPOSABLE_SANDBOX_LAB_ONLY":
            raise SandboxPolicyError("wrong_disposable_project_identity")
        return SandboxPolicyStatus(
            preview_id=self._preview_id, outcome="eligible", reason="fixed_sandbox_only",
            authorized=True, target=SANDBOX_TARGET,
            policy_fingerprint=decision.policy_fingerprint,
            action_fingerprint=decision.action_fingerprint,
        )

    def status(self) -> SandboxPolicyStatus:
        with self._lock:
            return self._check()

    def prepare(self) -> SandboxSessionResult:
        """Check policies and latest Studio read *before* backing up source."""
        with self._lock:
            if self._prepared is not None:
                raise SandboxPolicyError("one_policy_bound_transaction_per_process")
            self.ensure_fresh_preview()
            self._check()
            # Cross-check fresh authenticated read against preview, including
            # receipt freshness and exact path/class/source SHA-256.
            receipt = self._lab._inspector.read_script(SANDBOX_TARGET, timeout=20)
            self._previews.dry_run_check(self._preview_id, receipt)
            self._check()
            result = self._lab.prepare(self._operation)
            self._prepared = result.transaction_id
            try:
                decision = self._check()
                preview = self._previews.get(self._preview_id)
                row = self._receipts.save(
                    transaction_id=result.transaction_id, operation=self._operation,
                    backup_id=result.backup_id, preview_id=self._preview_id,
                    plan_fingerprint=preview.plan_fingerprint,
                    action_fingerprint=decision.action_fingerprint,
                    policy_fingerprint=decision.policy_fingerprint,
                )
                self._verify_receipt(row)
            except Exception as exc:
                # The Studio command was never enqueued. Preserve an explicit
                # blocked event, not a successful or unjournaled attempt.
                self._lab._journal.append(result.transaction_id, "blocked",
                                          reason="policy_receipt_not_durable_or_review_changed")
                raise SandboxPolicyError("policy_receipt_not_durable_or_review_changed") from exc
            return result

    def _verify_receipt(self, row) -> None:
        event = self._lab._journal.load(self._prepared)
        preview = self._previews.get(self._preview_id)
        if (
            row.transaction_id != event.transaction_id
            or row.backup_id != event.backup_id
            or row.operation != self._operation
            or row.expected_sha256 != event.expected_sha256
            or row.proposed_sha256 != event.proposed_sha256
            or row.preview_id != self._preview_id
            or row.plan_fingerprint != preview.plan_fingerprint
            or row.action_fingerprint != preview.action_fingerprint
            or row.policy_fingerprint != self._gate._policy.policy_fingerprint
            or row.review_status != "authorized"
        ):
            raise SandboxPolicyError("policy_receipt_does_not_match_live_transaction")

    def queue(self, confirmation: str) -> str:
        """Revoke-before-queue => blocked journal, no Studio command sent."""
        with self._lock:
            if self._prepared is None:
                raise SandboxPolicyError("prepare_and_backup_first")
            if self._queued:
                raise SandboxPolicyError("one_shot_queue_already_invoked")
            state = self._lab._journal.load(self._prepared)
            if state.state != "prepared":
                raise SandboxPolicyError("transaction_no_longer_prepared")
            try:
                self._check()
                self._verify_receipt(self._receipts.load(self._prepared))
                receipt = self._lab._inspector.read_script(SANDBOX_TARGET, timeout=20)
                self._previews.dry_run_check(self._preview_id, receipt)
                self._check()
            except Exception as exc:
                # A denial at this point is known to be before delivery.
                self._lab._journal.append(self._prepared, "blocked", reason="policy_or_receipt_invalidated_before_queue")
                self._queued = True
                raise SandboxPolicyError("policy_or_fresh_source_invalidated_before_queue") from exc
            # Do NOT consume the attempt for mistyped local confirmation;
            # underlying CAS lab validates the exact phrase. No bypass.
            request_id = self._lab.queue(confirmation)
            self._queued = True
            return request_id

    def progress(self) -> SandboxSessionResult:
        with self._lock:
            if self._prepared is None:
                raise SandboxPolicyError("no_prepared_transaction")
            # Once delivered, changing policy must never suppress necessary
            # result reconciliation, nor cause an automatic repeat of a write.
            return self._lab.progress()

    def close_unfinished(self) -> SandboxSessionResult | None:
        with self._lock:
            return self._lab.close_unfinished()

    @property
    def can_execute_general_studio_writes(self) -> bool:
        return False
