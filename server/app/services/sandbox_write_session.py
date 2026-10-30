# ============================================================================
# ROBLOXAI | AUTHENTICATED SANDBOX TRANSACTION + RECOVERY SESSION
# File: server/app/services/sandbox_write_session.py
# Version: 0.1.0 (development Step 18.3)
# Purpose: Bind the existing Studio read-only inspector, source BackupVault,
#          separate fixed-sandbox transport, and durable journal together.
# Security: NO general script writes, model actions, dynamic target/source,
#          silent retries, automatic rollback or production authorization.
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import uuid4

from app.services.backup_vault import BackupVault
from app.services.change_preview_service import (
    ChangeConflictError, PreviewError, ScriptChangePreview, validate_script_receipt,
)
from app.services.sandbox_transaction_journal import (
    JournalError, JournalEvent, SandboxTransactionJournal,
)
from app.tools.studio_cas_lab_contract import (
    APPLY_CONFIRMATION, RESTORE_CONFIRMATION, ORIGINAL_SHA256, PROPOSED_SHA256,
    ORIGINAL_SOURCE, PROPOSED_SOURCE, SANDBOX_TARGET,
)
from app.tools.studio_inspection import StudioInspector
from app.tools.studio_sandbox_cas_transport import SandboxCASCoordinator, SandboxTransportError


class SandboxWriteSessionError(RuntimeError):
    """No automatic retry or Studio mutation should follow this error."""


@dataclass(frozen=True)
class SandboxSessionResult:
    transaction_id: str
    state: str
    expected_sha256: str
    proposed_sha256: str
    observed_sha256: str | None
    backup_id: str
    plugin_reported: bool = True
    independently_attested: bool = False
    can_execute_general_studio_writes: bool = False
    automatic_retry_allowed: bool = False


