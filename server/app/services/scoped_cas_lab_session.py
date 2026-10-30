# ============================================================================
# ROBLOXAI | SCOPED CAS LAB LOCKED SOURCE TRANSACTION
# File: server/app/services/scoped_cas_lab_session.py
# Version: 0.1.0 (Step 18.5C / Phase 1)
# Purpose: Private backup + durable write-ahead journal + OS exact-target lock
#          around an explicitly human-reviewed DISPOSABLE scoped CAS command.
# Security: LAB ONLY. NOT Step18 trusted action/plan policy integration, not
#          production general writing, and never auto-retries/rolls back.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from datetime import datetime, timezone, timedelta
from difflib import unified_diff
from uuid import uuid4

from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ScriptChangePreview, validate_script_receipt
from app.services.scoped_cas_lab_journal import ScopedLabJournal, ScopedJournalError
from app.services.write_target_lock import StudioTargetLock
from app.tools.scoped_cas_transport import ScopedCASIntent, ScopedCASCoordinator, PROJECT
from app.tools.studio_inspection import StudioInspector

class ScopedLabSessionError(RuntimeError):
    """Session cannot safely proceed or its final state is not known."""

@dataclass(frozen=True)
class ScopedLabState:
    transaction_id: str | None
    state: str
    observed_sha256: str | None
    lock_held: bool
    independently_attested: bool = False


