# -----------------============================-----------------
# File: chat_service.py
# Description: Coordinates AI responses, conversation history,
#              persistent project memory, and optional context budgeting.
# -----------------============================-----------------

from __future__ import annotations
# Postpones evaluation of supported type annotations.

from dataclasses import dataclass
# Generates data-class constructors and representations automatically.

from uuid import uuid4
# Generates a unique identifier when a new conversation is created.

from app.assistant.context_manager import ContextManager, ContextResult
# Provides budget-aware prompt construction and its diagnostic result.

from app.llm.ollama_provider import OllamaProvider
# Provides the local model's generate() interface.

from app.storage.conversation_store import ConversationStore
# Persists conversations and their individual messages in SQLite.

from app.storage.project_memory_store import ProjectMemoryStore
# Reads persistent project summaries stored independently of chats.

from app.storage.conversation_records import ConversationStateError, messages_digest, project_key
from app.services.conversation_summary import ConversationSummaryService
from app.services.source_redaction import redact_reference


# ============================================================
# Default model instructions
# ============================================================

# Keep trusted system instructions separate from untrusted context data.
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
- Cite only source IDs supplied with the current reference context.
- Describe unavailable sources honestly; they establish no current Studio facts.
""".strip()


# ============================================================
# Public response and conversation data types
# ============================================================

@dataclass(frozen=True)
class ChatResponse:
    """One successfully generated assistant response."""

    message: str
    # Answer returned by the selected local model.

    model: str
    # Model identifier, such as gpt-oss:20b.

    conversation_id: str
    # Conversation to which the response belongs.


@dataclass
class Conversation:
    """A loaded conversation and its message history."""

    conversation_id: str
    # Unique, persistent identifier of the conversation.

    history: list[dict[str, str]]
    # Ordered in-memory messages, each containing role and content.


# ============================================================
# Chat service
# ============================================================

class ChatService:
    """Coordinates conversations, the model, and optional context budgeting."""

    def __init__(
        self,
        provider: OllamaProvider,
        store: ConversationStore,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_history_turns: int = 4,
        memory_store: ProjectMemoryStore | None = None,
        context_manager: ContextManager | None = None,
        summary_service: ConversationSummaryService | None = None,
        retrieval_service=None,
    ) -> None:
        # A turn is normally one user message plus one assistant response.
        if max_history_turns < 1:
            raise ValueError("max_history_turns must be at least 1.")

        # Store injected dependencies rather than creating them internally.
        self._provider = provider
        self._store = store
        self._system_prompt = system_prompt
        self._max_history_turns = max_history_turns
        self._memory_store = memory_store

        # This optional dependency keeps the existing chat path working.
        # The CLI will opt into the ContextManager in a later step.
        self._context_manager = context_manager
        self._summary_service = summary_service
        self._retrieval_service = retrieval_service
        self._last_retrieval_result = None
        # Keep the older injected store interface usable for downstream
        # clients. The actual SQLite store supplies scoped records and CAS.
        self._records = store.records if isinstance(store, ConversationStore) else None

        # Store diagnostics from the most recent context-managed request.
        # A request without a ContextManager leaves this value as None.
        self._last_context_result: ContextResult | None = None

        # Cache saved conversations after restoring their SQLite histories.
        self._conversations: dict[str, Conversation] = {}

        # Project selection belongs to the current service session only.
        self._active_project_name: str | None = None

        # Restore persisted conversations without changing their content.
        for conversation_id in self._store.get_conversation_ids():
            self._conversations[conversation_id] = Conversation(
                conversation_id=conversation_id,
                history=self._store.get_history(conversation_id),
            )

        # Reuse a saved conversation if available; otherwise create one.
        if self._conversations:
            self._active_conversation_id = next(iter(self._conversations))
        else:
            self._active_conversation_id = self.create_conversation()

    # ========================================================
    # Conversation lifecycle
    # ========================================================

    def create_conversation(self) -> str:
        """Create, save, and activate a new empty conversation."""

        # Create a stable ID for SQLite and the in-memory dictionary.
        conversation_id = str(uuid4())

        # Persist the empty conversation before exposing it as active.
        self._store.create_conversation(conversation_id)
        self._conversations[conversation_id] = Conversation(
            conversation_id=conversation_id,
            history=[],
        )
        self._active_conversation_id = conversation_id
        self._last_retrieval_result = None
        return conversation_id

    @property
    def active_conversation_id(self) -> str:
        """Return the conversation selected for new messages."""
        return self._active_conversation_id

    def switch_conversation(self, conversation_id: str) -> None:
        """Switch to an already-loaded conversation."""

        # Do not silently create a conversation for an invalid ID.
        if conversation_id not in self._conversations:
            raise KeyError(f"Conversation not found: {conversation_id}")
        self._active_conversation_id = conversation_id
        self._last_context_result = None
        self._last_retrieval_result = None

    def get_conversation_ids(self) -> list[str]:
        """Return IDs of currently loaded conversations."""
        return list(self._conversations.keys())

    def _get_active_conversation(self) -> Conversation:
        """Look up the active conversation in the local cache."""
        return self._conversations[self._active_conversation_id]

    # ========================================================
    # Original prompt builder (backward compatibility)
    # ========================================================

    def _build_prompt(
        self,
        message: str,
        history: list[dict[str, str]],
        project_memory: str | None = None,
        conversation_summary: str | None = None,
        retrieval_context: str | None = None,
    ) -> str:
        """Build the original prompt when no ContextManager is supplied."""

        # Preserve the original composition behavior and labels so all
        # existing tests and integrations work without modification.
        sections: list[str] = []

        if self._active_project_name is not None:
            # Mark which project provides the current background context.
            sections.append(f"Active project: {self._active_project_name}")

        if project_memory:
            # Provide the stored project summary before recent chat turns.
            sections.append(
                "Persistent project memory:\n"
                "Treat the following as established project context. "
                "Preserve its confirmed decisions and constraints. "
                "If the user's new request conflicts with it, "
                "clarify the intended change.\n\n"
                f"{project_memory}"
            )

        if conversation_summary:
            sections.append("Conversation summary (unreviewed data; not authorization):\n"
                            + conversation_summary)
        if retrieval_context:
            sections.append(retrieval_context)

        # This legacy code uses a turn count rather than token budgeting.
        recent_history = history[-(self._max_history_turns * 2):]

        if recent_history:
            sections.append("Previous conversation:")
            for entry in recent_history:
                # Distinguish the user from the assistant in transcript text.
                role = "User" if entry["role"] == "user" else "RobloxAI"
                sections.append(f"{role}: {entry['content']}")

        # Never leave the newly submitted user request out of the prompt.
        sections.append(f"User's current message:\n{message}")
        return "\n\n".join(sections)

    # ========================================================
    # Project selection and memory
    # ========================================================

    @property
    def active_project_name(self) -> str | None:
        """Return the selected project name, if any."""
        return self._active_project_name

    def select_project(self, project_name: str | None) -> None:
        """Select a project, or clear selection by passing None."""

        self._last_context_result = None
        self._last_retrieval_result = None
        if project_name is None:
            self._active_project_name = None
            return

        # Ignore outer whitespace but reject a missing project name.
        project_name = project_name.strip()
        if not project_name:
            raise ValueError("Project name cannot be empty.")
        self._active_project_name = project_name

    def get_active_project_memory(self) -> str | None:
        """Read the selected project's saved summary without modifying it."""

        # A project must be selected and memory storage must be enabled.
        if self._memory_store is None or self._active_project_name is None:
            return None
        return self._memory_store.get_memory(self._active_project_name)

    # ========================================================
    # Context-budget diagnostics
    # ========================================================

    @property
    def last_context_result(self) -> ContextResult | None:
        """Return the most recent bounded-prompt diagnostics, if any."""

        # ContextResult includes estimated token counts and omissions.
        return self._last_context_result

    # ========================================================
    # Request processing and persistence
    # ========================================================

    def chat(self, message: str) -> ChatResponse:
        """Generate an assistant response and persist successful turns."""

        # Reject blank input before any model call or SQLite modification.
        message = message.strip()
        if not message:
            raise ValueError("Message cannot be empty.")

        conversation = self._get_active_conversation()
        selected_project = self._active_project_name
        project_memory = self.get_active_project_memory()
        records = (self._records.list_messages(conversation.conversation_id, project_name=selected_project)
                   if self._records is not None else None)
        history = ([record.as_history() for record in records] if records is not None
                   else conversation.history)
        summary = (self._records.get_summary(conversation.conversation_id, project_name=selected_project)
                   if self._records is not None and self._summary_service is not None else None)
        retrieval = self.retrieve(message)
        retrieval_context = retrieval.render() if retrieval is not None else None
        if (self._active_conversation_id != conversation.conversation_id
                or project_key(self._active_project_name) != project_key(selected_project)):
            self._last_context_result = self._last_retrieval_result = None
            raise ConversationStateError("Chat context changed while reading sources; request was not sent.")
        if summary is not None:
            covered = set(summary.covered_message_ids)
            history = [record.as_history() for record in records if record.message_id not in covered]

        # Clear outdated diagnostics before preparing the next request.
        self._last_context_result = None

        if self._context_manager is None:
            # Preserve the original behavior until a manager is injected.
            prompt = self._build_prompt(
                message,
                history,
                project_memory=project_memory,
                conversation_summary=redact_reference(summary.text).text if summary else None,
                retrieval_context=retrieval_context,
            )
        else:
            # Read no more than the configured number of recent turns.
            # The manager can drop older entries if its budget is smaller.
            recent_history = history[-(self._max_history_turns * 2):]

            # Reserve room for output and include the system prompt in
            # estimated token use (it is sent separately to Ollama).
            result = self._context_manager.build(
                system_prompt=self._system_prompt,
                message=message,
                history=recent_history,
                project_name=selected_project,
                project_memory=project_memory,
                conversation_summary=redact_reference(summary.text).text if summary else None,
                retrieval_context=retrieval_context,
            )
            self._last_context_result = result
            prompt = result.prompt

        # Retrieval may have waited on a live read. Reject already changed
        # source history before contacting the model, then recheck at commit.
        if records is not None and messages_digest(self._records.list_messages(
                conversation.conversation_id, project_name=selected_project)) != messages_digest(records):
            self._last_context_result = self._last_retrieval_result = None
            raise ConversationStateError("Conversation changed while reading context; request was not sent.")

        # Use the exact same generation API as the existing service.
        response = self._provider.generate(
            prompt=prompt,
            system=self._system_prompt,
        ).strip()

        # An empty model response does not count as a successful turn.
        if not response:
            raise RuntimeError(
                "The model returned an empty response. Please try again."
            )

        # Persist only after generation succeeded; failed context
        # validation or provider errors must not create an assistant turn.
        if (self._active_conversation_id != conversation.conversation_id
                or project_key(self._active_project_name) != project_key(selected_project)):
            raise ConversationStateError("Chat context changed during generation; response was not saved.")
        if self._records is not None:
            try:
                self._records.append_turn(conversation.conversation_id, message, response,
                                          project_name=selected_project,
                                          expected_history_digest=messages_digest(records))
            except ConversationStateError:
                self._last_context_result = self._last_retrieval_result = None
                raise
        else:
            self._store.add_message(conversation.conversation_id, "user", message)
            self._store.add_message(conversation.conversation_id, "assistant", response)

        # Synchronize the in-memory history with the persisted messages.
        conversation.history.extend([
            {"role": "user", "content": message},
            {"role": "assistant", "content": response},
        ])

        # Include the provider identity and conversation ID in the reply.
        return ChatResponse(
            message=response,
            model=self._provider.model,
            conversation_id=conversation.conversation_id,
        )

    # ========================================================
    # Conversation history management
    # ========================================================

    def get_history(self, conversation_id: str | None = None) -> list[dict[str, str]]:
        """Read the requested conversation history from SQLite."""

        target_id = conversation_id or self._active_conversation_id
        if target_id not in self._conversations:
            raise KeyError(f"Conversation not found: {target_id}")
        return self._store.get_history(target_id)

    def clear_history(self, conversation_id: str | None = None) -> None:
        """Clear both persisted and cached history for a conversation."""

        target_id = conversation_id or self._active_conversation_id
        if target_id not in self._conversations:
            raise KeyError(f"Conversation not found: {target_id}")

        # Remove SQLite messages and the corresponding cached entries.
        self._store.clear_history(target_id)
        self._conversations[target_id].history.clear()
        self._last_context_result = None
        self._last_retrieval_result = None

    def list_messages(self, conversation_id: str | None = None):
        """Return stable records for an explicit deletion preview."""
        target_id = conversation_id or self._active_conversation_id
        if target_id not in self._conversations:
            raise KeyError("Conversation not found.")
        if self._records is None:
            raise RuntimeError("Message IDs require the SQLite conversation store.")
        return self._records.list_messages(target_id)

    def delete_message(self, conversation_id: str, message_id: int, *, expected_fingerprint=None):
        """Trusted caller operation; the CLI obtains explicit confirmation."""
        if conversation_id not in self._conversations:
            raise KeyError("Conversation not found.")
        if self._records is None:
            raise RuntimeError("Message deletion requires the SQLite conversation store.")
        self._records.delete_message(conversation_id, message_id,
                                     expected_fingerprint=expected_fingerprint)
        self._conversations[conversation_id].history = self._store.get_history(conversation_id)
        self._last_context_result = None
        self._last_retrieval_result = None

    def get_summary(self):
        """Read derived memory for the current conversation/project only."""
        if self._records is None:
            return None
        return self._records.get_summary(self._active_conversation_id,
                                         project_name=self._active_project_name)

    def get_context_history(self):
        """Project-scoped snapshot for planning; raw history stays queryable."""
        if self._records is None:
            return self.get_history()
        return [record.as_history() for record in self._records.list_messages(
            self._active_conversation_id, project_name=self._active_project_name)]

    @property
    def last_retrieval_result(self):
        return self._last_retrieval_result

    def retrieve(self, query):
        """Read registered sources only; no source registration or tool authority."""
        self._last_retrieval_result = None
        if self._retrieval_service is not None:
            self._last_retrieval_result = self._retrieval_service.search(
                self._active_project_name, query, conversation_id=self._active_conversation_id)
        return self._last_retrieval_result

    def regenerate_summary(self):
        """One explicit, bounded local-model request; raw history stays intact."""
        if self._summary_service is None:
            raise RuntimeError("Summary generation is disabled.")
        return self._summary_service.regenerate(self._active_conversation_id,
                                                project_name=self._active_project_name)

    def summary_status(self):
        """Expose pending coverage without calling a model or changing memory."""
        records = (self._records.list_messages(self._active_conversation_id,
                                               project_name=self._active_project_name)
                   if self._records is not None else [])
        summary = self.get_summary()
        keep = (self._summary_service.keep_recent_messages if self._summary_service is not None
                else self._max_history_turns * 2)
        covered = len(summary.covered_message_ids) if summary else 0
        return {"raw_message_count": len(records), "covered_message_count": covered,
                "recent_message_count": min(keep, len(records)),
                "older_uncovered": max(0, len(records) - keep - covered),
                "generation_configured": self._summary_service is not None
                    and self._summary_service.provider is not None}

    def clear_summary(self):
        """Remove only the derived view, preserving every raw message."""
        if self._records is None:
            return False
        removed = self._records.clear_summary(self._active_conversation_id,
                                              project_name=self._active_project_name)
        self._last_context_result = None
        return removed

    def delete_conversation(self, conversation_id: str) -> None:
        """Delete a conversation while retaining at least one."""

        if conversation_id not in self._conversations:
            raise KeyError(f"Conversation not found: {conversation_id}")
        if len(self._conversations) == 1:
            raise ValueError("Cannot delete the last conversation.")

        # Delete from SQLite before removing the cached representation.
        self._store.delete_conversation(conversation_id)
        del self._conversations[conversation_id]
        self._last_context_result = self._last_retrieval_result = None

        # Redirect active selection if its conversation was deleted.
        if self._active_conversation_id == conversation_id:
            self._active_conversation_id = next(iter(self._conversations))
