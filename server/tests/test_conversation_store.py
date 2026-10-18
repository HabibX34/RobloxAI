import pytest

from app.storage.conversation_store import ConversationStore


@pytest.fixture
def store(tmp_path):
    return ConversationStore(tmp_path / "test.db")


def test_create_and_list_conversations(store):
    store.create_conversation("conversation-1", "Robot Factory")

    assert store.get_conversation_ids() == ["conversation-1"]


def test_messages_are_saved_in_order(store):
    store.create_conversation("conversation-1")

    store.add_message("conversation-1", "user", "Hello")
    store.add_message("conversation-1", "assistant", "Welcome!")

    assert store.get_history("conversation-1") == [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Welcome!"},
    ]


def test_database_survives_store_recreation(tmp_path):
    database_path = tmp_path / "persistent.db"

    first_store = ConversationStore(database_path)
    first_store.create_conversation("conversation-1", "My project")
    first_store.add_message("conversation-1", "user", "Remember this")

    second_store = ConversationStore(database_path)

    assert second_store.get_history("conversation-1") == [
        {"role": "user", "content": "Remember this"},
    ]


def test_clear_history_preserves_conversation(store):
    store.create_conversation("conversation-1")
    store.add_message("conversation-1", "user", "Hello")

    store.clear_history("conversation-1")

    assert store.get_history("conversation-1") == []
    assert "conversation-1" in store.get_conversation_ids()


def test_delete_conversation(store):
    store.create_conversation("conversation-1")
    store.add_message("conversation-1", "user", "Hello")

    store.delete_conversation("conversation-1")

    assert "conversation-1" not in store.get_conversation_ids()
    assert store.get_history("conversation-1") == []


def test_invalid_message_role_is_rejected(store):
    store.create_conversation("conversation-1")

    with pytest.raises(ValueError, match="Invalid message role"):
        store.add_message("conversation-1", "system", "Hello")
