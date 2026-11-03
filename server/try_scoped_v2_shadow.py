# ============================================================================
# ROBLOXAI | STEP 18.5I3B MANUAL SHADOW CONNECTIVITY TOOL
# File: server/try_scoped_v2_shadow.py
# Version: 0.1.0
# Purpose: Offline status by default; manually opted-in connection-only lab.
# Security: No source commands, Studio edits, journals, fallback, or retries.
#           Never paste pairing secrets in chats/logs/source control.
# ============================================================================
from __future__ import annotations

import argparse
from app.tools.scoped_v2_shadow_transport import (
    DEFAULT_PORT, LocalV2ShadowTransport, V2ShadowCoordinator, V2ShadowError,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="V2 isolated shadow transport (NO source writes)")
    parser.add_argument("--serve-shadow", action="store_true", help="Manual opt-in to loopback-only shadow listener")
    parser.add_argument("--acknowledge-connection-only", action="store_true",
                        help="Required when serving; no command delivery exists")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    if not args.serve_shadow:
        print("ROBLOXAI I3B: DISABLED. No listening socket, queue, Studio or writes.")
        return 0
    if not args.acknowledge_connection_only:
        print("I3B BLOCKED: --acknowledge-connection-only required")
        return 2
    if args.port != DEFAULT_PORT:
        print("I3B BLOCKED: fixed isolated port required")
        return 2
    coordinator = V2ShadowCoordinator(shadow_enabled=True)
    try:
        server = LocalV2ShadowTransport(coordinator=coordinator, port=args.port)
    except (OSError, V2ShadowError) as error:
        print("I3B BLOCKED:", type(error).__name__)  # no token details
        return 2
    try:
        print("ROBLOXAI | V2 SHADOW CONNECTIVITY ONLY (NO SOURCE COMMANDS)")
        print("127.0.0.1:", server.port)
        print("Pair token is private: only enter directly into reviewed Studio shadow UI.")
        print("LOCAL PAIR TOKEN:", coordinator.pairing_token_for_local_console_only)
        print("No model/production writes; not Studio identity attestation.")
        server.start()
        # Privileged human console control only; never a server-side queue.
        while True:
            choice = input("shadow> ").strip().lower()
            if choice in {"exit", "stop"}:
                break
            if choice == "status":
                print("SHADOW STATUS:", coordinator.status())
            else:
                print("Only status | exit supported. No commands or writes exist.")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        server.close()
    print("Shadow closed; pairing credentials invalidated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
