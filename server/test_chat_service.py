# -----------------============================-----------------
# File: test_chat_service.py
# Description: Interactive CLI for bounded conversations and safe,
#              read-only structured planning proposals.
# -----------------============================-----------------

from pathlib import Path
# Resolves the application database path relative to this file.

from app.core.config import load_config
# Loads the active model profile and its effective generation settings.

from app.assistant.context_manager import ContextManager
# Prepares budget-aware prompts and records omitted context sections.

from app.assistant.chat_service import ChatService
# Coordinates model calls and persisted conversation history.

from app.assistant.planner import DevelopmentPlan, Planner
# Generates validated proposals without approving or executing actions.

from app.llm.ollama_provider import OllamaProvider
# Sends generation requests to the local Ollama server.

from app.storage.conversation_store import ConversationStore
# Persists conversations and messages in SQLite.

from app.storage.project_memory_store import ProjectMemoryStore
# Persists project-specific summaries independently of conversations.

from app.services.conversation_summary import ConversationSummaryService
from app.services.project_retrieval import KnowledgeRegistry, ProjectRetrieval
from app.services.studio_retrieval_session import StudioRetrievalSession
from app.services.source_redaction import redact_reference


# ============================================================
# Conversation display and selection helpers
# ============================================================

def get_conversation_label(
    service: ChatService,
    conversation_id: str,
) -> str:
    """Return a readable label based on the first user message."""

    # Read history without changing the stored title or message content.
    history = service.get_history(conversation_id)

    for entry in history:
        if entry["role"] == "user":
            # Convert multiline messages into a one-line menu label.
            title = entry["content"].replace("\n", " ").strip()

            # Avoid excessively wide conversation menus.
            if len(title) > 45:
                title = title[:42] + "..."

            return title or "Empty conversation"

    return "New conversation"


def list_conversations(service: ChatService) -> list[str]:
    """Print saved conversation labels and return their IDs."""

    conversation_ids = service.get_conversation_ids()

    if not conversation_ids:
        print("No conversations found.")
        return []

    print("\nSaved conversations:")

    for index, conversation_id in enumerate(conversation_ids, start=1):
        # Mark the active conversation without modifying storage.
        active = (
            " (active)"
            if conversation_id == service.active_conversation_id
            else ""
        )
        label = get_conversation_label(service, conversation_id)
        print(f"{index}. {label}{active}")

    print()
    return conversation_ids


def resolve_conversation(
    service: ChatService,
    number: str,
) -> str | None:
    """Translate a one-based menu number into a conversation ID."""

    # Reject inputs such as names, negative signs, or decimal values.
    if not number.isdigit():
        print("Use a conversation number, e.g. /switch 2.\n")
        return None

    # Convert one-based menu numbering to a zero-based Python index.
    conversation_ids = service.get_conversation_ids()
    index = int(number) - 1

    if index < 0 or index >= len(conversation_ids):
        print("Invalid conversation number.\n")
        return None

    return conversation_ids[index]


# ============================================================
# Project-memory commands
# ============================================================

def list_projects(service: ChatService) -> None:
    """Print projects with saved memory and mark the active project."""

    # This private attribute is retained for compatibility with the
    # existing CLI; a public accessor can replace it in a later step.
    memory_store = service._memory_store
    projects = memory_store.list_projects()

    if not projects:
        print("No projects have saved memory yet.\n")
        return

    print("\nProjects with saved memory:")

    for index, project_name in enumerate(projects, start=1):
        # Compare names case-insensitively, like ProjectMemoryStore.
        active = (
            " (active)"
            if project_name.casefold()
            == (service.active_project_name or "").casefold()
            else ""
        )
        print(f"{index}. {project_name}{active}")

    print()


def show_project_memory(service: ChatService) -> None:
    """Display the current project's saved memory without changing it."""

    project_name = service.active_project_name

    if project_name is None:
        print("Select a project first using /project <project name>.\n")
        return

    memory = service.get_active_project_memory()

    if memory is None:
        print(f"No saved memory for '{project_name}'.\n")
        return

    print(f"\n--- Memory: {project_name} ---")
    print(memory)
    print("--------------------------------\n")


