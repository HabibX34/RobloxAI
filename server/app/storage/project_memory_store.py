
from __future__ import annotations

import sqlite3
from pathlib import Path


class ProjectMemoryStore:
    """Stores persistent summaries for individual projects."""

    def __init__(self, database_path: str | Path) -> None:
        self._database_path = str(database_path)

        if self._database_path != ":memory:":
            Path(self._database_path).parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS project_memories (
                    project_name TEXT PRIMARY KEY COLLATE NOCASE,
                    summary TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def save_memory(
        self,
        project_name: str,
        summary: str,
    ) -> None:
        project_name = project_name.strip()

        if not project_name:
            raise ValueError("Project name cannot be empty.")

        if not summary.strip():
            raise ValueError("Project summary cannot be empty.")

        with self._connect() as connection:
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

    def get_memory(self, project_name: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT summary
                FROM project_memories
                WHERE project_name = ?
                """,
                (project_name.strip(),),
            ).fetchone()

        return row["summary"] if row else None

    def list_projects(self) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT project_name
                FROM project_memories
                ORDER BY project_name COLLATE NOCASE
                """
            ).fetchall()

        return [row["project_name"] for row in rows]

    def delete_memory(self, project_name: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM project_memories
                WHERE project_name = ?
                """,
                (project_name.strip(),),
            )

        return cursor.rowcount > 0
