# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 1 DISPOSABLE DYNAMIC SOURCE CAS LAB
# File: server/try_scoped_cas_lab.py
# Version: 0.1.0
# Purpose: Human-only exact two-target source review, off-Git backup, durable
#          journal, OS lock and separate localhost Studio CAS/readonly readback.
# Security: NOT a trusted production writer. No LLM/action/model dispatch.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path

from app.services.backup_vault import BackupVault
from app.services.change_preview_service import validate_script_receipt
from app.services.scoped_cas_lab_journal import ScopedLabJournal
from app.services.scoped_cas_lab_session import ScopedCASLabSession
from app.services.write_target_lock import StudioTargetLock
from app.tools.scoped_cas_transport import (
    ALLOWED_TARGETS, MAX_SOURCE_BYTES, ScopedCASIntent, LocalScopedCASTransport, PROJECT)
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
from app.tools.studio_inspection import StudioInspector
from datetime import datetime, timezone


def _source(path: str) -> str:
    original = Path(path).expanduser()
    if original.is_symlink() or any(parent.is_symlink() for parent in original.parents):
        raise ValueError("local_source_path_symlink_refused")
    p = original.absolute()
    if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError("local_proposed_file_missing_or_too_large")
    for parent in p.parents:
        if (parent / ".git").exists():
            raise ValueError("proposed_source_file_must_be_outside_git")
    return p.read_bytes().decode("utf-8", errors="strict")


