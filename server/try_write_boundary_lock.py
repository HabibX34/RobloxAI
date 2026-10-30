# ============================================================================
# ROBLOXAI | STEP 18.5A TARGET LOCK SMOKE TEST (OFFLINE)
# File: server/try_write_boundary_lock.py
# Version: 0.1.0
# Purpose: Exercise OS-backed exact-target exclusion; NEVER connects to Studio.
# ============================================================================

from __future__ import annotations

import argparse
import time

from app.services.write_boundary_scope import ExactWriteScope
from app.services.write_target_lock import StudioTargetLock, TargetLockError


def main() -> None:
    parser = argparse.ArgumentParser(description="OFFLINE, non-executing lock smoke test")
    parser.add_argument("--lock-dir", required=True, help="existing private folder outside Git")
    parser.add_argument("--hold-seconds", type=float, default=0.0,
                        help="0-15 seconds to hold lock; use a second console to test conflict")
    args = parser.parse_args()
    if not 0 <= args.hold_seconds <= 15:
        parser.error("--hold-seconds must be 0..15")
    scope = ExactWriteScope(project="DISPOSABLE_SANDBOX_LAB_ONLY",
                            target=("ServerStorage", "RobloxAI_CAS_Sandbox"),
                            script_class="ModuleScript")
    print("RobloxAI | STEP 18.5A OFFLINE EXACT-TARGET LOCK", flush=True)
    print("Only checks the OS process lock; NO Studio connection, source or write APIs.", flush=True)
    try:
        with StudioTargetLock(args.lock_dir, project=scope.project, target=scope.target):
            print("LOCK HELD: exact sandbox project/target (no write permission)", flush=True)
            if args.hold_seconds:
                time.sleep(args.hold_seconds)
        print("LOCK RELEASED: persistent .lock file intentionally retained", flush=True)
    except TargetLockError as exc:
        print("LOCK DENIED:", str(exc), flush=True)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
