# ============================================================================
# ROBLOXAI | GROUNDED INSPECTION RUN DEMO
# File: server/try_grounded_inspection_run.py
# Purpose: Exercise planning and evidence-grounded reads using the existing Bridge.
# ============================================================================

from __future__ import annotations

import argparse
import json

from app.core.config import load_config
from app.llm.ollama_provider import OllamaProvider
from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
from app.services.grounded_inspection_run import GroundedInspectionRun
from app.storage.inspection_checkpoint_store import InspectionCheckpointStore
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_contract import StudioProtocolError
from app.tools.studio_inspection import StudioInspector


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one scoped, read-only Studio inspection.")
    intent = parser.add_mutually_exclusive_group(required=True)
    intent.add_argument("--goal", help="Describe the read-only objective for the model planner")
    intent.add_argument("--discover-module", action="store_true",
                        help="Inspect the selected hierarchy and read its first observed ModuleScript")
    parser.add_argument("--project", required=True, help="Operator-selected project label")
    parser.add_argument("--root", required=True, help="Exact Studio service or slash-separated subtree")
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--checkpoint-db", help="Optional existing folder's inspection database path")
    parser.add_argument("--output-tokens", type=int, default=8192, help="Total reserved output tokens")
    parser.add_argument("--tokens-per-call", type=int, default=2048, help="Output cap for each model call")
    args = parser.parse_args()

    config = load_config()
    llm = config["llm"]
    policy = AutonomyPolicy(policy_from_config(config))
    store = InspectionCheckpointStore(args.checkpoint_db) if args.checkpoint_db else None

    def make_model(limit: int, seconds: float) -> OllamaProvider:
        # This run owns each provider instance. The normal chat provider
        # keeps its configured generation settings and timeout.
        return OllamaProvider(
            base_url=llm["base_url"], model=llm["model"],
            timeout_seconds=min(llm["timeout_seconds"], seconds),
            generation={**config["generation"], "num_predict": limit},
        )

    bridge = StudioBridge()
    server = LocalStudioBridgeServer(bridge, port=args.port)
    run = None
    try:
        server.start()
        print(f"RobloxAI grounded inspection | http://127.0.0.1:{server.port}")
        print("Local pairing token:", bridge.pairing_token)
        input("Pair the read-only Bridge in Studio, then press Enter to start: ")
        if not bridge.connected:
            print("Pair the Studio Bridge before starting the inspection.")
            return 1
        run = GroundedInspectionRun(
            policy, StudioInspector(bridge), make_model,
            total_output_tokens=args.output_tokens, output_tokens_per_call=args.tokens_per_call,
            discover_module=args.discover_module,
        )
        result = run.run(
            args.goal if not args.discover_module else "Inspect the hierarchy and read one observed ModuleScript.",
            project_name=args.project, root=tuple(args.root.split("/")),
            depth=args.depth, checkpoint_store=store,
        )
        inspection = result.inspection
        print(json.dumps({
            "inspection_status": result.status,
            "reason": result.reason,
            "planning_failure": result.planning_failure,
            "model_calls": result.model_calls,
            "model_output_tokens_reserved": result.model_output_tokens_reserved,
            "planned_steps": [
                {"id": step.id, "kind": step.kind, "depends_on": step.depends_on}
                for step in result.proposal.plan.steps
            ] if result.proposal else [],
            "open_questions": result.proposal.plan.open_questions if result.proposal else (),
            "run_id": inspection.run_id if inspection else None,
            "completed_steps": [step.step_id for step in inspection.completions] if inspection else [],
            "stopped_at": inspection.stopped_at if inspection else None,
            "read_failure": inspection.read_failure if inspection else None,
            "actions_reserved": inspection.budget.actions_reserved if inspection else 0,
        }, indent=2))
        return 0 if result.status == "completed" else 1
    except (EOFError, KeyboardInterrupt):
        print("\nInspection stopped by operator.")
        return 130
    except (ValueError, StudioProtocolError) as exc:
        print("Inspection setup refused:", exc)
        return 1
    finally:
        if run is not None:
            run.cancel()
        server.close()


if __name__ == "__main__":
    raise SystemExit(main())
