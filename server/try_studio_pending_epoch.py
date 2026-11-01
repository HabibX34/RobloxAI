# ============================================================================
# ROBLOXAI | STEP 18.5H1 OFFLINE STALE PENDING COMMAND DEMONSTRATOR
# File: server/try_studio_pending_epoch.py
# Version: 0.1.0
# Purpose: Simulate a new local Studio session invalidating old queued claims.
# Security: NO Studio/plugin/network I/O; NO actual pending-command invalidation
#          in existing Studio plugin. Never prints secret session epoch.
# ============================================================================
from __future__ import annotations

import argparse
from hashlib import sha256
from uuid import uuid4

from app.services.studio_pending_epoch import PendingEpochGuard, SessionEpochError


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="OFFLINE Studio epoch guard contract, NO Studio connection")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--scenario", choices=("disconnect", "restart", "replay", "expired", "wrong-place"),
                   default="disconnect")
    p.add_argument("--target", choices=("A", "B"), default="A")
    p.add_argument("--production-write", action="store_true")
    p.add_argument("--studio-apply", action="store_true")
    p.add_argument("--requeue", action="store_true")
    p.add_argument("--reconcile", action="store_true")
    args = p.parse_args(argv)
    if args.production_write or args.studio_apply or args.requeue or args.reconcile:
        print("H1 DENIED: no write, plugin approval, requeue or reconciliation capability")
        return 2
    if not args.demo:
        print("H1 DENIED: explicit --demo required. No Studio or network access.")
        return 2
    tick = [100.0]
    old = PendingEpochGuard(expected_universe_id=123, expected_place_id=456, clock=lambda:tick[0])
    if args.scenario == "wrong-place":
        try:
            old.pair(session_label="disposable_session_01", universe_id=123, place_id=999)
        except SessionEpochError:
            print("OFFLINE H1: wrong plugin-reported place rejected")
        else:
            raise AssertionError("mismatched_claim_accepted")
        return 0
    session = old.pair(session_label="disposable_session_01", universe_id=123, place_id=456)
    target = ("ServerStorage", "RobloxAI_Scoped_Test_" + args.target)
    first = sha256(b"-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 1 }").hexdigest()
    second = sha256(b"-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 8 }").hexdigest()
    request = str(uuid4())
    old.queue(request_id=request, target=target, expected_sha256=first,
              proposed_sha256=second, session_label=session.session_label, epoch_id=session.epoch_id)
    old.delivered(request_id=request, session_label=session.session_label, epoch_id=session.epoch_id)
    if args.scenario == "expired":
        tick[0] += 31
    elif args.scenario == "restart":
        old = PendingEpochGuard(expected_universe_id=123, expected_place_id=456, clock=lambda:tick[0])
    elif args.scenario == "disconnect":
        old.revoke("server_stopped")
    elif args.scenario == "replay":
        old.inspect_pending(request_id=request, target=target, expected_sha256=first,
                            proposed_sha256=second, session_label=session.session_label, epoch_id=session.epoch_id)
    try:
        old.inspect_pending(request_id=request, target=target, expected_sha256=first,
                            proposed_sha256=second, session_label=session.session_label, epoch_id=session.epoch_id)
    except SessionEpochError:
        print("OFFLINE H1: stale pending command refused | scenario:", args.scenario)
        print("PRODUCTION WRITES: False | STUDIO CONNECTED: False | REAL PLUGIN PATCHED: False")
        return 0
    raise AssertionError("stale_command_not_refused")


if __name__ == "__main__":
    raise SystemExit(main())
