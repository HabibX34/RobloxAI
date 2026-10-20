
# -----------------============================-----------------
# File: test_conversation_store.py
# Description: Tests the ConversationStore class to verify that
#              conversations and messages can be created, saved,
#              retrieved, cleared, and deleted correctly.
#              Also tests persistence and invalid message roles.
# -----------------============================-----------------


# Import pytest, the testing framework used to execute these tests,
# create reusable test fixtures, and verify that expected exceptions
# are raised.
import pytest

# Import the actual storage class that we want to test.
# This is the production implementation, not a mock or a replacement.
# The tests will call its real methods and use a real SQLite database.
from app.storage.conversation_store import ConversationStore


# Register a pytest fixture named "store".
# A fixture prepares an object or resource that tests can request
# simply by declaring it as a function parameter.
@pytest.fixture
def store(tmp_path):
    # tmp_path is a pytest-provided fixture.
    # It gives it this test run in a temporary directory managed by pytest.
    #
    # Build a path to a database file named "test.db" inside that
    # temporary directory. The "/" operator on a Path joins paths;
    # it does not divide numbers or require manual path separators.
    #
    # Create a real ConversationStore using that database path.
    # The store's constructor initializes its database and tables.
    #
    # The fixture returns the object so the test can use it.
    return ConversationStore(tmp_path / "test.db")


# Test that a conversation can be created and its ID can be listed.
# Pytest discovers this test because its name starts with "test_".
def test_create_and_list_conversations(store):
    # Create a conversation with an explicit ID and title.
    # This should insert a row into the conversation table.
    store.create_conversation("conversation-1", "Robot Factory")

    # Ask the store for all conversation IDs.
    # Assert that the result is exactly a list containing this ID.
    #
    # "==" compares the values of the two lists.
    # If the actual result differs, pytest reports the mismatch.
    assert store.get_conversation_ids() == ["conversation-1"]


# Test that messages are saved and retrieved in insertion order.
def test_messages_are_saved_in_order(store):
    # Create the parent conversation before adding its messages.
    store.create_conversation("conversation-1")

    # Save the user's message first.
    # The method should insert it into the message table.
    store.add_message("conversation-1", "user", "Hello")

    # Save the assistant's reply second.
    # It belongs to the same conversation but is a separate row.
    store.add_message("conversation-1", "assistant", "Welcome!")

    # Retrieve the conversation history.
    # Verify both the content and role of each message, as well
    # as the order in which the messages are returned.
    assert store.get_history("conversation-1") == [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Welcome!"},
    ]


# Test persistence: data should still be available after the original
# ConversationStore Python object has been replaced by a new object.
def test_database_survives_store_recreation(tmp_path):
    # Create a path for a database file named "persistent.db".
    # It lives in this test's temporary directory.
    database_path = tmp_path / "persistent.db"

    # Construct the first store.
    # Its initialization creates the database tables if necessary.
    first_store = ConversationStore(database_path)

    # Write a conversation and a message using the first store.
    first_store.create_conversation("conversation-1", "My project")
    first_store.add_message("conversation-1", "user", "Remember this")

    # Construct a second, independent Python store object using
    # exactly the same database path.
    #
    # The constructor initializes the database again, but
    # CREATE TABLE IF NOT EXISTS should preserve existing tables
    # and their data rather than recreate them from scratch.
    second_store = ConversationStore(database_path)

    # Read the history through the second object.
    # The message should still exist because it was stored in the
    # database file, not merely held inside first_store's memory.
    assert second_store.get_history("conversation-1") == [
        {"role": "user", "content": "Remember this"},
    ]


# Test that clearing a conversation's history removes its messages
# without deleting the conversation itself.
def test_clear_history_preserves_conversation(store):
    # Create the conversation and save a message.
    store.create_conversation("conversation-1")
    store.add_message("conversation-1", "user", "Hello")

    # Delete all messages associated with this conversation ID.
    # The conversation row itself should remain in the database.
    store.clear_history("conversation-1")

    # The history should now contain no messages.
    assert store.get_history("conversation-1") == []

    # The conversation should still appear in the list of IDs.
    assert "conversation-1" in store.get_conversation_ids()


# Test that deleting a conversation removes it from the store.
def test_delete_conversation(store):
    # Create a conversation and give it a message.
    store.create_conversation("conversation-1")
    store.add_message("conversation-1", "user", "Hello")

    # Delete the conversation.
    # The implementation intends for the associated messages to be
    # removed through SQLite's ON DELETE CASCADE foreign-key rule.
    store.delete_conversation("conversation-1")

    # Verify that the conversation no longer appears in the ID list.
    assert "conversation-1" not in store.get_conversation_ids()

    # Verify that retrieving the deleted conversation's history
    # returns an empty list.
    assert store.get_history("conversation-1") == []


# Test input validation: message roles other than "user" and
# "assistant" should be rejected by add_message().
def test_invalid_message_role_is_rejected(store):
    # Create a valid conversation first so the test isolates
    # the invalid-role behavior rather than the missing conversation.
    store.create_conversation("conversation-1")

    # pytest.raises checks that the code inside this block raises
    # the specified exception.
    #
    # ValueError is the expected exception type.
    # match= checks that the exception message matches the given
    # regular expression. Here, it must contain the phrase
    # "Invalid message role".
    with pytest.raises(ValueError, match="Invalid message role"):
        # "system" is deliberately invalid, according to the
        # ConversationStore implementation, which accepts only
        # "user" and "assistant".
        #
        # If add_message raises the expected ValueError, this test
        # passes. If it returns normally, the test fails.
        store.add_message("conversation-1", "system", "Hello")
