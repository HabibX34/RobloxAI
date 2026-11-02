# ============================================================================
# ROBLOXAI | STEP 18.5H2.1 OFFLINE DEADLINE FENCE GENERATOR CLI
# File: server/try_scoped_plugin_h21_upgrade.py
# Version: 0.1.0
# Purpose: Validate/generate distinct H2.1 scoped candidate without Studio.
# Security: No queue, write, install, model, rollback, or reconciliation.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path
from app.services.scoped_plugin_h21_upgrade import H21UpgradeError, run_h21_upgrade


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Offline-only exact H2->H2.1 scoped plugin hardening")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="Validate input and print candidate hashes; no file modification")
    actions.add_argument("--generate-h21-plugin", action="store_true", help="Create separate H2.1 candidate file only")
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    for flag in ("production-write", "queue", "apply", "reconcile", "rollback", "install-plugin"):
        parser.add_argument("--" + flag, action="store_true", help="Explicitly denied")
    args = parser.parse_args(argv)
    if any(getattr(args, k) for k in ("production_write", "queue", "apply", "reconcile", "rollback", "install_plugin")):
        print("H2.1 DENIED: no Studio access, write, queue, reconcile or install")
        return 2
    try:
        report = run_h21_upgrade(repository_root=args.repository_root,
                                generate=args.generate_h21_plugin)
    except (H21UpgradeError, OSError, UnicodeError) as exc:
        print("H2.1 UPGRADE BLOCKED:", type(exc).__name__, str(exc))
        return 2
    print("ROBLOXAI | H2.1 OFFLINE DEADLINE FENCE CANDIDATE")
    print("INPUT H2 SHA256:", report.h2_sha256)
    print("OUTPUT H2.1 SHA256:", report.h21_sha256)
    print("CANDIDATE FILE:", report.new_path)
    print("CREATED:", report.created, "| H2 MODIFIED:", report.h2_modified)
    print("STUDIO CONNECTED: False | PLUGIN INSTALLED: False | PRODUCTION WRITES: False")
    print("Review candidate and test offline; do NOT install before explicit supervised approval.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
