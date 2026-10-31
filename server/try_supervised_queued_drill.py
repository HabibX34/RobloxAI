# ============================================================================
# ROBLOXAI | STEP 18.5G2 SUPERVISED QUEUED LIVE DRILL PREFLIGHT CLI
# File: server/try_supervised_queued_drill.py
# Version: 0.1.0
# Purpose: Default-deny read-only offline readiness check + human runbook.
# Security: No Studio listener, CAS client, automatic kill, source mutation,
#          request queue/replay, journal reconciliation, or rollback.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path


def _parser():
    p = argparse.ArgumentParser(description='Step18.5G2 disposable Studio queued live drill: offline preflight only')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--guide', action='store_true')
    mode.add_argument('--preflight', action='store_true')
    p.add_argument('--target', choices=('A','B'), default='A')
    p.add_argument('--journal-dir')
    p.add_argument('--lock-dir')
    p.add_argument('--acknowledge-isolated-disposable-place', action='store_true')
    p.add_argument('--enable-offline-preflight', action='store_true')
    for forbidden in ('production-write','queue','requeue','reconcile','restore','kill-process'):
        p.add_argument('--'+forbidden, action='store_true', help='Always refused')
    return p


def _guide():
    print('ROBLOXAI | STEP 18.5G2 LIVE QUEUED DRILL — HUMAN SUPERVISION ONLY')
    print('This guide performs NO network, disk or Roblox Studio operation.')
    print('PRECONDITIONS: Windows G1 full regression passed; no unresolved target journal;')
    print('use a disposable Roblox place with ONLY allowlisted ServerStorage ModuleScripts.')
    print('1. Run G2 --preflight against existing private journal and lock directories.')
    print('2. In Studio, verify Target A/B source and that the SCOPED CAS lab plugin is paired')
    print('   only to the human-approved trusted-dispatch process, NOT a model agent.')
    print('3. Run existing try_trusted_scoped_dispatch.py; approve the exact plan/action.')
    print('   preview > plan_review > approve_plan > action_review > authorize_action')
    print('   > gate > bind > prepare > queue. Record printed UUID and QUEUE request ID.')
    print('4. CRITICAL: DO NOT type Studio WRITE phrase or click Approve pending.')
    print('   The Studio plugin may have polled even if the journal says queued.')
    print('5. Identify exact py.exe launcher AND python.exe worker from Windows process list:')
    print('   Get-CimInstance Win32_Process | Where-Object {')
    print('     $_.CommandLine -like "*try_trusted_scoped_dispatch.py*" } |')
    print('     Select-Object ProcessId,ParentProcessId,Name,CreationDate,CommandLine')
    print('   ONLY after visual identity verification, manually terminate that exact worker.')
    print('   NEVER kill unrelated Python processes or Roblox Studio.')
    print('6. DISABLE the old SCOPED CAS Studio plugin AND close/invalidate its pending')
    print('   approval UI. Operator must confirm it cannot execute old cached requests.')
    print('   Keep it disabled for all audit, readback and recovery operations.')
    print('7. Do not relaunch the write CLI. Do not requeue, approve, or delete .lock files.')
    print('8. Use existing try_queued_interruption_audit.py --audit (G1) with UUID, four')
    print('   private dirs, both shutdown acknowledgments and exact opt-in.')
    print('   If required, wait until the 190-second MINIMUM confirmation interval ends.')
    print('   Time passing does NOT independently prove pending plugin UI is gone.')
    print('9. Once G1 reports read_only_ready, use --observe --enable-readonly-bridge;')
    print('   pair ONLY read-only Bridge and complete ONE explicitly authorized source read.')
    print('   observed_expected means baseline is present NOW, not proof no earlier write.')
    print('   observed_desired / observed_other: STOP, preserve quarantine, investigate.')
    print('10. Only with observed_expected, no pending old UI and independent human review')
    print('    consider separate try_scoped_cas_lab.py --recover with fresh Studio read.')
    print('    G2/G1 NEVER clears quarantine; recovery logs are plugin-reported evidence.')
    print('No production/model writes, automatic retries, restores, or attestation.')


def main() -> int:
    a = _parser().parse_args()
    if any(getattr(a, x) for x in ('production_write','queue','requeue','reconcile','restore','kill_process')):
        print('G2 DRILL: BLOCKED. No write, queue, requeue, restore, reconcile or process-kill capability.')
        return 2
    if not a.preflight:
        _guide()
        return 0
    if not a.enable_offline_preflight or not a.acknowledge_isolated_disposable_place:
        print('G2 PREFLIGHT: BLOCKED. Explicit opt-in AND human disposable-place acknowledgment required.')
        return 2
    if not a.journal_dir or not a.lock_dir:
        print('G2 PREFLIGHT: BLOCKED. Existing private journal and lock roots required.')
        return 2

    from app.services.queued_live_supervision import QueuedLiveSupervisor
    from app.services.scoped_cas_lab_journal import ScopedLabJournal
    from app.services.write_target_lock import StudioTargetLock, _root
    from app.tools.scoped_cas_transport import ALLOWED_TARGETS, PROJECT

    journal = ScopedLabJournal(a.journal_dir)
    lock_root = Path(a.lock_dir).expanduser().absolute()
    journal._root(); _root(lock_root)
    if journal.root == lock_root:
        print('G2 PREFLIGHT: BLOCKED. Journal and lock directories must differ.')
        return 2
    target = ALLOWED_TARGETS[0 if a.target == 'A' else 1]
    lock = StudioTargetLock(lock_root, project=PROJECT, target=target)
    with lock:
        result = QueuedLiveSupervisor(journal=journal, lock=lock, target=target).preflight(
            disposable_place_acknowledged=True)
        print('ROBLOXAI | G2 QUEUED LIVE DRILL PREFLIGHT — OFFLINE ONLY')
        print('TARGET:', '/'.join(result.target), '| STATUS:', result.status)
        print('TRANSACTIONS:', result.transaction_count, '| TARGET SETTLED:', result.settled_target_count,
              '| TARGET UNRESOLVED:', result.unresolved_target_count,
              '| OTHER TARGET UNRESOLVED:', result.other_target_unresolved_count)
        print('INFORMATIONAL JOURNAL FINGERPRINT:', result.informational_fingerprint)
        print('STUDIO SOURCE CHECKED: False | INDEPENDENT STUDIO ATTESTATION: False')
        print('JOURNAL MODIFIED: False | QUEUE PERMITTED BY THIS TOOL: False | PRODUCTION WRITES: False')
        if result.status != 'manual_setup_only':
            print('G2 PREFLIGHT: BLOCKED. Resolve target journal quarantine through separately reviewed read-only recovery.')
            return 2
        print('G2 PREFLIGHT: TARGET JOURNAL CLEAR. Manual setup only; Studio identity, source and plugin status NOT verified.')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print('G2 PREFLIGHT: BLOCKED', type(exc).__name__)
        raise SystemExit(2)
