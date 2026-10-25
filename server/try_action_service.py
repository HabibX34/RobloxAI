# -----------------============================-----------------
# File: try_action_service.py
# Description: Tests the local Planner → Orchestrator → ApprovalService
#              → ActionService pipeline with inert sample Studio actions.
#              Studio access, SQLite writes, and tool dispatch are DISABLED.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Allows postponed type annotation evaluation in future extensions.

import json
# Encodes a complete, strictly validated example action request.

from app.assistant.context_manager import ContextManager, ContextBudgetError
# Applies the selected model's prompt and response token reservations.

from app.assistant.orchestrator import Orchestrator, OrchestrationError
# Creates a session-only development proposal for the example operation.

from app.assistant.planner import Planner, PlannerValidationError
# Uses the actual validated plan-generation interface already tested.

from app.core.config import load_config
# Reads the same model and context settings as the existing CLI.

from app.llm.ollama_provider import OllamaProvider, OllamaProviderError
# Calls the user's local Ollama model exactly once and handles errors.

from app.services.approval_service import ApprovalService, ApprovalError
# Records a human PLAN review only; this is NOT action-level permission.

from app.services.action_service import ActionService, ActionValidationError, ActionStateError
# Validates the inert description and returns its execution blockers.


# ============================================================
# Human review display (no automation or hidden authorization)
# ============================================================

def show_review(preview) -> None:
    """Display the exact plan scope the user is asked to review."""

    print("\n--- HUMAN PLAN REVIEW ---")
    print(f"Request ID: {preview.request.request_id}")
    print(f"Plan fingerprint: {preview.request.fingerprint}")
    print(f"Goal: {preview.goal}")
    print(f"Expires (UTC): {preview.request.expires_at.isoformat()}")

    # Unverified details are always printed as assumptions.
    for item in preview.assumptions:
        print(f"Unconfirmed: {item}")
    for item in preview.open_questions:
        print(f"Open question: {item}")
    for step_id, title, description, dependencies in preview.steps:
        print(f"  {step_id}: {title}")
        print(f"    {description}")
        print(f"    Depends on: {', '.join(dependencies) or 'none'}")

    # An exact phrase is needed. Explanation text or model-generated
    # recommendations must never count as a real user's decision.
    print("\nThis is plan REVIEW only, not a tool execution grant.")
    print(f"Approve exactly: {preview.approve_phrase}")
    print(f"Reject exactly: {preview.reject_phrase}")
    print("Press Enter to leave this request pending.")


# ============================================================
# End-to-end preview (one Ollama plan; zero Studio operations)
# ============================================================

def main() -> None:
    """Create a real plan and attach a safe, nonexecuting action draft."""

    # Read config but never save or modify configuration or history.
    config = load_config()
    llm = config["llm"]
    generation = config["generation"]

    manager = ContextManager(
        context_window=generation["num_ctx"],
        max_output_tokens=generation["num_predict"],
        safety_margin=config.get("context", {}).get("safety_margin_tokens", 384),
    )

    # The provider is the only object that communicates with Ollama.
    # No Roblox Studio connection is created by this script.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=generation,
    )

    try:
        planner = Planner(provider, max_steps=5, context_manager=manager)
        orchestrator = Orchestrator(planner)
        approvals = ApprovalService(orchestrator)
        orchestrator.attach_approval_service(approvals)
        actions = ActionService(orchestrator)

        print("RobloxAI Trusted Action System v0.1 — DRY RUN ONLY")
        print(f"Model: {llm['model']}")
        print("Studio tool execution: DISABLED")
        print("Changes to SQLite, files, and project memory: DISABLED")
        print("Per-action authorization: NOT IMPLEMENTED\n")

        # This is a single-line prompt, consistent with previous CLI tests.
        request = input("What should RobloxAI plan? ").strip()
        if not request:
            print("Empty input; nothing generated.")
            return

        # Only the plan is model-generated; the example action below is
        # authored by this demo, NOT by a second model generation call.
        proposal = orchestrator.propose(request)
        selected_step = proposal.plan.steps[0]
        print(f"\nProposal ID: {proposal.proposal_id}")
        print(f"Goal: {proposal.plan.goal}")
        print(f"Selected step: {selected_step.id} ({selected_step.kind})")
        print("Proposal status: proposed")

        # Use a service-rooted target without claiming the service's
        # children or any checkpoint scripts have actually been inspected.
        sample = {
            "schema_version": 1,
            "proposal_id": proposal.proposal_id,
            "step_id": selected_step.id,
            "actions": [{
                "id": "A1",
                "kind": "studio.inspect_hierarchy",
                "target": ["ServerScriptService"],
                "parameters": {"max_depth": 2},
            }],
        }

        batch = actions.propose_actions(
            json.dumps(sample, ensure_ascii=False),
            proposal_id=proposal.proposal_id,
            step_id=selected_step.id,
        )
        print("\n--- VALIDATED ACTION DRAFT ---")
        print(f"Action batch ID: {batch.batch_id}")
        print(f"Plan fingerprint: {batch.plan_fingerprint}")
        print(f"Action fingerprint: {batch.action_fingerprint}")
        for item in batch.actions:
            print(f"  {item.id}: {item.kind}")
            print(f"    Proposed target: {' / '.join(item.target)}")
            print(f"    Proposed depth: {item.max_depth}")
        print("Target existence has NOT been checked.")

        # Review the exact original plan before accepting any decision.
        request_for_review = orchestrator.request_review(proposal.proposal_id)
        preview = orchestrator.preview_review(proposal.proposal_id, request_for_review.request_id)
        show_review(preview)

        # Approval is accepted ONLY through exact human input here.
        decision = input("Human review (exact phrase or Enter): ")
        if decision == preview.approve_phrase:
            orchestrator.approve_review(
                proposal.proposal_id, request_for_review.request_id,
                confirmation=decision,
                reviewed_fingerprint=preview.request.fingerprint,
            )
            print("Plan review: APPROVED (not action-authorized)")
        elif decision == preview.reject_phrase:
            orchestrator.reject_review(
                proposal.proposal_id, request_for_review.request_id,
                confirmation=decision,
            )
            print("Plan review: REJECTED")
        else:
            print("Plan review: pending")

        # This final review always returns can_execute=False, even
        # after approval. No action dispatch method exists in v0.1.
        result = actions.review_batch(batch.batch_id)
        print("\n--- TRUSTED ACTION SAFETY REVIEW ---")
        print(f"Plan review status: {result.step_review_status}")
        print(f"Can execute action: {result.can_execute}")
        for blocker in result.blockers:
            print(f"  - {blocker}")
        print("\nNo Studio, filesystem, or database changes were made.")

    except (ValueError, RuntimeError, PlannerValidationError, ContextBudgetError, OrchestrationError, ApprovalError, ActionValidationError, ActionStateError, OllamaProviderError) as exc:
        # A provider error or invalid model JSON is reported, not used.
        print(f"\nAction preview failed safely: {exc}")
    finally:
        # Close the HTTP session even when generation or validation fails.
        provider.close()


# ============================================================
# Manual entry point
# ============================================================

if __name__ == "__main__":
    # Importing this module from tests cannot start the interactive demo.
    main()
