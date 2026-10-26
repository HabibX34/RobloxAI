# -----------------============================-----------------
# ROBLOXAI | STUDIO BRIDGE LIVE PAIRING PREVIEW
# File: server/try_studio_bridge.py
# Version: 0.1.0  (development Step 13)
# Description: Starts a LOCAL-ONLY plugin pairing endpoint and lets a
#              human request read-only bridge transport demonstrations.
#
# IMPORTANT: The supplied plugin returns an explicit permission_denied
# error for reads until Step 14. No game objects, scripts, files, SQLite,
# persistent project memory, or approval preferences are changed.
# -----------------============================-----------------

from __future__ import annotations
# Supports modern Python annotations without eager imports.

import argparse
# Lets the developer choose a local TCP port without editing source code.

from app.tools.studio_bridge import (
    BridgeTimeoutError, BridgeUnavailableError, LocalStudioBridgeServer,
    StudioBridge, StudioBridgeError,
)
# Starts a loopback-only transport and catches clear bridge failure types.

from app.tools.studio_contract import make_request
# Builds the exact validated read-only wire operations from Step 11.


# ============================================================
# Explicit human-facing local session
# ============================================================

def main() -> None:
    """Pair Roblox Studio without enabling any modifications."""

    # The bridge defaults to 127.0.0.1:8765; port 0 is useful for tests.
    parser = argparse.ArgumentParser(description="RobloxAI local Studio plugin bridge")
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()

    # Generate a new unpredictable in-memory pairing secret on every run.
    bridge = StudioBridge()
    server = LocalStudioBridgeServer(bridge, port=options.port)
    try:
        server.start()
        print("RobloxAI Studio Bridge — Step 13 | LOCAL CONNECTION ONLY")
        print(f"Listening on: http://127.0.0.1:{server.port}")
        print("Allow only the local Studio plugin to connect to this address.")
        print("Copy this pairing token into the plugin, NOT into GitHub or chat:")
        print(f"PAIRING TOKEN: {bridge.pairing_token}")
        print("No Luau execution, hierarchy inspection or Studio edits are enabled.")
        print("The plugin returns explicit errors for requested reads until Step 14.\n")

        # These commands are entered by the human running the bridge, not
        # supplied as model-generated actions or HTTP requests from clients.
        while True:
            try:
                line = input("bridge> ").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                break
            if line.lower() in {"quit", "exit", "stop"}:
                break
            if line.lower() == "status":
                print("Studio plugin paired:", "YES" if bridge.connected else "NO")
                continue
            if line.lower() == "help":
                print("status | inspect SERVICE [depth] | read SERVICE SCRIPT | exit")
                continue
            words = line.split()
            try:
                if len(words) in {2, 3} and words[0].lower() == "inspect":
                    depth = int(words[2]) if len(words) == 3 else 1
                    request = make_request("studio.inspect_hierarchy", (words[1],), max_depth=depth)
                elif len(words) == 3 and words[0].lower() == "read":
                    request = make_request("studio.read_script", (words[1], words[2]))
                else:
                    print("Type 'help' to show the demonstration commands.")
                    continue

                # Queue only strictly validated Step 11 read requests; this
                # does not assert that Roblox Studio has actually read data.
                request_id = bridge.enqueue_read(request)
                print("Read request queued:", request_id)
                observation = bridge.wait_result(request_id, timeout=15)
                print("Plugin response:", observation.response.status)
                if observation.response.error is not None:
                    print("Reported error:", observation.response.error.code,
                          observation.response.error.message)
                else:
                    print("Reported result received (unverified plugin data).")
                print("Live target verified:", observation.live_target_verified)
            except (StudioBridgeError, ValueError, TimeoutError) as exc:
                print("Bridge request refused:", exc)
    finally:
        # Drop the ephemeral token and stop handling HTTP when exiting.
        server.close()
        print("Bridge stopped; no persistent changes were made.")


if __name__ == "__main__":
    # Importing this script does not start HTTP or print a pairing token.
    main()
