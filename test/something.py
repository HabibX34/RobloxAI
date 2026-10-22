def _build_prompt(
        message: str,
        history: list[dict[str, str]],
        project_memory: str | None = None,
) -> str:
    _active_project_name = "Neon Arena"
    # Each item will become a section of the final prompt.
    sections: list[str] = []

    # Include the selected project name when one is active.
    if _active_project_name is not None:
        sections.append(
            f"Active project: {_active_project_name}"
        )

    # Include saved project context when available.
    if project_memory:
        sections.append(
            "Persistent project memory:\n"
            "Treat the following as established project context. "
            "Preserve its confirmed decisions and constraints. "
            "If the user's new request conflicts with it, "
            "clarify the intended change.\n\n"
            f"{project_memory}"
        )

    _max_history_turns = 4
    # Keep only the most recent configured number of turns.
    # Each turn normally contains two messages: user + assistant.
    recent_history = history[-(_max_history_turns * 2):]

    # Add previous messages in chronological order.
    if recent_history:
        sections.append("Previous conversation:")

        for entry in recent_history:
            # Display user messages as "User" and every other
            # role as "RobloxAI".
            role = (
                "User"
                if entry["role"] == "user"
                else "RobloxAI"
            )
            sections.append(f"{role}: {entry['content']}")

    # Always include the latest user message.
    sections.append(f"User's current message:\n{message}")

    # Separate the prompt sections with blank lines.
    return "\n\n".join(sections)


msg= "Let's proceed with Step 1: Design the Structured Project Memory Format. Inspect the existing ProjectMemoryStore, ChatService, and their tests before proposing changes. Design a structured project-memory format for RobloxAI supporting: project overview (name, description, goals, status), confirmed decisions, unapproved proposed ideas, technical architecture (systems, modules, scripts, dependencies, interfaces), implementation status (completed, in-progress, blocked, planned), constraints, open questions, and future plans. Keep the format concise enough for the model's context window, easy for Python to validate and the LLM to understand, and versioned for future schema changes. Explain how existing plain-text memories such as \"neon\" remain readable during migration. Never promote suggestions to confirmed decisions automatically, and never overwrite saved memory without explicit approval. For this step, design only: present the schema, explain each field, provide one realistic Roblox game example, and describe validation and backward-compatibility rules. Do not modify code yet. Wait for my approval before implementing anything."
project_memory = "Let's implement **Step  next: Structured Project Memory** for RobloxAI. Current status: - 42 tests passing. - Ollama integration with `gpt-oss:20b` works. - SQLite conversation persistence works. - `ProjectMemoryStore` is implemented and tested. - `ChatService` injects selected project memory into the model's prompt. - CLI supports `/projects`, `/project NAME`, `/project off`, `/memory`, and `/memory-save`. - Project memory is manually saved and persists across restarts. - Conversation history and project memory share `server/data/robloxai.db`. ## Goals 1. Design a structured format for project memory that can preserve:   - Project overview and goals.   - Confirmed gameplay mechanics and design decisions.   - Technical architecture and code organization.   - Scripts, systems, and implementation status.   - Constraints and requirements.   - Open questions and unresolved decisions.   - Future features and planned improvements. 2. Keep memory concise, organized, and useful to the LLM. Avoid storing the entire conversation history as project memory. 3. Maintain a clear distinction between:   - Confirmed decisions.   - Proposed ideas that have not been approved.   - Unresolved questions.   - Completed, in-progress, and planned features. 4. Preserve the existing `/memory-save` workflow. Do not silently overwrite saved project memory or automatically accept the model's suggestions. Any future memory update proposed by RobloxAI must require my explicit approval. 5. Keep the implementation modular and maintainable. Avoid unnecessary rewrites of the working SQLite storage layer and existing code. 6. Add or update tests for validation, persistence, structured memory formatting, and correct prompt integration. Keep all existing tests passing. ## Workflow Proceed one step at a time: 1. Inspect the existing implementation and identify the smallest necessary changes. 2. Explain the proposed structure and design before implementing it. 3. Implement only the current step. 4. Run the relevant tests and fix any regressions. 5. Wait for my confirmation before moving to the next step. Do not implement every feature at once. Start by designing the structured project-memory format and its validation rules, then wait for my approval before coding."


prompt = _build_prompt(msg, [], project_memory)

print(prompt)