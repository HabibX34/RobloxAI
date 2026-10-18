from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from app.llm.ollama_provider import OllamaProvider
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore


DEFAULT_SYSTEM_PROMPT = """
You are RobloxAI, an AI assistant specialized in Roblox game
development.

You help with:
- Roblox game design and architecture.
- Luau scripting and debugging.
- Roblox Studio UI and world building.
- Gameplay mechanics, balancing, and testing.

Rules:
- Explain technical decisions clearly.
- Prefer maintainable, modular solutions.
- Never claim to have changed Roblox Studio unless a
  tool has actually performed that action.
- Ask for approval before making changes through tools.
- Use conversation history to understand follow-up questions.
- Ask for clarification when a request is ambiguous.
""".strip()


@dataclass(frozen=True)
class ChatResponse:
    message: str
    model: str
    conversation_id: str


@dataclass
class Conversation:
    conversation_id: str
    history: list[dict[str, str]]


class ChatService:
    """Coordinates conversations, the LLM, and persistent storage."""

    def __init__(
        self,
        provider: OllamaProvider,
        store: ConversationStore,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_history_turns: int = 4,
        memory_store: ProjectMemoryStore | None = None,
    ) -> None:
        if max_history_turns < 1:
            raise ValueError("max_history_turns must be at least 1.")

        self._provider = provider
        self._store = store
        self._system_prompt = system_prompt
        self._max_history_turns = max_history_turns
        self._conversations: dict[str, Conversation] = {}
        self._memory_store = memory_store
        self._active_project_name: str | None = None

        for conversation_id in self._store.get_conversation_ids():
            self._conversations[conversation_id] = Conversation(
                conversation_id=conversation_id,
                history=self._store.get_history(conversation_id),
            )

        if self._conversations:
            self._active_conversation_id = next(
                iter(self._conversations)
            )
        else:
            self._active_conversation_id = self.create_conversation()

    def create_conversation(self) -> str:
        conversation_id = str(uuid4())

        self._store.create_conversation(conversation_id)

        self._conversations[conversation_id] = Conversation(
            conversation_id=conversation_id,
            history=[],
        )

        self._active_conversation_id = conversation_id
        return conversation_id

    @property
    def active_conversation_id(self) -> str:
        return self._active_conversation_id

    def switch_conversation(self, conversation_id: str) -> None:
        if conversation_id not in self._conversations:
            raise KeyError(
                f"Conversation not found: {conversation_id}"
            )

        self._active_conversation_id = conversation_id

    def get_conversation_ids(self) -> list[str]:
        return list(self._conversations.keys())

    def _get_active_conversation(self) -> Conversation:
        return self._conversations[self._active_conversation_id]

    def _build_prompt(
            self,
            message: str,
            history: list[dict[str, str]],
            project_memory: str | None = None,
    ) -> str:
        sections: list[str] = []

        if self._active_project_name is not None:
            sections.append(
                f"Active project: {self._active_project_name}"
            )

        if project_memory:
            sections.append(
                "Persistent project memory:\n"
                "Treat the following as established project context. "
                "Preserve its confirmed decisions and constraints. "
                "If the user's new request conflicts with it, "
                "clarify the intended change.\n\n"
                f"{project_memory}"
            )

        recent_history = history[-(self._max_history_turns * 2):]

        if recent_history:
            sections.append("Previous conversation:")

            for entry in recent_history:
                role = (
                    "User"
                    if entry["role"] == "user"
                    else "RobloxAI"
                )
                sections.append(f"{role}: {entry['content']}")

        sections.append(f"User's current message:\n{message}")

        return "\n\n".join(sections)

    @property
    def active_project_name(self) -> str | None:
        return self._active_project_name

    def select_project(self, project_name: str | None) -> None:
        if project_name is None:
            self._active_project_name = None
            return

        project_name = project_name.strip()

        if not project_name:
            raise ValueError("Project name cannot be empty.")

        self._active_project_name = project_name

    def get_active_project_memory(self) -> str | None:
        if self._memory_store is None:
            return None

        if self._active_project_name is None:
            return None

        return self._memory_store.get_memory(
            self._active_project_name
        )

    def chat(self, message: str) -> ChatResponse:
        message = message.strip()

        if not message:
            raise ValueError("Message cannot be empty.")

        conversation = self._get_active_conversation()

        project_memory = self.get_active_project_memory()

        prompt = self._build_prompt(
            message,
            conversation.history,
            project_memory=project_memory,
        )

        response = self._provider.generate(
            prompt=prompt,
            system=self._system_prompt,
        ).strip()

        if not response:
            raise RuntimeError(
                "The model returned an empty response. Please try again."
            )

        # Persist only after the model returns a valid response.
        self._store.add_message(
            conversation.conversation_id,
            "user",
            message,
        )
        self._store.add_message(
            conversation.conversation_id,
            "assistant",
            response,
        )

        conversation.history.extend([
            {"role": "user", "content": message},
            {"role": "assistant", "content": response},
        ])

        return ChatResponse(
            message=response,
            model=self._provider.model,
            conversation_id=conversation.conversation_id,
        )

    def get_history(
            self,
            conversation_id: str | None = None,
    ) -> list[dict[str, str]]:
        target_id = (
                conversation_id or self._active_conversation_id
        )

        if target_id not in self._conversations:
            raise KeyError(f"Conversation not found: {target_id}")

        return self._store.get_history(target_id)

    def clear_history(
        self,
        conversation_id: str | None = None,
    ) -> None:
        target_id = (
            conversation_id or self._active_conversation_id
        )

        if target_id not in self._conversations:
            raise KeyError(f"Conversation not found: {target_id}")

        self._store.clear_history(target_id)
        self._conversations[target_id].history.clear()

    def delete_conversation(self, conversation_id: str) -> None:
        if conversation_id not in self._conversations:
            raise KeyError(
                f"Conversation not found: {conversation_id}"
            )

        if len(self._conversations) == 1:
            raise ValueError(
                "Cannot delete the last conversation."
            )

        self._store.delete_conversation(conversation_id)
        del self._conversations[conversation_id]

        if self._active_conversation_id == conversation_id:
            self._active_conversation_id = next(
                iter(self._conversations)
            )