def save_project_memory(
    service: ChatService,
    memory_store: ProjectMemoryStore,
) -> None:
    """Replace memory only after the user explicitly confirms it."""

    project_name = service.active_project_name

    if project_name is None:
        print("Select a project first using /project <project name>.\n")
        return

    print(f"\nEnter the complete memory summary for '{project_name}'.")
    print("This replaces the existing summary.")
    print("Press Enter on an empty line to cancel.\n")

    # Preserve the original one-line entry workflow.
    summary = input("Summary: ").strip()

    if not summary:
        print("Nothing saved: summary cannot be empty.\n")
        return

    # The default answer is no; nothing is written without 'y'.
    confirmation = input(
        f"Replace saved memory for '{project_name}'? (y/N): "
    ).strip().lower()

    if confirmation != "y":
        print("Cancelled.\n")
        return

    memory_store.save_memory(project_name, summary)
    print("Project memory saved.\n")


# ============================================================
# Context Manager configuration and diagnostics
# ============================================================

def create_context_manager(config: dict) -> ContextManager:
    """Match the context budget to the active model's Ollama limits."""

    # load_config() resolves model-specific overrides into generation.
    # Read these effective values instead of hardcoding gpt-oss limits.
    generation = config["generation"]

    # Resolve the same context-window and output-token limits that
    # OllamaProvider receives for this active model profile.
    context_window = generation["num_ctx"]
    max_output_tokens = generation["num_predict"]

    # Leave some estimated capacity for message formatting and
    # tokenizer differences; this is not an exact token guarantee.
    safety_margin = config.get("context", {}).get(
        "safety_margin_tokens", 384
    )

    # Reject invalid configurations immediately instead of sending
    # requests with an inconsistent input/output token budget.
    return ContextManager(
        context_window=context_window,
        max_output_tokens=max_output_tokens,
        safety_margin=safety_margin,
    )


def show_context_status(
    service: ChatService,
    context_manager: ContextManager,
) -> None:
    """Report estimated capacity and the last request's omissions."""

    print("\nContext Manager:")
    print(f"  Context window: {context_manager.context_window} tokens")
    print(f"  Reserved output: {context_manager.max_output_tokens} tokens")
    print(f"  Safety margin: {context_manager.safety_margin} tokens")
    print(f"  Estimated input budget: {context_manager.input_budget} tokens")

    # ChatService v0.2 exposes this read-only diagnostic property.
    # No model call is needed to display the current limits.
    result = service.last_context_result

    if result is None:
        print("  No completed context assembly yet.\n")
        return

    print(f"  Last estimated input: {result.estimated_input_tokens} tokens")
    print(f"  Last estimated total: {result.estimated_total_tokens} tokens")

    # Inform the developer when older history or other optional
    # sections were excluded; the omitted data stays in SQLite.
    omitted = ", ".join(result.omitted_sections) or "none"
    print(f"  Last omitted sections: {omitted}\n")


# ============================================================
# Proposal-only planner helpers
# ============================================================

def create_planner(provider: OllamaProvider, context_manager: ContextManager) -> Planner:
    """Build a planner sharing the active model and context budget."""

    # The planner never owns the provider or calls provider.close().
    # The CLI owns its lifecycle and will close it in the finally block.
    return Planner(
        provider=provider,
        max_steps=5,
        context_manager=context_manager,
    )


def show_plan(plan: DevelopmentPlan) -> None:
    """Print an unapproved plan without mutating storage or Studio."""

    # The status comes from trusted Python code, not the LLM response.
    print(f"\nGoal: {plan.goal}")
    print(f"Status: {plan.status} (not approved)")

    # Report inferred context so the user can reject wrong assumptions.
    if plan.assumptions:
        print("\nUnconfirmed assumptions:")
        for item in plan.assumptions:
            print(f"  - {item}")

    # Open questions remain unresolved rather than being guessed away.
    if plan.open_questions:
        print("\nOpen questions:")
        for item in plan.open_questions:
            print(f"  - {item}")

    # Each step is a proposed task, not an executable command.
    print("\nProposed steps:")
    for step in plan.steps:
        dependencies = ", ".join(step.depends_on) or "none"
        print(f"  {step.id}. {step.title} [{step.kind}]")
        print(f"      {step.description}")
        print(f"      Depends on: {dependencies}")

    print("\nNo actions were executed. Review before approval.\n")


