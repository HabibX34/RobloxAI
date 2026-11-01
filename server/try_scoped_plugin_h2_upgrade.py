# ============================================================================
# ROBLOXAI | H2 SCOPED STUDIO PLUGIN UPGRADE CLI
# File: server/try_scoped_plugin_h2_upgrade.py
# Version: 0.1.0
# Purpose: Generate opt-in disposable Studio plugin lease watchdog from V1.
# Security: Pure filesystem transformation, NEVER runs Studio/servers/writers.
# ============================================================================
from __future__ import annotations

import argparse
from pathlib import Path
from app.services.scoped_plugin_h2_upgrade import PluginUpgradeError, run_upgrade


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="H2 opt-in new scoped Luau plugin generator; no Studio connection")
    g = p.add_mutually_exclusive_group()
    g.add_argument('--check', action='store_true', help='Validate the original and show output fingerprint (default)')
    g.add_argument('--generate-h2-plugin', action='store_true', help='Create a new V2 file; does NOT install/enable it')
    p.add_argument('--repository-root', type=Path,
                   default=Path(__file__).resolve().parents[1])
    for option in ('production-write','queue','apply','reconcile','rollback','install-plugin'):
        p.add_argument('--'+option, action='store_true')
    args = p.parse_args(argv)
    if any(getattr(args, x.replace('-','_')) for x in
           ('production-write','queue','apply','reconcile','rollback','install-plugin')):
        print('H2 DENIED: no Studio writes, queue, rollback, reconciliation or automatic installation')
        return 2
    try:
        result = run_upgrade(repository_root=args.repository_root,
                             generate=args.generate_h2_plugin)
    except (PluginUpgradeError, OSError, UnicodeError) as exc:
        print('H2 UPGRADE BLOCKED:', type(exc).__name__)
        return 2
    print('ROBLOXAI | H2 SCOPED STUDIO PLUGIN LEASE WATCHDOG')
    print('ORIGINAL SHA256:', result.original_sha256)
    print('GENERATED SHA256:', result.generated_sha256)
    print('NEW FILE:', result.output_path)
    print('CREATED:', result.wrote_file, '| ORIGINAL MODIFIED:', result.modifies_v1)
    print('STUDIO CONNECTED: False | PLUGIN INSTALLED: False | PRODUCTION WRITES: False')
    print('Disable/uninstall the old V1 plugin before manually installing the H2 variant.')
    print('Live behavior and final-check/editor race still require disposable Studio testing.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
