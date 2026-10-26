# -----------------============================-----------------
# ROBLOXAI | STUDIO TOOL CONTRACT DEMONSTRATION
# File: server/try_studio_contract.py
# Version: 0.1.0  (development Step 11)
# Description: Simulates a future Roblox Studio plugin handshake and
#              read-only responses using in-memory JSON fixtures.
#              Does NOT use Ollama, Studio, HTTP, SQLite, or the filesystem.
# -----------------============================-----------------

from __future__ import annotations
# Defers optional type-annotation evaluation.

import hashlib
# Computes the same exact-text digest a future Studio plugin must return.

import json
# Builds simulated JSON response messages; no commands are run.

from app.tools.studio_contract import (
    StudioHello,
    decode_hello,
    decode_request,
    decode_response,
    encode_hello,
    encode_request,
    make_request,
    negotiate_hello,
)
# Uses the same strict parser and immutable contract objects as Step 11 tests.


# ============================================================
# Fake plugin: a LOCAL DATA FIXTURE, not an actual Studio connection
# ============================================================

def fake_plugin_response(request) -> bytes:
    """Pretend a read-only Studio plugin reported one known sample object.

    CRITICAL: This function does NOT access Roblox Studio. The example
    contents are synthetic, so they must not be presented as real project
    inspection results or used to authorize a real script change.
    """

    # Both operations return the same outer envelope, bound to the exact
    # request ID and operation from the verified Python request object.
    envelope = {
        "type": "response",
        "version": 1,
        "request_id": request.request_id,
        "operation": request.operation,
        "status": "ok",
        "error": None,
    }

    if request.operation == "studio.inspect_hierarchy":
        # One synthetic root node and one synthetic ModuleScript child.
        # A future plugin must obtain these from actual Studio Instances.
        envelope["result"] = {
            "root": list(request.target),
            "nodes": [
                {
                    "path": list(request.target),
                    "class_name": "ServerScriptService",
                    "child_count": 1,
                },
                {
                    "path": [*request.target, "ExampleCheckpointModule"],
                    "class_name": "ModuleScript",
                    "child_count": 0,
                },
            ],
            "truncated": False,
        }
    else:
        # This is literal example Luau text, not sourced from a project.
        # The SHA-256 digest proves the returned text and digest agree;
        # it does NOT prove a real Studio Script contained that text.
        source = "return { Enabled = true }\n"
        envelope["result"] = {
            "target": list(request.target),
            "class_name": "ModuleScript",
            "source": source,
            "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        }

    return json.dumps(envelope, ensure_ascii=False).encode("utf-8")


# ============================================================
# Manual demonstration: negotiation, encoding, and correlated parsing
# ============================================================

def main() -> None:
    """Demonstrate the future protocol's structure without any transport."""

    print("RobloxAI Trusted Studio Tool Contract v0.1 — SIMULATED ONLY")
    print("Studio plugin connection: NOT IMPLEMENTED")
    print("Authenticated transport and source verification: NOT IMPLEMENTED")
    print("Lua execution and Studio edits: DISABLED")
    print("This script uses hard-coded fake plugin responses.\n")

    # A future Luau plugin will send a hello packet over a trusted bridge.
    # For Step 11, Python simply round-trips a synthetic hello locally.
    fake_peer = StudioHello(
        versions=(1,),
        capabilities=("studio.inspect_hierarchy", "studio.read_script"),
        plugin_version="mock-plugin-0.1",
    )
    validated_peer = decode_hello(encode_hello(fake_peer))
    agreed = negotiate_hello(validated_peer)

    print("--- SIMULATED VERSION NEGOTIATION ---")
    print(f"Wire protocol version: {agreed.version}")
    print("Supported read-only capabilities: " + ", ".join(agreed.capabilities))
    print("Peer identity authenticated: NO\n")

    # Create two separate requests, each with a fresh UUID4 for future
    # correlation. No requests are sent to an actual service or plugin.
    requests = (
        make_request(
            "studio.inspect_hierarchy", ("ServerScriptService",), max_depth=2,
        ),
        make_request(
            "studio.read_script", ("ServerScriptService", "ExampleCheckpointModule"),
        ),
    )

    for outgoing in requests:
        # Encoding checks all fields and enforces the byte-size limit.
        raw_request = encode_request(outgoing)
        locally_checked = decode_request(raw_request)

        print("--- VALIDATED READ REQUEST (NOT SENT) ---")
        print(f"Request ID: {locally_checked.request_id}")
        print(f"Operation: {locally_checked.operation}")
        print(f"Target: {list(locally_checked.target)}")
        print(f"Payload bytes: {len(raw_request)}")

        # Our fake function provides synthetic, deliberately untrusted data.
        # Parsing checks correlation and operation-specific data bounds.
        fake_wire = fake_plugin_response(locally_checked)
        reply = decode_response(fake_wire, expected_request=outgoing)
        print("Simulated response status: " + reply.status)

        if reply.operation == "studio.inspect_hierarchy":
            print(f"Reported node count: {len(reply.result.nodes)}")
            for node in reply.result.nodes:
                print(f"  {node.class_name}: {list(node.path)}")
        else:
            print(f"Reported Luau source: {reply.result.source.strip()}")
            print(f"Source SHA-256: {reply.result.sha256}")

        print("Verified against live Studio: NO\n")

    print("No Studio, SQLite, project memory, or filesystem changes were performed.")
    print("Next: Step 12 autonomy/risk policy, then Step 13 authenticated plugin bridge.")


# ============================================================
# Script entry point
# ============================================================

if __name__ == "__main__":
    # Importing this module in a test must not start a demo automatically.
    main()