def run_planner_request(
    service: ChatService,
    planner: Planner,
    request: str,
) -> DevelopmentPlan:
    """Build a proposal from the selected project and recent history."""

    # Only read the active project's memory. No save is attempted.
    memory = service.get_active_project_memory()

    # Match ChatService's four recent conversation turns (eight entries).
    # Read a snapshot; never append planning prompts to chat history.
    retrieve = getattr(service, "retrieve", None)
    retrieval = retrieve(request) if callable(retrieve) else None
    context_history = getattr(service, "get_context_history", None)
    recent_history = (context_history() if callable(context_history) else service.get_history())[-8:]

    # ContextManager budgets planning instructions, current request,
    # project memory, and history before the model generates a JSON plan.
    extra = {}
    if retrieval is not None and retrieval.render():
        extra["retrieval_context"] = retrieval.render()
    summary_reader = getattr(service, "get_summary", None)
    summary = summary_reader() if callable(summary_reader) else None
    if summary is not None:
        extra["conversation_summary"] = redact_reference(summary.text).text
    return planner.create_plan(
        request,
        project_name=service.active_project_name,
        project_memory=memory,
        history=recent_history,
        **extra,
    )


# ============================================================
# CLI command reference
# ============================================================

def create_summary_service(config, store, provider):
    """Build a separately budgeted local provider without generating text."""
    options = config.get("summaries", {})
    if not options.get("enabled", False):
        return None, None
    generation = options["generation"]
    manager = ContextManager(context_window=generation["num_ctx"],
                             max_output_tokens=generation["num_predict"],
                             safety_margin=config.get("context", {}).get("safety_margin_tokens", 384))
    # A main-model fallback also gets its own JSON-mode client; changing
    # summary options must not mutate the chat client's generation settings.
    owned = OllamaProvider(base_url=config["llm"]["base_url"], model=options["model"],
                           timeout_seconds=config["llm"]["timeout_seconds"],
                           generation=generation, json_mode=True)
    return ConversationSummaryService(store, owned, manager, keep_recent_messages=8), owned


def show_messages(service, argument=""):
    """Print stable database IDs instead of unstable list positions."""
    records = service.list_messages()
    if argument:
        if not argument.isascii() or not argument.isdecimal():
            print("Usage: /messages [message ID]\n")
            return
        record = next((m for m in records if m.message_id == int(argument)), None)
        if record is None:
            print("Message not found in this conversation.\n")
            return
        print(f"ID {record.message_id} | {record.role} | project {record.project_key or '(unassigned)'} | {record.created_at}")
        print(repr(record.content))
        print()
        return
    if not records:
        print("No conversation messages.\n")
        return
    for record in records:
        print(f"ID {record.message_id} | {record.role} | project {record.project_key or '(unassigned)'} | {record.content[:160]!r}")
    print()


def delete_message_command(service, argument):
    """Require an exact preview-bound confirmation, independently of auto mode."""
    if not argument.isascii() or not argument.isdecimal():
        print("Usage: /delete-message <message ID from /messages>\n")
        return
    message_id = int(argument)
    conversation_id = service.active_conversation_id
    record = next((m for m in service.list_messages(conversation_id) if m.message_id == message_id), None)
    if record is None:
        print("Message not found in this conversation.\n")
        return
    print(f"Permanently delete message ID {message_id} from conversation {conversation_id}?")
    print(f"Role: {record.role}; project: {record.project_key or '(unassigned)'}; characters: {len(record.content)}")
    print("Preview:", repr(record.content[:800]))
    print("Derived conversation summaries will be invalidated. Project memory stays separate.")
    if input(f"Type DELETE {message_id} to confirm: ") != f"DELETE {message_id}":
        print("Cancelled.\n")
        return
    service.delete_message(conversation_id, message_id, expected_fingerprint=record.fingerprint)
    print(f"Message {message_id} deleted; derived summaries invalidated.\n")


