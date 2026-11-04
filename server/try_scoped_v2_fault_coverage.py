# ============================================================================
# ROBLOXAI | STEP 18.5I3G OFFLINE FAULT COVERAGE REPORT CLI
# File: server/try_scoped_v2_fault_coverage.py
# Version: 0.1.0
# Purpose: Print reproducible, source-free I3F symbolic coverage to stdout.
# Security: NO Studio, HTTP, journal, subprocess, credentials, or report-file writes.
#           This CLI does NOT run pytest or provide executed test attestations.
# ============================================================================
from __future__ import annotations

import argparse
from app.services.scoped_v2_fault_coverage_report import (
    build_fault_coverage, canonical_fault_phase_matrix,
    exhaustive_three_event_matrix,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='Offline I3F symbolic coverage only; no Studio or source writes'
    )
    parser.add_argument('--suite', choices=('fault-phases', 'three-event-exhaustive'),
                        default='fault-phases')
    parser.add_argument('--pretty', action='store_true')
    args = parser.parse_args(argv)
    cases = (canonical_fault_phase_matrix() if args.suite == 'fault-phases'
             else exhaustive_three_event_matrix())
    report = build_fault_coverage(cases)
    print(report.to_json(pretty=args.pretty), end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
