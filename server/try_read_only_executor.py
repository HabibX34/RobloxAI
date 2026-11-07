# -----------------============================-----------------
# ROBLOXAI | STEP 15 LIVE TRUSTED READ-ONLY EXECUTOR DEMONSTRATION
# File: server/try_read_only_executor.py
# Version: 0.1.0  (development Step 15)
# Purpose: Show complete validated plan → action draft → autonomy policy →
#          authenticated Studio bridge → receipt → inspect-step completion.
# Scope: Studio reads and optional local SQLite checkpoints for plan runs.
# -----------------============================-----------------

from __future__ import annotations
# Allows readable modern types with no extra dependency setup.

import argparse
# Accept a chosen port and a trusted local project label.

import json
import shlex
# Build canonical model-shaped, VALIDATED action descriptions as text.

from app.assistant.orchestrator import Orchestrator
# Store the static example plan and manage its dependency structure.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Reuse the exact already-validated Planner plan-record types.

from app.services.action_service import ActionService, ActionValidationError, ActionStateError
# Validate each test draft against the actual selected proposal and step.

from app.services.autonomy_policy import AutonomyPolicy, AutonomyBudgetError, policy_from_config
# Classify unattended routine reads and enforce cancellation/operation budgets.

from app.services.read_only_executor import TrustedReadOnlyExecutor, ReadExecutionError
# New Step 15 trusted read-only execution and step completion layer.

from app.storage.inspection_checkpoint_store import InspectionCheckpointError, InspectionCheckpointStore

from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge, StudioBridgeError
# Keep traffic on authenticated IPv4 localhost HTTP, with fresh pairing secret.

from app.tools.studio_contract import StudioProtocolError
# Refuse invalid Studio paths or parameters before any network request.

from app.tools.studio_inspection import StudioInspector
# Exact authenticated, source-hash-validating Step 14 read facade.

COMMANDS = "Commands: status | inspect SERVICE [depth] | read SERVICE/SCRIPT | run SERVICE SERVICE/SCRIPT [depth] | progress | exit"


class DemoPlanner:
    """Return a STATIC, operator-known plan; never call Ollama."""

    def create_plan(self, request: str, **_: object) -> DevelopmentPlan:
        """Require a successful first inspect before a dependent script read."""
        return DevelopmentPlan(
            schema_version=1,
            goal="Demonstrate a bounded, safe Studio inspection workflow",
            assumptions=(), open_questions=(),
            steps=(
                PlanStep("S1", "Inspect Studio hierarchy", "Read a service tree", "inspect", ()),
                PlanStep("S2", "Read an existing script", "Read a module source and hash", "inspect", ("S1",)),
            ),
        )


def draft(actions: ActionService, proposal_id: str, step_id: str,
          operation: str, target: tuple[str, ...], *, depth: int | None = None):
    """Construct model-shaped JSON data which ActionService must validate."""
    parameters = {"max_depth": depth} if operation == "studio.inspect_hierarchy" else {}
    packet = {
        "schema_version": 1, "proposal_id": proposal_id, "step_id": step_id,
        "actions": [{"id": "A1", "kind": operation,
                     "target": list(target), "parameters": parameters}],
    }
    return actions.propose_actions(
        json.dumps(packet), proposal_id=proposal_id, step_id=step_id,
    )


def show_result(record) -> None:
    """Display validation evidence WITHOUT printing potentially secret code."""
    print("Operation:", record.operation)
    print("Executor outcome:", record.outcome)
    print("Paired plugin result verified:", record.success)
    print("Independently verified Studio identity: False")
    print("Can modify Studio: False")
    if record.reason:
        print("Reason:", record.reason)
    if record.receipt and record.receipt.hierarchy:
        hierarchy = record.receipt.hierarchy
        print("Reported nodes:", len(hierarchy.nodes), "| Truncated:", hierarchy.truncated)
        for node in hierarchy.nodes:
            print(" ", "/".join(node.path), f"({node.class_name})")
    elif record.receipt and record.receipt.script:
        source = record.receipt.script
        print("Script class:", source.class_name)
        print("Editor source digest validated locally:", record.receipt.source_sha256_validated)
        print("Source SHA-256:", source.sha256)
        print("Source characters (hidden by default):", len(source.source))
        print("Source is kept ONLY in this process and is not written to a file.")


