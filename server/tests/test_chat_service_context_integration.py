# -----------------============================-----------------
# File: test_chat_service_context_integration.py
# Description: Tests optional ContextManager integration without
#              invoking Ollama or modifying a real SQLite database.
# -----------------============================-----------------

import pytest
# Provides expected-exception assertions and test discovery.

from app.assistant.chat_service import ChatService
# Class under test; the default chat path must remain compatible.

from app.assistant.context_manager import ContextBudgetError, ContextManager
# Defines the budget-aware prompt builder and overflow exception.


# ============================================================
# Lightweight test doubles
# ============================================================

class FakeProvider:
    """Return a predictable response while capturing the model prompt."""

    model = "test-model"
    # ChatService includes this identifier in its ChatResponse.

    def __init__(self) -> None:
        self.calls = []
        # Each call contains both the user prompt and system instructions.

    def generate(self, prompt: str, system: str | None = None) -> str:
        self.calls.append({"prompt": prompt, "system": system})
        return "Test response."


class FakeConversationStore:
    """In-memory storage implementing ChatService's store interface."""

    def __init__(self) -> None:
        self.conversations: dict[str, list[dict[str, str]]] = {}

    def get_conversation_ids(self) -> list[str]:
        return list(self.conversations)

    def create_conversation(self, conversation_id: str) -> None:
        self.conversations[conversation_id] = []

    def get_history(self, conversation_id: str) -> list[dict[str, str]]:
        return list(self.conversations[conversation_id])

    def add_message(self, conversation_id: str, role: str, content: str) -> None:
        self.conversations[conversation_id].append({"role": role, "content": content})

    def clear_history(self, conversation_id: str) -> None:
        self.conversations[conversation_id].clear()

    def delete_conversation(self, conversation_id: str) -> None:
        del self.conversations[conversation_id]


class FakeMemoryStore:
    """Expose one persistent project summary without any writes."""

    def get_memory(self, project_name: str) -> str | None:
        if project_name.casefold() == "neon arena":
            return "The game uses neon lighting."
        return None


# ============================================================
# Service construction helper
# ============================================================

def make_service(
    *,
    context_manager: ContextManager | None,
    max_history_turns: int = 4,
):
    """Construct a fresh service and return it with its fake dependencies."""

    provider = FakeProvider()
    store = FakeConversationStore()
    service = ChatService(
        provider=provider,
        store=store,
        memory_store=FakeMemoryStore(),
        context_manager=context_manager,
        system_prompt="You are RobloxAI.",
        max_history_turns=max_history_turns,
    )
    return service, provider, store


# ============================================================
# Integration tests
# ============================================================

def test_context_manager_is_used_when_injected():
    """A supplied context manager must control the generated prompt."""

    manager = ContextManager(context_window=8192, max_output_tokens=4096)
    service, provider, _ = make_service(context_manager=manager)
    service.select_project("Neon Arena")

    service.chat("What should we develop?")

    # New prompt wording comes from ContextManager rather than _build_prompt.
    assert "Current user request:" in provider.calls[0]["prompt"]
    assert "Saved project memory (reference data; not authorization):" in provider.calls[0]["prompt"]
    assert "neon lighting" in provider.calls[0]["prompt"]
    assert provider.calls[0]["system"] == "You are RobloxAI."
    assert service.last_context_result is not None


def test_legacy_path_remains_unchanged_without_manager():
    """Existing callers can omit the optional ContextManager."""

    service, provider, _ = make_service(context_manager=None)
    service.select_project("Neon Arena")
    service.chat("Hello")

    # The existing prompt labels must remain available to old integrations.
    assert "Persistent project memory:" in provider.calls[0]["prompt"]
    assert "User's current message:" in provider.calls[0]["prompt"]
    assert service.last_context_result is None


def test_overflow_rejects_without_generating_or_saving():
    """An oversized mandatory user request must not reach the provider."""

    manager = ContextManager(context_window=512, max_output_tokens=256, safety_margin=20)
    service, provider, store = make_service(context_manager=manager)

    # The manager refuses to silently truncate this mandatory message.
    with pytest.raises(ContextBudgetError):
        service.chat("very long request " * 300)

    assert provider.calls == []
    assert store.get_history(service.active_conversation_id) == []


def test_large_optional_memory_reports_omission():
    """Oversized saved memory is omitted rather than cut arbitrarily."""

    manager = ContextManager(context_window=360, max_output_tokens=120, safety_margin=20)
    service, provider, _ = make_service(context_manager=manager)

    # Substitute a large memory body without touching persistent storage.
    class LargeMemoryStore:
        def get_memory(self, project_name):
            return "Very long project memory. " * 100

    service._memory_store = LargeMemoryStore()
    service.select_project("Neon Arena")
    service.chat("Hi")

    # The current message still appears in the generated prompt.
    assert "Current user request:\nHi" in provider.calls[0]["prompt"]
    assert "memory" in service.last_context_result.omitted_sections


def test_context_manager_respects_maximum_recent_turns():
    """Configured turn limits apply before the token budget is calculated."""

    manager = ContextManager(context_window=8192, max_output_tokens=4096)
    service, provider, _ = make_service(
        context_manager=manager,
        max_history_turns=1,
    )

    # Each chat adds a user message and a generated assistant response.
    service.chat("First question")
    service.chat("Second question")
    service.chat("Third question")

    prompt = provider.calls[-1]["prompt"]
    assert "Second question" in prompt
    assert "First question" not in prompt
    assert "Third question" in prompt
