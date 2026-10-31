# ============================================================================
# ROBLOXAI | STEP 18.5G1 QUEUED ACKNOWLEDGEMENT-LOSS AUDIT CLI
# File: server/try_queued_interruption_audit.py
# Version: 0.1.0
# Purpose: Human-supervised source-free queued-incident inspection, with an
#          OPTIONAL one-shot read-only Bridge under the existing target lock.
# Security: Default deny; no CAS listener, journal append, write, retry or
#          automated reconciliation. Requires old CAS plugin DISABLED.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path


def _parser():
    p = argparse.ArgumentParser(description='Step18.5G1 queued incident audit, disposable place only')
    m = p.add_mutually_exclusive_group()
    m.add_argument('--guide', action='store_true', help='Print preparation-only runbook; no I/O')
    m.add_argument('--audit', action='store_true', help='Inspect one previous queued incident')
    p.add_argument('--target', choices=('A', 'B'), default='A')
    p.add_argument('--transaction')
    for d in ('backup', 'journal', 'policy', 'lock'):
        p.add_argument('--'+d+'-dir')
    p.add_argument('--acknowledge-old-session-stopped', action='store_true')
    p.add_argument('--acknowledge-old-cas-plugin-disabled', action='store_true')
    p.add_argument('--enable-disposable-queued-audit', action='store_true')
    p.add_argument('--observe', action='store_true')
    p.add_argument('--enable-readonly-bridge', action='store_true')
    p.add_argument('--read-port', type=int, default=8765)
    p.add_argument('--production-write', action='store_true', help='Always denied')
    p.add_argument('--requeue', action='store_true', help='Always denied')
    p.add_argument('--reconcile', action='store_true', help='Always denied')
    return p


def _guide():
    print('ROBLOXAI | STEP 18.5G1 QUEUED INCIDENT — SAFE RUNBOOK')
    print('READ ONLY assessment tool. No Studio listener, file changes, CAS queue or retry by this guide.')
    print('FIRST: apply package and pass Windows full regression before considering a live experiment.')
    print('If doing a live exercise, use only the existing trusted-dispatch CLI with human approvals.')
    print('Queue once; DO NOT click Studio Approve pending / WRITE. Record the exact UUID.')
    print('Manually stop the verified Python worker PID (py.exe launcher and python.exe worker can differ).')
    print('Disable/close the prior SCOPED CAS plugin; ensure no outstanding approval UI may execute.')
    print('DO NOT delete lock files, relaunch write CLI, or attempt to replay queue.')
    print('Audit with exact target, transaction UUID, four existing private roots, two acknowledgements and explicit opt-in.')
    print('The 190-second confirmation window is a minimum grace period, NOT independent proof of plugin shutdown.')
    print('Only after ready, optionally start the read-only Bridge and inspect current source ONCE.')
    print('An expected/desired source match does not establish causality or independent Studio identity.')
    print('Reconciliation is a separate manual operation. This tool NEVER clears quarantine.')
    print('General/model/production Studio writes: DISABLED.')


