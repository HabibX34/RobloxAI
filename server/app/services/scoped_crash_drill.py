# ============================================================================
# ROBLOXAI | STEP 18.5F1 ISOLATED CROSS-PROCESS CRASH DRILL
# File: server/app/services/scoped_crash_drill.py
# Version: 0.1.1 (atomic synthetic readiness publication)
# Purpose: Kill a subprocess after fsynced synthetic scoped journal transitions
#          and verify kernel lock release WITHOUT clearing journal quarantine.
# Security: NO Studio, NO backups, NO policy receipts, NO writes, NO retries.
#           Distinct private drill roots only. This is an instrumentation TEST.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4
import os
import subprocess
import sys
import time

DRILL_DIRECTORY_NAME = 'RobloxAI_Step18_5F_Drill'
PROJECT = 'DISPOSABLE_SCOPED_LAB_ONLY'
TARGETS = {
    'A': ('ServerStorage', 'RobloxAI_Scoped_Test_A'),
    'B': ('ServerStorage', 'RobloxAI_Scoped_Test_B'),
}
SCENARIOS = ('prepared', 'queue_intent', 'queued', 'delivered',
             'plugin_succeeded', 'plugin_failed', 'unknown')
OLD = sha256(b'-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }').hexdigest()
NEW = sha256(b'-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 99, drill = true }').hexdigest()

class CrashDrillError(RuntimeError):
    """Failed closed: never interpret a malformed drill as successful recovery."""


@dataclass(frozen=True)
class CrashDrillResult:
    target: str
    scenario: str
    transaction_id: str
    durable_state: str
    child_killed: bool
    target_lock_reacquired: bool
    reentry_denied: bool
    production_writes_enabled: bool = False
    journal_reconciled: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


def private_drill_root(root: str | Path) -> Path:
    """A known basename outside git/symlinks, never any user's live journal."""
    if not isinstance(root, (str, Path)) or not str(root).strip():
        raise CrashDrillError('explicit_disposable_drill_directory_required')
    path = Path(root).expanduser().absolute()
    if path.name != DRILL_DIRECTORY_NAME:
        raise CrashDrillError('reserved_disposable_drill_directory_name_required')
    for ancestor in (path, *path.parents):
        if ancestor.is_symlink() or (ancestor / '.git').exists():
            raise CrashDrillError('drill_must_remain_outside_git_and_symlinks')
    if path.exists() and not path.is_dir():
        raise CrashDrillError('invalid_drill_root')
    return path


def _modules():
    # Defer all dependency imports until opt-in + private path checks.
    from app.services.scoped_cas_lab_journal import ScopedLabJournal, ScopedJournalError
    from app.services.write_target_lock import StudioTargetLock, TargetLockError
    return ScopedLabJournal, ScopedJournalError, StudioTargetLock, TargetLockError


def _run_directory(root: Path, run_id: str) -> Path:
    try:
        if type(run_id) is not str or str(UUID(run_id)) != run_id:
            raise ValueError('noncanonical_uuid')
    except (ValueError, TypeError, AttributeError) as exc:
        raise CrashDrillError('invalid_synthetic_run_id') from exc
    return root / run_id


def _scenario_check(target: str, scenario: str) -> None:
    if type(target) is not str or target not in TARGETS:
        raise CrashDrillError('only_disposable_targets_A_or_B_allowed')
    if type(scenario) is not str or scenario not in SCENARIOS:
        raise CrashDrillError('unknown_synthetic_failure_point')