def summary_command(service, argument):
    """Review a derived view or explicitly request one bounded model batch."""
    if argument not in {"", "show", "regenerate", "clear"}:
        print("Usage: /summary [show|regenerate|clear]\n")
        return
    if argument == "clear":
        if input("Type CLEAR SUMMARY to remove only the derived view: ") == "CLEAR SUMMARY":
            service.clear_summary()
            print("Derived summary cleared. Raw history preserved.\n")
        else:
            print("Cancelled.\n")
        return
    summary = service.regenerate_summary() if argument == "regenerate" else service.get_summary()
    status = service.summary_status()
    print(f"Recent messages retained verbatim: {status['recent_message_count']}; older messages not yet summarized: {status['older_uncovered']}")
    print("Summary generation configured:", "yes" if status["generation_configured"] else "no")
    if summary is None:
        print("No valid summary for this conversation/project. Use /summary regenerate when older history exists.\n")
        return
    print(f"Summary version {summary.summary_id}; {len(summary.covered_message_ids)} source messages; model {summary.model}")
    print(f"Created: {summary.created_at}; provenance: {summary.provenance}")
    print("Covered message IDs:", ", ".join(map(str, summary.covered_message_ids)))
    print(summary.text)
    print("Raw history is unchanged. Regeneration extends coverage by one bounded batch.\n")


def create_retrieval_service(config, store, memory_store):
    """Register no files/targets and open no listener on startup."""
    options = config.get("retrieval", {})
    if not options.get("enabled", False):
        return None, None, None
    registry = KnowledgeRegistry(store, max_files=options.get("max_files", 24))
    studio = StudioRetrievalSession()
    retrieval = ProjectRetrieval(store, memory_store, registry, studio_sources=studio,
                                 max_hits=options.get("max_hits", 4),
                                 max_context_chars=options.get("max_context_chars", 6000),
                                 max_messages=options.get("max_messages", 32))
    return retrieval, registry, studio


def show_retrieval(result, *, show_excerpts=True):
    if result is None:
        print("Project retrieval is disabled.\n")
        return
    if not result.hits:
        print("No matching current sources.\n")
    for hit in result.hits:
        print(f"Source {hit.source_id!r} | {hit.origin} | {hit.locator!r} | lines {hit.start_line}-{hit.end_line}")
        print(f"SHA256 {hit.sha256}; credential-pattern redaction: {'yes' if hit.redacted else 'no'}")
        if show_excerpts:
            print(repr(hit.excerpt))
    print(f"Changed: {len(result.changed_sources)}; absent from current snapshot: {len(result.missing_sources)}; unavailable: {len(result.unavailable_sources)}")
    if result.truncated:
        print("Retrieval limits clipped excerpts or omitted matches; the current request remains intact.")
    print()


def knowledge_command(service, registry, argument):
    if registry is None:
        print("Project retrieval is disabled.\n")
        return
    project = service.active_project_name
    parts = argument.split(maxsplit=1)
    mode = parts[0].lower() if parts else "list"
    value = parts[1] if len(parts) == 2 else ""
    if mode == "list":
        for identifier, path in registry.list_files(project):
            print(f"{identifier}: {path!r}")
    elif mode == "add" and value:
        print("Registered knowledge source:", registry.register(project, value))
    elif mode == "remove" and value:
        print("Registration removed." if registry.remove(project, value) else "Source not registered in this project.")
    else:
        print("Usage: /knowledge [list|add <absolute local file>|remove <source ID>]")
    print()


def studio_command(service, session, argument):
    if session is None:
        print("Studio retrieval is disabled.\n")
        return
    parts = argument.split(maxsplit=1)
    mode = parts[0].lower() if parts else "status"
    value = parts[1].strip() if len(parts) == 2 else ""
    if mode == "start" and not value:
        port = session.start(service.active_project_name)
        print(f"Read-only reader at 127.0.0.1:{port}. Pair the installed RobloxAI Bridge.")
        print("Temporary pairing token (keep local):", session.local_pairing_token)
        print("Then select hierarchy/script targets explicitly; no targets are selected automatically.")
    elif mode == "stop" and not value:
        session.close()
        print("Studio reader stopped.")
    elif mode == "status" and not value:
        status = session.status()
        print(f"Project: {status['project']}; port: {status['port']}; paired: {status['connected']}")
        for operation, path, depth in status["targets"]:
            print(f"{operation}: {path!r}; depth: {depth}")
    elif mode in {"hierarchy", "script"} and value:
        depth = None
        if mode == "hierarchy":
            tail = value.rsplit(maxsplit=1)
            value, depth = (tail[0], int(tail[1])) if len(tail) == 2 and tail[1].isdecimal() else (value, 1)
        session.add_target(service.active_project_name, "studio.inspect_hierarchy" if mode == "hierarchy" else "studio.read_script",
                           tuple(value.split("/")), max_depth=depth)
        print("Registered one read-only target for this session.")
    else:
        print("Usage: /studio [start|status|stop|hierarchy PATH [depth]|script PATH]")
    print()


