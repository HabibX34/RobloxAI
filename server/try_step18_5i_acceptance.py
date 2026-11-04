# ============================================================================
# ROBLOXAI | STEP 18.5I COMBINED OFFLINE ACCEPTANCE CLI
# File: server/try_step18_5i_acceptance.py
# Version: 0.1.0
# Purpose: Print source integrity, symbolic coverage and real-class fake-peer
#          execution evidence together without opening any listening socket.
# Notes: Exit 0 = these offline checks passed; Windows acceptance still pending.
#        Exit 1 = missing/drifted source or failed offline execution.
# ============================================================================
from __future__ import annotations

import argparse
import json

from offline_checks.step18_5i_acceptance import build_acceptance


def main() -> int:
    parser = argparse.ArgumentParser(description='Step 18.5I offline candidate checks only')
    parser.add_argument('--pretty', action='store_true')
    args = parser.parse_args()
    result = build_acceptance()
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False,
                     indent=2 if args.pretty else None,
                     separators=None if args.pretty else (',', ':')))
    return 0 if result['offline_checks_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
