import math


def check_context_limit(text: str, num_ctx: int, safety_margin: float = 0.10) -> dict:
    """
    Estimates token count and checks if the text exceeds the context window.

    Args:
        text: The input prompt/string to evaluate.
        num_ctx: Context-window allocation in tokens (e.g., 2048, 4096, 8192).
        safety_margin: Fractional buffer (0.10 = 10%) reserved to prevent overflow
                       and leave room for generation/system overhead.

    Returns:
        dict with estimated tokens, remaining tokens, and boolean status flags.
    """
    # Blended heuristic:
    # 1 token ≈ 4 characters in standard English prose.
    # 1 token ≈ 0.75 words (or ~1.33 tokens per word).
    text = text.strip()
    char_estimate = len(text) / 4.0
    word_estimate = len(text.split()) * 1.33

    # Taking the average (or higher for code/symbols) provides a resilient estimate
    estimated_tokens = math.ceil((char_estimate + word_estimate) / 2) if text.strip() else 0

    effective_ctx = int(num_ctx * (1.0 - safety_margin))
    is_reached = estimated_tokens >= num_ctx
    is_near_limit = estimated_tokens >= effective_ctx
    remaining = max(0, num_ctx - estimated_tokens)

    return {
        "estimated_tokens": estimated_tokens,
        "num_ctx": num_ctx,
        "remaining_tokens": remaining,
        "is_reached": is_reached,  # Exceeds total context limit
        "is_near_limit": is_near_limit  # Within the safety buffer threshold
    }


# --- Example Usage ---
sample_prompt = """
Active project: memory format

Persistent project memory:
Treat the following as established project context. Preserve its confirmed decisions and constraints. If the user's new request conflicts with it, clarify the intended change.

Let's implement **Step  next: Structured Project Memory** for RobloxAI. Current status: - 42 tests passing. - Ollama integration with `gpt-oss:20b` works. - SQLite conversation persistence works. - `ProjectMemoryStore` is implemented and tested. - `ChatService` injects selected project memory into the model's prompt. - CLI supports `/projects`, `/project NAME`, `/project off`, `/memory`, and `/memory-save`. - Project memory is manually saved and persists across restarts. - Conversation history and project memory share `server/data/robloxai.db`. ## Goals 1. Design a structured format for project memory that can preserve:   - Project overview and goals.   - Confirmed gameplay mechanics and design decisions.   - Technical architecture and code organization.   - Scripts, systems, and implementation status.   - Constraints and requirements.   - Open questions and unresolved decisions.   - Future features and planned improvements. 2. Keep memory concise, organized, and useful to the LLM. Avoid storing the entire conversation history as project memory. 3. Maintain a clear distinction between:   - Confirmed decisions.   - Proposed ideas that have not been approved.   - Unresolved questions.   - Completed, in-progress, and planned features. 4. Preserve the existing `/memory-save` workflow. Do not silently overwrite saved project memory or automatically accept the model's suggestions. Any future memory update proposed by RobloxAI must require my explicit approval. 5. Keep the implementation modular and maintainable. Avoid unnecessary rewrites of the working SQLite storage layer and existing code. 6. Add or update tests for validation, persistence, structured memory formatting, and correct prompt integration. Keep all existing tests passing. ## Workflow Proceed one step at a time: 1. Inspect the existing implementation and identify the smallest necessary changes. 2. Explain the proposed structure and design before implementing it. 3. Implement only the current step. 4. Run the relevant tests and fix any regressions. 5. Wait for my confirmation before moving to the next step. Do not implement every feature at once. Start by designing the structured project-memory format and its validation rules, then wait for my approval before coding.

User's current message:
Let's proceed with Step 1: Design the Structured Project Memory Format. Inspect the existing ProjectMemoryStore, ChatService, and their tests before proposing changes. Design a structured project-memory format for RobloxAI supporting: project overview (name, description, goals, status), confirmed decisions, unapproved proposed ideas, technical architecture (systems, modules, scripts, dependencies, interfaces), implementation status (completed, in-progress, blocked, planned), constraints, open questions, and future plans. Keep the format concise enough for the model's context window, easy for Python to validate and the LLM to understand, and versioned for future schema changes. Explain how existing plain-text memories such as "neon" remain readable during migration. Never promote suggestions to confirmed decisions automatically, and never overwrite saved memory without explicit approval. For this step, design only: present the schema, explain each field, provide one realistic Roblox game example, and describe validation and backward-compatibility rules. Do not modify code yet. Wait for my approval before implementing anything.

""".strip()



"""
Let's implement **Step  next: Structured Project Memory** for RobloxAI. Current status: - 42 tests passing. - Ollama integration with `gpt-oss:20b` works. - SQLite conversation persistence works. - `ProjectMemoryStore` is implemented and tested. - `ChatService` injects selected project memory into the model's prompt. - CLI supports `/projects`, `/project NAME`, `/project off`, `/memory`, and `/memory-save`. - Project memory is manually saved and persists across restarts. - Conversation history and project memory share `server/data/robloxai.db`. ## Goals 1. Design a structured format for project memory that can preserve:   - Project overview and goals.   - Confirmed gameplay mechanics and design decisions.   - Technical architecture and code organization.   - Scripts, systems, and implementation status.   - Constraints and requirements.   - Open questions and unresolved decisions.   - Future features and planned improvements. 2. Keep memory concise, organized, and useful to the LLM. Avoid storing the entire conversation history as project memory. 3. Maintain a clear distinction between:   - Confirmed decisions.   - Proposed ideas that have not been approved.   - Unresolved questions.   - Completed, in-progress, and planned features. 4. Preserve the existing `/memory-save` workflow. Do not silently overwrite saved project memory or automatically accept the model's suggestions. Any future memory update proposed by RobloxAI must require my explicit approval. 5. Keep the implementation modular and maintainable. Avoid unnecessary rewrites of the working SQLite storage layer and existing code. 6. Add or update tests for validation, persistence, structured memory formatting, and correct prompt integration. Keep all existing tests passing. ## Workflow Proceed one step at a time: 1. Inspect the existing implementation and identify the smallest necessary changes. 2. Explain the proposed structure and design before implementing it. 3. Implement only the current step. 4. Run the relevant tests and fix any regressions. 5. Wait for my confirmation before moving to the next step. Do not implement every feature at once. Start by designing the structured project-memory format and its validation rules, then wait for my approval before coding.

Let's proceed with Step 1: Design the Structured Project Memory Format. Inspect the existing ProjectMemoryStore, ChatService, and their tests before proposing changes. Design a structured project-memory format for RobloxAI supporting: project overview (name, description, goals, status), confirmed decisions, unapproved proposed ideas, technical architecture (systems, modules, scripts, dependencies, interfaces), implementation status (completed, in-progress, blocked, planned), constraints, open questions, and future plans. Keep the format concise enough for the model's context window, easy for Python to validate and the LLM to understand, and versioned for future schema changes. Explain how existing plain-text memories such as "neon" remain readable during migration. Never promote suggestions to confirmed decisions automatically, and never overwrite saved memory without explicit approval. For this step, design only: present the schema, explain each field, provide one realistic Roblox game example, and describe validation and backward-compatibility rules. Do not modify code yet. Wait for my approval before implementing anything.

"""
ctx_limit = 8192

result = check_context_limit(sample_prompt, num_ctx=ctx_limit)

print(f"Estimated Tokens : {result['estimated_tokens']}")
print(f"Remaining Space  : {result['remaining_tokens']}")
print(f"Reached Context? : {result['is_reached']}")
print(f"Near Limit (>90%): {result['is_near_limit']}")