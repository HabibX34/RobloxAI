
# -----------------============================-----------------
# File: project_memory_store.py
# Description: Persists summaries for individual RobloxAI
#              projects in SQLite. Supports saving or updating
#              memories, retrieving summaries, listing projects,
#              and deleting stored memories.
# -----------------============================-----------------


from __future__ import annotations
# Postpones evaluation of type annotations.

import sqlite3
# Provides SQLite database connections and SQL operations.

from pathlib import Path
# Provides cross-platform filesystem path handling.

from contextlib import contextmanager


# ============================================================
# Persistent project memory storage
# ============================================================

class ProjectMemoryStore:
    """Stores persistent summaries for individual projects."""

    # This class saves, retrieves, lists, and deletes project
    # summaries using an SQLite database.
    #
    # Each project has one stored summary, identified by its name.
    # Saving a summary for an existing project replaces the old
    # summary and updates its timestamp.

    def __init__(self, database_path: str | Path) -> None:
        # Store the database path as a string.
        # Accept either a string or a pathlib.Path object.
        self._database_path = str(database_path)
        self._closed = False
        self._memory_connection = (sqlite3.connect(":memory:")
                                   if self._database_path == ":memory:" else None)

        # Create the parent directory for file-based databases.
        # Skip directory creation for SQLite's special in-memory
        # database identifier, ":memory:".
        if self._database_path != ":memory:":
            Path(self._database_path).parent.mkdir(
                parents=True,  # Create missing parent directories.
                exist_ok=True,  # Do not fail if they already exist.
            )

        # Create the project_memories table if it does not exist.
        self._initialize_database()

    # ========================================================
    # Database connection
    # ========================================================

    @contextmanager
    def _connect(self):
        # Open a connection to the configured SQLite database.
        if self._closed:
            raise RuntimeError("Project memory store is closed.")
        connection = self._memory_connection or sqlite3.connect(self._database_path)

        # Return database rows that support column-name access.
        # This allows expressions such as row["summary"] instead
        # of requiring numeric indexes such as row[0].
        connection.row_factory = sqlite3.Row

        # SQLite's connection context handles transactions, not closure.
        # Close every file handle explicitly, including exceptional paths.
        try:
            with connection:
                yield connection
        finally:
            if self._memory_connection is None:
                connection.close()

    def close(self):
        """Release the optional in-memory database; file calls close eagerly."""
        if self._memory_connection is not None:
            self._memory_connection.close()
            self._memory_connection = None
        self._closed = True

    # ========================================================
    # Database initialization
    # ========================================================

    def _initialize_database(self) -> None:
        # Open a connection and manage the transaction.
        # The connection context manager commits or rolls back
        # transactions but does not automatically close the
        # connection.
        with self._connect() as connection:

            # Create the project memory table if it does not exist.
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS project_memories (
                    project_name TEXT PRIMARY KEY COLLATE NOCASE,
                    summary TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            # project_name:
            #   Unique project identifier, compared without
            #   distinguishing uppercase and lowercase letters.
            #
            # summary:
            #   Stored project summary; cannot be SQL NULL.
            #
            # updated_at:
            #   Timestamp is automatically assigned when a row is
            #   first inserted, unless another value is supplied.

    # ========================================================
    # Save or update project memory
    # ========================================================

    def save_memory(
        self,
        project_name: str,
        summary: str,
    ) -> None:

        # Remove leading and trailing whitespace from the name.
        project_name = project_name.strip()

        # Reject an empty project name.
        if not project_name:
            raise ValueError("Project name cannot be empty.")

        # Reject summaries that contain only whitespace.
        if not summary.strip():
            raise ValueError("Project summary cannot be empty.")

        # Open a database connection for the write operation.
        with self._connect() as connection:

            # Insert a new project summary.
            # If the project already exists, update its summary
            # and timestamp instead of inserting a duplicate.
            connection.execute(
                """
                INSERT INTO project_memories (project_name, summary)
                VALUES (?, ?)
                ON CONFLICT(project_name) DO UPDATE SET
                    summary = excluded.summary,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (project_name, summary.strip()),
            )

            # excluded.summary refers to the summary value that
            # the attempted INSERT would have inserted.
            #
            # CURRENT_TIMESTAMP updates the timestamp whenever
            # an existing project's summary is replaced.

    # ========================================================
    # Retrieve project memory
    # ========================================================

    def get_memory(self, project_name: str) -> str | None:

        # Search using the project name after trimming whitespace.
        with self._connect() as connection:

            # Retrieve the summary for the matching project.
            # fetchone() returns one row or None if no match exists.
            row = connection.execute(
                """
                SELECT summary
                FROM project_memories
                WHERE project_name = ?
                """,
                (project_name.strip(),),
            ).fetchone()

        # Return the stored summary if the project exists.
        # Otherwise, return None.
        return row["summary"] if row else None

    # ========================================================
    # List projects with stored memories
    # ========================================================

    def list_projects(self) -> list[str]:

        # Open a connection to retrieve project names.
        with self._connect() as connection:

            # Select project names and sort them alphabetically,
            # ignoring uppercase/lowercase differences for sorting.
            rows = connection.execute(
                """
                SELECT project_name
                FROM project_memories
                ORDER BY project_name COLLATE NOCASE
                """
            ).fetchall()

        # Extract the project_name column from each returned row.
        return [row["project_name"] for row in rows]

    def get_bounded_memory(self, project_name, *, max_bytes=65536):
        """Return existence and bounded text separately; never truncate a digest source."""
        if type(max_bytes) is not int or not 1 <= max_bytes <= 65536:
            raise ValueError("Project reference byte limit is invalid.")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT CASE WHEN length(CAST(summary AS BLOB))<=? THEN summary ELSE NULL END AS summary FROM project_memories WHERE project_name=?",
                (max_bytes, project_name.strip()),
            ).fetchone()
            return (row is not None, row["summary"] if row is not None else None)

    # ========================================================
    # Delete project memory
    # ========================================================

    def delete_memory(self, project_name: str) -> bool:

        # Open a connection to delete the requested project memory.
        with self._connect() as connection:

            # Delete the matching row.
            # The parameterized query safely treats the project
            # name as a value rather than SQL syntax.
            cursor = connection.execute(
                """
                DELETE FROM project_memories
                WHERE project_name = ?
                """,
                (project_name.strip(),),
            )

            # Keep the cursor so rowcount can indicate whether
            # a database row was actually deleted.

        # Return True if a row was deleted; otherwise return False.
        return cursor.rowcount > 0
