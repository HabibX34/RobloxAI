# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 OFFLINE TIMING DIAGNOSTIC GENERATOR CLI
# File: server/try_scoped_plugin_h22_upgrade.py
# Version: 0.1.0
# Purpose: Validate and generate a separate source-free H2.2 plugin candidate.
# Security: No network, Studio, queue, install, source write, journal or retry.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path
from app.services.scoped_plugin_h22_upgrade import H22UpgradeError, run_h22_upgrade


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline-only H2.1 to H2.2 source-free timing instrumentation")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check input and output hashes without creating files")
    mode.add_argument("--generate-h22-plugin", action="store_true", help="Create only separate H2.2 source candidate")
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    for key in ("production-write", "queue", "apply", "reconcile", "rollback", "install-plugin", "start-dispatcher"):
        parser.add_argument("--" + key, action="store_true", help="Always denied")
    args = parser.parse_args(argv)
    if any(getattr(args, x) for x in ("production_write", "queue", "apply", "reconcile", "rollback", "install_plugin", "start_dispatcher")):
        print("H2.2 BLOCKED: no Studio connection, installation, queue or source write capability")
        return 2
    try:
        report = run_h22_upgrade(repository_root=args.repository_root, generate=args.generate_h22_plugin)
    except (H22UpgradeError, OSError, UnicodeError) as e:
        print("H2.2 BLOCKED:", type(e).__name__, str(e))
        return 2
    print("ROBLOXAI | H2.2 SOURCE-FREE WATCHDOG TIMING CANDIDATE")
    print("INPUT H2.1 SHA256:", report.input_sha256)
    print("OUTPUT H2.2 SHA256:", report.output_sha256)
    print("CANDIDATE FILE:", report.output_path)
    print("CREATED:", report.created, "| H2.1 MODIFIED:", report.h21_modified)
    print("STUDIO CONNECTED: False | PLUGIN INSTALLED: False | PRODUCTION WRITES: False")
    print("No actual Studio timing was observed. Do not install until separately approved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