def print_help() -> None:
    """Show supported commands without invoking the model."""

    print(
        "\nAvailable commands:\n"
        "  /new                 Start a new conversation\n"
        "  /conversations       List saved conversations\n"
        "  /switch N            Switch conversations\n"
        "  /history             Show current conversation history\n"
        "  /messages [ID]       List IDs or review one full source message\n"
        "  /delete-message ID   Preview and confirm one permanent deletion\n"
        "  /summary [command]   Show, regenerate or clear a derived summary\n"
        "  /retrieve QUERY      Search current project sources with citations\n"
        "  /knowledge COMMAND   List/add/remove local knowledge registrations\n"
        "  /studio COMMAND      Start/stop a read-only reader; select targets\n"
        "  /clear               Clear current conversation history\n"
        "  /delete N            Delete a conversation\n"
        "  /projects            List projects with saved memory\n"
        "  /project NAME        Select a project\n"
        "  /project off         Clear project selection\n"
        "  /memory              Show active project memory\n"
        "  /memory-save         Save or replace project memory\n"
        "  /context             Show context budget and last omissions\n"
        "  /plan REQUEST        Preview an unapproved development plan\n"
        "  /help                Show available commands\n"
        "  /exit                Exit RobloxAI\n"
    )


# ============================================================
# CLI entry point
# ============================================================

