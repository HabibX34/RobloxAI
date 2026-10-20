
# -----------------============================-----------------
# File: test_project_memory_integration.py
# Description: Tests project selection and project-memory injection
#              into ChatService prompts.
# -----------------============================-----------------

# Import the service that builds prompts and coordinates model calls.
from app.assistant.chat_service import ChatService

# Import the storage layer for conversation messages and metadata.
from app.storage.conversation_store import ConversationStore

# Import the storage layer for persistent project summaries.
from app.storage.project_memory_store import ProjectMemoryStore


# A lightweight replacement for the real OllamaProvider.
# It records the most recent prompt so tests can inspect its contents.
class FakeProvider:
    # ChatService reads this attribute when building ChatResponse.
    model = "test-model"

    def __init__(self):
        # Store the latest prompt passed to generate().
        # None means no generation call has occurred yet.
        self.last_prompt = None

    def generate(self, prompt, system=None):
        # Capture the prompt constructed by ChatService.
        self.last_prompt = prompt

        # Return predictable output without running a real LLM.
        # The system argument is accepted to match the provider interface.
        return "Test response."


# Verify that selecting a project causes its name and saved summary
# to appear in the prompt sent to the provider.
def test_project_memory_is_included_in_prompt(tmp_path):
    # Both stores use the same SQLite file but manage separate tables.
    database = tmp_path / "test.db"

    conversation_store = ConversationStore(database)
    memory_store = ProjectMemoryStore(database)
    provider = FakeProvider()

    # Save a persistent summary for this project.
    memory_store.save_memory(
        "Neon Arena",
        "The game uses neon visuals and shifting geometry.",
    )

    # Inject the provider and both storage components into the service.
    service = ChatService(
        provider=provider,
        store=conversation_store,
        memory_store=memory_store,
    )

    # Select the project whose saved memory should be included.
    service.select_project("Neon Arena")

    # Generate a response; ChatService builds the prompt first.
    service.chat("What should we build next?")

    # Confirm the selected project is identified in the prompt.
    assert "Active project: Neon Arena" in provider.last_prompt

    # Confirm the prompt identifies the persistent-memory section.
    assert "Persistent project memory:" in provider.last_prompt

    # Confirm the actual saved summary is included.
    assert "neon visuals and shifting geometry" in provider.last_prompt


# Verify that saved project memory is not injected merely because
# a project exists in storage; the user must select it first.
def test_project_memory_is_not_included_without_project_selection(
    tmp_path,
):
    database = tmp_path / "test.db"

    conversation_store = ConversationStore(database)
    memory_store = ProjectMemoryStore(database)
    provider = FakeProvider()

    # Save a summary but do not select this project in ChatService.
    memory_store.save_memory(
        "Neon Arena",
        "This text should not appear without selecting the project.",
    )

    service = ChatService(
        provider=provider,
        store=conversation_store,
        memory_store=memory_store,
    )

    # No project selection is made before chatting.
    service.chat("Hello")

    # Neither the active-project marker nor its saved summary
    # should appear in the constructed prompt.
    assert "Active project:" not in provider.last_prompt
    assert "This text should not appear" not in provider.last_prompt


# Verify that changing the selected project changes which saved
# project summary is included in subsequent prompts.
def test_switching_projects_changes_memory(tmp_path):
    database = tmp_path / "test.db"

    conversation_store = ConversationStore(database)
    memory_store = ProjectMemoryStore(database)
    provider = FakeProvider()

    # Store two different project summaries in the database.
    memory_store.save_memory("Neon Arena", "Neon game requirements.")
    memory_store.save_memory("Sky Islands", "Floating island requirements.")

    service = ChatService(
        provider=provider,
        store=conversation_store,
        memory_store=memory_store,
    )

    # Select the first project and generate a prompt.
    service.select_project("Neon Arena")
    service.chat("Summarize the project.")

    # The first prompt should contain only the selected project's memory.
    assert "Neon game requirements" in provider.last_prompt
    assert "Floating island requirements" not in provider.last_prompt

    # Change the selection and generate another prompt.
    service.select_project("Sky Islands")
    service.chat("Summarize the project.")

    # The second prompt should use the newly selected project.
    assert "Sky Islands" in provider.last_prompt
    assert "Floating island requirements" in provider.last_prompt

    # The previously selected project's summary should no longer
    # be injected as the active project's persistent memory.
    assert "Neon game requirements" not in provider.last_prompt


# Verify that passing None clears the active project selection.
def test_project_selection_can_be_cleared(tmp_path):
    database = tmp_path / "test.db"

    service = ChatService(
        provider=FakeProvider(),
        store=ConversationStore(database),
        memory_store=ProjectMemoryStore(database),
    )

    # Selecting a project updates the active-project property.
    service.select_project("Neon Arena")
    assert service.active_project_name == "Neon Arena"

    # Passing None means no project is currently selected.
    service.select_project(None)
    assert service.active_project_name is None


# Verify that a whitespace-only project name is rejected.
def test_project_selection_rejects_empty_name(tmp_path):
    # Import pytest for the expected-exception assertion.
    import pytest

    # Construct a service with both storage dependencies.
    service = ChatService(
        provider=FakeProvider(),
        store=ConversationStore(tmp_path / "test.db"),
        memory_store=ProjectMemoryStore(tmp_path / "test.db"),
    )

    # A name consisting only of spaces must raise ValueError.
    with pytest.raises(ValueError):
        service.select_project("   ")