class ScopedCASLabSession:
    def __init__(self, *, inspector: StudioInspector, coordinator: ScopedCASCoordinator,
                 backup: BackupVault, journal: ScopedLabJournal,
                 lock: StudioTargetLock, intent: ScopedCASIntent):
        if (type(inspector) is not StudioInspector or type(coordinator) is not ScopedCASCoordinator
                or type(backup) is not BackupVault or type(journal) is not ScopedLabJournal
                or type(lock) is not StudioTargetLock or type(intent) is not ScopedCASIntent):
            raise TypeError("real_scoped_lab_components_required")
        intent.validate()
        if lock.project != PROJECT or lock.target != intent.target:
            raise ScopedLabSessionError("lock_must_match_exact_project_and_target")
        if backup.root in {journal.root, lock.root} or journal.root == lock.root:
            raise ScopedLabSessionError("private_storage_directories_must_be_distinct")
        self.inspector = inspector
        self.coordinator = coordinator
        self.backup = backup
        self.journal = journal
        self.lock = lock
        self.intent = intent
        self.txid: str | None = None
        self.state = "new"
        self._attempted = False
        self._request_id: str | None = None

    def _read(self, expected_source: str, expected_hash: str) -> tuple[str, str]:
        receipt = self.inspector.read_script(self.intent.target, timeout=20)
        source, digest, klass, _ = validate_script_receipt(
            receipt, self.intent.target, clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
        if klass != "ModuleScript" or source != expected_source or digest != expected_hash:
            raise ScopedLabSessionError("fresh_studio_source_does_not_match_expected")
        return digest, receipt.request.request_id

    def _preview(self, observed: str) -> ScriptChangePreview:
        intent = self.intent
        now = datetime.now(timezone.utc)
        left = intent.expected_source.splitlines(keepends=True)
        right = intent.proposed_source.splitlines(keepends=True)
        return ScriptChangePreview(
            preview_id=str(uuid4()), batch_id=str(uuid4()), proposal_id=str(uuid4()),
            step_id="SCOPED_TEST_ONLY", action_id="LOCAL_HUMAN_ONLY",
            project_name=PROJECT, plan_fingerprint=sha256(b"local_disposable_lab_not_trusted_plan").hexdigest(),
            action_fingerprint=intent.proposed_sha256, target=intent.target,
            script_class="ModuleScript", expected_sha256=intent.expected_sha256,
            proposed_sha256=intent.proposed_sha256,
            original_source=intent.expected_source, proposed_source=intent.proposed_source,
            unified_diff="".join(unified_diff(left, right, fromfile="expected", tofile="proposed")),
            original_line_count=len(left), proposed_line_count=len(right),
            original_bytes=len(intent.expected_source.encode("utf-8")),
            proposed_bytes=len(intent.proposed_source.encode("utf-8")),
            observation_request_id=observed, observed_at=now, prepared_at=now,
            expires_at=now+timedelta(minutes=2))

    def prepare(self) -> ScopedLabState:
        if self._attempted or self.state != "new":
            raise ScopedLabSessionError("one_scoped_transaction_per_process")
        self._attempted = True
        self.lock.acquire()
        self.state = "locked"
        try:
            self.journal.assert_clear("/".join(self.intent.target))
            if not self.coordinator.status().paired:
                raise ScopedLabSessionError("scoped_studio_plugin_not_paired")
            observed_digest, observation_request_id = self._read(self.intent.expected_source, self.intent.expected_sha256)
            if observed_digest != self.intent.expected_sha256:
                raise ScopedLabSessionError("authenticated_readback_hash_mismatch")
            backup = self.backup.save(self._preview(observation_request_id))
            loaded = self.backup.load(backup.backup_id)
            if (loaded.original_source != self.intent.expected_source
                    or loaded.target != self.intent.target
                    or loaded.expected_sha256 != self.intent.expected_sha256):
                raise ScopedLabSessionError("backup_reload_identity_mismatch")
            self.txid = self.journal.create(target="/".join(self.intent.target),
                                            expected=self.intent.expected_sha256,
                                            proposed=self.intent.proposed_sha256,
                                            backup_id=backup.backup_id)
            self.state = "prepared"
            return self.status()
        except BaseException:
            if self.txid is not None:
                try: self.journal.append(self.txid, "unknown")
                except BaseException: pass
            self.lock.release()
            self.state = "closed"
            raise

    def queue(self, typed: str) -> str:
        if self.state != "prepared" or not self.lock.held or self.txid is None:
            raise ScopedLabSessionError("locked_prepared_transaction_required")
        if type(typed) is not str or typed != self.intent.console_confirmation:
            raise ScopedLabSessionError("exact_human_queue_phrase_required")
        # Fresh inspection and exact hash check while kernel lock is held.
        self._read(self.intent.expected_source, self.intent.expected_sha256)
        if self.journal.history(self.txid)[-1]["state"] != "prepared":
            raise ScopedLabSessionError("already_queued_or_uncertain")
        self.journal.append(self.txid, "queue_intent")
        # Any interruption from here is uncertain, even if the queue call
        # failed to return. No retry is allowed in this process or a new one.
        self.state = "unknown"
        request_id = self.coordinator.queue_reviewed_from_local_cli(self.intent, typed)
        self._request_id = request_id
        self.journal.append(self.txid, "queued", request_id=request_id)
        self.state = "queued"
        return request_id

    def progress(self) -> ScopedLabState:
        if self.txid is None or not self.lock.held or self.state not in {"prepared", "queued", "unknown"}:
            raise ScopedLabSessionError("no_active_locked_transaction")
        last = self.journal.history(self.txid)[-1]
        if last["state"] in {"verified", "plugin_failed", "observed_other"}:
            return self.status()
        status = self.coordinator.status()
        if self._request_id and status.transaction_id != self._request_id:
            self.journal.append(self.txid, "unknown")
            self.state = "unknown"
        else:
            cur = last["state"]
            if cur == "queued" and status.state in {"delivered", "finished", "unknown"}:
                self.journal.append(self.txid, "delivered", request_id=self._request_id or "")
                cur = "delivered"
            if cur == "delivered":
                if status.state == "finished" and status.outcome == "succeeded" and status.observed_sha256 == self.intent.proposed_sha256:
                    self.journal.append(self.txid, "plugin_succeeded", request_id=self._request_id or "")
                    cur = "plugin_succeeded"
                elif status.state in {"finished", "unknown", "expired"}:
                    self.journal.append(self.txid, "unknown")
                    self.state = "unknown"
            if cur == "plugin_succeeded":
                try:
                    self._read(self.intent.proposed_source, self.intent.proposed_sha256)
                except Exception:
                    self.journal.append(self.txid, "unknown")
                    self.state = "unknown"
                else:
                    self.journal.append(self.txid, "verified")
                    self.state = "verified"
                    self.lock.release()
            elif cur in {"queue_intent", "queued"} and status.state in {"idle", "expired", "unknown"}:
                self.journal.append(self.txid, "unknown")
                self.state = "unknown"
        return self.status()

    def status(self) -> ScopedLabState:
        if self.txid is None:
            return ScopedLabState(None, self.state, None, self.lock.held)
        row = self.journal.history(self.txid)[-1]
        return ScopedLabState(self.txid, row["state"],
                              self.intent.proposed_sha256 if row["state"] == "verified" else None,
                              self.lock.held)

    def close(self) -> None:
        if not self.lock.held:
            return
        try:
            if self.txid is not None:
                row = self.journal.history(self.txid)[-1]
                if row["state"] in {"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded"}:
                    self.journal.append(self.txid, "unknown")
        finally:
            self.state = "closed"
            self.lock.release()
