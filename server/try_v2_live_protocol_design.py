# ============================================================================
# ROBLOXAI | STEP 18.5 NEXT V2 DESIGN CHECK CLI
# File: server/try_v2_live_protocol_design.py
# Version: 0.1.0
# Purpose: Validate fixed inert examples and print design findings only.
# Notes: No connection, installation, journal, source mutation or live options.
# ============================================================================
from __future__ import annotations
import argparse
import json
from offline_checks.v2_live_protocol_design import design_report


def main() -> int:
    parser = argparse.ArgumentParser(description='Offline checks of the next v2 protocol design')
    parser.add_argument('--pretty', action='store_true')
    args = parser.parse_args()
    print(json.dumps(design_report(), sort_keys=True, ensure_ascii=True,
                     allow_nan=False, indent=2 if args.pretty else None))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
