# -----------------============================-----------------
# File: try_orchestrator.py
# Description: Manually previews an unapproved RobloxAI development plan
#              using the real local Ollama model and ContextManager.
#              Does not modify conversation history, project memory,
#              local files, or Roblox Studio objects.
# -----------------============================-----------------

from app.assistant.context_manager import ContextManager
# Reuses the bounded prompt system from the existing chat service.

from app.assistant.orchestrator import Orchestrator, OrchestrationError
# Coordinates session-local proposals and safe, blocked step previews.

from app.assistant.planner import Planner, PlannerValidationError
# Generates and validates a strict JSON development plan.

from app.core.config import load_config
# Loads the model and generation settings from the existing TOML files.

from app.llm.ollama_provider import OllamaProvider, OllamaProviderError
# Uses the configured local Ollama service without any external API key.


# ============================================================
# Preview-only live orchestrator test
# ============================================================

def main() -> None:
    """Propose and review one plan without approving or executing it."""

    # Read exactly the same resolved configuration as the normal CLI.
    config = load_config()
    llm = config["llm"]
    generation = config["generation"]

    # A context budget must use the model's effective generation limits.
    # Keep the same safety-margin default as your existing CLI.
    context = ContextManager(
        context_window=generation.get("num_ctx", config.get("context", {}).get("default_context_tokens", 8192)),
        max_output_tokens=generation.get("num_predict", 4096),
        safety_margin=config.get("context", {}).get("safety_margin_tokens", 384),
    )

    # Set up the local provider. The finally block closes its session.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=generation,
    )

    try:
        # The planner uses the context budget and validates generated JSON.
        planner = Planner(provider, context_manager=context, max_steps=5)

        # The orchestrator can store and preview proposals in memory.
        # It cannot approve or execute a proposed action.
        orchestrator = Orchestrator(planner)

        print("RobloxAI Orchestrator v0.1 — preview-only test")
        print(f"Model: {llm['model']}")
        print("Changes to Studio, files, SQLite, and project memory: DISABLED")
        print("Approvals and tool execution: NOT IMPLEMENTED\n")

        # One-line terminal input matches the behavior of existing scripts.
        request = input("What should RobloxAI plan? ").strip()
        if not request:
            print("Empty request; no proposal generated.")
            return

        # Generate a plan through the trusted Planner validation layer.
        proposal = orchestrator.propose(request)

        # Read the safe review snapshot; this operation is model-free.
        review = orchestrator.review(proposal.proposal_id)
        print(f"\nProposal ID: {proposal.proposal_id}")
        print(f"Goal: {proposal.plan.goal}")
        print(f"Status: {proposal.status} (not approved)")
        print(f"Created at (UTC): {proposal.created_at.isoformat()}")

        # Display model assumptions and questions as UNCONFIRMED notes.
        if proposal.plan.assumptions:
            print("\nUnconfirmed assumptions:")
            for assumption in proposal.plan.assumptions:
                print(f"  - {assumption}")

        if review.open_questions:
            print("\nOpen questions:")
            for question in review.open_questions:
                print(f"  - {question}")

        print("\nProposed steps (all execution blocked):")
        for step in review.steps:
            print(f"  {step.step_id}. {step.title} [{step.kind}]")
            print(f"      Prerequisites: {', '.join(step.depends_on) or 'none'}")
            print(f"      Can execute: {step.can_execute}")
            for blocker in step.blockers:
                print(f"      - {blocker}")

        # Diagnostics show whether context was omitted, NOT deleted.
        if planner.last_context_result is not None:
            result = planner.last_context_result
            print(f"\nEstimated planning input: {result.estimated_input_tokens} tokens")
            print("Omitted context: " + (", ".join(result.omitted_sections) or "none"))

        # This is the final state of a v0.1 proposal.
        print("\nNo changes were made. Proposal requires future approval infrastructure.")

    except (PlannerValidationError, OllamaProviderError, OrchestrationError, ValueError) as exc:
        # Report expected failures; never treat invalid output as approval.
        print(f"\nOrchestrator could not produce a valid proposal: {exc}")

    finally:
        # Always close the local provider's HTTP session.
        provider.close()


# ============================================================
# Direct script entry point
# ============================================================

if __name__ == "__main__":
    # Importing this file in tests does not call Ollama.
    main()