class SandboxWriteSession:
    """Explicit, paired, human-operated sandbox lab. Studio plugin alone writes.

    Entry points enforce this ordering: read exact source -> off-Git durable
    backup -> durable prepared event -> fresh source read -> durable queue
    intent -> ONE fixed command -> plugin reports -> independent second
    authenticated *plugin-reported* read -> durable verified event.

    This is a laboratory integration, NOT authorization from Step 18's general
    TrustedWriteDispatcher; it cannot target arbitrary objects or source.
    """

    def __init__(self, inspector: StudioInspector, transport: SandboxCASCoordinator,
                 vault: BackupVault, journal: SandboxTransactionJournal) -> None:
        if (not isinstance(inspector, StudioInspector)
                or not isinstance(transport, SandboxCASCoordinator)
                or not isinstance(vault, BackupVault)
                or not isinstance(journal, SandboxTransactionJournal)):
            raise TypeError("Use real read-only inspector, isolated transport, backup vault and journal")
        self._inspector = inspector
        self._transport = transport
        self._vault = vault
        self._journal = journal
        self._transaction_id: str | None = None
        self._operation: str | None = None

    @staticmethod
    def _expected(operation: str) -> tuple[str, str, str, str, str]:
        if operation == "apply":
            return ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256, PROPOSED_SHA256, APPLY_CONFIRMATION
        if operation == "restore":
            return PROPOSED_SOURCE, ORIGINAL_SOURCE, PROPOSED_SHA256, ORIGINAL_SHA256, RESTORE_CONFIRMATION
        raise SandboxWriteSessionError("only_fixed_sandbox_apply_or_restore")

    def _read_exact(self, expected_sha256: str, expected_source: str) -> tuple[str, datetime, str]:
        """Recompute the digest from exact target/class, never trust a bare hash."""
        receipt = self._inspector.read_script(SANDBOX_TARGET, timeout=20)
        source, digest, class_name, when = validate_script_receipt(
            receipt, SANDBOX_TARGET, clock=lambda: datetime.now(timezone.utc),
            max_age_seconds=60,
        )
        if class_name != "ModuleScript" or digest != expected_sha256 or source != expected_source:
            raise ChangeConflictError("sandbox_changed_or_not_exact_expected_fixture")
        return source, when, receipt.request.request_id

    def prepare(self, operation: str) -> SandboxSessionResult:
        """Explicitly persist private source FIRST; never enqueue a mutation."""
        if self._transaction_id is not None:
            raise SandboxWriteSessionError("one_attempt_per_python_session")
        old, new, expected, proposed, _ = self._expected(operation)
        # Ensure an interrupted older transaction is investigated rather
        # than using a new session to repeat or cover up an unknown result.
        for identifier in self._journal.list_ids():
            if self._journal.needs_human_reconciliation(identifier):
                raise JournalError("unresolved_prior_write_must_be_inspected")
        source, observed_at, request_id = self._read_exact(expected, old)
        now = datetime.now(timezone.utc)
        ident = str(uuid4())
        # ScriptChangePreview is an inert *fixed laboratory* preview. It is
        # NOT a forged action authorization or Step 18 policy approval.
        preview = ScriptChangePreview(
            preview_id=ident, batch_id=ident, proposal_id=ident,
            step_id="SANDBOX_LAB", action_id="FIXED_CAS_LAB",
            project_name="DISPOSABLE_SANDBOX_LAB_ONLY",
            plan_fingerprint=expected, action_fingerprint=proposed,
            target=SANDBOX_TARGET, script_class="ModuleScript",
            expected_sha256=expected, proposed_sha256=proposed,
            original_source=source, proposed_source=new, unified_diff="[source hidden]",
            original_bytes=len(old.encode("utf-8")), proposed_bytes=len(new.encode("utf-8")),
            observation_request_id=request_id, observed_at=observed_at,
            prepared_at=now, expires_at=now + timedelta(seconds=120),
            provenance="paired-plugin-reported fixed sandbox lab; not Studio attestation",
        )
        backup = self._vault.save(preview)
        loaded = self._vault.load(backup.backup_id)
        if loaded.expected_sha256 != expected or loaded.original_source != old:
            raise SandboxWriteSessionError("private_backup_failed_integrity_check")
        event = self._journal.create(operation=operation, backup_id=backup.backup_id)
        self._transaction_id = event.transaction_id
        self._operation = operation
        return self._result(event)

    def queue(self, confirmation: str) -> str:
        """Require *fresh* evidence and local typed phrase before queueing.

        The plugin STILL requires typed confirmation within Studio itself.
        There is no HTTP endpoint for Python to queue a CAS command.
        """
        if self._transaction_id is None or self._operation is None:
            raise SandboxWriteSessionError("prepare_and_backup_first")
        old, _, expected, _, phrase = self._expected(self._operation)
        if type(confirmation) is not str or confirmation != phrase:
            raise SandboxWriteSessionError("local_human_confirmation_required")
        if self._journal.load(self._transaction_id).state != "prepared":
            raise SandboxWriteSessionError("one_shot_request_already_attempted")
        if not self._transport.status().paired:
            raise SandboxWriteSessionError("sandbox_transport_plugin_not_paired")
        # A new authenticated read is required immediately before the local
        # one-shot queue. It is NOT a substitute for plugin-side atomic CAS.
        self._read_exact(expected, old)
        self._journal.append(self._transaction_id, "queue_intent")
        try:
            request_id = self._transport.queue(self._operation, confirmation)
        except SandboxTransportError as exc:
            self._journal.append(self._transaction_id, "blocked", reason="local_queue_rejected")
            raise SandboxWriteSessionError("sandbox_queue_rejected") from exc
        # If power fails *here*, queue_intent survives, and recovery will
        # classify this action as UNKNOWN instead of resending it.
        self._journal.append(self._transaction_id, "queued", request_id=request_id)
        return request_id

    def _result(self, event: JournalEvent) -> SandboxSessionResult:
        return SandboxSessionResult(
            event.transaction_id, event.state, event.expected_sha256,
            event.proposed_sha256, event.observed_sha256, event.backup_id,
        )

    def progress(self) -> SandboxSessionResult:
        """Reconcile authenticated plugin report plus post-write readback.

        If Studio's report is missing, mismatched or readback fails, never
        assume success and NEVER issue the mutation again.
        """
        if self._transaction_id is None:
            raise SandboxWriteSessionError("no_prepared_transaction")
        current = self._journal.load(self._transaction_id)
        if current.state not in {"queued", "delivered", "plugin_succeeded"}:
            return self._result(current)
        status = self._transport.status()
        # A misrouted acknowledgement cannot advance an unrelated attempt.
        if status.transaction_id is not None and current.request_id is not None and status.transaction_id != current.request_id:
            current = self._journal.append(self._transaction_id, "unknown",
                                           reason="transport_request_identity_mismatch")
            return self._result(current)
        if current.state == "queued" and status.state in {"delivered", "finished", "unknown"}:
            current = self._journal.append(self._transaction_id, "delivered",
                                           request_id=status.transaction_id)
        if current.state == "queued" and status.state in {"expired", "idle"}:
            current = self._journal.append(self._transaction_id, "unknown", reason="command_not_confirmed")
        if current.state == "delivered":
            if status.state == "unknown" or status.state == "expired":
                current = self._journal.append(self._transaction_id, "unknown", reason="delivery_or_acknowledgement_uncertain")
            elif status.state == "finished":
                if status.outcome == "succeeded" and status.observed_sha256 == current.proposed_sha256:
                    current = self._journal.append(self._transaction_id, "plugin_succeeded",
                                                   observed_sha256=status.observed_sha256)
                else:
                    current = self._journal.append(self._transaction_id, "plugin_failed", reason="plugin_report_not_success",
                                                   observed_sha256=status.observed_sha256)
        if current.state == "plugin_succeeded":
            _, desired, _, proposed, _ = self._expected(current.operation)
            try:
                self._read_exact(proposed, desired)
            except Exception:
                # No retry of the write, even on transient read errors.
                current = self._journal.append(self._transaction_id, "unknown",
                                               reason="fresh_readback_missing_or_diverged")
            else:
                current = self._journal.append(self._transaction_id, "verified",
                                               reason="read_only_plugin_reports_desired_source",
                                               observed_sha256=proposed)
        return self._result(current)

    def close_unfinished(self) -> SandboxSessionResult | None:
        """Record conservative uncertainty BEFORE closing a delivered session."""
        if self._transaction_id is None:
            return None
        current = self._journal.load(self._transaction_id)
        if current.state in {"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded"}:
            current = self._journal.append(self._transaction_id, "unknown",
                                           reason="local_session_exited_without_final_result")
        return self._result(current)


