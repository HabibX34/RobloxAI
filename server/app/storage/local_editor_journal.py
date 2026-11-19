# ============================================================================
# ROBLOXAI | DURABLE TRUSTED LOCAL EDITOR INTENTS
# File: server/app/storage/local_editor_journal.py
# Purpose: Source-free one-shot intent/outcome records, never replay grants.
# Security: Off-Git private storage; unresolved attempts block target reuse.
# ============================================================================
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import stat
from threading import RLock

from app.tools.local_editor_contract import EditorError, canonical, identifier

TERMINAL = frozenset({"verified", "not_delivered", "conflict"})
TRANSITIONS = {
    "prepared": {"delivered", "not_delivered", "unknown"},
    "delivered": {"peer_reported", "unknown"},
    "peer_reported": {"verified", "conflict", "unknown"},
    "unknown": set(), "verified": set(), "not_delivered": set(), "conflict": set(),
}


class LocalEditorJournal:
    """Private metadata only; BackupVault separately owns original source.

    Each operation closes SQLite handles. FULL synchronous transactions
    precede delivery. Restart never turns an unresolved row into authority.
    The target's kernel lock must also be held by the owning dispatcher.
    """
    def __init__(self, directory):
        self.root = Path(directory).absolute()
        self._lock = RLock()
        if not self.root.is_dir():
            raise EditorError("private_journal_directory_must_exist")
        for part in (self.root, *self.root.parents):
            info = part.lstat()
            if part.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400 or (part / ".git").exists():
                raise EditorError("private_off_git_journal_required")
        self.path = self.root / "trusted_local_editor.sqlite3"
        if not self.path.exists():
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        info = self.path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or self.path.is_symlink() or info.st_size > 16 * 1024 * 1024:
            raise EditorError("journal_file_refused")
        self._identity = (info.st_dev, info.st_ino)
        with self._connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0 and not db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                db.execute("""CREATE TABLE edits (
                    transaction_id TEXT PRIMARY KEY, preview_id TEXT NOT NULL UNIQUE,
                    project TEXT NOT NULL, target TEXT NOT NULL, expected_sha256 TEXT NOT NULL,
                    proposed_sha256 TEXT NOT NULL, backup_id TEXT NOT NULL,
                    plan_fingerprint TEXT NOT NULL, action_fingerprint TEXT NOT NULL,
                    policy_fingerprint TEXT NOT NULL, context_sha256 TEXT NOT NULL,
                    state TEXT NOT NULL, code TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))""")
                db.execute("PRAGMA user_version=1")
            elif version != 1:
                raise EditorError("journal_schema_refused")
            columns = [row[1] for row in db.execute("PRAGMA table_info(edits)")]
            if columns != ["transaction_id", "preview_id", "project", "target", "expected_sha256",
                           "proposed_sha256", "backup_id", "plan_fingerprint", "action_fingerprint",
                           "policy_fingerprint", "context_sha256", "state", "code", "created_at", "updated_at"]:
                raise EditorError("journal_schema_refused")
            if db.execute("SELECT COUNT(*) FROM edits").fetchone()[0] > 1000:
                raise EditorError("journal_record_limit")

    @contextmanager
    def _connect(self):
        with self._lock:
            info = self.path.lstat()
            if (info.st_dev, info.st_ino) != self._identity or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode):
                raise EditorError("journal_identity_changed")
            db = sqlite3.connect(self.path, timeout=0)
            db.row_factory = sqlite3.Row
            try:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("PRAGMA journal_mode=DELETE")
                with db:
                    yield db
            finally:
                db.close()

    def rows(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM edits ORDER BY created_at,transaction_id")]

    def unresolved(self, project=None, target=None):
        # A bounded journal lets audit avoid unbounded source/row loading.
        return [r for r in self.rows() if r["state"] not in TERMINAL
                and (project is None or r["project"] == project)
                and (target is None or r["target"] == canonical(list(target)))]

    def begin(self, transaction_id, preview, backup_id, policy_fingerprint, context_sha256):
        identifier(transaction_id)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM edits").fetchone()[0] >= 1000:
                raise EditorError("journal_record_limit")
            target = canonical(list(preview.target))
            if db.execute("SELECT 1 FROM edits WHERE project=? AND target=? AND state NOT IN ('verified','not_delivered','conflict')",
                          (preview.project_name, target)).fetchone():
                raise EditorError("target_quarantined")
            db.execute("""INSERT INTO edits(transaction_id,preview_id,project,target,expected_sha256,
                proposed_sha256,backup_id,plan_fingerprint,action_fingerprint,policy_fingerprint,
                context_sha256,state) VALUES (?,?,?,?,?,?,?,?,?,?,?,'prepared')""",
                (transaction_id, preview.preview_id, preview.project_name, target, preview.expected_sha256,
                 preview.proposed_sha256, backup_id, preview.plan_fingerprint, preview.action_fingerprint,
                 policy_fingerprint, context_sha256))

    def transition(self, transaction_id, previous, state, code=""):
        identifier(transaction_id)
        if previous not in TRANSITIONS or state not in TRANSITIONS[previous]:
            raise EditorError("journal_transition_refused")
        if type(code) is not str or len(code) > 64 or any(c not in "abcdefghijklmnopqrstuvwxyz_" for c in code):
            raise EditorError("stable_error_code_required")
        with self._connect() as db:
            changed = db.execute("UPDATE edits SET state=?,code=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE transaction_id=? AND state=?",
                                 (state, code, transaction_id, previous)).rowcount
            if changed != 1:
                raise EditorError("journal_transition_conflict")
