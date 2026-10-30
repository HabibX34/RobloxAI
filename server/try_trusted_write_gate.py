# -----------------============================-----------------
# ROBLOXAI | STEP 18 TRUSTED WRITE GATE DEMONSTRATION
# File: server/try_trusted_write_gate.py
# Version: 0.1.0  (simulation-first)
# Purpose: Preview a real Studio read and test guarded IN-MEMORY CAS only.
# Security: NO Roblox Studio writes, Luau execution or model tool calls.
#          Simulator opt-in requires --simulate AND private --backup-dir.
#          Local demo policy flags NEVER change config/settings.toml.
# -----------------============================-----------------
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.assistant.orchestrator import Orchestrator
from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.action_service import ActionService
from app.services.action_authorization_service import ActionAuthorizationService
from app.services.approval_service import ApprovalService
from app.services.autonomy_policy import (
    DEFAULT_ENABLED_OPERATIONS, AutonomyPolicy, TrustedWorkScope, policy_from_config,
)
from app.services.backup_vault import BackupVault, BackupError
from app.services.change_preview_service import ChangePreviewService, PreviewError
from app.services.trusted_write_dispatcher import (
    SimulatedCASStore, TrustedWriteDispatcher, WriteGateError,
)
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer, StudioBridgeError
from app.tools.studio_inspection import StudioInspector
from app.tools.studio_contract import make_request, StudioProtocolError

COMMENT = "-- RobloxAI Step 18 SIMULATION ONLY; Studio source remains unchanged\n"


