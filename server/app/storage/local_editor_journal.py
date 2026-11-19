# ============================================================================
# ROBLOXAI | DURABLE TRUSTED LOCAL EDITOR INTENTS
# File: server/app/storage/local_editor_journal.py
# Purpose: Source-free one-shot intent/outcome records, never replay grants.
# Security: Off-Git private storage; unresolved attempts block target reuse.
# ============================================================================
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import stat
from threading import RLock

from app.tools.local_editor_contract import EditorError, canonical, digest, identifier

TERMINAL = frozenset({"verified", "not_delivered", "conflict"})
TRANSITIONS = {
    "prepared": {"delivered", "not_delivered", "unknown"},
    "delivered": {"peer_reported", "unknown"},
    "peer_reported": {"verified", "conflict", "unknown"},
    "unknown": set(), "verified": set(), "not_delivered": set(), "conflict": set(),
}
INTENT_FIELDS = ("transaction_id", "preview_id", "project", "target", "expected_sha256",
    "proposed_sha256", "backup_id", "plan_fingerprint", "action_fingerprint",
    "policy_fingerprint", "context_sha256", "created_at")
RESOLUTION_FIELDS = ("transaction_id", "intent_sha256", "prior_state", "observed_sha256",
    "classification", "context_sha256", "instance_nonce", "read_request_id",
    "receipt_observed_at", "policy_fingerprint", "operator_reviewed_at", "confirmation_sha256")


def intent_digest(row):
    """Fingerprint immutable intent metadata; retain the original outcome."""
    return sha256(canonical({key: row[key] for key in INTENT_FIELDS}).encode("ascii")).hexdigest()


def observed_classification(row, observed):
    digest(observed)
    return ("baseline_observed" if observed == row["expected_sha256"] else
            "proposal_observed" if observed == row["proposed_sha256"] else "diverged_observed")


