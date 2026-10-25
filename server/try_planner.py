# -----------------============================-----------------
# File: try_planner.py
# Description: Manually tests Planner v0.1 with the configured local
#              Ollama model without executing, storing, or approving work.
# -----------------============================-----------------

from app.assistant.planner import Planner, PlannerValidationError
# Requests and validates a structured development plan.

from app.core.config import load_config
# Loads the active local model and Ollama connection settings.

from app.llm.ollama_provider import OllamaProvider
# Connects to the existing local Ollama HTTP endpoint.


# ============================================================
# Read-only development plan preview
# ============================================================

def main() -> None:
    """Generate and print one proposed plan without applying any steps."""

    # Read the same configuration used by your existing chat CLI.
    config = load_config()
    llm = config["llm"]

    # Construct a dedicated provider for this single manual test.
    # Its close() method will be called even if generation fails.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=config["generation"],
    )

    try:
        # Keep initial testing modest to reduce the risk of exceeding
        # gpt-oss:20b's configured maximum generated token count.
        planner = Planner(provider, max_steps=5)

        print("RobloxAI Planner v0.1 — proposal preview only")
        print(f"Model: {llm['model']}")
        print("No files, Roblox Studio objects, or memories will be changed.\n")

        # This is a single-line input, consistent with the chat CLI.
        request = input("What should RobloxAI plan? ").strip()
        if not request:
            print("No request supplied; nothing generated.")
            return

        # This calls Ollama once, then validates the JSON response.
        plan = planner.create_plan(request)

        # Show the goal and immutable proposal status.
        print(f"\nGoal: {plan.goal}")
        print(f"Status: {plan.status} (not approved)")

        # Make assumptions and unresolved requirements visible.
        if plan.assumptions:
            print("\nUnconfirmed assumptions:")
            for note in plan.assumptions:
                print(f"  - {note}")

        if plan.open_questions:
            print("\nOpen questions:")
            for question in plan.open_questions:
                print(f"  - {question}")

        # Print each step, its type, and any dependencies.
        # Displaying steps never authorizes their execution.
        print("\nProposed steps:")
        for step in plan.steps:
            dependencies = ", ".join(step.depends_on) or "none"
            print(f"  {step.id}. {step.title} [{step.kind}]")
            print(f"      {step.description}")
            print(f"      Depends on: {dependencies}")

        print("\nNo actions were executed. Review before approval.")

    # Display errors from malformed or incomplete model output.
    # Provider errors intentionally remain separate from schema errors.
    except PlannerValidationError as exc:
        print(f"\nInvalid planner response: {exc}")

    finally:
        # Release the requests.Session connection regardless of outcome.
        provider.close()


# ============================================================
# Script entry point
# ============================================================

if __name__ == "__main__":
    # Importing this module in a test does not start the manual prompt.
    main()
