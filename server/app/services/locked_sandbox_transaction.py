# ============================================================================
# ROBLOXAI | STEP 18.5B TRANSACTION-LIFETIME SANDBOX WRITE LOCK
# File: server/app/services/locked_sandbox_transaction.py
# Version: 0.1.0
# Purpose: Hold the exact-target OS lock for the ENTIRE human-reviewed fixed
#          sandbox transaction: backup -> journal -> CAS -> readback -> final.
# Security: Fixed fixture ONLY. Never retries a mutation or breaks old locks.
#          A crashed OS lock is not clearance: unresolved journals fail closed.
# ============================================================================

from __future__ import annotations

from threading import RLock

from app.services.policy_bound_sandbox import PolicyBoundSandboxSession
from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxSessionResult
from app.services.write_target_lock import StudioTargetLock
from app.tools.studio_cas_lab_contract import SANDBOX_TARGET


class LockedTransactionError(RuntimeError):
    """The transaction lifecycle or cross-process ownership is unsafe."""


_PROJECT = "DISPOSABLE_SANDBOX_LAB_ONLY"
# The existing journal treats a crashed prepared/queued/delivered command as
# unresolved; these may NEVER be bypassed just because the OS lock is free.
_UNRESOLVED = frozenset({"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "unknown"})
# A failure report is not proof a Studio callback made no change. Such records
# require manual investigation before another locked write to this target.
_QUARANTINE = _UNRESOLVED | {"plugin_failed", "observed_other"}


class LockedSandboxTransaction:
    """Narrow opt-in wrapper around the *real* Step 18.4 policy-bound lab.

    Lock acquisition is before the *first* private backup, and lock release
    follows a durable terminal event or conservative unknown finalization.
    This wrapper cannot change the CAS source, target, or permission policy.

    A cross-process lock works only if ALL cooperating writers use the same
    lock directory and the same project identity. It does not lock Roblox
    Studio's human editor or a different plugin. Studio-side CAS is still
    required, and both authenticated plugin reports are not Studio identity
    attestation.
    """

    def __init__(self, policy_session: PolicyBoundSandboxSession,
                 lock: StudioTargetLock, journal: SandboxTransactionJournal) -> None:
        if (type(policy_session) is not PolicyBoundSandboxSession
                or type(lock) is not StudioTargetLock
                or type(journal) is not SandboxTransactionJournal):
            raise TypeError("real_policy_session_target_lock_and_journal_required")
        if lock.project != _PROJECT or lock.target != SANDBOX_TARGET:
            raise LockedTransactionError("lock_must_cover_exact_disposable_sandbox")
        if policy_session._lab._journal is not journal:
            raise LockedTransactionError("journal_must_match_policy_sandbox_session")
        if policy_session._prepared is not None:
            raise LockedTransactionError("cannot_wrap_prepared_transaction")
        self._policy = policy_session
        self._target_lock = lock
        self._journal = journal
        self._mutex = RLock()
        self._state = "new"
        self._transaction_id: str | None = None
        self._attempted = False

    @property
    def locked(self) -> bool:
        return self._target_lock.held

    @property
    def can_execute_general_studio_writes(self) -> bool:
        return False

    @property
    def transaction_id(self) -> str | None:
        return self._transaction_id

    def status(self):
        # The CLI may show a gate status before taking a filesystem lock,
        # but no backup, journal or transport queue occurs until prepare().
        return self._policy.status()

    def _reject_prior_unknown(self) -> None:
        # This scan MUST occur under the OS lock, not in an unguarded CLI
        # preflight. The earlier journal's own create() scan is defense in
        # depth against a crash between the scan and event persistence.
        if not self.locked:
            raise LockedTransactionError("prior_journal_scan_requires_held_os_lock")
        for txid in self._journal.list_ids():
            if self._journal.load(txid).state in _QUARANTINE:
                raise LockedTransactionError("prior_transaction_requires_manual_reconciliation")

    def prepare(self) -> SandboxSessionResult:
        with self._mutex:
            if self._attempted or self._state != "new":
                raise LockedTransactionError("one_locked_transaction_attempt_per_process")
            self._attempted = True
            self._target_lock.acquire()
            self._state = "locked"
            try:
                self._reject_prior_unknown()
                # Existing controller checks current trusted plan/action,
                # freshly reads Studio, saves source backup BEFORE queueing,
                # and writes the policy receipt + journal.
                result = self._policy.prepare()
                self._transaction_id = result.transaction_id
                if self._journal.load(self._transaction_id).state != "prepared":
                    raise LockedTransactionError("prepared_transaction_not_durable")
                self._state = "prepared"
                return result
            except BaseException:
                # If a transaction got as far as the journal, finalize it
                # conservatively BEFORE relinquishing the kernel lock. If
                # finalization fails, the next process must fail closed when
                # scanning that journal (or upon corrupt journal parse).
                if self._policy._lab._transaction_id is not None:
                    try:
                        self._policy.close_unfinished()
                    except BaseException:
                        pass
                self._state = "closed"
                self._target_lock.release()
                raise

    def queue(self, phrase: str) -> str:
        with self._mutex:
            if self._state != "prepared" or not self.locked:
                raise LockedTransactionError("locked_prepared_transaction_required")
            if self._journal.load(self._transaction_id).state != "prepared":
                raise LockedTransactionError("journal_no_longer_prepared")
            # Any failure after a durable queue_intent is always recovered via
            # a fresh read; do not call queue a second time.
            request_id = self._policy.queue(phrase)
            self._state = "queued"
            return request_id

    def progress(self) -> SandboxSessionResult:
        with self._mutex:
            if self._state not in {"prepared", "queued", "unknown"} or not self.locked:
                raise LockedTransactionError("transaction_not_active_under_lock")
            result = self._policy.progress()
            if result.transaction_id != self._transaction_id:
                raise LockedTransactionError("transaction_result_identity_mismatch")
            if result.state in {"verified", "blocked"}:
                # Terminal event has been durably recorded by the underlying
                # service before the lock is released. No automatic rollback.
                self._state = "closed"
                self._target_lock.release()
            elif result.state in {"unknown", "plugin_failed"}:
                self._state = "unknown"  # quarantine for this process
            return result

    def close(self) -> SandboxSessionResult | None:
        """End session conservatively; never dispatch CAS or retry.

        Kernel locks cannot survive process death. On orderly exit, persist
        the UNKNOWN marker first. On abrupt death, next process detects
        unfinished event by scanning the journal while holding the lock.
        """
        with self._mutex:
            if self._state == "closed":
                return None
            if not self.locked:
                self._state = "closed"
                return None
            try:
                result = self._policy.close_unfinished()
            finally:
                # Even when journal fsync fails, preserve the on-disk old
                # event and signal an error to the caller. A future process
                # will inspect it under lock rather than assume success.
                self._state = "closed"
                self._target_lock.release()
            return result

    def __enter__(self) -> "LockedSandboxTransaction":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
