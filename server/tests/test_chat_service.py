from unittest.mock import Mock

import pytest

from app.assistant.chat_service import ChatService
from app.storage.conversation_store import ConversationStore


@pytest.fixture
def provider():
    mock = Mock()
    mock.model = "test-model"
    mock.generate.return_value = "Hello from RobloxAI!"
    return mock


@pytest.fixture
def chat_service(provider, tmp_path):
    store = ConversationStore(tmp_path / "chat_test.db")

    return ChatService(
        provider=provider,
        store=store,
        max_history_turns=2,
    )


# Original chat-service tests

def test_chat_returns_response(chat_service):
    result = chat_service.chat("Hello")

    assert result.message == "Hello from RobloxAI!"
    assert result.model == "test-model"
    assert result.conversation_id == chat_service.active_conversation_id


def test_successful_chat_saves_history(chat_service):
    chat_service.chat("Hello")

    history = chat_service.get_history()

    assert len(history) == 2
    assert history[0] == {
        "role": "user",
        "content": "Hello",
    }
    assert history[1] == {
        "role": "assistant",
        "content": "Hello from RobloxAI!",
    }


def test_follow_up_includes_previous_conversation(
    chat_service,
    provider,
):
    chat_service.chat("I am making a robot factory game")
    chat_service.chat("Suggest an upgrade")

    second_prompt = provider.generate.call_args_list[1].kwargs["prompt"]

    assert "I am making a robot factory game" in second_prompt
    assert "Suggest an upgrade" in second_prompt
    assert "Hello from RobloxAI!" in second_prompt


def test_empty_message_is_rejected(chat_service, provider):
    with pytest.raises(ValueError, match="Message cannot be empty"):
        chat_service.chat("   ")

    provider.generate.assert_not_called()


def test_failed_generation_does_not_save_history(
    chat_service,
    provider,
):
    provider.generate.side_effect = RuntimeError("Model unavailable")

    with pytest.raises(RuntimeError, match="Model unavailable"):
        chat_service.chat("Hello")

    assert chat_service.get_history() == []


def test_clear_history(chat_service):
    chat_service.chat("Hello")
    chat_service.clear_history()

    assert chat_service.get_history() == []


# Conversation-management tests

def test_create_conversation_generates_unique_ids(chat_service):
    first_id = chat_service.active_conversation_id
    second_id = chat_service.create_conversation()

    assert first_id != second_id
    assert second_id in chat_service.get_conversation_ids()


def test_conversations_keep_separate_histories(chat_service):
    first_id = chat_service.active_conversation_id
    chat_service.chat("This is project Alpha")

    second_id = chat_service.create_conversation()
    chat_service.chat("This is project Beta")

    assert "Alpha" in str(chat_service.get_history(first_id))
    assert "Beta" not in str(chat_service.get_history(first_id))

    assert "Beta" in str(chat_service.get_history(second_id))
    assert "Alpha" not in str(chat_service.get_history(second_id))


def test_switch_conversation_restores_history(chat_service):
    first_id = chat_service.active_conversation_id
    chat_service.chat("Remember project Alpha")

    chat_service.create_conversation()
    chat_service.switch_conversation(first_id)

    assert "Remember project Alpha" in str(chat_service.get_history())


def test_unknown_conversation_cannot_be_selected(chat_service):
    with pytest.raises(KeyError, match="Conversation not found"):
        chat_service.switch_conversation("does-not-exist")


def test_delete_conversation(chat_service):
    first_id = chat_service.active_conversation_id
    second_id = chat_service.create_conversation()

    chat_service.delete_conversation(second_id)

    assert second_id not in chat_service.get_conversation_ids()
    assert first_id in chat_service.get_conversation_ids()


def test_cannot_delete_last_conversation(chat_service):
    only_id = chat_service.active_conversation_id

    with pytest.raises(ValueError, match="last conversation"):
        chat_service.delete_conversation(only_id)
