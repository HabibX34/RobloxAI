# -----------------============================-----------------
# RobloxAI Chat Service - Interactive CLI / Manual Test Harness
# -----------------============================-----------------

# Resolve a database path relative to this script.
from pathlib import Path

# Import the existing application services and configuration loader.
from app.core.config import load_config
from app.llm.ollama_provider import OllamaProvider
from app.assistant.chat_service import ChatService
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore


# Produce a readable title from the first user message in a conversation.
# This is a display label; it does not update the database title.
def get_conversation_label(
    service: ChatService,
    conversation_id: str,
) -> str:
    # Retrieve the full saved history for the requested conversation.
    history = service.get_history(conversation_id)

    for entry in history:
        if entry["role"] == "user":
            # Flatten multiline text into one line and remove outer spaces.
            title = entry["content"].replace("\n", " ").strip()
            # Truncate long labels to a maximum of 45 characters.
            if len(title) > 45:
                title = title[:42] + "..."
            return title or "Empty conversation"

    return "New conversation"


# Display numbered conversations and mark the currently active one.
def list_conversations(service: ChatService) -> list[str]:
    conversation_ids = service.get_conversation_ids()

    if not conversation_ids:
        print("No conversations found.")
        return []

    print("\nSaved conversations:")

    # Human-facing numbers start at 1, not 0.
    for index, conversation_id in enumerate(conversation_ids, start=1):
        label = get_conversation_label(service, conversation_id)
        active = (
            " (active)"
            if conversation_id == service.active_conversation_id
            else ""
        )
        print(f"{index}. {label}{active}")

    print()
    return conversation_ids


# Translate a user-entered number into an actual conversation UUID.
def resolve_conversation(
    service: ChatService,
    number: str,
) -> str | None:
    # Only nonnegative integer strings are accepted as menu numbers.
    if not number.isdigit():
        print("Use a conversation number, e.g. /switch 2.\n")
        return None

    conversation_ids = service.get_conversation_ids()
    # Convert a 1-based menu number to a 0-based list index.
    index = int(number) - 1

    if index < 0 or index >= len(conversation_ids):
        print("Invalid conversation number.\n")
        return None

    return conversation_ids[index]


# Print the projects for which a persistent memory summary exists.
def list_projects(service: ChatService) -> None:
    # Access the service's internal memory store (private-by-convention).
    # This assumes a memory store was supplied to ChatService.
    memory_store = service._memory_store
    projects = memory_store.list_projects()

    if not projects:
        print("No projects have saved memory yet.\n")
        return

    print("\nProjects with saved memory:")

    for index, project_name in enumerate(projects, start=1):
        active = (
            " (active)"
            if project_name.casefold()
            == (service.active_project_name or "").casefold()
            else ""
        )
        print(f"{index}. {project_name}{active}")

    print()


# Display the saved summary of the currently selected project.
def show_project_memory(service: ChatService) -> None:
    project_name = service.active_project_name

    if project_name is None:
        print(
            "Select a project first using "
            "/project <project name>.\n"
        )
        return

    # A missing summary is represented by None.
    memory = service.get_active_project_memory()

    if memory is None:
        print(f"No saved memory for '{project_name}'.\n")
        return

    print(f"\n--- Memory: {project_name} ---")
    print(memory)
    print("--------------------------------\n")


# Ask the user to enter and confirm a replacement project summary.
def save_project_memory(
    service: ChatService,
    memory_store: ProjectMemoryStore,
) -> None:
    project_name = service.active_project_name

    if project_name is None:
        print(
            "Select a project first using "
            "/project <project name>.\n"
        )
        return

    print(f"\nEnter the complete memory summary for '{project_name}'.")
    print("This replaces the existing summary.")
    print("Press Enter on an empty line to cancel.\n")

    # Reads one line only; this is not a multiline text editor.
    summary = input("Summary: ").strip()

    if not summary:
        print("Nothing saved: summary cannot be empty.\n")
        return

    confirmation = input(
        f"Replace saved memory for '{project_name}'? (y/N): "
    ).strip().lower()

    # Any answer other than y cancels the replacement.
    if confirmation != "y":
        print("Cancelled.\n")
        return

    # Insert or replace the summary using ProjectMemoryStore.
    memory_store.save_memory(project_name, summary)
    print("Project memory saved.\n")


# Print the supported terminal commands and their usage.
def print_help() -> None:
    print(
        "\nAvailable commands:\n"
        "  /new                 Start a new conversation\n"
        "  /conversations       List saved conversations\n"
        "  /switch N            Switch conversations\n"
        "  /history             Show current conversation history\n"
        "  /clear               Clear current conversation history\n"
        "  /delete N            Delete a conversation\n"
        "  /projects            List projects with saved memory\n"
        "  /project NAME        Select a project\n"
        "  /project off         Clear project selection\n"
        "  /memory              Show active project memory\n"
        "  /memory-save         Save or replace project memory\n"
        "  /help                Show available commands\n"
        "  /exit                Exit RobloxAI\n"
    )


