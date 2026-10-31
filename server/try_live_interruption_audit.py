# ============================================================================
# ROBLOXAI | STEP 18.5F2 LIVE INTERRUPTION READ-ONLY SUPERVISOR
# File: server/try_live_interruption_audit.py
# Version: 0.1.0
# Purpose: Print supervised live interruption procedure; inspect ONE durable
#          scoped incident after its writer has stopped. Optional fresh read.
# Security: No Studio CAS transport, no write or rollback API, no auto-kill.
#          Always explicitly opt in; never edits the user's journal.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path


def _parser():
    parser = argparse.ArgumentParser(description='Step18.5F2 supervised disposable-place live interruption; no writer')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--guide', action='store_true', help='Print safe manual interruption procedure; no I/O')
    mode.add_argument('--audit', action='store_true', help='Read-only audit of a stopped live transaction')
    parser.add_argument('--scenario', choices=('prepared', 'queued'), default='prepared')
    parser.add_argument('--target', choices=('A','B'), default='A')
    parser.add_argument('--transaction')
    parser.add_argument('--backup-dir')
    parser.add_argument('--journal-dir')
    parser.add_argument('--policy-dir')
    parser.add_argument('--lock-dir')
    parser.add_argument('--acknowledge-old-session-stopped', action='store_true')
    parser.add_argument('--enable-disposable-interruption-audit', action='store_true')
    parser.add_argument('--observe', action='store_true', help='Start only read-only Bridge after audit gates pass')
    parser.add_argument('--enable-readonly-bridge', action='store_true')
    parser.add_argument('--read-port', type=int, default=8765)
    parser.add_argument('--production-write', action='store_true', help='Always refused')
    return parser


def _guide(scenario):
    print('ROBLOXAI | 18.5F2 SUPERVISED INTERRUPT — DISPOSABLE PLACE ONLY')
    print('No Studio connection, backend listener or local file operation by this guide.')
    print('Use ONLY try_trusted_scoped_dispatch.py with existing human approvals.')
    print('Create distinct disposable proposed source; keep original backup private.')
    print('Start the trusted dispatch CLI in PowerShell window A; pair read-only and scoped CAS plugins.')
    print('Review preview, approve plan, review and authorize exact action, gate, bind, prepare.')
    print('Record the *printed* transaction UUID and target; confirm TARGET LOCK HELD: True.')
    if scenario == 'prepared':
        print('STOP POINT: immediately after prepare, BEFORE queue. No source change requested.')
    else:
        print('STOP POINT: immediately after queue but BEFORE any Studio WRITE approval.')
        print('UNSAFE IF APPROVED: a queued source may already be applied. Do not guess the outcome.')
    print('In window B, identify the EXACT Python PID for try_trusted_scoped_dispatch.py:')
    print('Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*try_trusted_scoped_dispatch.py*" } | Select-Object ProcessId,CommandLine')
    print('Visually verify the PID belongs to the SINGLE lab CLI instance, not Studio/Ollama.')
    print('ONLY THEN manually run: Stop-Process -Id <VERIFIED_LAB_CLI_PID> -Force')
    print('Never kill Roblox Studio, other plugins, or an unrelated Python process.')
    print('Do not restart the write CLI. In particular NEVER requeue the transaction.')
    print('Run this script with --audit, exact UUID, same private dirs, old-session acknowledgment and explicit opt-in.')
    print('If the audit shows a 190s window pending, wait for expiry and perform fresh READ-ONLY observation.')
    print('No journal finalization is performed; quarantine persists. Reconciliation is a separate reviewed procedure.')
    print('Production/model writes: False; independently attested Studio identity: False')


