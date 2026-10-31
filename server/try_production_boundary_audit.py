# ============================================================================
# ROBLOXAI | STEP 18.5E1 OFFLINE PRODUCTION-BOUNDARY AUDIT
# File: server/try_production_boundary_audit.py
# Version: 0.1.0
# Purpose: Read-only, exact-target locked review of past scoped transactions.
# Security: NO Studio bridge, no source mutation, no rollback, no model tools.
# ============================================================================
from __future__ import annotations

import argparse
from contextlib import ExitStack
from pathlib import Path

from app.services.scoped_transaction_audit import ScopedTransactionAuditor
from app.services.studio_identity_boundary import StudioIdentityClaim, assess_production_identity


TARGETS = (("ServerStorage", "RobloxAI_Scoped_Test_A"),
           ("ServerStorage", "RobloxAI_Scoped_Test_B"))


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OFFLINE, READ-ONLY boundary audit; NO production writes")
    p.add_argument("--backup-dir")
    p.add_argument("--journal-dir")
    p.add_argument("--policy-dir")
    p.add_argument("--lock-dir")
    p.add_argument("--transaction", help="Canonical journal transaction UUID; no source content")
    p.add_argument("--recovery-assess", action="store_true")
    p.add_argument("--old-session-stopped", action="store_true")
    p.add_argument("--rollback-assess", action="store_true")
    p.add_argument("--observed-sha256", help="USER-CLAIMED source digest, NOT an authenticated Studio read")
    p.add_argument("--identity-check", action="store_true")
    p.add_argument("--universe-id", type=int)
    p.add_argument("--place-id", type=int)
    p.add_argument("--reported-universe-id", type=int)
    p.add_argument("--reported-place-id", type=int)
    p.add_argument("--production-write", action="store_true", help="Always rejected: no production capability exists")
    return p


def main() -> int:
    args = _parser().parse_args()
    if args.production_write:
        print("PRODUCTION WRITES: BLOCKED. Step 18.5E1 has no writer or production capability.")
        return 2
    if args.identity_check:
        if any(v is None for v in (args.universe_id, args.place_id)):
            print("BLOCKED: exact expected universe/place IDs required")
            return 2
        claims = ()
        if args.reported_universe_id is not None or args.reported_place_id is not None:
            if args.reported_universe_id is None or args.reported_place_id is None:
                print("BLOCKED: incomplete plugin identity claim")
                return 2
            claims = (StudioIdentityClaim(args.reported_universe_id, args.reported_place_id, "local-report"),)
        decision = assess_production_identity(expected_universe_id=args.universe_id,
                                               expected_place_id=args.place_id,
                                               claims=claims)
        print("STUDIO IDENTITY:", decision.status, "|", decision.reason)
        print("INDEPENDENTLY ATTESTED:", decision.independently_attested)
        print("PRODUCTION WRITES ENABLED:", decision.production_writes_enabled)
        return 0
    if not all((args.backup_dir, args.journal_dir, args.policy_dir, args.lock_dir)):
        print("BLOCKED: all four off-Git private directories are required")
        return 2
    if (args.recovery_assess or args.rollback_assess) and not args.transaction:
        print("BLOCKED: exact --transaction UUID required for an assessment")
        return 2
    if args.rollback_assess and (args.recovery_assess or not args.observed_sha256):
        print("BLOCKED: rollback candidate needs --observed-sha256 and no recovery flag")
        return 2
    if args.observed_sha256 and not args.rollback_assess:
        print("BLOCKED: user-provided hash only belongs to --rollback-assess")
        return 2
    # Defer the imports and OS locks until we have rejected every write mode.
    from app.services.backup_vault import BackupVault
    from app.services.scoped_cas_lab_journal import ScopedLabJournal
    from app.services.scoped_policy_receipts import ScopedPolicyReceiptStore
    from app.services.write_target_lock import StudioTargetLock, _root
    from app.tools.scoped_cas_transport import PROJECT
    vault = BackupVault(args.backup_dir)
    journal = ScopedLabJournal(args.journal_dir)
    policy = ScopedPolicyReceiptStore(args.policy_dir)
    locks = Path(args.lock_dir).expanduser().absolute()
    vault._directory()
    journal._root()
    policy._root()
    _root(locks)
    if len({vault.root, journal.root, policy.root, locks}) != 4:
        print("BLOCKED: private roots must be distinct")
        return 2
    auditor = ScopedTransactionAuditor(journal=journal, backup=vault, policy_receipts=policy)
    # Acquire both exact-target cooperative kernel locks BEFORE reading the
    # journal. If any is busy, fail closed rather than printing a torn audit.
    with ExitStack() as stack:
        for target in TARGETS:
            stack.enter_context(StudioTargetLock(locks, project=PROJECT, target=target))
        if args.transaction:
            identifiers = [args.transaction]
        else:
            identifiers = [row["txid"] for row in journal.audit()]
        print("RobloxAI | 18.5E1 OFFLINE BOUNDARY AUDIT — NO Studio connection")
        print("General/model/production Studio writes: DISABLED")
        print("Kernel locks held during source-free audit: 2")
        for txid in identifiers:
            item = auditor.audit(txid)
            print("TX:", item.transaction_id, "|", item.target,
                  "|", item.last_state, "|", item.evidence,
                  "| recovery:", item.recovery, "| rollback:", item.rollback)
            if args.recovery_assess:
                state = auditor.recovery_assessment(txid,
                                                      old_session_stopped=args.old_session_stopped)
                print("RECOVERY ASSESSMENT:", state.status, state.reason,
                      "| remaining seconds:", state.seconds_remaining)
            if args.rollback_assess:
                phrase = "ASSESS " + item.proposed_sha256[:12].upper()
                typed = input("Type " + phrase + " for an INERT, NONEXECUTING assessment: ")
                state = auditor.rollback_assessment(txid, observed_sha256=args.observed_sha256,
                                                    human_confirmation=typed)
                print("ROLLBACK ASSESSMENT:", state.status, state.reason)
                print("This is NOT a verified Studio read or rollback permission.")
        print("TRANSACTIONS INSPECTED:", len(identifiers))
        print("INDEPENDENT STUDIO ATTESTATION: False")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Do not expose private backup paths, Luau source or authentication
        # material from exception objects in CLI output.
        print("AUDIT BLOCKED:", type(exc).__name__)
        raise SystemExit(2)