# Initialize the application dependencies and run the CLI event loop.
def main() -> None:
    # Resolve settings and the selected model profile from TOML.
    config = load_config()
    llm = config["llm"]

    # Keep the SQLite database in a data/ folder beside this script.
    database_path = (
        Path(__file__).resolve().parent
        / "data"
        / "robloxai.db"
    )

    # Both stores use the same SQLite file but different tables.
    store = ConversationStore(database_path)
    memory_store = ProjectMemoryStore(database_path)

    # Configure the local Ollama HTTP client.
    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=config["generation"],
    )

    # Load saved conversations and connect optional project memory.
    service = ChatService(
        provider=provider,
        store=store,
        max_history_turns=4,
        memory_store=memory_store,
    )

    try:
        print("RobloxAI Chat Service")
        print(f"Model: {llm['model']}")
        print(f"Active conversation: {service.active_conversation_id}")
        print("Active project: None")
        print("Type /help to see available commands.\n")

        # Repeat until the user enters an exit command or input stops.
        while True:
            try:
                # Read and normalize the next terminal input line.
                message = input("You: ").strip()

                if not message:
                    continue

                # Split into the command word and an optional argument.
                # Project names may contain spaces because maxsplit is 1.
                parts = message.split(maxsplit=1)
                command = parts[0].lower()
                argument = parts[1].strip() if len(parts) > 1 else ""

                # Exit the interactive loop.
                if command in {"/exit", "exit", "quit"}:
                    break

                if command == "/help":
                    print_help()
                    continue

                # Create and activate a fresh conversation.
                if command == "/new":
                    conversation_id = service.create_conversation()
                    print(
                        f"New conversation created: {conversation_id}\n"
                    )
                    continue

                # List all known conversation IDs as numbered labels.
                if command == "/conversations":
                    list_conversations(service)
                    continue

                # Resolve the number before switching conversations.
                if command == "/switch":
                    conversation_id = resolve_conversation(
                        service, argument
                    )

                    if conversation_id is not None:
                        service.switch_conversation(conversation_id)
                        print(
                            "Switched to: "
                            f"{get_conversation_label(service, conversation_id)}\n"
                        )
                    continue

                # Display every saved message in the active conversation.
                if command == "/history":
                    history = service.get_history()

                    if not history:
                        print("No conversation history.\n")
                    else:
                        for entry in history:
                            role = (
                                "You"
                                if entry["role"] == "user"
                                else "RobloxAI"
                            )
                            print(f"{role}: {entry['content']}\n")
                    continue

                # Ask for confirmation before deleting messages.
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

                # Ask for confirmation before deleting a conversation.
                if command == "/delete":
                    conversation_id = resolve_conversation(
                        service, argument
                    )

                    if conversation_id is None:
                        continue

                    label = get_conversation_label(
                        service, conversation_id
                    )
                    confirmation = input(
                        f"Delete '{label}' permanently? (Y/N): "
                    ).strip().lower()

                    if confirmation == "y":
                        service.delete_conversation(conversation_id)
                        print("Conversation deleted.\n")
                    else:
                        print("Cancelled.\n")
                    continue

                # Show only projects that already have saved summaries.
                if command == "/projects":
                    list_projects(service)
                    continue

                # Select a project or clear selection with /project off.
                if command == "/project":
                    if not argument:
                        print(
                            "Usage: /project <project name> "
                            "or /project off\n"
                        )
                    elif argument.casefold() == "off":
                        service.select_project(None)
                        print("Active project cleared.\n")
                    else:
                        service.select_project(argument)
                        print(f"Active project: {argument}\n")
                    continue

                # Print the active project's persistent memory.
                if command == "/memory":
                    show_project_memory(service)
                    continue

                # Interactively replace the active project's summary.
                if command == "/memory-save":
                    save_project_memory(service, memory_store)
                    continue

                # Reject unknown slash commands instead of sending to the LLM.
                if command.startswith("/"):
                    print("Unknown command. Type /help for help.\n")
                    continue

                # Ordinary text (without a slash prefix) goes to the LLM.
                response = service.chat(message)

                print(f"\nRobloxAI [{response.model}]:")
                print(f"{response.message}\n")

            # Report common application errors without terminating the CLI.
            except (ValueError, RuntimeError, KeyError) as exc:
                print(f"\nError: {exc}\n")

    finally:
        provider.close()


# Execute main() only when this file is run directly.
if __name__ == "__main__":
    main()