def main() -> None:
    """Run a manual, read-only inspection example with real Roblox Studio."""
    parser = argparse.ArgumentParser(description="RobloxAI Step 15 trusted read-only executor demo")
    parser.add_argument("--port", type=int, default=8765,
                        help="Local server port; 8765 is the Step 13/14 default")
    parser.add_argument("--project", default="Local Studio Demo",
                        help="Trusted user-selected project LABEL; not Roblox place attestation")
    parser.add_argument("--checkpoint-db", help="Opt in to a dedicated SQLite file for run history")
    history = parser.add_mutually_exclusive_group()
    history.add_argument("--list-runs", action="store_true", help="List recent checkpoint runs and exit")
    history.add_argument("--show-run", metavar="RUN_ID", help="Show one historical checkpoint and exit")
    history.add_argument("--show-job", metavar="JOB_ID", help="Show a durable inspection job and its attempts")
    history.add_argument('--cancel-job', metavar='JOB_ID', help='Record an operator stop for an inspection job and exit')
    history.add_argument("--checkpoint-schema", type=int, choices=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
                         help="Migrate an existing checkpoint file and exit")
    args = parser.parse_args()
    checkpoint_store = InspectionCheckpointStore(args.checkpoint_db) if args.checkpoint_db else None
    if (args.list_runs or args.show_run is not None or args.show_job is not None or args.cancel_job is not None
            or args.checkpoint_schema is not None):
        if checkpoint_store is None:
            parser.error("checkpoint commands require --checkpoint-db")
        try:
            if args.cancel_job is not None:
                print(json.dumps(checkpoint_store.request_job_cancel(args.cancel_job), indent=2))
                return
            if args.checkpoint_schema is not None:
                checkpoint_store.migrate(args.checkpoint_schema)
                print(json.dumps({"checkpoint_schema": args.checkpoint_schema}))
                return
            if args.list_runs:
                saved = checkpoint_store.recent()
            elif args.show_job is not None:
                saved = checkpoint_store.get_job(args.show_job)
            else:
                saved = checkpoint_store.get(args.show_run)
        except InspectionCheckpointError as exc:
            parser.exit(1, f"{exc}\n")
        if saved is None:
            parser.exit(1, "Unknown inspection job ID.\n" if args.show_job is not None else "Unknown inspection run ID.\n")
        print(json.dumps(saved, indent=2))
        return
    # Load the existing app configuration only when the developer runs the
    # demo; importing the module for tests must not touch configuration.
    from app.core.config import load_config
    policy = AutonomyPolicy(policy_from_config(load_config()))
    orchestrator = Orchestrator(DemoPlanner())
    plan = orchestrator.propose("Read Studio project safely", project_name=args.project)
    actions = ActionService(orchestrator)
    bridge = StudioBridge()
    inspector = StudioInspector(bridge)
    executor = TrustedReadOnlyExecutor(actions, orchestrator, policy, inspector)
    server = LocalStudioBridgeServer(bridge, port=args.port)

    started_inspection = False
    started_script = False
    try:
        server.start()
        print("RobloxAI | Step 15 TRUSTED READ-ONLY EXECUTOR")
        print("Listening at:", f"http://127.0.0.1:{server.port}")
        print("Project LABEL:", args.project)
        print("Approval preference:", policy.settings.require_approval)
        print("Pair the existing Step 14 RobloxAI plugin with this token LOCALLY:")
        print("PAIRING TOKEN:", bridge.pairing_token)
        print("Never share the pairing token or script-source contents.")
        print("Studio access: read-only.")
        if checkpoint_store is not None:
            print("Run checkpoint storage: enabled")
        print(COMMANDS)
        while True:
            try:
                text = input("trusted-read> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if text.lower() in {"exit", "quit", "stop"}:
                break
            if text.lower() == "status":
                print("Studio plugin paired:", "YES" if bridge.connected else "NO")
                print("Read-only action slots left:", executor.budget.snapshot().actions_remaining)
                continue
            if text.lower() == "progress":
                print("S1 inspect complete:", executor.step_completed(plan.proposal_id, "S1"))
                print("S2 dependent read complete:", executor.step_completed(plan.proposal_id, "S2"))
                continue
            try:
                words = shlex.split(text)
                if len(words) in (3, 4) and words[0].lower() == "run":
                    if started_inspection or started_script:
                        print("Run requires a fresh demo session.")
                        continue
                    if not bridge.connected:
                        print("Pair the read-only Bridge before starting a run.")
                        continue
                    depth = int(words[3]) if len(words) == 4 else 2
                    first = draft(actions, plan.proposal_id, "S1", "studio.inspect_hierarchy",
                                  tuple(words[1].split("/")), depth=depth)
                    try:
                        draft(actions, plan.proposal_id, "S2", "studio.read_script", tuple(words[2].split("/")))
                    except (ActionValidationError, ActionStateError):
                        actions.discard_batch(first.batch_id)
                        raise
                    started_inspection = started_script = True
                    result = executor.run_inspection_plan(plan.proposal_id, checkpoint_store=checkpoint_store)
                    if result.run_id:
                        print("Run ID:", result.run_id)
                    print("Run status:", result.status)
                    print("Completed steps:", ", ".join(step.step_id for step in result.completions) or "none")
                    if result.reason:
                        print("Stopped at:", result.stopped_at, "| Reason:", result.reason)
                    if result.read_failure:
                        print("Read failure:", result.read_failure)
                        if result.read_failure == "target_not_found":
                            print("Select the exact path of an existing script from the Studio hierarchy.")
                        elif result.read_failure == "not_script":
                            print("Select a Script, LocalScript, or ModuleScript.")
                    print("Read actions used:", result.budget.actions_reserved)
                elif len(words) in (2, 3) and words[0].lower() == "inspect":
                    if started_inspection:
                        print("S1 was already attempted. Start a new demo to retry a failed read safely.")
                        continue
                    depth = int(words[2]) if len(words) == 3 else 2
                    target = tuple(words[1].split("/"))
                    batch = draft(actions, plan.proposal_id, "S1", "studio.inspect_hierarchy", target, depth=depth)
                    started_inspection = True
                    record = executor.execute(batch.batch_id, "A1")
                    show_result(record)
                    if record.success:
                        completed = executor.complete_inspect_step(plan.proposal_id, "S1")
                        print("S1 completed with evidence:", completed.action_count, "successful read")
                elif len(words) == 2 and words[0].lower() == "read":
                    if started_script:
                        print("S2 was already attempted. Start a new demo to retry safely.")
                        continue
                    if not executor.step_completed(plan.proposal_id, "S1"):
                        print("S2 blocked: complete S1 inspect successfully first.")
                        continue
                    target = tuple(words[1].split("/"))
                    batch = draft(actions, plan.proposal_id, "S2", "studio.read_script", target)
                    started_script = True
                    record = executor.execute(batch.batch_id, "A1")
                    show_result(record)
                    if record.success:
                        executor.complete_inspect_step(plan.proposal_id, "S2")
                        print("S2 completed with a correlated source-hash-validated receipt.")
                elif text:
                    print(COMMANDS)
            except (ReadExecutionError, StudioBridgeError, StudioProtocolError,
                    ActionValidationError, ActionStateError, AutonomyBudgetError, ValueError) as exc:
                print("Trusted read refused:", str(exc))
    except KeyboardInterrupt:
        print("\nInspection run cancelled.")
    finally:
        # Cancellation ensures an outstanding read cannot authorize progress.
        executor.cancel()
        server.close()
        print("Read-only demo ended.")


if __name__ == "__main__":
    main()
