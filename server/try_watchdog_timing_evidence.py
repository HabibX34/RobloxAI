# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 OFFLINE WATCHDOG TRACE ASSESSMENT CLI
# File: server/try_watchdog_timing_evidence.py
# Version: 0.1.0
# Purpose: Assess only source-free H2.2 Studio Output timing lines offline.
# Security: Read-only. No Studio, source, credentials, journal, queue or retry.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path
from app.services.watchdog_timing_evidence import (
    MAX_LOG_BYTES, WatchdogTimingError, assess_timing,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline only; paste only ROBLOXAI_H22_TIMING event lines")
    parser.add_argument("--trace-file", type=Path, required=True,
                        help="Manually curated, source-free trace file outside Git")
    parser.add_argument("--stop-before", required=True, help="Offset-aware Get-Date -Format o before worker stop")
    parser.add_argument("--stop-after", required=True, help="Offset-aware Get-Date -Format o after worker stop")
    for name in ("queue", "write", "reconcile", "retry", "rollback", "install-plugin"):
        parser.add_argument("--"+name, action="store_true", help="Denied")
    args = parser.parse_args(argv)
    if any(getattr(args, n) for n in ("queue", "write", "reconcile", "retry", "rollback", "install_plugin")):
        print("H2.2 TRACE BLOCKED: no Studio or journal mutation capability")
        return 2
    try:
        path = args.trace_file.expanduser().absolute()
        if (not path.is_file() or path.is_symlink() or
                any((parent / ".git").exists() or parent.is_symlink() for parent in path.parents)):
            raise WatchdogTimingError("trace_must_be_regular_file_outside_git")
        if path.stat().st_size > MAX_LOG_BYTES:
            raise WatchdogTimingError("trace_too_large")
        raw = path.read_text(encoding="utf-8-sig", errors="strict")
        assessment = assess_timing(raw, stop_before=args.stop_before, stop_after=args.stop_after)
    except (OSError, UnicodeError, WatchdogTimingError) as e:
        print("H2.2 TRACE BLOCKED:", type(e).__name__, str(e))
        return 2
    print("ROBLOXAI | H2.2 WATCHDOG TIMING EVIDENCE (OFFLINE)")
    print("ASSESSMENT:", assessment.status)
    print("REASON:", assessment.reason)
    print("PENDING AGE AT FAILURE (ms):", assessment.pending_age_at_probe_ms)
    print("REMAINING AT FAILURE (ms):", assessment.remaining_at_probe_ms)
    print("CONFIRMED STOP TO FAILURE (ms):", assessment.worker_stop_to_probe_ms)
    print("SOURCE MODIFIED: False | JOURNAL TOUCHED: False | STUDIO ATTESTED: False")
    print("Correlated timing is not atomic crash fencing or Luau callback validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