def _publish_ready_marker(run: Path, txid: str, scenario: str) -> None:
    """Expose readiness only after the entire marker has been flushed.

    The parent kills on the final filename's appearance. Creating that file
    before writing allowed termination between open/write/fsync on Windows.
    Stage exclusively in the same private run directory, flush, then publish
    with an atomic rename. Failed/partial staging remains diagnostic evidence.
    """
    staged = run / 'READY_SYNTHETIC_ONLY.pending'
    ready = run / 'READY_SYNTHETIC_ONLY'
    with staged.open('x', encoding='ascii', newline='\n') as stream:
        stream.write(txid + '\n' + scenario + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(staged, ready)


def child_run(*, root: str | Path, run_id: str, target: str, scenario: str) -> None:
    """Worker: make journal entries under lock, signal ready, await parent kill.

    NEVER use for existing transactions. There is intentionally NO backup ID
    in BackupVault: it is synthetic and cannot be mistaken for a recoverable
    real Studio transaction. The subprocess MUST be killed by the parent.
    """
    _scenario_check(target, scenario)
    parent = private_drill_root(root)
    run = _run_directory(parent, run_id)
    # Child may only operate on a parent-created private run directory.
    if not run.is_dir() or run.is_symlink():
        raise CrashDrillError('missing_precreated_drill_run_directory')
    journal_root, lock_root = run / 'journal', run / 'locks'
    if not journal_root.is_dir() or not lock_root.is_dir() or journal_root.is_symlink() or lock_root.is_symlink():
        raise CrashDrillError('missing_precreated_private_journal_or_lock_root')
    if any(journal_root.iterdir()) or (run / 'READY_SYNTHETIC_ONLY').exists():
        raise CrashDrillError('fresh_empty_synthetic_run_required')
    Journal, _, Lock, _ = _modules()
    journal = Journal(journal_root)
    lock = Lock(lock_root, project=PROJECT, target=TARGETS[target])
    lock.acquire()
    # Deliberately do NOT enter a context manager: parent kills this process.
    txid = journal.create(target='/'.join(TARGETS[target]), expected=OLD,
                          proposed=NEW, backup_id=str(uuid4()))
    request = str(uuid4())
    stages = {
        'prepared': (),
        'queue_intent': ('queue_intent',),
        'queued': ('queue_intent', 'queued'),
        'delivered': ('queue_intent', 'queued', 'delivered'),
        'plugin_succeeded': ('queue_intent', 'queued', 'delivered', 'plugin_succeeded'),
        'plugin_failed': ('queue_intent', 'queued', 'delivered', 'plugin_failed'),
        'unknown': ('queue_intent', 'queued', 'delivered', 'unknown'),
    }[scenario]
    for state in stages:
        journal.append(txid, state, request_id=request if state in {
            'queued', 'delivered', 'plugin_succeeded', 'plugin_failed'} else '')
    if journal.history(txid)[-1]['state'] != scenario:
        raise CrashDrillError('synthetic_journal_was_not_flushed')
    _publish_ready_marker(run, txid, scenario)
    # If the parent does not kill, worker eventually exits in failure state.
    time.sleep(45)
    os._exit(88)


def run_crash_drill(*, root: str | Path, target: str, scenario: str,
                    timeout_seconds: float = 12.0) -> CrashDrillResult:
    """Actually kill a worker holding the OS lock after a durable journal step.

    Never requeue or reconcile. A kernel lock is expected to become available
    after the worker dies while the durable journal still blocks re-entry.
    """
    _scenario_check(target, scenario)
    if type(timeout_seconds) not in (int, float) or not 1 <= timeout_seconds <= 30:
        raise CrashDrillError('invalid_crash_drill_timeout')
    root_path = private_drill_root(root)
    root_path.mkdir(mode=0o700, parents=True, exist_ok=True)
    # UUID prevents collision and never opens another user's transaction.
    run_id = str(uuid4())
    run = _run_directory(root_path, run_id)
    run.mkdir(mode=0o700)
    (run / 'journal').mkdir(mode=0o700)
    (run / 'locks').mkdir(mode=0o700)
    cmd = [sys.executable, '-m', 'app.services.scoped_crash_drill', '--worker',
           '--root', str(root_path), '--run-id', run_id, '--target', target,
           '--scenario', scenario]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    ready = run / 'READY_SYNTHETIC_ONLY'
    try:
        deadline = time.monotonic() + timeout_seconds
        while not ready.is_file() and time.monotonic() < deadline:
            if proc.poll() is not None:
                raise CrashDrillError('worker_exited_before_synthetic_journal_ready')
            time.sleep(0.04)
        if not ready.is_file():
            raise CrashDrillError('worker_did_not_reach_synthetic_crash_point')
        # Worker still owns the kernel lock at the point of termination.
        if proc.poll() is not None:
            raise CrashDrillError('worker_died_before_parent_termination')
        # Confirm the child ACTUALLY owns the target's kernel lock before kill.
        _, _, Lock, LockError = _modules()
        competing = Lock(run / 'locks', project=PROJECT, target=TARGETS[target])
        try:
            with competing:
                raise CrashDrillError('competing_lock_was_not_denied_during_child_lifetime')
        except LockError:
            pass
        proc.kill()  # TerminateProcess on Windows, SIGKILL on POSIX.
        proc.communicate(timeout=timeout_seconds)
        if proc.returncode == 0:
            raise CrashDrillError('worker_was_not_forcibly_terminated')
        Journal, JournalError, Lock, _ = _modules()
        journal = Journal(run / 'journal')
        scanned = journal.audit()
        if len(scanned) != 1 or scanned[0]['state'] != scenario:
            raise CrashDrillError('durable_journal_state_did_not_survive_kill')
        txid = scanned[0]['txid']
        if ready.read_text(encoding='ascii').splitlines() != [txid, scenario]:
            raise CrashDrillError('worker_ready_marker_does_not_match_journal')
        lock = Lock(run / 'locks', project=PROJECT, target=TARGETS[target])
        with lock:
            if journal.history(txid)[-1]['state'] != scenario:
                raise CrashDrillError('cross_process_journal_recheck_failed')
            try:
                journal.assert_clear('/'.join(TARGETS[target]))
            except JournalError:
                denied = True
            else:
                raise CrashDrillError('dangerously_allowed_reentry_after_crash')
        return CrashDrillResult('/'.join(TARGETS[target]), scenario, txid,
                                scenario, True, True, denied)
    finally:
        if proc.poll() is None:
            proc.kill()
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description='Step18.5F: actual child process kill in isolated synthetic lab ONLY')
    p.add_argument('--root', required=True)
    p.add_argument('--target', choices=['A', 'B'], required=True)
    p.add_argument('--scenario', choices=SCENARIOS, required=True)
    p.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--run-id', help=argparse.SUPPRESS)
    p.add_argument('--enable-disposable-crash-drill', action='store_true')
    a = p.parse_args()
    if a.worker:
        if not a.run_id:
            p.error('worker_requires_private_run_id')
        child_run(root=a.root, run_id=a.run_id, target=a.target, scenario=a.scenario)
        return 88
    if not a.enable_disposable_crash_drill:
        print('CRASH DRILL: BLOCKED (explicit isolated opt-in required; no files or servers touched)')
        return 2
    try:
        r = run_crash_drill(root=a.root, target=a.target, scenario=a.scenario)
    except Exception as exc:
        print('CRASH DRILL BLOCKED:', type(exc).__name__)
        return 2
    print('ISOLATED CRASH VERIFIED:', r.target, '|', r.scenario)
    print('KERNEL LOCK REACQUIRED:', r.target_lock_reacquired)
    print('DURABLE REENTRY DENIED:', r.reentry_denied)
    print('STUDIO CONNECTED: False | JOURNAL RECONCILED: False | PRODUCTION WRITES: False')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