def main() -> int:
    args = _parser().parse_args()
    if args.production_write:
        print('PRODUCTION WRITES: BLOCKED. Step 18.5F2 has no production writer.')
        return 2
    if not args.audit:
        if args.observe or args.transaction:
            print('INTERRUPTION: BLOCKED. --audit required for transaction inspection')
            return 2
        _guide(args.scenario)
        return 0
    if not args.enable_disposable_interruption_audit:
        print('LIVE INCIDENT AUDIT: BLOCKED (explicit opt-in required; no server started)')
        return 2
    if not args.acknowledge_old_session_stopped:
        print('LIVE INCIDENT AUDIT: BLOCKED (human must stop old writer session first)')
        return 2
    if not all((args.transaction,args.backup_dir,args.journal_dir,args.policy_dir,args.lock_dir)):
        print('LIVE INCIDENT AUDIT: BLOCKED (exact UUID and four private directories required)')
        return 2
    if args.observe and not args.enable_readonly_bridge:
        print('READBACK: BLOCKED (explicit read-only Bridge opt-in required; no server started)')
        return 2
    if not 0 <= args.read_port <= 65535:
        print('READBACK: BLOCKED (invalid read-only Bridge port)')
        return 2

    # Import real components only AFTER default-deny; no write transport imported.
    from app.services.backup_vault import BackupVault
    from app.services.scoped_cas_lab_journal import ScopedLabJournal
    from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
    from app.services.scoped_transaction_audit import ScopedTransactionAuditor
    from app.services.live_interruption_guard import LiveInterruptionGuard
    from app.services.write_target_lock import StudioTargetLock, _root
    from app.tools.scoped_cas_transport import PROJECT, ALLOWED_TARGETS

    backup = BackupVault(args.backup_dir)
    journal = ScopedLabJournal(args.journal_dir)
    receipts = ScopedPolicyReceiptStore(args.policy_dir)
    lock_root = Path(args.lock_dir).expanduser().absolute()
    backup._directory(); journal._root(); receipts._root(); _root(lock_root)
    if len({backup.root, journal.root, receipts.root, lock_root}) != 4:
        print('LIVE INCIDENT AUDIT: BLOCKED (private directories must be separate)')
        return 2
    target = ALLOWED_TARGETS[0 if args.target == 'A' else 1]
    lock = StudioTargetLock(lock_root, project=PROJECT, target=target)
    auditor = ScopedTransactionAuditor(journal=journal, backup=backup, policy_receipts=receipts)
    with lock:
        guard = LiveInterruptionGuard(auditor=auditor, lock=lock,
                                     txid=args.transaction, target=target)
        report = guard.assess(old_session_stopped=True)
        print('ROBLOXAI | 18.5F2 LIVE INTERRUPTION AUDIT — READ ONLY')
        print('TARGET:', '/'.join(report.target), '| TX:', report.transaction_id)
        print('DURABLE STATE:', report.durable_state, '| EVIDENCE:', report.evidence)
        print('INCIDENT:', report.status, '|', report.reason)
        print('WAIT SECONDS:', report.wait_seconds)
        print('KERNEL LOCK HELD:', report.lock_held,
              '| JOURNAL REENTRY DENIED:', report.reentry_quarantined)
        print('EVIDENCE FINGERPRINT:', report.evidence_fingerprint)
        print('JOURNAL MODIFIED: False | INDEPENDENTLY ATTESTED: False | PRODUCTION WRITES: False')
        if not args.observe:
            return 0
        if report.status != 'read_only_ready':
            print('READBACK: BLOCKED (confirmation grace or recovery quarantine); no Bridge started')
            return 2
        from app.services.scoped_recovery_readback import ScopedRecoveryReadback
        from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
        from app.tools.studio_inspection import StudioInspector
        bridge = StudioBridge()
        listener = LocalStudioBridgeServer(bridge, port=args.read_port)
        try:
            listener.start()
            print('Read-only Bridge port:', listener.port)
            print('READ TOKEN:', bridge.pairing_token)
            print('Pair ONLY the existing read-only Bridge; do NOT pair/approve a CAS plugin.')
            print('Commands: status | observe | exit')
            reader = ScopedRecoveryReadback(auditor=auditor, inspector=StudioInspector(bridge), lock=lock)
            spent = False
            while True:
                try:
                    command = input('incident-readonly> ').strip().lower()
                except (EOFError, KeyboardInterrupt):
                    break
                if command in {'exit', 'quit'}:
                    break
                if command == 'status':
                    print('READ PAIRED:', bridge.connected, '| LOCK:', lock.held,
                          '| PRODUCTION WRITES: False')
                elif command == 'observe':
                    if spent:
                        print('READBACK: BLOCKED one observation per session')
                        continue
                    spent = True
                    phrase = 'OBSERVE ' + report.proposed_sha256[:12].upper()
                    typed = input('Type ' + phrase + ' to inspect ONLY (NOT restore): ')
                    observed = guard.observe(reader=reader, old_session_stopped=True,
                                             confirmation=typed)
                    print('OBSERVATION:', observed.observed_state, '| SOURCE HASH:', observed.observed_sha256)
                    print('JOURNAL MODIFIED: False | REQUEUE: False | PRODUCTION WRITES: False')
                else:
                    print('Unknown command; status | observe | exit')
        finally:
            listener.close()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        # No script source, private path or pairing token in failure messages.
        print('LIVE INCIDENT: BLOCKED', type(exc).__name__)
        raise SystemExit(2)
