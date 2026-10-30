# ============================================================================
# ROBLOXAI | STEP 18.2 ISOLATED AUTHENTICATED STUDIO CAS DEMONSTRATION
# File: server/try_studio_sandbox_cas_transport.py
# Version: 0.1.0
# Purpose: Locally queue one human-confirmed networked CAS fixture action.
# Security: TEST PLACE ONLY. A separate LAB plugin must approve the request
#          in Studio. No model, general source, arbitrary instance, or normal
#          RobloxAI read-only bridge mutation is possible from this CLI.
# ============================================================================

from __future__ import annotations

import argparse
from app.tools.studio_cas_lab_contract import APPLY_CONFIRMATION, RESTORE_CONFIRMATION
from app.tools.studio_sandbox_cas_transport import (
    DEFAULT_PORT, LocalSandboxCASTransport, SandboxTransportError,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Opt-in disposable fixed-fixture Studio CAS lab")
    parser.add_argument("--operation", required=True, choices=("apply", "restore"))
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    phrase = APPLY_CONFIRMATION if args.operation == "apply" else RESTORE_CONFIRMATION
    print("RobloxAI | STEP 18.2 AUTHENTICATED SANDBOX CAS LAB")
    print("TEST PLACE ONLY — ServerStorage/RobloxAI_CAS_Sandbox")
    print("This is NOT the normal read-only Studio bridge (port 8765).")
    print("No model, arbitrary source code, file writes or production mutation permissions.")
    print("Operation:", args.operation, "| expected confirmation:", phrase)
    server = LocalSandboxCASTransport(port=args.port)
    try:
        server.start()
        print(f"Listening only on http://127.0.0.1:{server.port}")
        print("Pair the SEPARATE RobloxAI Sandbox CAS Transport Lab plugin with this PRIVATE token:")
        print("PAIRING TOKEN:", server.coordinator.pairing_token_for_local_console_only)
        print("Never share the token. It expires when this process exits.")
        print("Type: status | queue | result | cancel | exit")
        while True:
            try:
                command = input("sandbox-cas> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nStopping. A delivered request with missing result is UNKNOWN; inspect Studio.")
                break
            if command in ("exit", "quit"):
                break
            if command in ("status", "result"):
                s = server.coordinator.status()
                print("Plugin paired:", s.paired)
                print("Operation:", s.operation, "| transaction state:", s.state)
                print("Plugin-reported outcome:", s.outcome, "| code:", s.error_code)
                print("Observed digest:", s.observed_sha256)
                print("Independently attested:", s.independently_attested)
                if s.state == "unknown":
                    print("UNKNOWN OUTCOME: do NOT retry; inspect the sandbox manually.")
            elif command == "queue":
                if not server.coordinator.status().paired:
                    print("No lab plugin paired yet.")
                    continue
                typed = input(f"Type {phrase} to enqueue ONE fixed sandbox action: ")
                try:
                    request_id = server.coordinator.queue(args.operation, typed)
                    print("Queued one sandbox request:", request_id)
                    print("Studio will display it. Type the SAME phrase in the lab plugin")
                    print("and click its Approve pending button. No auto execution.")
                except SandboxTransportError as err:
                    print("Queue refused:", err)
            elif command == "cancel":
                try:
                    server.coordinator.abort_queued_for_local_cli()
                    print("Undelivered queued request cancelled; will not be retried.")
                except SandboxTransportError as err:
                    print("Cancellation refused:", err)
            elif command:
                print("Commands: status | queue | result | cancel | exit")
    finally:
        s = server.coordinator.status()
        if s.state == "delivered":
            print("WARNING: command was delivered without final result. Inspect Studio manually.")
        server.stop()
        print("Sandbox CAS session closed. No automatic retries or persistent project changes.")


if __name__ == "__main__":
    main()
