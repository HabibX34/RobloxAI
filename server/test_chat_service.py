
from pathlib import Path

from app.core.config import load_config
from app.llm.ollama_provider import OllamaProvider
from app.assistant.chat_service import ChatService
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore


def get_conversation_label(
    service: ChatService,
    conversation_id: str,
) -> str:
    history = service.get_history(conversation_id)

    for entry in history:
        if entry["role"] == "user":
            title = entry["content"].replace("\n", " ").strip()
            if len(title) > 45:
                title = title[:42] + "..."
            return title or "Empty conversation"

    return "New conversation"


def list_conversations(service: ChatService) -> list[str]:
    conversation_ids = service.get_conversation_ids()

    if not conversation_ids:
        print("No conversations found.")
        return []

    print("\nSaved conversations:")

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


def resolve_conversation(
    service: ChatService,
    number: str,
) -> str | None:
    if not number.isdigit():
        print("Use a conversation number, e.g. /switch 2.\n")
        return None

    conversation_ids = service.get_conversation_ids()
    index = int(number) - 1

    if index < 0 or index >= len(conversation_ids):
        print("Invalid conversation number.\n")
        return None

    return conversation_ids[index]


def list_projects(service: ChatService) -> None:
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


def show_project_memory(service: ChatService) -> None:
    project_name = service.active_project_name

    if project_name is None:
        print(
            "Select a project first using "
            "/project <project name>.\n"
        )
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

    summary = input("Summary: ").strip()

    if not summary:
        print("Nothing saved: summary cannot be empty.\n")
        return

    confirmation = input(
        f"Replace saved memory for '{project_name}'? (y/N): "
    ).strip().lower()

    if confirmation != "y":
        print("Cancelled.\n")
        return

    memory_store.save_memory(project_name, summary)
    print("Project memory saved.\n")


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


def main() -> None:
    config = load_config()
    llm = config["llm"]

    database_path = (
        Path(__file__).resolve().parent
        / "data"
        / "robloxai.db"
    )

    store = ConversationStore(database_path)
    memory_store = ProjectMemoryStore(database_path)

    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=config["generation"],
    )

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

        while True:
            try:
                message = input("You: ").strip()

                if not message:
                    continue

                parts = message.split(maxsplit=1)
                command = parts[0].lower()
                argument = parts[1].strip() if len(parts) > 1 else ""

                if command in {"/exit", "exit", "quit"}:
                    break

                if command == "/help":
                    print_help()
                    continue

                if command == "/new":
                    conversation_id = service.create_conversation()
                    print(
                        f"New conversation created: {conversation_id}\n"
                    )
                    continue

                if command == "/conversations":
                    list_conversations(service)
                    continue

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

                if command == "/projects":
                    list_projects(service)
                    continue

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

                if command == "/memory":
                    show_project_memory(service)
                    continue

                if command == "/memory-save":
                    save_project_memory(service, memory_store)
                    continue

                if command.startswith("/"):
                    print("Unknown command. Type /help for help.\n")
                    continue

                response = service.chat(message)

                print(f"\nRobloxAI [{response.model}]:")
                print(f"{response.message}\n")

            except (ValueError, RuntimeError, KeyError) as exc:
                print(f"\nError: {exc}\n")

    finally:
        provider.close()


if __name__ == "__main__":
    main()