def main():
    parser = argparse.ArgumentParser(description="DISPOSABLE-PLACE ONLY human-reviewed dynamic source CAS laboratory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--target", choices=["A", "B"])
    mode.add_argument("--audit", action="store_true")
    mode.add_argument("--recover", metavar="UUID")
    parser.add_argument("--proposed-file", help="UTF8 local proposed Luau source outside Git (only in target mode)")
    parser.add_argument("--enable-disposable-scoped-lab", action="store_true")
    parser.add_argument("--backup-dir", required=True)
    parser.add_argument("--journal-dir", required=True)
    parser.add_argument("--lock-dir", required=True)
    parser.add_argument("--acknowledge-old-session-stopped", action="store_true")
    parser.add_argument("--read-port", type=int, default=8765)
    parser.add_argument("--scoped-port", type=int, default=8767)
    args = parser.parse_args()
    if args.scoped_port != 8767:
        parser.error("Scoped Lab plugin requires the dedicated localhost port 8767")
    if args.target and not args.proposed_file:
        parser.error("--target requires --proposed-file")
    if not args.target and args.proposed_file:
        parser.error("--proposed-file is only supported with --target")
    vault = BackupVault(args.backup_dir)
    journal = ScopedLabJournal(args.journal_dir)
    lock_root = Path(args.lock_dir).expanduser().absolute()
    vault._directory()
    journal._root()
    from app.services.write_target_lock import _root
    _root(lock_root)
    if len({vault.root, journal.root, lock_root}) != 3:
        parser.error("backup, journal and lock directories must be distinct")
    if args.audit:
        rows = journal.audit()
        print("RobloxAI | SCOPED LAB OFFLINE AUDIT — NO Studio connection")
        for row in rows:
            print(row["txid"], row["target"], row["state"])
        unresolved = sum(row["state"] in {"prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "unknown", "plugin_failed", "observed_other"} for row in rows)
        print("Transactions:", len(rows), "| unresolved:", unresolved)
        return
    if args.recover and not args.acknowledge_old_session_stopped:
        parser.error("read-only recovery requires --acknowledge-old-session-stopped")
    if args.target and not args.enable_disposable_scoped_lab:
        print("LAB WRITE POLICY: BLOCKED. Explicit --enable-disposable-scoped-lab required.")
        print("No localhost servers, backups, journals or source writes started.")
        return
    proposed = _source(args.proposed_file) if args.target else None
    target = ALLOWED_TARGETS[0 if args.target == "A" else 1] if args.target else None
    if args.recover:
        row = journal.history(args.recover)[-1]
        target = tuple(row["target"].split("/"))
    assert target is not None
    lock = StudioTargetLock(lock_root, project=PROJECT, target=target)
    bridge = StudioBridge()
    read_listener = LocalStudioBridgeServer(bridge, port=args.read_port)
    scoped = LocalScopedCASTransport(port=args.scoped_port) if args.target else None
    active = None
    lock_recovery = False
    try:
        read_listener.start()
        if scoped:
            scoped.start()
        print("RobloxAI | STEP 18.5C PHASE 1 SCOPED CAS LAB — DISPOSABLE PLACE ONLY")
        print("No general/model Studio writes. Private token never paste in chat.")
        print("Read-only Bridge port:", read_listener.port)
        print("READ TOKEN:", bridge.pairing_token)
        if scoped:
            print("Scoped CAS Lab port:", scoped.port)
            print("SCOPED TOKEN:", scoped.coordinator.pairing_token_for_local_console_only)
        inspector = StudioInspector(bridge)
        if args.recover:
            print("Pair read-only Bridge; command: recover | exit. No writes possible.")
        else:
            print("Pair BOTH the read-only Bridge and separate SCOPED CAS LAB plugin.")
            print("Commands: status | inspect | prepare | queue | result | history | exit")
        while True:
            try:
                cmd = input("scoped-cas> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                break
            if cmd in {"exit", "quit"}:
                break
            try:
                if cmd == "status":
                    print("Read paired:", bridge.connected)
                    if scoped:
                        print("Scoped paired:", scoped.coordinator.status().paired)
                    print("Target lock held:", lock.held)
                    print("General Studio writes enabled: False")
                elif cmd == "inspect" and proposed is not None:
                    receipt = inspector.read_script(target, timeout=20)
                    original, digest, klass, _ = validate_script_receipt(
                        receipt, target, clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
                    intent = ScopedCASIntent.for_disposable_test(target, original, proposed)
                    if klass != "ModuleScript": raise ValueError("wrong_script_class")
                    print("TARGET:", "/".join(target))
                    print("Original hash:", digest)
                    print("Proposed hash:", intent.proposed_sha256)
                    print("=== FULL PROPOSED LUAU SOURCE (REVIEW) ===")
                    print(proposed)
                    print("=== END PROPOSED SOURCE ===")
                    print("No change has been authorized or queued.")
                elif cmd == "prepare" and proposed is not None:
                    if active is not None: raise ValueError("one_preparation_per_session")
                    receipt = inspector.read_script(target, timeout=20)
                    original, digest, klass, _ = validate_script_receipt(
                        receipt, target, clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
                    if klass != "ModuleScript": raise ValueError("wrong_script_class")
                    intent = ScopedCASIntent.for_disposable_test(target, original, proposed)
                    print("EXACT TARGET:", "/".join(intent.target))
                    print("EXPECTED HASH:", intent.expected_sha256)
                    print("PROPOSED HASH:", intent.proposed_sha256)
                    print("=== FULL SOURCE FOR EXPLICIT HUMAN REVIEW ===")
                    print(intent.proposed_source)
                    print("=== END SOURCE ===")
                    phrase = "REVIEW " + intent.proposed_sha256[:12].upper()
                    if input("Type " + phrase + " before backup and preparation: ") != phrase:
                        raise ValueError("source_review_not_confirmed")
                    active = ScopedCASLabSession(inspector=inspector, coordinator=scoped.coordinator,
                                                  backup=vault, journal=journal, lock=lock, intent=intent)
                    state = active.prepare()
                    print("Private backup and journal prepared:", state.transaction_id)
                    print("LOCK HELD:", state.lock_held)
                elif cmd == "queue" and active is not None:
                    phrase = active.intent.console_confirmation
                    typed = input("Type " + phrase + " to queue ONE reviewed source change: ")
                    request_id = active.queue(typed)
                    print("Queued request:", request_id)
                    print("In Studio review FULL source, type:", active.intent.studio_confirmation)
                    print("Then click Approve pending. NEVER auto-executes.")
                elif cmd == "result" and active is not None:
                    state = active.progress()
                    print("State:", state.state, "| lock held:", state.lock_held)
                    print("Readback hash:", state.observed_sha256)
                    if state.state == "unknown": print("UNKNOWN: do not retry. Exit, audit, recover read-only.")
                elif cmd == "history" and active and active.txid:
                    for row in journal.history(active.txid):
                        print(row["seq"], row["state"])
                elif cmd == "recover" and args.recover:
                    if lock_recovery: raise ValueError("read_only_recovery_already_attempted")
                    lock_recovery = True
                    lock.acquire()
                    try:
                        current = journal.history(args.recover)[-1]
                        if current["target"] != "/".join(target): raise ValueError("recovery_target_mismatch")
                        receipt = inspector.read_script(target, timeout=20)
                        _, digest, klass, _ = validate_script_receipt(
                            receipt, target, clock=lambda: datetime.now(timezone.utc), max_age_seconds=60)
                        if klass != "ModuleScript": raise ValueError("recovery_class_mismatch")
                        row = journal.reconcile(args.recover, digest, old_session_stopped=True)
                        print("Read-only observation:", row["state"])
                        print("Observed SHA-256:", digest)
                        print("NO source modified; no CAS queue sent.")
                    finally:
                        lock.release()
                else:
                    print("Unknown or unavailable command for this mode")
            except Exception as exc:
                code = str(exc)
                if len(code) > 80 or not code.replace("_", "").isalnum():code="details_hidden"
                print("BLOCKED/UNCERTAIN:", type(exc).__name__, code)
                print("No automatic retry. If queued/delivered, audit and reconcile manually.")
    finally:
        if active is not None:
            try:
                if active.lock.held and active.txid:
                    print("Transaction exit state:", active.status().state)
                active.close()
            except Exception as exc:
                print("WARNING: failed to finalize journal, treat any in-flight command as UNKNOWN:", type(exc).__name__)
        if scoped:
            scoped.stop()
        read_listener.close()
        print("Scoped CAS lab closed. Production Studio writes remain DISABLED.")

if __name__ == "__main__":
    main()
