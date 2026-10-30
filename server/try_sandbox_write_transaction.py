# ============================================================================
# ROBLOXAI | STEP 18.3 PRIVATE JOURNALED STUDIO CAS LAB
# File: server/try_sandbox_write_transaction.py
# Version: 0.1.1 (offline journal audit and repair guidance)
# Purpose: Dual-pair fixed sandbox lab demo with source backup, immutable
#          write-ahead journal, correlated result and independent readback.
# Security: Human only, disposable place only. NO model/general write path.
# ============================================================================

from __future__ import annotations

import argparse

from app.services.backup_vault import BackupVault
from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxWriteSession, inspect_after_restart
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
from app.tools.studio_inspection import StudioInspector
from app.tools.studio_sandbox_cas_transport import LocalSandboxCASTransport


def main() -> None:
    parser = argparse.ArgumentParser(description="DISPOSABLE TEST PLACE: durable sandbox CAS transaction lab")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--operation", choices=("apply", "restore"))
    group.add_argument("--recover", metavar="TRANSACTION_UUID")
    group.add_argument("--audit", action="store_true",
                       help="Offline/read-only journal audit; does not start any server or pair Studio")
    parser.add_argument("--acknowledge-old-session-stopped", action="store_true",
                        help="Required for read-only recovery after old plugin session stops")
    parser.add_argument("--backup-dir", required=True, help="existing private directory OUTSIDE Git")
    parser.add_argument("--journal-dir", required=True, help="existing private directory OUTSIDE Git")
    parser.add_argument("--read-port", type=int, default=8765)
    parser.add_argument("--lab-port", type=int, default=8766)
    args = parser.parse_args()
    if args.recover and not args.acknowledge_old_session_stopped:
        parser.error("Recovery requires --acknowledge-old-session-stopped and the 190-second safety interval")

    # Refuse source-vault or audit directories under Git or through symlinks
    # before opening either network listener. Do not auto-create directories.
    vault = BackupVault(args.backup_dir)
    journal = SandboxTransactionJournal(args.journal_dir)
    vault._directory()
    journal._root()
    if vault.root == journal.root:
        parser.error("backup and journal directories must be different")

    if args.audit:
        # This diagnostic must be runnable BEFORE pairing Studio and must not
        # require reopening a place. Display IDs and states only, not Lua,
        # backup contents, tokens or arbitrary raw journal JSON.
        ids = journal.list_ids()
        unresolved = []
        print("RobloxAI | OFFLINE READ-ONLY SANDBOX JOURNAL AUDIT")
        for identifier in ids:
            entry = journal.load(identifier)  # Strict hash-chain validation.
            if journal.needs_human_reconciliation(identifier):
                unresolved.append(entry)
                print("UNRESOLVED:", entry.transaction_id,
                      "| operation:", entry.operation, "| state:", entry.state)
        print("Transactions examined:", len(ids), "| unresolved:", len(unresolved))
        if unresolved:
            print("BLOCKED until each unresolved write has been inspected.")
            print("Stop the old CAS server and let its pending Studio window expire.")
            print("For each transaction, use --recover UUID --acknowledge-old-session-stopped")
            print("with the same PRIVATE backup/journal directories, then pair the READ-ONLY Bridge.")
            print("Recovery only observes source; it never queues another CAS command.")
        else:
            print("No unresolved journal transactions; a fresh session may be prepared")
            print("IF its exact source hash and all other preflight checks pass.")
        return

    bridge = StudioBridge()
    read_server = LocalStudioBridgeServer(bridge, port=args.read_port)
    lab_server = LocalSandboxCASTransport(port=args.lab_port) if args.operation else None
    session = None
    try:
        read_server.start()
        if lab_server is not None:
            lab_server.start()
            session = SandboxWriteSession(StudioInspector(bridge), lab_server.coordinator, vault, journal)
        print("RobloxAI | STEP 18.3 PRIVATE SANDBOX WRITE JOURNAL (LAB ONLY)")
        print("DISPOSABLE STUDIO PLACE ONLY: ServerStorage/RobloxAI_CAS_Sandbox")
        print("NO MODEL ACTIONS, NO ARBITRARY SCRIPTS, NO PRODUCTION WRITES")
        print("Pair normal READ-ONLY RobloxAI Bridge at 127.0.0.1:%d:" % read_server.port)
        print("READ-ONLY TOKEN:", bridge.pairing_token)
        if lab_server is not None:
            print("Pair SEPARATE Sandbox CAS Transport Lab at 127.0.0.1:%d:" % lab_server.port)
            print("CAS LAB TOKEN:", lab_server.coordinator.pairing_token_for_local_console_only)
        print("These secrets are temporary; never paste them into chat or GitHub.")
        if args.recover:
            print("RECOVERY MODE: read-only, cannot issue CAS requests.")
            print("Commands: status | recover | history | exit")
        else:
            print("Commands: status | prepare | queue | result | history | exit")
        while True:
            try:
                cmd = input("journal-cas> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nExiting; an in-flight request remains uncertain until verified.")
                break
            if cmd in {"exit", "quit"}:
                break
            try:
                if cmd == "status":
                    print("Read plugin paired:", bridge.connected)
                    if lab_server is not None:
                        s = lab_server.coordinator.status()
                        print("CAS plugin paired:", s.paired, "| transport:", s.state,
                              "| plugin outcome:", s.outcome)
                    if session is not None and session._transaction_id is not None:
                        e = journal.load(session._transaction_id)
                        print("Journal state:", e.state, "| transaction ID:", e.transaction_id)
                elif cmd == "prepare" and session is not None:
                    result = session.prepare(args.operation)
                    print("Prepared private backup + durable journal; no command queued.")
                    print("Transaction ID:", result.transaction_id, "| backup ID:", result.backup_id)
                    print("Expected hash:", result.expected_sha256)
                    print("Proposed hash:", result.proposed_sha256)
                elif cmd == "queue" and session is not None:
                    phrase = "APPLY SANDBOX" if args.operation == "apply" else "RESTORE SANDBOX"
                    typed = input(f"Type {phrase} to queue ONE sandbox action: ")
                    request_id = session.queue(typed)
                    print("Queued exact sandbox action:", request_id)
                    print("CONFIRM SEPARATELY in Studio's CAS Transport Lab input and click Approve pending.")
                elif cmd == "result" and session is not None:
                    result = session.progress()
                    print("Durable transaction status:", result.state)
                    print("Readback digest:", result.observed_sha256)
                    print("Independently attested:", result.independently_attested)
                    if result.state == "unknown":
                        print("UNKNOWN: do not retry. Restart in --recover read-only mode.")
                    elif result.state == "verified":
                        print("Verified by a SEPARATE paired-plugin source read; no independent Studio attestation.")
                elif cmd == "recover" and args.recover:
                    result = inspect_after_restart(StudioInspector(bridge), journal, vault, args.recover,
                                                   old_session_stopped=True)
                    print("Read-only recovery observation:", result.state)
                    print("Observed digest:", result.observed_sha256)
                    print("NO write, restore or retry was executed.")
                elif cmd == "history":
                    ident = args.recover if args.recover else session._transaction_id if session else None
                    if ident is None:
                        print("No transaction prepared in this session.")
                    else:
                        for item in journal.history(ident):
                            print(f"  #{item.seq}: {item.state} | reason: {item.reason}")
                else:
                    print("Unknown command for this mode; use status/prepare/queue/result/history/exit or recovery.")
            except Exception as exc:
                # No raw script, tokens or backup contents are displayed.
                detail = str(exc)
                # Only stable identifier-like errors may be shown. Never echo
                # untrusted plugin text, source, tokens or filesystem data.
                safe_detail = detail if (len(detail) <= 100 and detail.replace("_", "").isalnum()) else "details_hidden"
                print("Operation blocked or uncertain:", type(exc).__name__, safe_detail)
                if safe_detail in {"unresolved_prior_write_must_be_inspected",
                                   "unresolved_transaction_must_be_inspected_first"}:
                    print("Use --audit with the same private directories to list unresolved IDs.")
                    print("Reconcile each ID via --recover only AFTER the old session is stopped")
                    print("and its confirmation window has expired. Do not bypass the journal.")
                print("Do NOT retry any delivered or uncertain CAS request.")
    finally:
        if session is not None:
            try:
                s = session.close_unfinished()
                if s is not None and s.state == "unknown":
                    print("Journal marked UNKNOWN. Preserve transaction ID for read-only recovery:", s.transaction_id)
            except Exception as exc:
                print("WARNING: journal finalization failed; treat ALL in-flight writes as UNKNOWN:", type(exc).__name__)
        if lab_server is not None:
            lab_server.stop()
        read_server.close()
        print("Sandbox lab closed. Studio source was never modified by the Python process itself.")


if __name__ == "__main__":
    main()
