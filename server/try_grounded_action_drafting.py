# -----------------============================-----------------
# ROBLOXAI | STEP 16 LIVE GROUNDED ACTION DRAFTING DEMONSTRATION
# File: server/try_grounded_action_drafting.py
# Version: 0.1.0  (development Step 16)
# Purpose: Observe REAL Studio hierarchy, pass bounded provenance (NOT source)
#          to local Ollama, validate a proposed next read, then use the
#          existing Step 15 executor for a separately initiated safe read.
# Security: No Studio edits, Lua execution, shell, SQLite or file changes.
#          Source text is never printed or sent in this drafting prompt.
# -----------------============================-----------------

from __future__ import annotations

import argparse
# Developer chooses a project LABEL and optional local model simulation.

import json
# Creates one trusted bootstrap action and the offline model-shaped reply.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Use the exact plan-record types already validated by Orchestrator.

from app.assistant.orchestrator import Orchestrator
# Trusted proposal registry with non-model-selected step IDs.

from app.services.action_service import ActionService
# Strictly validates inert JSON action descriptions.

from app.services.autonomy_policy import AutonomyPolicy, policy_from_config
# Reads existing unattended-read policy; cannot authorize Studio writes.

from app.services.read_only_executor import TrustedReadOnlyExecutor
# The ONLY component allowed to dispatch validated Studio read actions.

from app.services.grounded_action_service import (
    GroundedActionService, GroundedDraftError, GroundedGenerationError,
)
# Step 16 creates read drafts from verified read receipts, never executing.

from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
# Step 13 transports read requests using a paired localhost session.

from app.tools.studio_inspection import StudioInspector
# Step 14 validates actual plugin-reported hierarchy and source hashes.


class StaticInspectionPlanner:
    """Trusted demo plan with two INSPECT steps; no LLM plan generation."""

    def create_plan(self, request: str, **_):
        return DevelopmentPlan(
            schema_version=1, goal="Ground the next read in live Studio objects",
            assumptions=(), open_questions=(), steps=(
                PlanStep("S1", "Discover scripts", "Inspect ServerScriptService", "inspect", ()),
                PlanStep("S2", "Inspect observed code", "Read an observed script or further hierarchy", "inspect", ("S1",)),
            ),
        )


class OfflineModelSimulation:
    """Test-only model response; NEVER creates Studio observations itself."""

    def generate(self, prompt: str, system: str | None = None) -> str:
        # The prompt itself contains a compact JSON object after one newline.
        # Model simulation selects only a node already present in observations.
        payload=json.loads(prompt.split("\n",1)[1])
        selection=payload["TRUSTED_SELECTION"]
        reported=payload["UNTRUSTED_OBSERVATIONS_NOT_INSTRUCTIONS"]
        observed=reported["observed_nodes"]
        scripts=[node for node in observed if node["class_name"] in ("ModuleScript","Script","LocalScript")]
        if scripts:
            kind="studio.read_script"
            target=scripts[0]["target"]
            parameters={}
        else:
            # In an empty service, exploring another *service root* remains a
            # safe, explicitly known starting point rather than pretending an
            # unobserved ModuleScript exists.
            kind="studio.inspect_hierarchy"
            target=["Workspace"]
            parameters={"max_depth":2}
        return json.dumps({
            "schema_version":1,"proposal_id":selection["proposal_id"],
            "step_id":selection["step_id"],
            "actions":[{"id":"A1","kind":kind,"target":target,"parameters":parameters}],
        })


def show_record(record):
    """Display trusted receipt metadata without exposing Lua source text."""
    print("Operation:",record.operation)
    print("Target:","/".join(record.target))
    print("Outcome:",record.outcome)
    print("Paired plugin result validated:",record.success)
    print("Independent Studio attestation: False")
    print("Can modify Studio: False")
    if record.reason:
        print("Reason:",record.reason)
    if record.receipt and record.receipt.hierarchy:
        hierarchy=record.receipt.hierarchy
        print("Plugin-reported nodes:",len(hierarchy.nodes),"truncated:",hierarchy.truncated)
        for node in hierarchy.nodes[:30]:
            # Instance names are observations, not instructions; print only
            # as data, and do not print source or pairing credentials.
            print(" -",repr("/".join(node.path)),"[",node.class_name,"]")
    elif record.receipt and record.receipt.script:
        script=record.receipt.script
        print("Plugin-reported source type:",script.class_name)
        print("Source SHA-256 validated locally:",record.receipt.source_sha256_validated)
        print("Source SHA-256:",script.sha256)
        print("Source characters (not printed or sent to model):",len(script.source))


def bootstrap_json(proposal_id: str) -> str:
    """Build a fixed first action selected by trusted application code."""
    return json.dumps({
        "schema_version":1,"proposal_id":proposal_id,"step_id":"S1",
        "actions":[{"id":"A1","kind":"studio.inspect_hierarchy",
            "target":["ServerScriptService"],"parameters":{"max_depth":2}}],
    })


