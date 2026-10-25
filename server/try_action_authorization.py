# -----------------============================-----------------
# File: try_action_authorization.py
# Description: Demonstrates two separate human decisions: first a
#              PLAN review, then an EXACT ACTION authorization.
#              NO Studio tools, SQLite writes, or file modifications.
# Version: 0.1.0
# -----------------============================-----------------

from __future__ import annotations
# Supports modern annotations and keeps imports straightforward.

import json
# Serializes a single safe, inert example action description.

from app.assistant.context_manager import ContextManager
# Applies the same estimated token budget used in the existing chat CLI.

from app.assistant.orchestrator import Orchestrator
# Stores the proposed plan in temporary process memory.

from app.assistant.planner import Planner
# Generates one validated proposal using the configured local model.

from app.core.config import load_config
# Reads the existing TOML settings without modifying them.

from app.llm.ollama_provider import OllamaProvider
# Makes one local Ollama generation request for the initial plan.

from app.services.action_service import ActionService
# Validates an inert example Studio hierarchy-inspection draft.

from app.services.approval_service import ApprovalService
# Captures a separate human plan-review decision before action review.

from app.services.action_authorization_service import ActionAuthorizationService
# Records exact-action consent, never passes control to a Studio executor.


# ============================================================
# Trusted human-facing display helpers
# ============================================================

def show_plan_preview(preview) -> None:
    """Display the COMPLETE planned scope before accepting a decision."""

    # The trusted CLI, not the LLM, owns the confirmation prompt.
    print("\n--- HUMAN PLAN REVIEW ---")
    print(f"Request: {preview.request.request_id}")
    print(f"Proposal: {preview.request.proposal_id}")
    print(f"Goal: {preview.goal}")
    print(f"Plan fingerprint: {preview.request.fingerprint}")
    print(f"Expires UTC: {preview.request.expires_at.isoformat()}")

    # Explicitly label assumptions so review does not turn them into facts.
    for assumption in preview.assumptions:
        print(f"Unconfirmed assumption: {assumption}")
    for question in preview.open_questions:
        print(f"Open question: {question}")

    # Show the human every plan step in the selected plan-wide scope.
    for step_id, title, description, prerequisites in preview.steps:
        print(f"  {step_id}. {title}")
        print(f"      {description}")
        print(f"      Depends on: {', '.join(prerequisites) or 'none'}")

    print("Plan review alone does NOT authorize any Studio action.")
    print(f"To approve the PLAN review: {preview.approve_phrase}")
    print(f"To reject the PLAN review: {preview.reject_phrase}")


def show_action_preview(preview) -> None:
    """Display an EXACT action including full source when applicable."""

    # Action authorization must be a different human confirmation.
    print("\n--- SEPARATE HUMAN ACTION REVIEW ---")
    print(f"Authorization request: {preview.request.request_id}")
    print(f"Action batch: {preview.request.batch_id}")
    print(f"Action ID: {preview.request.action_id}")
    print(f"Parent proposal: {preview.request.proposal_id}")
    print(f"Plan fingerprint: {preview.request.plan_fingerprint}")
    print(f"Action fingerprint: {preview.request.action_fingerprint}")
    print(f"Step: {preview.request.step_id} — {preview.step_title}")
    print(f"Operation: {preview.kind}")
    print(f"Proposed target segments: {list(preview.target)!r}")

    # Display operation-specific parameters without altering their values.
    if preview.max_depth is not None:
        print(f"Max depth: {preview.max_depth}")
    if preview.expected_sha256 is not None:
        print(f"Expected existing source SHA-256: {preview.expected_sha256}")
    if preview.source is not None:
        # IMPORTANT: never abbreviate a write payload in a real UI.
        print("FULL proposed replacement Luau source:")
        print(preview.source)

    for warning in preview.warnings:
        print(f"WARNING: {warning}")
    print(f"Expires UTC: {preview.request.expires_at.isoformat()}")
    print(f"To record ACTION consent: {preview.authorize_phrase}")
    print(f"To deny this ACTION: {preview.deny_phrase}")


# ============================================================
# Manual two-stage workflow — preview only
# ============================================================