def inspect_after_restart(inspector: StudioInspector, journal: SandboxTransactionJournal,
                          vault: BackupVault, transaction_id: str, *,
                          old_session_stopped: bool = False,
                          clock: Callable[[], datetime] | None = None) -> SandboxSessionResult:
    """READ ONLY recovery: classify fresh source; never dispatch restore/retry.

    Inspecting even an original fixture is NOT proof the previous mutation
    never happened: another human may already have restored it manually.
    """
    if not isinstance(inspector, StudioInspector) or not isinstance(journal, SandboxTransactionJournal) or not isinstance(vault, BackupVault):
        raise TypeError("real trusted recovery inputs required")
    if old_session_stopped is not True:
        raise SandboxWriteSessionError("explicit_old_session_shutdown_confirmation_required")
    history = journal.history(transaction_id)
    if history[-1].state in {"verified", "blocked", "plugin_failed", "observed_desired", "observed_expected", "observed_other"}:
        raise JournalError("transaction_already_final")
    at_risk = [item for item in history if item.state in {
        "queue_intent", "queued", "delivered", "plugin_succeeded"}]
    if at_risk:
        # The Studio CAS lab can retain a displayed pending command after
        # Python disconnects. Never classify the source and clear an unknown
        # transaction while that old human-confirmation window can be live.
        now = clock() if clock is not None else datetime.now(timezone.utc)
        if (not isinstance(now, datetime) or now.tzinfo is None or
                now.utcoffset() is None):
            raise SandboxWriteSessionError("trusted_recovery_clock_required")
        latest = datetime.fromisoformat(at_risk[-1].created_at)
        if now.astimezone(timezone.utc) < latest + timedelta(seconds=190):
            raise SandboxWriteSessionError("old_studio_confirmation_window_not_expired")
    record = journal.mark_unknown_after_restart(transaction_id)
    loaded = vault.load(record.backup_id)
    if (loaded.target != SANDBOX_TARGET or loaded.expected_sha256 != record.expected_sha256
            or loaded.proposed_sha256 != record.proposed_sha256):
        raise SandboxWriteSessionError("recovery_backup_metadata_mismatch")
    receipt = inspector.read_script(SANDBOX_TARGET, timeout=20)
    source, observed, klass, _ = validate_script_receipt(
        receipt, SANDBOX_TARGET, clock=lambda: datetime.now(timezone.utc), max_age_seconds=60,
    )
    if klass != "ModuleScript":
        raise SandboxWriteSessionError("recovery_target_class_mismatch")
    record = journal.record_observation(transaction_id, observed)
    return SandboxSessionResult(record.transaction_id, record.state,
                                record.expected_sha256, record.proposed_sha256,
                                record.observed_sha256, record.backup_id)