def main(database_path: str | Path | None = None) -> None:
    """Initialize RobloxAI's dependencies and process CLI commands."""

    # Load the selected model and merged model-generation settings.
    config = load_config()
    llm = config["llm"]

    # Retain the legacy developer entrypoint's path for compatibility.
    # The supported robloxai.py launcher supplies a private user-data path
    # instead, so a new chat cannot modify the tracked historical database.
    if database_path is None:
        database_path = Path(__file__).resolve().parent / "data" / "robloxai.db"

    # Conversation messages and project memories share one SQLite file.
    store = ConversationStore(database_path)
    memory_store = ProjectMemoryStore(database_path)

    # Use the SAME resolved generation options for the model provider
    # and context-budget manager, preventing configuration drift.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=config["generation"],
    )

    summary_provider = None
    studio_session = None
    try:
        # The new manager is purely a prompt builder; it cannot modify
        # conversations, project memory, Roblox scripts, or Studio objects.
        context_manager = create_context_manager(config)
        summary_service, summary_provider = create_summary_service(config, store, provider)
        retrieval, registry, studio_session = create_retrieval_service(config, store, memory_store)

        # ChatService accepts an optional context_manager dependency.
        # Providing it here enables bounded prompts for real CLI requests.
        service = ChatService(
            provider=provider,
            store=store,
            max_history_turns=4,
            memory_store=memory_store,
            context_manager=context_manager,
            summary_service=summary_service,
            retrieval_service=retrieval,
        )

        # Planner uses the same Ollama instance and the same input budget.
        # It has no execution tools and cannot write project memory.
        planner = create_planner(provider, context_manager)

        print("RobloxAI Chat Service")
        print(f"Model: {llm['model']}")
        print(f"Active conversation: {service.active_conversation_id}")
        print("Active project: None")
        print("Context Manager: enabled (type /context for details)")
        print("Type /help to see available commands.\n")

        while True:
            try:
                # Keep one input line per CLI request, including commands.
                message = input("You: ").strip()

                if not message:
                    continue

                # maxsplit=1 keeps multiword project names intact.
                parts = message.split(maxsplit=1)
                command = parts[0].lower()
                argument = parts[1].strip() if len(parts) > 1 else ""

                if command in {"/exit", "exit", "quit"}:
                    break

                if command == "/help":
                    print_help()
                    continue

                if command == "/context":
                    show_context_status(service, context_manager)
                    continue

                if command == "/messages":
                    show_messages(service, argument)
                    continue

                if command == "/delete-message":
                    delete_message_command(service, argument)
                    continue

                if command == "/summary":
                    summary_command(service, argument)
                    continue

                if command == "/retrieve":
                    if not argument:
                        print("Usage: /retrieve <query>\n")
                    else:
                        show_retrieval(service.retrieve(argument))
                    continue

                if command == "/knowledge":
                    knowledge_command(service, registry, argument)
                    continue

                if command == "/studio":
                    studio_command(service, studio_session, argument)
                    continue

                if command == "/plan":
                    # Require the request on the same line; an empty plan
                    # command never reaches the provider.
                    if not argument:
                        print("Usage: /plan <development request>\n")
                        continue

                    # The plan is displayed but NOT inserted into SQLite,
                    # treated as approval, or sent to Studio for execution.
                    plan = run_planner_request(service, planner, argument)
                    show_plan(plan)
                    sources = getattr(service, "last_retrieval_result", None)
                    if sources is not None and sources.hits and planner.last_context_result is not None and "retrieval" not in planner.last_context_result.omitted_sections:
                        show_retrieval(sources, show_excerpts=False)

                    # Optional diagnostics help identify context omissions
                    # without exposing or deleting the original history.
                    context = planner.last_context_result
                    if context is not None:
                        omitted = ", ".join(context.omitted_sections) or "none"
                        print(f"Planner estimated input: {context.estimated_input_tokens} tokens")
                        print(f"Planner omitted sections: {omitted}\n")
                    continue

                if command == "/new":
                    conversation_id = service.create_conversation()
                    print(f"New conversation created: {conversation_id}\n")
                    continue

                if command == "/conversations":
                    list_conversations(service)
                    continue

                if command == "/switch":
                    conversation_id = resolve_conversation(service, argument)
                    if conversation_id is not None:
                        service.switch_conversation(conversation_id)
                        label = get_conversation_label(service, conversation_id)
                        print(f"Switched to: {label}\n")
                    continue

                if command == "/history":
                    history = service.get_history()
                    if not history:
                        print("No conversation history.\n")
                    else:
                        for entry in history:
                            role = "You" if entry["role"] == "user" else "RobloxAI"
                            print(f"{role}: {entry['content']}\n")
                    continue

                if command == "/clear":
                    confirmation = input(
                        "Clear all messages in this conversation? (y/N): "
                    ).strip().lower()
                    if confirmation == "y":
                        service.clear_history()
                        print("Conversation history cleared.\n")
                    else:
                        print("Cancelled.\n")
                    continue

                if command == "/delete":
                    conversation_id = resolve_conversation(service, argument)
                    if conversation_id is None:
                        continue
                    label = get_conversation_label(service, conversation_id)
                    confirmation = input(
                        f"Delete '{label}' permanently? (Y/N): "
                    ).strip().lower()
                    if confirmation == "y":
                        service.delete_conversation(conversation_id)
                        print("Conversation deleted.\n")
                    else:
                        print("Cancelled.\n")
                    continue

                if command == "/projects":
                    list_projects(service)
                    continue

                if command == "/project":
                    if not argument:
                        print("Usage: /project <project name> or /project off\n")
                    elif argument.casefold() == "off":
                        service.select_project(None)
                        print("Active project cleared.\n")
                    else:
                        service.select_project(argument)
                        print(f"Active project: {argument}\n")
                    continue

                if command == "/memory":
                    show_project_memory(service)
                    continue

                if command == "/memory-save":
                    save_project_memory(service, memory_store)
                    continue

                if command.startswith("/"):
                    print("Unknown command. Type /help for help.\n")
                    continue

                # Send ordinary input through the bounded-context pathway.
                # ChatService handles saving a successful exchange to SQLite.
                response = service.chat(message)
                print(f"\nRobloxAI [{response.model}]:")
                print(f"{response.message}\n")
                sources = service.last_retrieval_result
                if sources is not None and sources.hits and service.last_context_result is not None and "retrieval" not in service.last_context_result.omitted_sections:
                    show_retrieval(sources, show_excerpts=False)

            # Report recoverable errors without terminating the chat loop.
            except (ValueError, RuntimeError, KeyError, OSError) as exc:
                print(f"\nError: {exc}\n")

    finally:
        # Release the HTTP session even if CLI startup or chat fails.
        if studio_session is not None:
            studio_session.close()
        if summary_provider is not None:
            summary_provider.close()
        provider.close()
        # Older injected stores may expose only the legacy method set.
        for resource in (memory_store, store):
            close = getattr(resource, "close", None)
            if callable(close):
                close()


# Execute the interactive CLI only when launched as a script.
if __name__ == "__main__":
    main()
