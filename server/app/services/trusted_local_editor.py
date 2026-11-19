# ============================================================================
# ROBLOXAI | TRUSTED LOCAL STUDIO DISPATCHER
# File: server/app/services/trusted_local_editor.py
# Purpose: Registered preview -> backup/intent -> one-shot CAS -> fresh read.
# Security: Choice A only; no attestation/instant external revocation claim.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.services.trusted_write_dispatcher import TrustedWriteDispatcher
from app.services.autonomy_policy import PolicyRequest
from app.services.write_target_lock import StudioTargetLock
from app.storage.local_editor_journal import LocalEditorJournal, TERMINAL
from app.tools.local_editor_channel import EditorTicket, LocalEditorChannel
from app.tools.local_editor_contract import EditorError, canonical, source_digest
from app.tools.studio_inspection import StudioInspector


@dataclass(repr=False)
class PendingLocalEdit:
    transaction_id: str
    preview_id: str
    backup_id: str
    preview: object = field(repr=False)
    context: dict = field(repr=False)
    ticket: EditorTicket = field(repr=False)
    target_lock: StudioTargetLock = field(repr=False)

    def __repr__(self):
        return "PendingLocalEdit(<private registered operation>)"


@dataclass(frozen=True)
class LocalEditResult:
    transaction_id: str
    preview_id: str
    backup_id: str
    outcome: str
    code: str
    observed_sha256: str | None = None
    provenance: str = "trusted_local_plugin_readback"
    independently_attested: bool = False


