# ============================================================================
# ROBLOXAI | INSPECTION CHECKPOINT STORE
# File: server/app/storage/inspection_checkpoint_store.py
# Purpose: Persist source-free inspection history at completed step boundaries.
# ============================================================================

from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import TYPE_CHECKING
from uuid import uuid4

if TYPE_CHECKING:
    from app.services.read_only_executor import InspectionRunResult, ReadStepCompletion


_APPLICATION_ID = 0x52414943  # RAIC, dedicated to the inspection checkpoint database.
_SCHEMA_VERSION = 1


class InspectionCheckpointError(RuntimeError):
    """Checkpoint storage is unavailable, incompatible, or out of sequence."""


class InspectionCheckpointStore:
    """Store historical evidence references independently of chat and authority."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path).expanduser().absolute()

    @contextmanager
    def _transaction(self, *, write: bool):
        # Use a fresh connection for each operation. BEGIN IMMEDIATE serializes
        # schema initialization and updates across multiple local processes.
        uri = self._path.as_uri() + ("?mode=rwc" if write else "?mode=ro")
        try:
            with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys = ON")
                if write:
                    db.execute("PRAGMA synchronous = FULL")
                with db:
                    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                    application_id = db.execute("PRAGMA application_id").fetchone()[0]
                    version = db.execute("PRAGMA user_version").fetchone()[0]
                    if write and (application_id, version) == (0, 0):
                        if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                            raise InspectionCheckpointError("Choose a dedicated inspection checkpoint database.")
                        self._initialize(db)
                    elif (application_id, version) != (_APPLICATION_ID, _SCHEMA_VERSION):
                        raise InspectionCheckpointError("Unsupported inspection checkpoint database.")
                    yield db
        except sqlite3.Error as exc:
            raise InspectionCheckpointError("Inspection checkpoint database is unavailable.") from exc

    @staticmethod
    def _initialize(db: sqlite3.Connection) -> None:
        # Individual DDL statements participate in the caller's transaction.
        db.execute("""
            CREATE TABLE inspection_runs (
                run_id TEXT PRIMARY KEY,
                proposal_id TEXT NOT NULL,
                plan_fingerprint TEXT NOT NULL,
                started_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN (
                    'unfinished', 'completed', 'blocked', 'failed', 'cancelled', 'budget_exhausted'
                )),
                finished_at TEXT,
                reason TEXT,
                stopped_at TEXT,
                read_failure TEXT,
                actions_reserved INTEGER,
                elapsed_seconds REAL
            )
        """)
        db.execute("""
            CREATE TABLE inspection_steps (
                run_id TEXT NOT NULL REFERENCES inspection_runs(run_id),
                step_id TEXT NOT NULL,
                manifest_fingerprint TEXT NOT NULL,
                action_count INTEGER NOT NULL CHECK (action_count > 0),
                recorded_at TEXT NOT NULL,
                PRIMARY KEY (run_id, step_id)
            )
        """)
        db.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
        db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    def begin(self, proposal_id: str, plan_fingerprint: str) -> str:
        run_id = str(uuid4())
        with self._transaction(write=True) as db:
            db.execute("""
                INSERT INTO inspection_runs (run_id, proposal_id, plan_fingerprint, started_at, status)
                VALUES (?, ?, ?, ?, 'unfinished')
            """, (run_id, proposal_id, plan_fingerprint, datetime.now(timezone.utc).isoformat()))
        return run_id

    def save_step(self, run_id: str, step: ReadStepCompletion) -> None:
        # Bind the evidence to the original run and its exact plan. Commit each
        # step before the executor proceeds to the next Studio action.
        with self._transaction(write=True) as db:
            inserted = db.execute("""
                INSERT INTO inspection_steps
                    (run_id, step_id, manifest_fingerprint, action_count, recorded_at)
                SELECT run_id, ?, ?, ?, ? FROM inspection_runs
                WHERE run_id = ? AND proposal_id = ? AND plan_fingerprint = ? AND status = 'unfinished'
            """, (step.step_id, step.manifest_fingerprint, step.action_count,
                  step.recorded_at.isoformat(), run_id, step.proposal_id, step.plan_fingerprint))
            if inserted.rowcount != 1:
                raise InspectionCheckpointError("Step evidence does not match an unfinished run.")

    def finish(self, run_id: str, result: InspectionRunResult) -> None:
        with self._transaction(write=True) as db:
            updated = db.execute("""
                UPDATE inspection_runs SET status = ?, finished_at = ?, reason = ?, stopped_at = ?,
                    read_failure = ?, actions_reserved = ?, elapsed_seconds = ?
                WHERE run_id = ? AND proposal_id = ? AND status = 'unfinished'
            """, (result.status, datetime.now(timezone.utc).isoformat(), result.reason, result.stopped_at,
                  result.read_failure, result.budget.actions_reserved, result.budget.elapsed_seconds,
                  run_id, result.proposal_id))
            if updated.rowcount != 1:
                raise InspectionCheckpointError("Run is already finalized or unavailable.")

    def get(self, run_id: str) -> dict[str, object] | None:
        """Return historical metadata with a consistent read-only SQLite snapshot."""
        with self._transaction(write=False) as db:
            row = db.execute("SELECT * FROM inspection_runs WHERE run_id = ?", (run_id,)).fetchone()
            if row is None:
                return None
            steps = db.execute("""
                SELECT step_id, manifest_fingerprint, action_count, recorded_at
                FROM inspection_steps WHERE run_id = ? ORDER BY rowid
            """, (run_id,))
            return {**dict(row), "historical_steps": [dict(step) for step in steps]}

    def recent(self) -> list[dict[str, object]]:
        """Find recent run IDs after the demo or host process exits."""
        with self._transaction(write=False) as db:
            rows = db.execute("""
                SELECT run_id, status, started_at, finished_at
                FROM inspection_runs ORDER BY rowid DESC LIMIT 20
            """)
            return [dict(row) for row in rows]