def main() -> int:
    args = _parser().parse_args()
    if args.production_write or args.requeue or args.reconcile:
        print('QUEUED INCIDENT: BLOCKED. No write, retry, requeue or reconciliation capability.')
        return 2
    if not args.audit:
        if args.observe or args.transaction or args.enable_readonly_bridge:
            print('QUEUED INCIDENT: BLOCKED. --audit required for incident inspection.')
            return 2
        _guide()
        return 0
    if not args.enable_disposable_queued_audit:
        print('QUEUED AUDIT: BLOCKED. Explicit isolated opt-in required; no listener started.')
        return 2
    if not args.acknowledge_old_session_stopped or not args.acknowledge_old_cas_plugin_disabled:
        print('QUEUED AUDIT: BLOCKED. Old writer stopped AND old scoped CAS plugin disabled required.')
        return 2
    if not all((args.transaction, args.backup_dir, args.journal_dir, args.policy_dir, args.lock_dir)):
        print('QUEUED AUDIT: BLOCKED. Exact UUID and four existing private roots required.')
        return 2
    if args.observe and not args.enable_readonly_bridge:
        print('READBACK: BLOCKED. Separate explicit read-only Bridge opt-in required.')
        return 2
    if not 1 <= args.read_port <= 65535:
        print('QUEUED AUDIT: BLOCKED. Invalid read-only port.')
        return 2

    from app.services.backup_vault import BackupVault
    from app.services.scoped_cas_lab_journal import ScopedLabJournal
    from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
    from app.services.scoped_transaction_audit import ScopedTransactionAuditor
    from app.services.queued_interruption_guard import QueuedInterruptionGuard
    from app.services.write_target_lock import StudioTargetLock, _root
    from app.tools.scoped_cas_transport import PROJECT, ALLOWED_TARGETS

    backup = BackupVault(args.backup_dir)
    journal = ScopedLabJournal(args.journal_dir)
    policy = ScopedPolicyReceiptStore(args.policy_dir)
    root = Path(args.lock_dir).expanduser().absolute()
    backup._directory(); journal._root(); policy._root(); _root(root)
    if len({backup.root, journal.root, policy.root, root}) != 4:
        print('QUEUED AUDIT: BLOCKED. Private roots must be distinct.')
        return 2
    target = ALLOWED_TARGETS[0 if args.target == 'A' else 1]
    lock = StudioTargetLock(root, project=PROJECT, target=target)
    auditor = ScopedTransactionAuditor(journal=journal, backup=backup, policy_receipts=policy)
    with lock:
        guard = QueuedInterruptionGuard(auditor=auditor, lock=lock, txid=args.transaction, target=target)
        report = guard.assess(old_session_stopped=True, old_cas_plugin_disabled=True)
        print('ROBLOXAI | 18.5G1 QUEUED INCIDENT — READ ONLY')
        print('TX:', report.transaction_id, '| TARGET:', '/'.join(report.target))
        print('DURABLE:', report.durable_state, '| LAST QUEUE EVENT:', report.last_queue_event)
        print('AMBIGUITY:', report.ambiguity)
        print('READINESS:', report.status, '|', report.reason, '| WAIT SECONDS:', report.wait_seconds)
        print('REENTRY QUARANTINED:', report.reentry_quarantined, '| LOCK HELD:', report.lock_held)
        print('EVIDENCE FINGERPRINT:', report.evidence_fingerprint)
        print('STUDIO ATTESTED: False | JOURNAL MODIFIED: False | RETRY: False | PRODUCTION WRITES: False')
        if not args.observe:
            return 0
        if report.status != 'read_only_ready':
            print('READBACK: BLOCKED. Old confirmation window or quarantine has not cleared.')
            return 2
        from app.services.scoped_recovery_readback import ScopedRecoveryReadback
        from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
        from app.tools.studio_inspection import StudioInspector
        bridge = StudioBridge()
        listener = LocalStudioBridgeServer(bridge, port=args.read_port)
        try:
            listener.start()
            print('Read-only Bridge port:', listener.port)
            print('PRIVATE READ TOKEN:', bridge.pairing_token)
            print('Pair ONLY read-only Bridge. The previous scoped CAS plugin MUST remain disabled.')
            print('Commands: status | observe | exit')
            reader = ScopedRecoveryReadback(auditor=auditor, inspector=StudioInspector(bridge), lock=lock)
            attempted = False
            while True:
                try:
                    cmd = input('queued-readonly> ').strip().lower()
                except (KeyboardInterrupt, EOFError):
                    break
                if cmd in ('exit', 'quit'):
                    break
                if cmd == 'status':
                    print('READ PAIRED:', bridge.connected, '| LOCK:', lock.held,
                          '| CAS PLUGIN MUST REMAIN DISABLED | PRODUCTION WRITES: False')
                elif cmd == 'observe':
                    if attempted:
                        print('READBACK: BLOCKED. One read attempt per session.')
                        continue
                    attempted = True
                    phrase = 'OBSERVE ' + report.proposed_sha256[:12].upper()
                    typed = input('Type ' + phrase + ' to READ only (NOT RECONCILE/RETRY): ')
                    observed = guard.observe(reader=reader, old_session_stopped=True,
                                             old_cas_plugin_disabled=True, confirmation=typed)
                    print('OBSERVATION:', observed.observation, '| SOURCE HASH:', observed.observed_sha256)
                    print('INTERPRETATION:', observed.interpretation)
                    print('JOURNAL MODIFIED: False | REQUEUE: False | PRODUCTION WRITES: False')
                else:
                    print('Unknown command. status | observe | exit')
        finally:
            listener.close()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Never print secrets, source, paths or private source object repr.
        print('QUEUED INCIDENT: BLOCKED', type(exc).__name__)
        raise SystemExit(2)