def main() -> None:
    """Generate one plan, review twice, and prove execution stays locked."""

    # Read all model settings from the existing user configuration files.
    config = load_config()
    llm = config["llm"]
    generation = config["generation"]

    # Reuse the local model's actual context/output allocations.
    manager = ContextManager(
        context_window=generation["num_ctx"],
        max_output_tokens=generation["num_predict"],
        safety_margin=config.get("context", {}).get("safety_margin_tokens", 384),
    )

    # The HTTP session is closed in finally on every outcome.
    provider = OllamaProvider(
        base_url=llm["base_url"], model=llm["model"],
        timeout_seconds=llm["timeout_seconds"], generation=generation,
    )

    try:
        # Assemble the existing trusted services without a Studio executor.
        planner = Planner(provider, max_steps=5, context_manager=manager)
        orchestrator = Orchestrator(planner)
        plan_approvals = ApprovalService(orchestrator)
        orchestrator.attach_approval_service(plan_approvals)
        actions = ActionService(orchestrator)
        authorizations = ActionAuthorizationService(actions, orchestrator)

        print("RobloxAI Action-Level Authorization v0.1 — DRY RUN")
        print(f"Model: {llm['model']}")
        print("Studio execution: DISABLED")
        print("File changes, database writes, project-memory updates: DISABLED")
        print("A second exact-action approval is required after plan review.\n")

        # One model call creates the plan; remaining steps use trusted Python.
        request = input("What should RobloxAI plan? ").strip()
        if not request:
            print("Empty request: nothing generated or stored.")
            return
        proposal = orchestrator.propose(request)
        print(f"\nProposal ID: {proposal.proposal_id}")
        print(f"Goal: {proposal.plan.goal}")
        print("Plan remains a proposal; no actions have executed.")

        # The first human review covers the COMPLETE proposed plan.
        plan_request = orchestrator.request_review(proposal.proposal_id)
        plan_preview = orchestrator.preview_review(proposal.proposal_id, plan_request.request_id)
        show_plan_preview(plan_preview)
        plan_confirmation = input("Plan decision (exact phrase or Enter): ")

        if plan_confirmation == plan_preview.approve_phrase:
            orchestrator.approve_review(
                proposal.proposal_id, plan_request.request_id,
                confirmation=plan_confirmation,
                reviewed_fingerprint=plan_preview.request.fingerprint,
            )
            print("Plan review recorded: APPROVED (still no tool permission)")
        elif plan_confirmation == plan_preview.reject_phrase:
            orchestrator.reject_review(
                proposal.proposal_id, plan_request.request_id,
                confirmation=plan_confirmation,
            )
            print("Plan review recorded: REJECTED. No action will be reviewed.")
            return
        else:
            print("No exact plan confirmation. Plan review remains pending.")
            return

        # Example draft is built by the trusted SCRIPT, not by a second LLM
        # response. The target is deliberately NOT verified to exist.
        step_id = proposal.plan.steps[0].id
        action_text = json.dumps({
            "schema_version": 1,
            "proposal_id": proposal.proposal_id,
            "step_id": step_id,
            "actions": [{
                "id": "A1", "kind": "studio.inspect_hierarchy",
                "target": ["ServerScriptService"],
                "parameters": {"max_depth": 2},
            }],
        })
        batch = actions.propose_actions(
            action_text, proposal_id=proposal.proposal_id, step_id=step_id,
        )
        print(f"\nCreated validated ACTION DRAFT: {batch.batch_id}")
        print("Proposed target exists? NOT CHECKED")

        # The next request specifically selects only action A1.
        action_request = authorizations.request_action(batch.batch_id, "A1")
        action_preview = authorizations.preview(action_request.request_id)
        show_action_preview(action_preview)
        action_confirmation = input("Action decision (exact phrase or Enter): ")

        if action_confirmation == action_preview.authorize_phrase:
            decision = authorizations.authorize(
                action_request.request_id,
                confirmation=action_confirmation,
                reviewed_action_fingerprint=action_preview.request.action_fingerprint,
                reviewed_plan_fingerprint=action_preview.request.plan_fingerprint,
            )
            print(f"\nAction human decision recorded: {decision.status.upper()}")
        elif action_confirmation == action_preview.deny_phrase:
            decision = authorizations.deny(
                action_request.request_id, confirmation=action_confirmation,
            )
            print(f"\nAction human decision recorded: {decision.status.upper()}")
        else:
            print("\nNo exact action confirmation. Request remains pending.")

        # Even TWO human approvals do not provide an execution interface.
        print("\n--- FINAL SAFETY RESULT ---")
        print(f"Plan review status: {orchestrator.review(proposal.proposal_id).steps[0].review_status}")
        print(f"Action consent status: {authorizations.get_status(action_request.request_id)}")
        print(f"Can execute Studio action: {actions.review_batch(batch.batch_id).can_execute}")
        print("Trusted Studio executor: NOT IMPLEMENTED")
        print("No Studio, file, or database changes were performed.")

    except (ValueError, RuntimeError) as error:
        # Validation and model failures are reported without side effects.
        print(f"\nPreview stopped: {error}")
    finally:
        # Close the reusable Ollama HTTP session after this manual preview.
        provider.close()


# ============================================================
# CLI entry point
# ============================================================

if __name__ == "__main__":
    # Importing this module in pytest will not run the interactive CLI.
    main()