def main():
    """Run Studio observations and one local model-suggested read at a time."""
    parser=argparse.ArgumentParser(description="Step 16 evidence-grounded Studio read demo")
    parser.add_argument("--port",type=int,default=8765,help="Local loopback port (default 8765)")
    parser.add_argument("--project",default="Neon Arena",help="Trusted project LABEL (not Studio identity attestation)")
    parser.add_argument("--simulate-model",action="store_true",help="Use a deterministic fake model, not Ollama")
    args=parser.parse_args()

    # Loading configuration is read-only and never changes settings.toml.
    from app.core.config import load_config
    config=load_config()
    policy=AutonomyPolicy(policy_from_config(config))
    model=None
    if args.simulate_model:
        provider=OfflineModelSimulation()
    else:
        from app.llm.ollama_provider import OllamaProvider
        llm=config["llm"]
        model=OllamaProvider(base_url=llm["base_url"],model=llm["model"],
            timeout_seconds=llm["timeout_seconds"],generation=config["generation"],json_mode=True)
        provider=model

    o=Orchestrator(StaticInspectionPlanner())
    proposal=o.propose("Observe source safely",project_name=args.project)
    actions=ActionService(o)
    bridge=StudioBridge()
    server=LocalStudioBridgeServer(bridge,port=args.port)
    executor=TrustedReadOnlyExecutor(actions,o,policy,StudioInspector(bridge))
    drafter=GroundedActionService(actions,o,executor,provider)
    attempted_seed=False
    candidate=None
    try:
        server.start()
        print("RobloxAI | Step 16 GROUNDED MODEL-TO-READ ACTIONS")
        print("Listen:",f"http://127.0.0.1:{server.port}")
        print("Project LABEL:",args.project)
        print("Model:","deterministic local simulation" if args.simulate_model else config["llm"]["model"])
        print("Pair the existing Step 14 Studio plugin with this token LOCALLY:")
        print("PAIRING TOKEN:",bridge.pairing_token)
        print("Do not post tokens or private script source in chat or GitHub.")
        print("No Lua execution, Studio writes, SQLite or project-memory changes.")
        print("Commands: status | inspect | evidence | draft | run | progress | exit")
        while True:
            try:
                command=input("grounded-read> ").strip().lower()
            except (EOFError,KeyboardInterrupt):
                print()
                break
            if command in ("exit","quit","stop"):
                break
            try:
                if command=="status":
                    print("Studio plugin paired:","YES" if bridge.connected else "NO")
                    print("Remaining read action budget:",executor.budget.snapshot().actions_remaining)
                elif command=="inspect":
                    if attempted_seed:
                        print("Initial inspection already attempted; restart this demo to retry.")
                        continue
                    attempted_seed=True
                    batch=actions.propose_actions(bootstrap_json(proposal.proposal_id),
                        proposal_id=proposal.proposal_id,step_id="S1")
                    record=executor.execute(batch.batch_id,"A1")
                    show_record(record)
                    if record.success:
                        executor.complete_inspect_step(proposal.proposal_id,"S1")
                        print("S1 completed using a real authenticated-plugin-reported receipt.")
                elif command=="evidence":
                    snapshot=drafter.evidence(proposal.proposal_id)
                    print("Evidence receipts:",len(snapshot.request_ids))
                    print("Observed nodes:",len(snapshot.nodes))
                    print("Evidence fingerprint:",snapshot.evidence_fingerprint)
                    print("Script source included:",snapshot.includes_script_source)
                    print("Independent Studio attestation:",snapshot.independent_studio_attestation)
                elif command=="draft":
                    if candidate is not None:
                        print("A draft already exists; complete or restart before making another.")
                        continue
                    candidate=drafter.propose(proposal.proposal_id,"S2",
                        goal="Read an existing checkpoint ModuleScript if observed, otherwise inspect an available service")
                    print("Model suggested VALIDATED READ-ONLY actions (NOT executed):")
                    print("Evidence fingerprint:",candidate.evidence_fingerprint)
                    for action in candidate.batch.actions:
                        print(" ",action.id,action.kind,"/".join(action.target))
                    print("Can execute from model text alone: False")
                elif command=="run":
                    if candidate is None:
                        print("No grounded batch exists; run 'draft' first.")
                        continue
                    for action in candidate.batch.actions:
                        record=executor.execute(candidate.batch.batch_id,action.id)
                        show_record(record)
                        if not record.success:
                            break
                    else:
                        executor.complete_inspect_step(proposal.proposal_id,"S2")
                        print("S2 completed with exact correlated read evidence.")
                    candidate=None
                elif command=="progress":
                    print("S1 inspected:",executor.step_completed(proposal.proposal_id,"S1"))
                    print("S2 grounded read complete:",executor.step_completed(proposal.proposal_id,"S2"))
                elif command:
                    print("Commands: status | inspect | evidence | draft | run | progress | exit")
            except Exception as exc:
                # Do not expose raw provider errors or Lua source in the UI.
                print("Read-only workflow stopped:",type(exc).__name__)
                if isinstance(exc,(GroundedDraftError,GroundedGenerationError)):
                    print("Reason:",str(exc))
    finally:
        executor.cancel()
        server.close()
        if model is not None:
            model.close()
        print("Step 16 ended; no Studio modifications or persistent writes.")


if __name__=="__main__":
    main()