class TrustedLocalEditor:
    """Actual editor dispatch, deliberately separate from the old simulator.

    Uses the same genuine policy/plan/action/review/preview/backup graph.
    Only a trusted caller can supply a scope ID. Delivery rechecks the gate;
    model JSON, peer reports and saved approvals cannot mint a capability.
    The target lock spans fresh read, backup, durable delivery and readback.
    """
    def __init__(self, gate, channel, journal, *, lock_dir):
        if (type(gate) is not TrustedWriteDispatcher or type(channel) is not LocalEditorChannel
                or type(journal) is not LocalEditorJournal or not channel.enabled):
            raise TypeError("real_enabled_local_editor_components_required")
        if gate._vault is None:
            raise EditorError("private_backup_vault_required")
        self.gate, self.channel, self.journal = gate, channel, journal
        self.inspector = StudioInspector(channel.bridge)
        self.lock_dir = Path(lock_dir).absolute()
        self._lock, self._pending, self._cancelled = RLock(), None, False
        self._retired, self._state_lock = False, RLock()

    def __repr__(self):
        return "TrustedLocalEditor(<registered actions; private source excluded>)"

    def _live(self, context):
        if self._cancelled:
            raise EditorError("editor_cancelled")
        self.gate.budget._check_live()
        if self.channel.binding() != context:
            raise EditorError("editor_binding_changed")

    def _guard(self, preview, context, scope_id):
        self.read_guard(preview.target, context)
        if self.gate._previews.get(preview.preview_id) != preview:
            raise EditorError("registered_preview_changed")
        if not self.channel.scope.permits(preview.project_name, preview.target, preview.script_class):
            raise EditorError("explicit_editor_scope_required")
        if (source_digest(preview.original_source) != preview.expected_sha256
                or source_digest(preview.proposed_source) != preview.proposed_sha256):
            raise EditorError("registered_source_changed")
        decision = self.gate.preflight(preview.preview_id, scope_id=scope_id)
        if decision.outcome != "eligible":
            raise EditorError("policy_or_review_blocks_edit")
        return decision

    def read_guard(self, target, context):
        self._live(context)
        if tuple(target) not in dict(self.channel.scope.targets):
            raise EditorError("selected_read_target_required")
        decision = self.gate._policy.evaluate(PolicyRequest("studio.read_script",
            self.channel.scope.project_name, tuple(target)))
        if decision.outcome != "unattended":
            raise EditorError("policy_blocks_source_read")

    def _state(self, transaction_id):
        rows = [r for r in self.journal.rows() if r["transaction_id"] == transaction_id]
        if len(rows) != 1:
            raise EditorError("owned_intent_missing")
        return rows[0]["state"]

    def _unknown(self, transaction_id, code):
        state = self._state(transaction_id)
        if state not in TERMINAL and state != "unknown":
            self.journal.transition(transaction_id, state, "unknown", code)

    def prepare(self, preview_id, *, scope_id=None):
        """Fresh source + private backup + durable intent before any offer.

        This method may wait on the read channel. Delivery's guard does not
        perform a network read, so the plugin can poll both channels without
        a read-wait/editor-poll deadlock. Studio's callback owns final CAS.
        """
        with self._lock:
            if self._pending is not None:
                raise EditorError("finish_current_edit_first")
            preview = self.gate._previews.get(preview_id)
            context = self.channel.binding()
            decision = self._guard(preview, context, scope_id)
            if any(r["preview_id"] == preview_id for r in self.journal.rows()):
                raise EditorError("preview_already_attempted")
            target_lock = StudioTargetLock(self.lock_dir, project=preview.project_name, target=preview.target)
            target_lock.acquire()
            transaction_id, begun = str(uuid4()), False
            try:
                if self.journal.unresolved(preview.project_name, preview.target):
                    raise EditorError("target_quarantined")
                fresh = self.inspector.read_script(preview.target, timeout=3,
                    check_live=lambda: self._guard(preview, context, scope_id))
                self.gate._previews.dry_run_check(preview_id, fresh)
                backup = self.gate._vault.save(preview)
                decision = self._guard(preview, context, scope_id)
                self.gate.budget.reserve_actions(1)
                self.journal.begin(transaction_id, preview, backup.backup_id, decision.policy_fingerprint,
                                   sha256(canonical(context).encode("ascii")).hexdigest())
                begun = True
                command = {"transaction_id": transaction_id, "request_id": str(uuid4()),
                           "context": context, "target": list(preview.target),
                           "instance_nonce": self.channel.bound_instance(preview.target, preview.script_class),
                           "class_name": preview.script_class, "project": preview.project_name,
                           "expected_sha256": preview.expected_sha256, "proposed_sha256": preview.proposed_sha256,
                           "expected_source": preview.original_source, "proposed_source": preview.proposed_source}
                ticket = self.channel.offer(command, deadline=self.channel._clock() + 5,
                    guard=lambda: self._guard(preview, context, scope_id),
                    before_delivery=lambda: self.journal.transition(transaction_id, "prepared", "delivered"))
                pending = PendingLocalEdit(transaction_id, preview_id, backup.backup_id, preview, context, ticket, target_lock)
                self._pending = pending
                return pending
            except BaseException:
                try:
                    if begun:
                        # A scheduling interruption after offer admission may
                        # have raced delivery; preserve durable uncertainty.
                        self._unknown(transaction_id, "preparation_interrupted")
                finally:
                    target_lock.release()
                raise

    def finish(self, pending, *, timeout=8):
        """A peer success alone never marks a transaction verified."""
        if type(timeout) not in (int, float) or not 0 < timeout <= 30:
            raise ValueError("bounded_editor_wait_required")
        with self._lock:
            if type(pending) is not PendingLocalEdit or pending is not self._pending:
                raise EditorError("owned_pending_edit_required")
        ticket = pending.ticket
        if not ticket.ready.wait(timeout):
            self.channel.close()
        with self._lock:
            if pending is not self._pending:
                raise EditorError("edit_closed_while_waiting")
            preview = pending.preview
            observed = None
            outcome, code = "unknown", "unverified_outcome"
            try:
                result = ticket.result or {"outcome": "unknown", "code": "result_missing"}
                if not ticket.delivered:
                    # Closing the channel on timeout prevents later delivery.
                    self.journal.transition(pending.transaction_id, "prepared", "not_delivered", "not_delivered")
                    outcome, code = "not_delivered", result["code"]
                elif result["outcome"] in {"applied", "conflict", "denied"}:
                    self.journal.transition(pending.transaction_id, "delivered", "peer_reported", result["code"])
                    self.read_guard(preview.target, pending.context)
                    fresh = self.inspector.read_script(preview.target, timeout=3,
                                                      check_live=lambda: self.read_guard(preview.target, pending.context))
                    if not fresh.success or fresh.script is None or fresh.script.class_name != preview.script_class:
                        raise EditorError("verification_read_failed")
                    observed = fresh.script.sha256
                    self._live(pending.context)
                    if (result["outcome"] == "applied" and observed == preview.proposed_sha256
                            and fresh.script.source == preview.proposed_source):
                        self.journal.transition(pending.transaction_id, "peer_reported", "verified", "verified_readback")
                        outcome, code = "verified", "verified_readback"
                    elif result["outcome"] in {"conflict", "denied"}:
                        self.journal.transition(pending.transaction_id, "peer_reported", "conflict", result["code"])
                        outcome, code = result["outcome"], result["code"]
                    else:
                        self._unknown(pending.transaction_id, "readback_mismatch")
                        code = "readback_mismatch"
                else:
                    self._unknown(pending.transaction_id, "unverified_outcome")
                    code = result["code"]
            except Exception:
                self._unknown(pending.transaction_id, "verification_unavailable")
                outcome, code = "unknown", "verification_unavailable"
            finally:
                try:
                    self.channel.finish(ticket)
                finally:
                    pending.target_lock.release()
                    self._pending = None
            return LocalEditResult(pending.transaction_id, pending.preview_id, pending.backup_id,
                                   outcome, code, observed)

    def cancel(self):
        # A retired graph must never close the channel now owned by a later
        # graph. This separate lock preserves immediate stop during finish().
        with self._state_lock:
            self._cancelled = True
            self.gate.cancel()
            if not self._retired:
                self.channel.close()

    def retire(self):
        """Permanently fence an idle graph without revoking the paired peer.

        The session serializes replacement. Pending/uncertain work cannot be
        retired, and every old preview still encounters its cancelled budget.
        Never wait behind an in-flight finish and then mistake it for idle.
        """
        with self._state_lock:
            if not self._lock.acquire(blocking=False):
                raise EditorError('editor_graph_busy')
            try:
                if self._retired or self._pending is not None or self.journal.unresolved():
                    raise EditorError('idle_resolved_editor_graph_required')
                self._cancelled, self._retired = True, True
                self.gate.cancel()
            finally:
                self._lock.release()

    def close(self):
        self.cancel()
        with self._lock:
            if self._pending is not None:
                pending = self._pending
                try:
                    if pending.ticket.delivered:
                        self._unknown(pending.transaction_id, "host_stopped")
                    else:
                        self.journal.transition(pending.transaction_id, "prepared", "not_delivered", "host_stopped")
                finally:
                    try:
                        self.channel.finish(pending.ticket)
                    finally:
                        pending.target_lock.release()
                        self._pending = None