def reconciliation_phrase(transaction_id, observed, classification):
    return f"RECONCILE {identifier(transaction_id)} {digest(observed)} {classification}"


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
            # Schema creation/upgrade is one transaction. Existing edit rows,
            # unknown outcomes and private backup references are preserved.
            db.execute("BEGIN IMMEDIATE")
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
                version = 1
            if version == 1:
                db.execute("""CREATE TABLE reconciliations (
                    transaction_id TEXT PRIMARY KEY REFERENCES edits(transaction_id),
                    intent_sha256 TEXT NOT NULL, prior_state TEXT NOT NULL,
                    observed_sha256 TEXT NOT NULL, classification TEXT NOT NULL,
                    context_sha256 TEXT NOT NULL, instance_nonce TEXT NOT NULL,
                    read_request_id TEXT NOT NULL, receipt_observed_at TEXT NOT NULL,
                    policy_fingerprint TEXT NOT NULL, operator_reviewed_at TEXT NOT NULL,
                    confirmation_sha256 TEXT NOT NULL)""")
                db.execute("PRAGMA user_version=2")
            elif version != 2:
                raise EditorError("journal_schema_refused")
            columns = [row[1] for row in db.execute("PRAGMA table_info(edits)")]
            if columns != ["transaction_id", "preview_id", "project", "target", "expected_sha256",
                           "proposed_sha256", "backup_id", "plan_fingerprint", "action_fingerprint",
                           "policy_fingerprint", "context_sha256", "state", "code", "created_at", "updated_at"]:
                raise EditorError("journal_schema_refused")
            if db.execute("SELECT COUNT(*) FROM edits").fetchone()[0] > 1000:
                raise EditorError("journal_record_limit")
            if ([r[1] for r in db.execute("PRAGMA table_info(reconciliations)")] != list(RESOLUTION_FIELDS)
                    or {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} != {"edits", "reconciliations"}):
                raise EditorError("journal_schema_refused")
            self._validated_resolutions(db)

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
        resolved = {r["transaction_id"] for r in self.resolutions()}
        return [r for r in self.rows() if r["state"] not in TERMINAL
                and r["transaction_id"] not in resolved
                and (project is None or r["project"] == project)
                and (target is None or r["target"] == canonical(list(target)))]

    @staticmethod
    def _validated_resolutions(db):
        rows = [dict(r) for r in db.execute("SELECT * FROM reconciliations ORDER BY operator_reviewed_at,transaction_id LIMIT 1001")]
        if len(rows) > 1000:
            raise EditorError("journal_record_limit")
        for result in rows:
            original = db.execute("SELECT * FROM edits WHERE transaction_id=?", (identifier(result["transaction_id"]),)).fetchone()
            if original is None:
                raise EditorError("reconciliation_intent_missing")
            original = dict(original)
            for key in ("intent_sha256", "observed_sha256", "context_sha256", "policy_fingerprint", "confirmation_sha256"):
                digest(result[key])
            identifier(result["instance_nonce"])
            identifier(result["read_request_id"])
            phrase = reconciliation_phrase(result["transaction_id"], result["observed_sha256"], result["classification"])
            if (original["state"] in TERMINAL or original["state"] not in TRANSITIONS
                    or result["prior_state"] != original["state"]
                    or result["intent_sha256"] != intent_digest(original)
                    or result["classification"] != observed_classification(original, result["observed_sha256"])
                    or result["confirmation_sha256"] != sha256(phrase.encode("ascii")).hexdigest()):
                raise EditorError("reconciliation_record_changed")
        return rows

    def resolutions(self):
        """Read explicit operator observations; never reinterpret as execution."""
        with self._connect() as db:
            return self._validated_resolutions(db)

    def acknowledge_resolution(self, record):
        """Append under ownership after the reconciler's second fresh read.

        The original row stays unknown/interrupted. This acknowledgement
        releases quarantine; it never verifies the old command's execution
        or authorizes another edit. No update/delete/replay API is provided.
        """
        if type(record) is not dict or set(record) != set(RESOLUTION_FIELDS):
            raise EditorError("exact_reconciliation_record_required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM reconciliations WHERE transaction_id=?", (record["transaction_id"],)).fetchone():
                raise EditorError("intent_already_reconciled")
            db.execute("INSERT INTO reconciliations("+",".join(RESOLUTION_FIELDS)+") VALUES ("+
                       ",".join("?" for _ in RESOLUTION_FIELDS)+")", tuple(record[k] for k in RESOLUTION_FIELDS))
            # Validate before commit, so a malformed/orphaned/tampered
            # acknowledgement rolls back without releasing quarantine.
            self._validated_resolutions(db)

    def downgrade_empty_reconciliation_schema(self):
        """Explicit offline lossless downgrade; used history refuses loss."""
        from app.services.write_target_lock import StudioTargetLock
        with StudioTargetLock(self.root / "locks", project="RobloxAI_LocalEditorHost",
                              target=("ServerStorage", "RobloxAI_HostOwnership")):
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT COUNT(*) FROM reconciliations").fetchone()[0]:
                    raise EditorError("used_reconciliation_history_blocks_downgrade")
                db.execute("DROP TABLE reconciliations")
                db.execute("PRAGMA user_version=1")

    def begin(self, transaction_id, preview, backup_id, policy_fingerprint, context_sha256):
        identifier(transaction_id)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._validated_resolutions(db)
            if db.execute("SELECT COUNT(*) FROM edits").fetchone()[0] >= 1000:
                raise EditorError("journal_record_limit")
            target = canonical(list(preview.target))
            if db.execute("SELECT 1 FROM edits WHERE project=? AND target=? AND state NOT IN ('verified','not_delivered','conflict') AND transaction_id NOT IN (SELECT transaction_id FROM reconciliations)",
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
            if db.execute("SELECT 1 FROM reconciliations WHERE transaction_id=?", (transaction_id,)).fetchone():
                raise EditorError("reconciled_intent_is_immutable")
            changed = db.execute("UPDATE edits SET state=?,code=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE transaction_id=? AND state=?",
                                 (state, code, transaction_id, previous)).rowcount
            if changed != 1:
                raise EditorError("journal_transition_conflict")
