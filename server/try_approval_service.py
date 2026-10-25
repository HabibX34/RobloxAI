# -----------------============================-----------------
# File: try_approval_service.py
# Description: Demonstrates plan review, explicit human approval,
#              and rejection without executing any Roblox Studio action.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Defers evaluation of forward-referenced type annotations.

from app.assistant.context_manager import ContextManager
# Keeps the planning request within the active model's context budget.

from app.assistant.orchestrator import Orchestrator
# Generates a temporary, still-unapproved development proposal.

from app.assistant.planner import Planner
# Requests a structured, strictly validated JSON development plan.

from app.core.config import load_config
# Loads the same local Ollama settings as the main RobloxAI CLI.

from app.llm.ollama_provider import OllamaProvider
# Calls the configured local model for an initial proposal only.

from app.services.approval_service import ApprovalError, ApprovalService
# Records review decisions without touching Studio or persistent storage.


# ============================================================
# Human review preview
# ============================================================

def display_review(preview) -> None:
    """Print the complete plan or selected step before asking for input."""

    # A trusted user-facing surface must display what the person is
    # reviewing. This presentation does NOT itself grant permission.
    print("\n--- EXACT APPROVAL REVIEW ---")
    print(f"Request ID: {preview.request.request_id}")
    print(f"Proposal ID: {preview.request.proposal_id}")
    print(f"Scope: {preview.request.scope}")
    print(f"Project: {preview.request.project_name or 'none'}")
    print(f"Goal: {preview.goal}")
    print(f"Expires at (UTC): {preview.request.expires_at.isoformat()}")
    print(f"Fingerprint: {preview.request.fingerprint}")

    # Keep the model's assumptions separate from facts confirmed by users.
    if preview.assumptions:
        print("Unconfirmed assumptions:")
        for assumption in preview.assumptions:
            print(f"  - {assumption}")

    # Unanswered questions must never silently become confirmed choices.
    if preview.open_questions:
        print("Open questions:")
        for question in preview.open_questions:
            print(f"  - {question}")

    # Display exact step descriptions and the order constraints.
    print("Steps in this approval scope:")
    for step_id, title, description, depends_on in preview.steps:
        dependencies = ", ".join(depends_on) or "none"
        print(f"  {step_id}. {title}")
        print(f"      {description}")
        print(f"      Depends on: {dependencies}")

    print("\nIMPORTANT: An approval here records a REVIEW decision only.")
    print("It DOES NOT authorize tools or execute any Studio modifications.")
    print(f"To approve, enter EXACTLY: {preview.approve_phrase}")
    print(f"To reject, enter EXACTLY: {preview.reject_phrase}")
    print("Or press Enter to exit without deciding.\n")


# ============================================================
# Live local-model demonstration
# ============================================================

def main() -> None:
    """Run a single plan preview, then ask for explicit human review."""

    config = load_config()
    llm = config["llm"]
    generation = config["generation"]

    # Use the same bounded-context settings as the existing CLI.
    manager = ContextManager(
        context_window=generation["num_ctx"],
        max_output_tokens=generation["num_predict"],
        safety_margin=config.get("context", {}).get("safety_margin_tokens", 384),
    )

    # A dedicated provider can be closed in finally even on errors.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=generation,
    )

    try:
        # The reviewer receives validated plans, never raw executable JSON.
        planner = Planner(provider, max_steps=5, context_manager=manager)
        orchestrator = Orchestrator(planner)
        approvals = ApprovalService(orchestrator)

        print("RobloxAI Approval System v0.1 — review decisions ONLY")
        print(f"Model: {llm['model']}")
        print("Studio changes, file edits, database writes: DISABLED")
        print("Approval does not unlock a tool executor.\n")

        # Each manual run creates a fresh, temporary proposal.
        request_text = input("What should RobloxAI plan? ").strip()
        if not request_text:
            print("Nothing submitted; no request was created.")
            return

        # Planner invokes Ollama exactly once, validates the plan, and
        # Orchestrator keeps it in its session-local proposal registry.
        proposal = orchestrator.propose(request_text)
        print(f"\nProposal ID: {proposal.proposal_id}")

        # Permit either entire-plan review or a specific step, such as S1.
        # Selecting a step does not mean its dependencies are complete.
        scope = input("Approval scope (plan or S1/S2/...): ").strip()
        step_id = None if scope.casefold() in {"plan", ""} else scope
        approval_request = approvals.create_request(proposal.proposal_id, step_id=step_id)
        preview = approvals.review(approval_request.request_id)
        display_review(preview)

        # This input comes from a HUMAN using the CLI. Never forward text
        # from a model response into this decision function.
        confirmation = input("Human decision: ")
        if confirmation == preview.approve_phrase:
            decision = approvals.approve(
                approval_request.request_id,
                confirmation=confirmation,
                reviewed_fingerprint=preview.request.fingerprint,
            )
            print(f"\nReview recorded: {decision.status.upper()} — execution still BLOCKED")
        elif confirmation == preview.reject_phrase:
            decision = approvals.reject(
                approval_request.request_id,
                confirmation=confirmation,
            )
            print(f"\nReview recorded: {decision.status.upper()} — execution still BLOCKED")
        else:
            # Empty/incorrect input must not approve or reject anything.
            print("\nNo decision recorded; request remains pending in this process.")

        print(f"Current review status: {approvals.get_status(approval_request.request_id)}")
        print("No changes were made to Roblox Studio, SQLite, or project files.")

    except (ValueError, ApprovalError) as error:
        # Invalid step scope or approval state is reported without execution.
        print(f"\nApproval preview error: {error}")
    finally:
        # Release the HTTP session regardless of result or cancellation.
        provider.close()


# ============================================================
# Python script entry point
# ============================================================

if __name__ == "__main__":
    # Importing this module during testing does not start an Ollama run.
    main()
