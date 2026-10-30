# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 1 OFFLINE SCOPED TARGET LOCK PROBE
# File: server/try_scoped_cas_lock.py
# Version: 0.1.0
# Purpose: A second PowerShell console can verify a scoped transaction holds
#          its own exact-target lock. No network, Studio or write capabilities.
# ============================================================================
from __future__ import annotations

import argparse
from time import sleep
from app.services.write_target_lock import StudioTargetLock, TargetLockError
from app.tools.scoped_cas_transport import ALLOWED_TARGETS, PROJECT


def main():
    p=argparse.ArgumentParser(description="OFFLINE only: scoped target kernel lock probe")
    p.add_argument('--lock-dir', required=True)
    p.add_argument('--target', required=True, choices=('A','B'))
    p.add_argument('--hold-seconds', type=int, default=0)
    args=p.parse_args()
    if not 0<=args.hold_seconds<=60:
        p.error('--hold-seconds must be between 0 and 60')
    lock=StudioTargetLock(args.lock_dir,project=PROJECT,
                          target=ALLOWED_TARGETS[0 if args.target=='A' else 1])
    try:
        lock.acquire()
    except TargetLockError as exc:
        print('SCOPED LOCK DENIED:', str(exc))
        return
    try:
        print('SCOPED LOCK HELD:', '/'.join(lock.target), flush=True)
        sleep(args.hold_seconds)
    finally:
        lock.release()
        print('SCOPED LOCK RELEASED (do not delete the persistent .lock file)')

if __name__=='__main__':
    main()
