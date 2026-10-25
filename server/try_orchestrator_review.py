# -----------------============================-----------------
# File: try_orchestrator_review.py
# Description: Manually previews the Orchestrator v0.2 review lifecycle
#              using a local model and explicit human confirmation.
#              NEVER executes Studio tools or changes persistent data.
# Version: 0.2.0
# -----------------============================-----------------

from __future__ import annotations
# Allows modern annotations without eagerly resolving every type.

from app.assistant.context_manager import ContextManager
# Applies the active model's context and output-token budgets.

from app.assistant.orchestrator import Orchestrator, OrchestrationError
# Tracks proposed plans and presents human-review state snapshots.

from app.assistant.planner import Planner, PlannerValidationError
# Generates strictly validated, proposal-only JSON through the LLM.

from app.core.config import load_config
# Reads the user's existing TOML settings without changing them.

from app.llm.ollama_provider import OllamaProvider
# Sends one plan-generation request to the local Ollama service.

from app.services.approval_service import ApprovalError, ApprovalService
# Records explicit human review decisions, not tool permissions.


# ============================================================
# Trusted console review display
# ============================================================

def display_preview(preview) -> None:
    """Show the complete proposal scope before accepting human input."""

    # Only this trusted CLI reads the user confirmation. Never pass
    # model-generated text to the approve_review() method as a decision.
    print("\n--- REVIEW REQUEST ---")
    print(f"Request ID: {preview.request.request_id}")
    print(f"Proposal ID: {preview.request.proposal_id}")
    print(f"Scope: {preview.request.scope}")
    print(f"Project: {preview.request.project_name or 'none'}")
    print(f"Goal: {preview.goal}")
    print(f"Expires at (UTC): {preview.request.expires_at.isoformat()}")
    print(f"Fingerprint: {preview.request.fingerprint}")

    # Show all assumptions as *unconfirmed*, never as decisions.
    if preview.assumptions:
        print("Unconfirmed assumptions:")
        for assumption in preview.assumptions:
            print(f"  - {assumption}")

    # Unanswered questions remain visible after review approval.
    if preview.open_questions:
        print("Open questions:")
        for question in preview.open_questions:
            print(f"  - {question}")

    # Step-level scope displays only the step selected for review.
    print("Steps in review scope:")
    for step_id, title, description, depends_on in preview.steps:
        print(f"  {step_id}. {title}")
        print(f"      {description}")
        print(f"      Depends on: {', '.join(depends_on) or 'none'}")

    # Exact human commands are unique to this request and are not
    # read from, or decided by, the language model.
    print("\nREVIEW DOES NOT GRANT STUDIO OR TOOL PERMISSIONS.")
    print(f"Approve by entering exactly: {preview.approve_phrase}")
    print(f"Reject by entering exactly: {preview.reject_phrase}")
    print("Press Enter to leave the request pending.")


# ============================================================
# Orchestrator v0.2 live demonstration
# ============================================================

def main() -> None:
    """Create a temporary proposal, review it, and show all blockers."""

    # Load settings without editing the filesystem or SQLite database.
    config = load_config()
    llm = config["llm"]
    generation = config["generation"]

    # Use the same conservative budget already used by the main CLI.
    manager = ContextManager(
        context_window=generation["num_ctx"],
        max_output_tokens=generation["num_predict"],
        safety_margin=config.get("context", {}).get("safety_margin_tokens", 384),
    )

    # This provider is owned by the script and closed in finally.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=generation,
    )

    try:
        # Link the same validated planner, temporary orchestrator, and
        # review registry used by unit/integration tests.
        planner = Planner(provider, max_steps=5, context_manager=manager)
        orchestrator = Orchestrator(planner)
        approvals = ApprovalService(orchestrator)
        orchestrator.attach_approval_service(approvals)

        print("RobloxAI Orchestrator v0.2 — review lifecycle ONLY")
        print(f"Model: {llm['model']}")
        print("File edits, SQLite writes, Studio changes: DISABLED")
        print("Tool execution and action-level authorization: NOT IMPLEMENTED\n")

        # Generate exactly one new plan through the existing local model.
        request_text = input("What should RobloxAI plan? ").strip()
        if not request_text:
            print("Empty request; no proposal was created.")
            return

        proposal = orchestrator.propose(request_text)
        print(f"\nProposal ID: {proposal.proposal_id}")
        print(f"Goal: {proposal.plan.goal}")
        print(f"Status: {proposal.status} (not an execution authorization)")

        # Require an exact plan-wide or step-specific human review scope.
        selected_scope = input("Review scope (plan or S1/S2/...): ").strip()
        step_id = None if selected_scope.lower() in ("", "plan") else selected_scope
        approval_request = orchestrator.request_review(proposal.proposal_id, step_id=step_id)
        preview = orchestrator.preview_review(proposal.proposal_id, approval_request.request_id)
        display_preview(preview)

        # A user copying the exact printed command makes the decision.
        # Any other input—including explanatory prose—leaves it pending.
        human_text = input("Human decision (exact phrase or Enter): ")
        if human_text == preview.approve_phrase:
            orchestrator.approve_review(
                proposal.proposal_id,
                approval_request.request_id,
                confirmation=human_text,
                reviewed_fingerprint=preview.request.fingerprint,
            )
            print("\nHuman review recorded: APPROVED (execution still blocked)")
        elif human_text == preview.reject_phrase:
            orchestrator.reject_review(
                proposal.proposal_id,
                approval_request.request_id,
                confirmation=human_text,
            )
            print("\nHuman review recorded: REJECTED (execution still blocked)")
        else:
            print("\nNo decision recorded; review remains pending.")

        # Summarize the actual review status and blockers for every step.
        print("\n--- ORCHESTRATOR REVIEW ---")
        for step in orchestrator.review(proposal.proposal_id).steps:
            print(f"{step.step_id}. {step.title}")
            print(f"    Review status: {step.review_status}")
            print(f"    Can execute: {step.can_execute}")
            for blocker in step.blockers:
                print(f"    - {blocker}")

        print("\nNo changes made to Studio, SQLite, or project files.")

    except (ValueError, ApprovalError, OrchestrationError, PlannerValidationError) as error:
        # Report normal validation, state or approval failures safely.
        print(f"\nReview error: {error}")
    finally:
        # Release the HTTP session for both success and error paths.
        provider.close()


# ============================================================
# Entry point
# ============================================================

if __name__ == "__main__":
    # Tests may import this file without immediately running the LLM.
    main()