class FixedDeveloperPlanner:
    """One bounded, developer-created plan without consulting Ollama."""

    def create_plan(self, request: str, **kwargs) -> DevelopmentPlan:
        return DevelopmentPlan(1, "Demonstrate trusted write preflight", (), (), (
            PlanStep("S1", "Design", "Select one known script", "design", ()),
            PlanStep("S2", "Implement", "Preview a fixed comment; never apply to Studio", "implement", ()),
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description="RobloxAI Step 18 simulator-first write policy demonstration")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--project", default="Neon Arena")
    parser.add_argument("--target", default="ServerScriptService/CheckpointTest")
    parser.add_argument("--simulate", action="store_true", help="Allow only PRIVATE in-memory CAS, not Studio writes")
    parser.add_argument("--backup-dir", default=None, help="Existing private directory OUTSIDE Git (required for --simulate)")
    parser.add_argument("--approval", choices=("true", "false"), default="true",
                        help="Simulation-only policy preference; never changes settings.toml")
    parser.add_argument("--demo-reviewed-scope", action="store_true",
                        help="Simulate a controller-held reviewed scope for this exact target (not a Studio grant)")
    args = parser.parse_args()

    target = tuple(args.target.split("/"))
    make_request("studio.read_script", target)
    if args.simulate and args.backup_dir is None:
        parser.error("--simulate requires an explicitly created private --backup-dir outside Git")
    backup = BackupVault(Path(args.backup_dir)) if args.backup_dir else None
    if backup is not None:
        backup._directory()  # early fail-closed check, *no directory created*
    policy_cfg = {"assistant": {"require_approval": args.approval == "true", "autonomy": {
        "enabled_operations": sorted(DEFAULT_ENABLED_OPERATIONS | ({"studio.replace_script_source"} if args.simulate else set())),
        "writable_projects": [args.project] if args.simulate else [],
    }}}
    scopes = (TrustedWorkScope(
        scope_id="demo-previously-reviewed-work",
        project_name=args.project,
        operation="studio.replace_script_source",
        target_prefix=target,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    ),) if args.demo_reviewed_scope else ()

    orchestrator = Orchestrator(FixedDeveloperPlanner())
    approvals = ApprovalService(orchestrator)
    orchestrator.attach_approval_service(approvals)
    proposal = orchestrator.propose("Preview and simulate exact script changes", project_name=args.project)
    actions = ActionService(orchestrator)
    previews = ChangePreviewService(actions, orchestrator)
    authorizations = ActionAuthorizationService(actions, orchestrator)
    policy = AutonomyPolicy(policy_from_config(policy_cfg), trusted_scopes=scopes)
    # Non-simulating sessions cannot call simulate_commit because the
    # dispatcher has no private vault and no user action is exposed.
    if backup is None:
        backup = BackupVault(Path("/nonexistent-step18-private-vault"))
    gate = TrustedWriteDispatcher(previews, actions, orchestrator, policy, authorizations, backup)

    bridge = StudioBridge()
    listener = LocalStudioBridgeServer(bridge, port=args.port)
    inspector = StudioInspector(bridge)
    current = None
    simulator = None
    scope_id = "demo-previously-reviewed-work" if args.demo_reviewed_scope else None
    try:
        listener.start()
        print("RobloxAI | STEP 18 — WRITE POLICY GATE / SIMULATION ONLY")
        print("Studio transport: READ-ONLY. No Studio mutation endpoint or writer plugin installed.")
        print("Local demo setting require_approval:", args.approval, "(does NOT change settings.toml)")
        print("In-memory CAS simulation enabled:", args.simulate)
        print("Project label:", args.project, "| target:", "/".join(target))
        print("Pair your existing Step 14/17 READ-ONLY plugin with this PRIVATE token locally:")
        print("PAIRING TOKEN:", bridge.pairing_token)
        print("Do NOT share the token, source or private backups.")
        print("Commands: status | preview | gate | verify | simulate | progress | exit")
        while True:
            try:
                cmd = input("write-gate> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if cmd in {"exit", "quit", "stop"}:
                break
            if cmd == "status":
                print("Studio paired:", bridge.connected)
                print("Studio writes enabled: False")
                print("In-memory simulation only:", args.simulate)
                continue
            try:
                if cmd == "preview":
                    observed = inspector.read_script(target)
                    if not observed.success or observed.script is None:
                        print("Read failed:", observed.error)
                        continue
                    text = observed.script.source
                    new_text = text + ("" if not text or text.endswith("\n") else "\n") + COMMENT
                    source_sha256 = observed.script.sha256
                    batch = actions.propose_actions(json.dumps({
                        "schema_version": 1, "proposal_id": proposal.proposal_id,
                        "step_id": "S2", "actions": [{"id": "A1", "kind": "studio.replace_script_source",
                            "target": list(target), "parameters": {"source": new_text,
                            "expected_sha256": source_sha256}}],
                    }), proposal_id=proposal.proposal_id, step_id="S2")
                    current = previews.prepare(batch.batch_id, "A1", observed)
                    simulator = SimulatedCASStore(target, text)
                    print("Preview valid:", current.has_change)
                    print("Baseline SHA-256:", current.expected_sha256)
                    print("Proposed SHA-256:", current.proposed_sha256)
                    print("Studio can execute from preview: False")
                    print("Source and diff are hidden; the Studio source is unchanged.")
                elif cmd == "gate":
                    if current is None:
                        print("Run 'preview' first.")
                        continue
                    decision = gate.preflight(current.preview_id, scope_id=scope_id)
                    print("Current trust gate:", decision.outcome)
                    print("Reason:", decision.reason)
                    print("Review status:", decision.review_status)
                    print("Can execute in Studio:", decision.can_execute_studio)
                elif cmd == "verify":
                    if current is None:
                        print("Run 'preview' first.")
                        continue
                    live = previews.dry_run_check(current.preview_id, inspector.read_script(target))
                    print("Fresh matching Studio read:", live.current_source_matches)
                    print("This is not a Studio write authorization:", live.can_execute)
                elif cmd == "simulate":
                    if not args.simulate:
                        print("Simulation disabled. Restart with --simulate and a private --backup-dir.")
                        continue
                    if current is None or simulator is None:
                        print("Run 'preview' first.")
                        continue
                    fresh = inspector.read_script(target)
                    record = gate.simulate_commit(current.preview_id, fresh, simulator, scope_id=scope_id)
                    print("IN-MEMORY simulation outcome:", record.outcome)
                    print("Simulated source digest:", record.observed_sha256)
                    print("Backup ID (private off-Git archive):", record.backup_id)
                    print("Studio modified: False")
                    real_after = inspector.read_script(target)
                    print("Studio baseline still matches:",
                          real_after.success and real_after.script is not None and
                          real_after.script.sha256 == current.expected_sha256)
                elif cmd == "progress":
                    print("Simulated transactions:", len(gate.records()))
                    print("Real Roblox Studio source replacements: 0")
                    print("Records (no source):", [(r.outcome, r.error_code) for r in gate.records()])
                elif cmd:
                    print("Commands: status | preview | gate | verify | simulate | progress | exit")
            except (WriteGateError, PreviewError, BackupError, StudioBridgeError, StudioProtocolError,
                    ValueError, RuntimeError, OSError) as exc:
                # Do not echo raw exceptions from private Luau source.
                print("Blocked/failed:", type(exc).__name__, str(exc)[:200])
    finally:
        listener.close()
        print("Step 18 demo ended. No Studio modifications, Luau execution or project changes.")


if __name__ == "__main__":
    main()
