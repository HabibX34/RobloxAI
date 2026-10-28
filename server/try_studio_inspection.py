# -----------------============================-----------------
# ROBLOXAI | LIVE READ-ONLY STUDIO INSPECTION PREVIEW
# File: server/try_studio_inspection.py
# Version: 0.1.0  (development Step 14)
# Description: Interactive developer-only local inspection of a paired
#              Roblox Studio plugin with NO edits, code execution or writes.
# -----------------============================-----------------

from __future__ import annotations
# Permit modern type annotations while remaining import-safe.

import argparse
# Optional override for the localhost port (default 8765).

from app.tools.studio_bridge import (
    LocalStudioBridgeServer, StudioBridge, StudioBridgeError,
)
# Reuse exactly the authenticated, loopback-only Step 13 bridge.

from app.tools.studio_contract import StudioProtocolError
# Display invalid paths/operations as safe validation errors.

from app.tools.studio_inspection import StudioInspector
# Trusted developer-only facade for correlated plugin read results.


def target_from_text(value: str) -> tuple[str, ...]:
    """Split a path into literal Instance names (NOT Luau expressions)."""
    # Slashes are separators. Roblox Instance names containing slashes are
    # unsupported by this safe protocol version.
    return tuple(value.split("/"))


def display(receipt) -> None:
    """Show confirmed protocol validation without overclaiming Studio proof."""
    print("Protocol result:", receipt.response.status)
    print("Paired transport authenticated:", receipt.transport_authenticated)
    print("Independently verified Roblox target:", receipt.independently_verified)
    if not receipt.success:
        print("Reported plugin error:", receipt.error.code, receipt.error.message)
        return
    if receipt.hierarchy:
        data = receipt.hierarchy
        print("Plugin-reported hierarchy nodes:", len(data.nodes))
        print("Truncated:", data.truncated)
        for node in data.nodes:
            print("  ", "/".join(node.path), f"({node.class_name}; {node.child_count} children)")
    elif receipt.script:
        data = receipt.script
        print("Plugin-reported script class:", data.class_name)
        print("Source digest validated locally:", receipt.source_sha256_validated)
        print("Source SHA-256:", data.sha256)
        print("---- EDITOR SOURCE (read-only; may contain secrets) ----")
        print(data.source)
        print("---- END SOURCE ----")
    print("This is authenticated-plugin-reported data, NOT independent Studio attestation.")


def main() -> None:
    """Run a temporary local bridge until the user enters exit."""
    parser = argparse.ArgumentParser(description="RobloxAI read-only Studio inspection")
    parser.add_argument("--port", type=int, default=8765)
    settings = parser.parse_args()
    bridge = StudioBridge()  # fresh secret every launch, never saved.
    server = LocalStudioBridgeServer(bridge, port=settings.port)
    inspector = StudioInspector(bridge)
    try:
        server.start()
        print("RobloxAI | Step 14 READ-ONLY Studio inspection")
        print(f"Listening at http://127.0.0.1:{server.port} (loopback only)")
        print("Pair the Step 14 RobloxAI Bridge plugin with this token locally:")
        print("PAIRING TOKEN:", bridge.pairing_token)
        print("Do not post the token or script source to GitHub or chat.")
        print("No modifications, Lua execution, SQLite or project writes are supported.")
        print("Commands: status | inspect SERVICE[/CHILD...] [depth] | read SERVICE/SCRIPT | exit")
        while True:
            try:
                line = input("studio-read> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if line.lower() in ("exit", "quit", "stop"):
                break
            if line.lower() == "status":
                print("Studio plugin paired:", "YES" if bridge.connected else "NO")
                continue
            args = line.split()
            try:
                if len(args) >= 2 and args[0].lower() == "inspect" and len(args) <= 3:
                    depth = int(args[2]) if len(args) == 3 else 2
                    display(inspector.inspect(target_from_text(args[1]), max_depth=depth))
                elif len(args) == 2 and args[0].lower() == "read":
                    display(inspector.read_script(target_from_text(args[1])))
                elif line:
                    print("Use: status | inspect SERVICE[/CHILD...] [depth] | read SERVICE/SCRIPT | exit")
            except (StudioBridgeError, StudioProtocolError, ValueError) as exc:
                print("Read rejected:", exc)
    finally:
        server.close()
        print("Studio read session stopped; project files and place unchanged.")


if __name__ == "__main__":
    main()
