# -----------------============================-----------------
# ROBLOXAI | CONVERSATION RECORDS AND DERIVED MEMORY
# File: conversation_records.py
# Description: Stable message IDs, project-scoped snapshots and
#              transactional summary provenance/invalidation.
# -----------------============================-----------------

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json


# The sentinel distinguishes a raw message listing from the unassigned
# project scope (None). Named projects never inherit unassigned messages.
ALL_PROJECTS = object()


class ConversationStateError(RuntimeError):
    """History or derived memory changed while an operation was prepared."""


def project_key(name: str | None) -> str:
    """Use the same canonical scope for case variants without guessing names."""
    if name is None:
        return ""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Project name cannot be empty.")
    return name.strip().casefold()


@dataclass(frozen=True)
class MessageRecord:
    message_id: int
    conversation_id: str
    role: str
    content: str
    created_at: str
    project_key: str

    @property
    def fingerprint(self) -> str:
        # Binding a deletion preview to exact bytes prevents a changed
        # message from being silently deleted after confirmation.
        return messages_digest([self])

    def as_history(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


def messages_digest(messages) -> str:
    """Hash IDs, scope and exact text; timestamps are not authorization."""
    data = [[m.message_id, m.conversation_id, m.project_key, m.role, m.content]
            for m in messages]
    return sha256(json.dumps(data, ensure_ascii=False, separators=(",", ":"))
                  .encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ConversationSummary:
    summary_id: int
    conversation_id: str
    project_key: str
    text: str
    covered_message_ids: tuple[int, ...]
    source_digest: str
    model: str
    created_at: str
    provenance: str = "model_generated_unreviewed"


class ConversationRecords:
    """Extra tables in the existing chat database, never project memory.

    The owning ConversationStore supplies closed, foreign-key-enabled
    connections. Model work runs outside transactions; commit rechecks the
    exact source prefix and previous summary ID under a write reservation.
    """

    def __init__(self, store):
        self.store = store

    @staticmethod
    def initialize(connection):
        # Additive migration: old IDs, role/content bytes and timestamps
        # stay untouched. Historical messages have unassigned project scope.
        columns = {row[1] for row in connection.execute("PRAGMA table_info(messages)")}
        if "project_key" not in columns:
            connection.execute("ALTER TABLE messages ADD COLUMN project_key TEXT NOT NULL DEFAULT ''")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS conversation_summaries (
                summary_id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                project_key TEXT NOT NULL,
                text TEXT NOT NULL,
                covered_message_ids TEXT NOT NULL,
                source_digest TEXT NOT NULL,
                model TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                provenance TEXT NOT NULL DEFAULT 'model_generated_unreviewed'
                    CHECK (provenance = 'model_generated_unreviewed'),
                UNIQUE (conversation_id, project_key),
                FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
            )
        """)
        # Database triggers also protect callers using old store methods or
        # another SQLite connection. A text edit/delete invalidates every
        # derived summary for that conversation in the SAME transaction.
        connection.execute("""
            CREATE TRIGGER IF NOT EXISTS robloxai_summary_message_deleted
            AFTER DELETE ON messages BEGIN
                DELETE FROM conversation_summaries WHERE conversation_id = OLD.conversation_id;
            END
        """)
        connection.execute("""
            CREATE TRIGGER IF NOT EXISTS robloxai_summary_message_edited
            AFTER UPDATE ON messages BEGIN
                DELETE FROM conversation_summaries
                WHERE conversation_id IN (OLD.conversation_id, NEW.conversation_id);
            END
        """)

    @staticmethod
    def _messages(connection, conversation_id, scope=ALL_PROJECTS):
        sql = "SELECT message_id, conversation_id, role, content, created_at, project_key FROM messages WHERE conversation_id = ?"
        args = [conversation_id]
        if scope is not ALL_PROJECTS:
            sql += " AND project_key = ?"
            args.append(project_key(scope))
        rows = connection.execute(sql + " ORDER BY message_id", args).fetchall()
        return [MessageRecord(*row) for row in rows]

    def list_messages(self, conversation_id, *, project_name=ALL_PROJECTS):
        with self.store._connect() as connection:
            return self._messages(connection, conversation_id, project_name)

    def bounded_reference_messages(self, conversation_id, *, project_name, limit=32, max_bytes=65536):
        """Read a bounded recent window without loading oversized text values."""
        if type(limit) is not int or not 1 <= limit <= 64 or type(max_bytes) is not int or not 1 <= max_bytes <= 65536:
            raise ValueError("Reference message limits are invalid.")
        with self.store._connect() as connection:
            rows = connection.execute(
                "SELECT message_id,role,CASE WHEN length(CAST(content AS BLOB))<=? THEN content ELSE NULL END FROM messages WHERE conversation_id=? AND project_key=? ORDER BY message_id DESC LIMIT ?",
                (max_bytes, conversation_id, project_key(project_name), limit),
            ).fetchall()
            return list(reversed(rows))

    def append_turn(self, conversation_id, message, response, *, project_name=None,
                    expected_history_digest):
        # If a user deletes/edits context during generation, reject the
        # entire late response instead of storing text derived from it.
        with self.store._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = self._messages(connection, conversation_id, project_name)
            if messages_digest(current) != expected_history_digest:
                raise ConversationStateError("Conversation changed during generation; response was not saved.")
            if not connection.execute("SELECT 1 FROM conversations WHERE conversation_id = ?", (conversation_id,)).fetchone():
                raise KeyError("Conversation not found.")
            connection.executemany(
                "INSERT INTO messages (conversation_id, role, content, project_key) VALUES (?, ?, ?, ?)",
                [(conversation_id, role, text, project_key(project_name))
                 for role, text in (("user", message), ("assistant", response))],
            )

    def delete_message(self, conversation_id, message_id, *, expected_fingerprint=None):
        if type(message_id) is not int or not 1 <= message_id < 2**63:
            raise ValueError("Message ID must be a positive integer.")
        with self.store._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT message_id, conversation_id, role, content, created_at, project_key FROM messages WHERE conversation_id = ? AND message_id = ?",
                (conversation_id, message_id),
            ).fetchone()
            if row is None:
                raise KeyError("Message not found in this conversation.")
            if expected_fingerprint is not None and MessageRecord(*row).fingerprint != expected_fingerprint:
                raise ConversationStateError("Message changed after preview; nothing was deleted.")
            connection.execute("DELETE FROM messages WHERE conversation_id = ? AND message_id = ?",
                               (conversation_id, message_id))

    @staticmethod
    def _summary(connection, conversation_id, scope):
        row = connection.execute(
            "SELECT summary_id, conversation_id, project_key, text, covered_message_ids, source_digest, model, created_at, provenance FROM conversation_summaries WHERE conversation_id = ? AND project_key = ?",
            (conversation_id, project_key(scope)),
        ).fetchone()
        if row is None:
            return None
        try:
            ids = json.loads(row[4])
            if not isinstance(ids, list) or not ids or any(type(i) is not int or i < 1 for i in ids) or ids != sorted(set(ids)):
                raise ValueError()
            return ConversationSummary(*row[:4], tuple(ids), *row[5:])
        except (ValueError, TypeError) as exc:
            raise ConversationStateError("Summary provenance is invalid; regenerate after review.") from exc

    def get_summary(self, conversation_id, *, project_name=None):
        with self.store._connect() as connection:
            summary = self._summary(connection, conversation_id, project_name)
            if summary is None:
                return None
            # Rechecking the prefix on every use also rejects stale manually
            # copied records. A digest is consistency evidence, not a signature.
            prefix = self._messages(connection, conversation_id, project_name)[:len(summary.covered_message_ids)]
            if tuple(m.message_id for m in prefix) != summary.covered_message_ids or messages_digest(prefix) != summary.source_digest:
                return None
            return summary

    def save_summary(self, conversation_id, *, project_name, text, covered_message_ids,
                     source_digest, model, expected_summary_id):
        ids = tuple(covered_message_ids)
        if not ids or any(type(i) is not int or i < 1 for i in ids) or list(ids) != sorted(set(ids)):
            raise ValueError("Summary coverage must be an ordered nonempty message prefix.")
        if not isinstance(text, str) or not text.strip() or len(text) > 6000:
            raise ValueError("Summary must contain at most 6000 characters.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Summary model provenance is required.")
        with self.store._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            previous = self._summary(connection, conversation_id, project_name)
            if (previous.summary_id if previous else None) != expected_summary_id:
                raise ConversationStateError("Summary changed during generation; candidate was not saved.")
            prefix = self._messages(connection, conversation_id, project_name)[:len(ids)]
            if tuple(m.message_id for m in prefix) != ids or messages_digest(prefix) != source_digest:
                raise ConversationStateError("Summary source changed during generation; candidate was not saved.")
            connection.execute("DELETE FROM conversation_summaries WHERE conversation_id = ? AND project_key = ?",
                               (conversation_id, project_key(project_name)))
            connection.execute(
                "INSERT INTO conversation_summaries (conversation_id, project_key, text, covered_message_ids, source_digest, model) VALUES (?, ?, ?, ?, ?, ?)",
                (conversation_id, project_key(project_name), text, json.dumps(ids), source_digest, model),
            )
            return self._summary(connection, conversation_id, project_name)

    def clear_summary(self, conversation_id, *, project_name=None):
        with self.store._connect() as connection:
            cursor = connection.execute("DELETE FROM conversation_summaries WHERE conversation_id = ? AND project_key = ?",
                                        (conversation_id, project_key(project_name)))
            return cursor.rowcount > 0
