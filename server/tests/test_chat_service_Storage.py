from app.assistant.chat_service import ChatService
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore


class FakeProvider:
    model = "test-model"

    def __init__(self):
        self.last_prompt = None

    def generate(self, prompt, system=None):
        self.last_prompt = prompt
        return "Test response."


def test_project_memory_is_included_in_prompt(tmp_path):
    database = tmp_path / "test.db"

    conversation_store = ConversationStore(database)
    memory_store = ProjectMemoryStore(database)
    provider = FakeProvider()

    memory_store.save_memory(
        "Neon Arena",
        "The game uses neon visuals and shifting geometry.",
    )

    service = ChatService(
        provider=provider,
        store=conversation_store,
        memory_store=memory_store,
    )

    service.select_project("Neon Arena")
    service.chat("What should we build next?")

    assert "Active project: Neon Arena" in provider.last_prompt
    assert "Persistent project memory:" in provider.last_prompt
    assert "neon visuals and shifting geometry" in provider.last_prompt


def test_project_memory_is_not_included_without_project_selection(
    tmp_path,
):
    database = tmp_path / "test.db"

    conversation_store = ConversationStore(database)
    memory_store = ProjectMemoryStore(database)
    provider = FakeProvider()

    memory_store.save_memory(
        "Neon Arena",
        "This text should not appear without selecting the project.",
    )

    service = ChatService(
        provider=provider,
        store=conversation_store,
        memory_store=memory_store,
    )

    service.chat("Hello")

    assert "Active project:" not in provider.last_prompt
    assert "This text should not appear" not in provider.last_prompt


def test_switching_projects_changes_memory(tmp_path):
    database = tmp_path / "test.db"

    conversation_store = ConversationStore(database)
    memory_store = ProjectMemoryStore(database)
    provider = FakeProvider()

    memory_store.save_memory("Neon Arena", "Neon game requirements.")
    memory_store.save_memory("Sky Islands", "Floating island requirements.")

    service = ChatService(
        provider=provider,
        store=conversation_store,
        memory_store=memory_store,
    )

    service.select_project("Neon Arena")
    service.chat("Summarize the project.")

    assert "Neon game requirements" in provider.last_prompt
    assert "Floating island requirements" not in provider.last_prompt

    service.select_project("Sky Islands")
    service.chat("Summarize the project.")

    assert "Sky Islands" in provider.last_prompt
    assert "Floating island requirements" in provider.last_prompt
    assert "Neon game requirements" not in provider.last_prompt


def test_project_selection_can_be_cleared(tmp_path):
    database = tmp_path / "test.db"

    service = ChatService(
        provider=FakeProvider(),
        store=ConversationStore(database),
        memory_store=ProjectMemoryStore(database),
    )

    service.select_project("Neon Arena")
    assert service.active_project_name == "Neon Arena"

    service.select_project(None)
    assert service.active_project_name is None


def test_project_selection_rejects_empty_name(tmp_path):
    import pytest

    service = ChatService(
        provider=FakeProvider(),
        store=ConversationStore(tmp_path / "test.db"),
        memory_store=ProjectMemoryStore(tmp_path / "test.db"),
    )

    with pytest.raises(ValueError):
        service.select_project("   ")