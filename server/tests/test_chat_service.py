
# -----------------============================-----------------
# File: test_chat_service.py
# Description: Tests ChatService response generation, prompt context,
#              persistent history, and conversation management.
# -----------------============================-----------------

# Mock creates fake objects and methods for isolated unit tests.
from unittest.mock import Mock

# Pytest provides fixtures and assertions for expected exceptions.
import pytest

# Import the service being tested.
from app.assistant.chat_service import ChatService

# Import the real conversation storage implementation.
from app.storage.conversation_store import ConversationStore


# Create a mock model provider for each test that requests this fixture.
@pytest.fixture
def provider():
    mock = Mock()

    # Simulate the model identifier exposed by the real provider.
    mock.model = "test-model"

    # Every generate() call returns this text unless a test overrides
    # the mock with a different return value or an exception.
    mock.generate.return_value = "Hello from RobloxAI!"

    return mock


# Create a ChatService with a real, isolated SQLite database and
# a mocked model provider.
@pytest.fixture
def chat_service(provider, tmp_path):
    # tmp_path is a temporary directory supplied by pytest.
    # Each test gets its own temporary path, avoiding shared test data.
    store = ConversationStore(tmp_path / "chat_test.db")

    return ChatService(
        provider=provider,
        store=store,
        max_history_turns=2,
    )


# -----------------============================-----------------
# Original chat-service tests
# -----------------============================-----------------


# Verify that chat() returns a structured response with the expected
# text, model identifier, and active conversation ID.
def test_chat_returns_response(chat_service):
    result = chat_service.chat("Hello")

    assert result.message == "Hello from RobloxAI!"
    assert result.model == "test-model"
    assert result.conversation_id == chat_service.active_conversation_id


# Verify that a successful exchange saves both messages in history.
def test_successful_chat_saves_history(chat_service):
    chat_service.chat("Hello")

    history = chat_service.get_history()

    # One user message plus one assistant response should be stored.
    assert len(history) == 2

    assert history[0] == {
        "role": "user",
        "content": "Hello",
    }

    assert history[1] == {
        "role": "assistant",
        "content": "Hello from RobloxAI!",
    }


# Verify that a follow-up prompt contains recent conversation context.
def test_follow_up_includes_previous_conversation(
    chat_service,
    provider,
):
    # The first exchange should be added to history.
    chat_service.chat("I am making a robot factory game")

    # The second request should receive that earlier exchange as context.
    chat_service.chat("Suggest an upgrade")

    # Retrieve the keyword arguments from the second generate() call.
    second_prompt = provider.generate.call_args_list[1].kwargs["prompt"]

    # The prompt should contain the earlier user message.
    assert "I am making a robot factory game" in second_prompt

    # The prompt should contain the current user message.
    assert "Suggest an upgrade" in second_prompt

    # The prompt should also contain the earlier assistant response.
    assert "Hello from RobloxAI!" in second_prompt


# Verify that whitespace-only messages are rejected before generation.
def test_empty_message_is_rejected(chat_service, provider):
    with pytest.raises(ValueError, match="Message cannot be empty"):
        chat_service.chat("   ")

    # The model provider must not be called for invalid input.
    provider.generate.assert_not_called()


# Verify that a failed model call does not save a completed exchange.
def test_failed_generation_does_not_save_history(
    chat_service,
    provider,
):
    # Configure generate() to raise an exception when called.
    provider.generate.side_effect = RuntimeError("Model unavailable")

    # The exception should propagate out of chat().
    with pytest.raises(RuntimeError, match="Model unavailable"):
        chat_service.chat("Hello")

    # Since generation failed before persistence, history should remain empty.
    assert chat_service.get_history() == []


# Verify that clearing history removes messages from the conversation.
def test_clear_history(chat_service):
    # Create a successful exchange first.
    chat_service.chat("Hello")

    # Clear its saved history.
    chat_service.clear_history()

    # The conversation should still exist, but contain no messages.
    assert chat_service.get_history() == []


# -----------------============================-----------------
# Conversation-management tests
# -----------------============================-----------------


# Verify that creating conversations produces distinct IDs and
# registers each conversation with the service.
def test_create_conversation_generates_unique_ids(chat_service):
    # The fixture creates an initial conversation automatically.
    first_id = chat_service.active_conversation_id

    # Creating another conversation also makes it active.
    second_id = chat_service.create_conversation()

    assert first_id != second_id
    assert second_id in chat_service.get_conversation_ids()


# Verify that each conversation maintains its own message history.
def test_conversations_keep_separate_histories(chat_service):
    first_id = chat_service.active_conversation_id
    chat_service.chat("This is project Alpha")

    # A new conversation should start with an independent history.
    second_id = chat_service.create_conversation()
    chat_service.chat("This is project Beta")

    # The first conversation must contain Alpha but not Beta.
    assert "Alpha" in str(chat_service.get_history(first_id))
    assert "Beta" not in str(chat_service.get_history(first_id))

    # The second conversation must contain Beta but not Alpha.
    assert "Beta" in str(chat_service.get_history(second_id))
    assert "Alpha" not in str(chat_service.get_history(second_id))


# Verify that switching back to an existing conversation exposes
# its previously saved history.
def test_switch_conversation_restores_history(chat_service):
    first_id = chat_service.active_conversation_id
    chat_service.chat("Remember project Alpha")

    # Create a different conversation, which becomes active.
    chat_service.create_conversation()

    # Switch back to the first conversation.
    chat_service.switch_conversation(first_id)

    # With no explicit ID, get_history() now reads the active one.
    assert "Remember project Alpha" in str(chat_service.get_history())


# Verify that the service rejects an ID it does not recognize.
def test_unknown_conversation_cannot_be_selected(chat_service):
    with pytest.raises(KeyError, match="Conversation not found"):
        chat_service.switch_conversation("does-not-exist")


# Verify that a conversation can be deleted without deleting another.
def test_delete_conversation(chat_service):
    first_id = chat_service.active_conversation_id
    second_id = chat_service.create_conversation()

    # Delete the second conversation.
    chat_service.delete_conversation(second_id)

    # The deleted conversation should no longer be registered.
    assert second_id not in chat_service.get_conversation_ids()

    # The first conversation should remain available.
    assert first_id in chat_service.get_conversation_ids()


# Verify that the service refuses to delete its final conversation.
def test_cannot_delete_last_conversation(chat_service):
    only_id = chat_service.active_conversation_id

    with pytest.raises(ValueError, match="last conversation"):
        chat_service.delete_conversation(only_id)
