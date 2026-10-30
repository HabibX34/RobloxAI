# ============================================================================
# ROBLOXAI | ISOLATED CAS LAB — OFFLINE FIXTURE INSTRUCTIONS
# File: server/try_studio_cas_lab.py
# Version: 0.1.0 (Step 18.1)
# Purpose: Print exact disposable sandbox content and hashes for a human test.
# Security: Prints ONLY fixed, public test source; no Studio connection,
#           project writes, models, backups or execution capabilities.
# ============================================================================

from app.tools.studio_cas_lab_contract import (
    SANDBOX_TARGET, ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256,
    PROPOSED_SHA256, APPLY_CONFIRMATION, RESTORE_CONFIRMATION,
)


def main() -> None:
    print("RobloxAI | Step 18.1 ISOLATED STUDIO CAS LAB")
    print("This CLI does NOT connect to Roblox Studio or modify your project.")
    print("Install the separate lab plugin ONLY in a disposable test place.")
    print("Create a ModuleScript manually:", "/".join(SANDBOX_TARGET))
    print("--- EXACT ORIGINAL FIXTURE (copy into a new ModuleScript) ---")
    print(ORIGINAL_SOURCE)
    print("--- END FIXTURE ---")
    print("Original SHA-256:", ORIGINAL_SHA256)
    print("Proposed SHA-256:", PROPOSED_SHA256)
    print("The lab can update only from fixed original to fixed proposed, and restore.")
    print("After inspecting inside the lab, type exactly:", APPLY_CONFIRMATION)
    print("After verifying the mutation, type exactly:", RESTORE_CONFIRMATION)
    print("Never test on important scripts or production places.")
    print("Neither this demo nor the lab grants RobloxAI automated write access.")


if __name__ == "__main__":
    main()
