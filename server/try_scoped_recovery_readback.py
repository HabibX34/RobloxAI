# ============================================================================
# ROBLOXAI | STEP 18.5E2 HUMAN-ONLY READBACK RECOVERY ASSESSMENT CLI
# File: server/try_scoped_recovery_readback.py
# Version: 0.1.0
# Purpose: Locked, freshly authenticated Studio read; NO journal mutation.
# Security: No scoped CAS plugin, no Studio writer, no automatic rollback.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Step 18.5E2 read-only crash recovery: disposable place only")
    mode = p.add_mutually_exclusive_group(required=False)
    mode.add_argument("--recovery-assess", action="store_true")
    mode.add_argument("--rollback-assess", action="store_true")
    p.add_argument("--transaction")
    p.add_argument("--backup-dir")
    p.add_argument("--journal-dir")
    p.add_argument("--policy-dir")
    p.add_argument("--lock-dir")
    p.add_argument("--acknowledge-old-session-stopped", action="store_true")
    p.add_argument("--enable-readonly-bridge", action="store_true")
    p.add_argument("--read-port", type=int, default=8765)
    p.add_argument("--production-write", action="store_true", help="Always refused")
    return p


def main() -> int:
    args = _parser().parse_args()
    if args.production_write:
        print("PRODUCTION WRITES: BLOCKED. Step 18.5E2 has no writer or production capability.")
        return 2
    if not (args.recovery_assess or args.rollback_assess):
        print("READBACK BLOCKED: explicit --recovery-assess or --rollback-assess required")
        return 2
    if not args.enable_readonly_bridge:
        print("READBACK BLOCKED: explicit --enable-readonly-bridge required; no server started")
        return 2
    if not args.acknowledge_old_session_stopped:
        print("READBACK BLOCKED: previous write session must be explicitly stopped")
        return 2
    if not all((args.transaction, args.backup_dir, args.journal_dir, args.policy_dir, args.lock_dir)):
        print("READBACK BLOCKED: transaction and four off-Git private directories required")
        return 2
    if not 0 <= args.read_port <= 65535:
        print("READBACK BLOCKED: invalid read-only Bridge port")
        return 2

    # Defer imports until after default-deny; no untrusted request can start
    # the read-only listener or create a Studio mutation endpoint.
    from app.services.backup_vault import BackupVault
    from app.services.scoped_cas_lab_journal import ScopedLabJournal
    from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
    from app.services.scoped_transaction_audit import ScopedTransactionAuditor
    from app.services.scoped_recovery_readback import ScopedRecoveryReadback
    from app.services.write_target_lock import StudioTargetLock, _root
    from app.tools.scoped_cas_transport import PROJECT
    from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
    from app.tools.studio_inspection import StudioInspector

    vault, journal, policy = (BackupVault(args.backup_dir), ScopedLabJournal(args.journal_dir),
                              ScopedPolicyReceiptStore(args.policy_dir))
    lock_dir = Path(args.lock_dir).expanduser().absolute()
    vault._directory()
    journal._root()
    policy._root()
    _root(lock_dir)
    if len({vault.root, journal.root, policy.root, lock_dir}) != 4:
        print("READBACK BLOCKED: all four private directories must be separate")
        return 2
    auditor = ScopedTransactionAuditor(journal=journal, backup=vault, policy_receipts=policy)
    audited = auditor.audit(args.transaction)
    target = tuple(audited.target.split("/"))
    lock = StudioTargetLock(lock_dir, project=PROJECT, target=target)
    with lock:  # Holds cooperating transaction lock through fresh read.
        audited = auditor.audit(args.transaction)
        if args.recovery_assess:
            ready = auditor.recovery_assessment(args.transaction, old_session_stopped=True)
            if ready.status != "read_only_assessment_only":
                print("RECOVERY READBACK BLOCKED:", ready.reason,
                      "| seconds remaining:", ready.seconds_remaining)
                return 2
        elif audited.last_state != "verified" or not audited.has_matching_policy_receipt:
            print("ROLLBACK READBACK BLOCKED: verified policy transaction required")
            return 2
        bridge = StudioBridge()
        listener = LocalStudioBridgeServer(bridge, port=args.read_port)
        try:
            listener.start()
            print("RobloxAI | STEP 18.5E2 READ-ONLY STUDIO RECOVERY")
            print("Target:", audited.target)
            print("Read-only Bridge port:", listener.port)
            print("READ TOKEN:", bridge.pairing_token)
            print("Pair ONLY existing read-only Bridge. Never paste token in chat.")
            print("NO CAS transport, source write, journal reconciliation or rollback exists in this CLI.")
            inspector = StudioInspector(bridge)
            reader = ScopedRecoveryReadback(auditor=auditor, inspector=inspector, lock=lock)
            print("Commands: status | observe | exit")
            used = False
            while True:
                try:
                    command = input("recovery-readonly> ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    break
                if command in {"exit", "quit"}:
                    break
                if command == "status":
                    print("Read paired:", bridge.connected,
                          "| target lock held:", lock.held,
                          "| production writes: False")
                elif command == "observe":
                    if used:
                        print("READBACK BLOCKED: one observation per process; restart only for a new assessment")
                        continue
                    used = True
                    if args.rollback_assess:
                        phrase = "ASSESS " + audited.proposed_sha256[:12].upper()
                        typed = input("Type " + phrase + " to ASSESS (NOT RESTORE): ")
                        report = reader.assess_verified_rollback(
                            args.transaction, old_session_stopped=True, confirmation=typed)
                        print("ROLLBACK:", report.status, report.reason,
                              "| observed hash:", report.observed_sha256)
                    else:
                        report = reader.observe_uncertain(args.transaction, old_session_stopped=True)
                        print("READBACK:", report.observation,
                              "| observed hash:", report.observed_sha256)
                        print("NEXT:", report.suggested_next_step)
                    print("INDEPENDENTLY ATTESTED: False")
                    print("JOURNAL MODIFIED: False | PRODUCTION WRITES: False")
                else:
                    print("Unknown command; supported: status | observe | exit")
        finally:
            listener.close()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Never leak private paths, Luau source, local tokens or OS metadata.
        print("READBACK BLOCKED:", type(exc).__name__)
        raise SystemExit(2)
