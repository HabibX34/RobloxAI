
# -----------------============================-----------------
# File: conversation_store.py
# Description: Stores RobloxAI conversations and messages in an
#              SQLite database, including history retrieval,
#              conversation management, and deletion.
# -----------------============================-----------------


from __future__ import annotations
# Postpones evaluation of type annotations.

import sqlite3
# Python's built-in SQLite database library.
# Provides database connections, SQL execution, and transactions.

from pathlib import Path
# Provides a convenient, cross-platform way to handle file paths.

from contextlib import contextmanager
from app.storage.conversation_records import ConversationRecords, project_key


# ============================================================
# Conversation storage
# ============================================================

class ConversationStore:
    """Persists RobloxAI conversations and messages in SQLite."""

    # This class manages the database operations for chat history.
    # It creates the database schema and provides methods to
    # create, retrieve, clear, and delete conversations.

    def __init__(self, database_path: str | Path) -> None:
        # Accept either a string path or an existing Path object.
        # Convert the supplied value into a Path object.
        self.database_path = Path(database_path)
        self._closed = False
        # A shared in-memory connection survives individual transactions;
        # file databases use a fresh, explicitly closed connection per call.
        self._memory_connection = (sqlite3.connect(":memory:")
                                   if str(self.database_path) == ":memory:" else None)
        self.records = ConversationRecords(self)

        # For file-based databases, ensure the parent directory
        # exists before SQLite attempts to create the database.
        # ":memory:" is handled especially because it is not a
        # filesystem location.
        if str(self.database_path) != ":memory:":
            self.database_path.parent.mkdir(
                parents=True,  # Create missing parent directories.
                exist_ok=True,  # Do not fail if they already exist.
            )

        # Create the required database tables if they do not exist.
        self._initialize_database()

    # ========================================================
    # Database connection
    # ========================================================

    @contextmanager
    def _connect(self):
        # Open a new SQLite connection to the configured database.
        # Every call to this method creates a separate connection.
        if self._closed:
            raise RuntimeError("Conversation store is closed.")
        connection = self._memory_connection or sqlite3.connect(self.database_path)
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            if self._memory_connection is None:
                connection.close()

    def close(self) -> None:
        """Release an optional in-memory database; file handles close per call."""
        if self._memory_connection is not None:
            self._memory_connection.close()
            self._memory_connection = None
        self._closed = True

    # ========================================================
    # Database initialization
    # ========================================================

    def _initialize_database(self) -> None:
        # The connection context manager commits successful
        # transactions and rolls back an open transaction if an
        # exception occurs. It does not automatically close the
        # connection; here the connection is also used as a
        # context manager? No: the expression is a connection
        # context manager, so explicit close handling is separate.
        with self._connect() as connection:

            # Serialize the additive migration with other startup processes.
            # An interrupted/failed migration rolls back rather than exposing
            # a partially installed summary schema to the next connection.
            connection.execute("BEGIN IMMEDIATE")

            # Create the conversation table if it does not exist.
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT 'New conversation',
                    created_at TEXT NOT NULL DEFAULT (
                        strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                    )
                )
                """
            )

            # Create the message table if it does not exist.
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL
                        CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (
                        strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                    ),
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(conversation_id)
                        ON DELETE CASCADE
                )
                """
            )

            # SQLite foreign-key enforcement is disabled by default.
            # Enable it on this particular database connection.
            connection.execute("PRAGMA foreign_keys = ON")
            self.records.initialize(connection)

    # ========================================================
    # Create a conversation
    # ========================================================

    def create_conversation(
        self,
        conversation_id: str,
        title: str = "New conversation",
    ) -> None:

        # Open a database connection for this operation.
        with self._connect() as connection:

            # Insert a new conversation record.
            # The question marks are SQL parameter placeholders.
            # The actual values are supplied separately below.
            connection.execute(
                """
                INSERT INTO conversations (conversation_id, title)
                VALUES (?, ?)
                """,
                (conversation_id, title),
            )

            # created_at is omitted from the INSERT statement,
            # so SQLite supplies its configured default timestamp.

    # ========================================================
    # Add a message
    # ========================================================

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *, project_name: str | None = None,
    ) -> int:

        # Allow only messages from the user or the assistant.
        if role not in {"user", "assistant"}:
            raise ValueError(f"Invalid message role: {role}")

        # Open a connection to insert the message.
        with self._connect() as connection:

            # Insert a message associated with a conversation.
            # SQLite automatically generates message_id and
            # created_at because those columns are omitted.
            cursor = connection.execute(
                """
                INSERT INTO messages (conversation_id, role, content, project_key)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, role, content, project_key(project_name)),
            )
            return cursor.lastrowid

    def list_messages(self, conversation_id, **options):
        """Expose stable IDs without changing the legacy role/content API."""
        return self.records.list_messages(conversation_id, **options)

    def delete_message(self, conversation_id, message_id, **options):
        """Delete one scoped record and invalidate summaries atomically."""
        return self.records.delete_message(conversation_id, message_id, **options)

    # ========================================================
    # Retrieve conversation history
    # ========================================================

    def get_history(
        self,
        conversation_id: str,
    ) -> list[dict[str, str]]:

        # Open a connection to read the conversation's messages.
        with self._connect() as connection:

            # Select messages belonging to this conversation.
            # Order them by their automatically assigned message IDs
            # so they are returned in insertion order.
            rows = connection.execute(
                """
                SELECT role, content
                FROM messages
                WHERE conversation_id = ?
                ORDER BY message_id ASC
                """,
                (conversation_id,),
            ).fetchall()

            # fetchall() retrieves all matching rows as a list.
            # The connection context manager handles transaction
            # management but does not itself close the connection.

        # Convert each SQL row into a dictionary.
        # The resulting list can be consumed by other Python modules.
        return [
            {"role": role, "content": content}
            for role, content in rows
        ]

    # ========================================================
    # List conversation IDs
    # ========================================================

    def get_conversation_ids(self) -> list[str]:

        # Open a connection to query all conversation identifiers.
        with self._connect() as connection:

            # Sort conversations by creation timestamp.
            # rowid provides a secondary ordering when timestamps
            # are identical.
            rows = connection.execute(
                """
                SELECT conversation_id
                FROM conversations
                ORDER BY created_at ASC, rowid ASC
                """
            ).fetchall()

        # Each SQL row contains one column, so row[0] extracts
        # the conversation_id from that row.
        return [row[0] for row in rows]

    # ========================================================
    # Clear a conversation's message history
    # ========================================================

    def clear_history(self, conversation_id: str) -> None:

        # Open a connection for the deletion operation.
        with self._connect() as connection:

            # Delete messages associated with the specified
            # conversation but preserve the conversation record.
            connection.execute(
                """
                DELETE FROM messages
                WHERE conversation_id = ?
                """,
                (conversation_id,),
            )

    # ========================================================
    # Delete an entire conversation
    # ========================================================

    def delete_conversation(self, conversation_id: str) -> None:

        # Open a connection for the deletion operation.
        with self._connect() as connection:

            # Enable foreign-key enforcement on this connection.
            # This is necessary for ON DELETE CASCADE to work
            # when deleting a conversation.
            connection.execute("PRAGMA foreign_keys = ON")

            # Delete the conversation record.
            # With foreign keys enabled, SQLite also deletes
            # associated messages through ON DELETE CASCADE.
            connection.execute(
                """
                DELETE FROM conversations
                WHERE conversation_id = ?
                """,
                (conversation_id,),
            )
