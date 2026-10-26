# -----------------============================-----------------
# ROBLOXAI | AUTONOMY AND RISK POLICY PREVIEW
# File: server/try_autonomy_policy.py
# Version: 0.1.0
# Description: Shows trusted approval-mode decisions and run budgets
#              without invoking Ollama, Roblox Studio, or any executor.
# This script DOES NOT change settings.toml, project files, or SQLite.
# -----------------============================-----------------

from __future__ import annotations
# Allows forward references to type declarations without eager lookup.

from copy import deepcopy
# Makes an isolated config copy so a comparison never changes settings.

from app.core.config import load_config
# Loads the same resolved local TOML configuration used by the CLI.

from app.services.autonomy_policy import (
    AutonomyPolicy, AutonomyRunBudget, PolicyRequest, policy_from_config,
)
# Provides settings validation, human-review choices and local stop limits.


# ============================================================
# Human-readable, non-executing decision preview
# ============================================================

def describe(policy: AutonomyPolicy, request: PolicyRequest) -> None:
    """Show one policy answer and its reasons; NEVER dispatch the action."""

    decision = policy.evaluate(request)
    print(f"  Operation: {decision.operation}")
    print(f"  Risk classification: {decision.risk}")
    print(f"  Policy outcome: {decision.outcome}")
    for reason in decision.reasons:
        print(f"  Reason: {reason}")
    print(f"  Can execute Studio action: {decision.can_execute}")
    print()


def main() -> None:
    """Compare the two approval modes using configured allowlisted work."""

    # Read the user's existing settings once, without writing them back.
    config = load_config()
    current_settings = policy_from_config(config)

    # This synthetic target is only an illustrative Instance path. We do
    # NOT claim that it actually exists in Roblox Studio.
    project_name = "Neon Arena"
    inspect = PolicyRequest(
        operation="studio.inspect_hierarchy", project_name=project_name,
        target=("ServerScriptService",),
    )
    major = PolicyRequest(operation="decision.architecture", project_name=project_name)
    proposed_write = PolicyRequest(
        operation="studio.replace_script_source", project_name=project_name,
        target=("ServerScriptService", "CheckpointManager"),
    )

    print("RobloxAI Autonomy and Risk Policy v0.1 — DRY RUN ONLY")
    print(f"Configured assistant.require_approval: {current_settings.require_approval}")
    print("All tool execution and Studio communication: DISABLED")
    print("No Ollama generation, files, config changes or SQLite writes.\n")

    # Show actual current policy first, including the deliberately
    # restricted write allowlist in the default configuration.
    print("--- CURRENT SETTINGS ---")
    current = AutonomyPolicy(current_settings)
    print(f"Policy fingerprint: {current.policy_fingerprint}")
    for operation in (inspect, major, proposed_write):
        describe(current, operation)

    # Compare true/false without requiring the user to edit a real file.
    # Explicit write permissions remain exactly as configured.
    print("--- IN-MEMORY COMPARISON; SETTINGS.TOML IS UNCHANGED ---")
    for require_approval in (True, False):
        variant = deepcopy(config)
        variant.setdefault("assistant", {})["require_approval"] = require_approval
        test_policy = AutonomyPolicy(policy_from_config(variant))
        print(f"require_approval = {str(require_approval).lower()}")
        describe(test_policy, major)
        describe(test_policy, proposed_write)

    # Demonstrate local accounting ONLY. No background job starts here.
    print("--- AUTONOMY LIMITS (SIMULATED RESERVATIONS) ---")
    budget = AutonomyRunBudget(current_settings)
    print(f"Available slots before: {budget.snapshot().actions_remaining}")
    budget.reserve_actions(1)
    print(f"Available slots after one reservation: {budget.snapshot().actions_remaining}")
    budget.cancel()
    print(f"Cancellation flag: {budget.snapshot().cancelled}")
    print("\nNEXT: A trusted Studio bridge/executor must enforce all real permissions.")
    print("Nothing was sent to or changed inside Roblox Studio.")


# ============================================================
# Safe standalone entry point
# ============================================================

if __name__ == "__main__":
    # Importing this file during tests must NOT run the demonstration.
    main()
