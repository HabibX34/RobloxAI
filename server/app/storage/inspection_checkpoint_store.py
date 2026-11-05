# ============================================================================
# ROBLOXAI | INSPECTION CHECKPOINT STORE
# File: server/app/storage/inspection_checkpoint_store.py
# Purpose: Persist source-free inspection history at completed step boundaries.
# ============================================================================

from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import TYPE_CHECKING
from uuid import uuid4

if TYPE_CHECKING:
    from app.services.action_service import ActionBatch
    from app.services.autonomy_policy import PolicyDecision
    from app.services.read_only_executor import InspectionRunResult, ReadStepCompletion


_APPLICATION_ID = 0x52414943  # RAIC, dedicated to the inspection checkpoint database.
_SCHEMA_VERSION = 3


@dataclass(frozen=True)
class ModelBudgetCheckpoint:
    """Cumulative reserved output budget, distinct from measured token usage."""

    calls: int
    output_tokens_reserved: int
    output_token_limit: int


class InspectionCheckpointError(RuntimeError):
    """Checkpoint storage is unavailable, incompatible, or out of sequence."""


class InspectionCheckpointStore:
    """Store historical evidence references independently of chat and authority."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path).expanduser().absolute()

    @contextmanager
    def _transaction(
        self, *, write: bool, schema_version: int | None = None, minimum_schema: int = 2,
    ):
        # Use a fresh connection for each operation. BEGIN IMMEDIATE serializes
        # schema initialization and updates across multiple local processes.
        mode = "ro" if not write else "rw" if schema_version is not None else "rwc"
        uri = self._path.as_uri() + f"?mode={mode}"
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
                        version = 1
                    elif application_id != _APPLICATION_ID or version not in (1, 2, _SCHEMA_VERSION):
                        raise InspectionCheckpointError("Unsupported inspection checkpoint database.")
                    if write:
                        target = max(version, minimum_schema) if schema_version is None else schema_version
                        if version == 1 and target >= 2:
                            self._upgrade(db)
                            version = 2
                        if version == 2 and target == 3:
                            self._upgrade_jobs(db)
                        if version == 3 and target < 3:
                            self._downgrade_jobs(db)
                            version = 2
                        if version == 2 and target == 1:
                            self._downgrade(db)
                    yield db
        except (sqlite3.Error, json.JSONDecodeError) as exc:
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
        db.execute("PRAGMA user_version = 1")

    @staticmethod
    def _upgrade(db: sqlite3.Connection) -> None:
        # Keep original run and step rows intact. The side tables are optional
        # for old records, so opening v1 history never fabricates provenance.
        db.execute("""
            CREATE TABLE inspection_job_state (
                run_id TEXT PRIMARY KEY REFERENCES inspection_runs(run_id),
                open_questions_json TEXT NOT NULL,
                model_calls INTEGER CHECK (model_calls >= 0),
                model_output_tokens_reserved INTEGER CHECK (model_output_tokens_reserved >= 0),
                model_output_token_limit INTEGER CHECK (
                    model_output_token_limit > 0
                    AND model_output_tokens_reserved <= model_output_token_limit
                )
            )
        """)
        db.execute("""
            CREATE TABLE inspection_read_decisions (
                run_id TEXT NOT NULL REFERENCES inspection_runs(run_id),
                step_id TEXT NOT NULL,
                batch_id TEXT NOT NULL,
                action_id TEXT NOT NULL,
                action_fingerprint TEXT NOT NULL,
                policy_fingerprint TEXT NOT NULL,
                operation TEXT NOT NULL,
                outcome TEXT NOT NULL,
                risk TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY (run_id, batch_id, action_id)
            )
        """)
        db.execute("PRAGMA user_version = 2")

    @staticmethod
    def _downgrade(db: sqlite3.Connection) -> None:
        # Downgrading a used v2 database would discard evidence. Refuse it
        # rather than silently losing reservations or decision provenance.
        if (db.execute("SELECT 1 FROM inspection_job_state LIMIT 1").fetchone()
                or db.execute("SELECT 1 FROM inspection_read_decisions LIMIT 1").fetchone()):
            raise InspectionCheckpointError("Cannot downgrade a database with version 2 evidence.")
        db.execute("DROP TABLE inspection_read_decisions")
        db.execute("DROP TABLE inspection_job_state")
        db.execute("PRAGMA user_version = 1")

    @staticmethod
    def _upgrade_jobs(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE inspection_jobs (
                job_id TEXT PRIMARY KEY,
                intent_fingerprint TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE inspection_job_attempts (
                attempt_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL REFERENCES inspection_jobs(job_id),
                ordinal INTEGER NOT NULL CHECK (ordinal BETWEEN 1 AND 3),
                status TEXT NOT NULL CHECK (status IN (
                    'active', 'interrupted', 'completed', 'blocked', 'failed',
                    'cancelled', 'budget_exhausted'
                )),
                started_at TEXT NOT NULL,
                finished_at TEXT,
                reason TEXT,
                run_id TEXT UNIQUE REFERENCES inspection_runs(run_id),
                UNIQUE (job_id, ordinal)
            )
        """)
        db.execute("""
            CREATE UNIQUE INDEX inspection_job_one_active
            ON inspection_job_attempts (job_id) WHERE status = 'active'
        """)
        db.execute("PRAGMA user_version = 3")

    @staticmethod
    def _downgrade_jobs(db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM inspection_jobs LIMIT 1").fetchone():
            raise InspectionCheckpointError("Cannot downgrade a database with durable inspection jobs.")
        db.execute("DROP TABLE inspection_job_attempts")
        db.execute("DROP TABLE inspection_jobs")
        db.execute("PRAGMA user_version = 2")

    def open_job_attempt(self, job_id: str, intent_fingerprint: str, *, restart: bool) -> str:
        """Claim an attempt while the caller holds the job's kernel lock."""
        now = datetime.now(timezone.utc).isoformat()
        attempt_id = str(uuid4())
        with self._transaction(write=True, minimum_schema=3) as db:
            ordinal = 1
            if restart:
                job = db.execute("SELECT * FROM inspection_jobs WHERE job_id = ?", (job_id,)).fetchone()
                if job is None:
                    raise InspectionCheckpointError("Unknown inspection job.")
                if job["intent_fingerprint"] != intent_fingerprint:
                    raise InspectionCheckpointError("Restart intent or configuration differs from the original job.")
                last = db.execute("""
                    SELECT a.attempt_id, a.ordinal, a.status, r.status AS run_status
                    FROM inspection_job_attempts a LEFT JOIN inspection_runs r ON r.run_id = a.run_id
                    WHERE a.job_id = ? ORDER BY a.ordinal DESC LIMIT 1
                """, (job_id,)).fetchone()
                if last is None or last["status"] not in {"active", "interrupted"}:
                    raise InspectionCheckpointError("Only an interrupted inspection job can be restarted.")
                if last["run_status"] not in {None, "unfinished"}:
                    raise InspectionCheckpointError("The linked inspection already has a terminal outcome.")
                ordinal = last["ordinal"] + 1
                if ordinal > 3:
                    raise InspectionCheckpointError("Inspection job attempt limit reached.")
                # The kernel lock proves that the previous cooperating process
                # no longer owns the job. Preserve its linked run as evidence.
                db.execute("""
                    UPDATE inspection_job_attempts SET status = 'interrupted', finished_at = ?
                    WHERE attempt_id = ? AND status = 'active'
                """, (now, last["attempt_id"]))
            else:
                db.execute("INSERT INTO inspection_jobs VALUES (?, ?, ?)", (job_id, intent_fingerprint, now))
            db.execute("""
                INSERT INTO inspection_job_attempts
                    (attempt_id, job_id, ordinal, status, started_at)
                VALUES (?, ?, ?, 'active', ?)
            """, (attempt_id, job_id, ordinal, now))
        return attempt_id

    def finish_job_attempt(self, attempt_id: str, status: str, *, reason: str | None = None) -> None:
        with self._transaction(write=True, minimum_schema=3) as db:
            updated = db.execute("""
                UPDATE inspection_job_attempts SET status = ?, finished_at = ?, reason = ?
                WHERE attempt_id = ? AND status = 'active' AND ? != 'active'
                  AND (? != 'completed' OR EXISTS (
                      SELECT 1 FROM inspection_runs r
                      WHERE r.run_id = inspection_job_attempts.run_id AND r.status = 'completed'
                  ))
            """, (status, datetime.now(timezone.utc).isoformat(), reason, attempt_id, status, status))
            if updated.rowcount != 1:
                raise InspectionCheckpointError("Job attempt is inactive or lacks completion evidence.")

    def get_job(self, job_id: str) -> dict[str, object] | None:
        with self._transaction(write=False) as db:
            if db.execute("PRAGMA user_version").fetchone()[0] < 3:
                return None
            job = db.execute("SELECT * FROM inspection_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if job is None:
                return None
            attempts = db.execute("""
                SELECT a.attempt_id, a.ordinal, a.status, a.started_at, a.finished_at,
                       a.reason, a.run_id, r.status AS run_status
                FROM inspection_job_attempts a LEFT JOIN inspection_runs r ON r.run_id = a.run_id
                WHERE a.job_id = ? ORDER BY a.ordinal
            """, (job_id,))
            return {**dict(job), "attempts": [dict(row) for row in attempts]}

    @staticmethod
    def _assert_active_run_owner(db: sqlite3.Connection, run_id: str) -> None:
        if db.execute("PRAGMA user_version").fetchone()[0] >= 3:
            attempt = db.execute("""
                SELECT status FROM inspection_job_attempts WHERE run_id = ?
            """, (run_id,)).fetchone()
            if attempt is not None and attempt["status"] != "active":
                raise InspectionCheckpointError("The checkpoint belongs to an inactive job attempt.")

    def migrate(self, version: int) -> None:
        """Move an existing checkpoint file to a supported schema transactionally."""
        if type(version) is not int or version not in (1, 2, _SCHEMA_VERSION):
            raise InspectionCheckpointError("Unsupported checkpoint schema target.")
        with self._transaction(write=True, schema_version=version):
            pass

    def begin(
        self, proposal_id: str, plan_fingerprint: str, *,
        open_questions: tuple[str, ...] = (),
        model_budget: ModelBudgetCheckpoint | None = None,
        job_attempt_id: str | None = None,
    ) -> str:
        # Questions are bounded plan text. They are historical prompts for the
        # operator and are never interpreted as approval or executable input.
        if (type(open_questions) is not tuple or len(open_questions) > 12
                or any(type(q) is not str or not 1 <= len(q) <= 500 for q in open_questions)):
            raise InspectionCheckpointError("Open questions exceed checkpoint limits.")
        run_id = str(uuid4())
        with self._transaction(write=True, minimum_schema=3 if job_attempt_id else 2) as db:
            db.execute("""
                INSERT INTO inspection_runs (run_id, proposal_id, plan_fingerprint, started_at, status)
                VALUES (?, ?, ?, ?, 'unfinished')
            """, (run_id, proposal_id, plan_fingerprint, datetime.now(timezone.utc).isoformat()))
            if job_attempt_id is not None:
                linked = db.execute("""
                    UPDATE inspection_job_attempts SET run_id = ?
                    WHERE attempt_id = ? AND status = 'active' AND run_id IS NULL
                """, (run_id, job_attempt_id))
                if linked.rowcount != 1:
                    raise InspectionCheckpointError("A run requires an active, unlinked job attempt.")
            if open_questions or model_budget is not None:
                db.execute("""
                    INSERT INTO inspection_job_state
                        (run_id, open_questions_json, model_calls,
                         model_output_tokens_reserved, model_output_token_limit)
                    VALUES (?, ?, ?, ?, ?)
                """, (run_id, json.dumps(open_questions),
                      model_budget.calls if model_budget else None,
                      model_budget.output_tokens_reserved if model_budget else None,
                      model_budget.output_token_limit if model_budget else None))
        return run_id

    def reserve_model_output(self, run_id: str, budget: ModelBudgetCheckpoint) -> None:
        """Commit each additional reservation before the next provider request."""
        with self._transaction(write=True) as db:
            self._assert_active_run_owner(db, run_id)
            updated = db.execute("""
                UPDATE inspection_job_state SET model_calls = ?, model_output_tokens_reserved = ?
                WHERE run_id = ? AND model_calls + 1 = ?
                  AND model_output_tokens_reserved < ? AND model_output_token_limit = ?
                  AND EXISTS (
                    SELECT 1 FROM inspection_runs WHERE run_id = ? AND status = 'unfinished'
                  )
            """, (budget.calls, budget.output_tokens_reserved, run_id, budget.calls,
                  budget.output_tokens_reserved, budget.output_token_limit, run_id))
            if updated.rowcount != 1:
                raise InspectionCheckpointError("Model reservation does not match the unfinished run.")

    def record_read_decision(
        self, run_id: str, batch: ActionBatch, action_id: str,
        decision: PolicyDecision, recorded_at: datetime,
    ) -> None:
        """Keep policy provenance separate from proof that a read completed."""
        with self._transaction(write=True) as db:
            self._assert_active_run_owner(db, run_id)
            inserted = db.execute("""
                INSERT INTO inspection_read_decisions
                    (run_id, step_id, batch_id, action_id, action_fingerprint, policy_fingerprint,
                     operation, outcome, risk, recorded_at)
                SELECT run_id, ?, ?, ?, ?, ?, ?, ?, ?, ? FROM inspection_runs
                WHERE run_id = ? AND proposal_id = ? AND plan_fingerprint = ? AND status = 'unfinished'
            """, (batch.step_id, batch.batch_id, action_id, batch.action_fingerprint,
                  decision.policy_fingerprint, decision.operation, decision.outcome, decision.risk,
                  recorded_at.isoformat(), run_id, batch.proposal_id, batch.plan_fingerprint))
            if inserted.rowcount != 1:
                raise InspectionCheckpointError("Policy decision does not match an unfinished run.")

    def save_step(self, run_id: str, step: ReadStepCompletion) -> None:
        # Bind the evidence to the original run and its exact plan. Commit each
        # step before the executor proceeds to the next Studio action.
        with self._transaction(write=True) as db:
            self._assert_active_run_owner(db, run_id)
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
            self._assert_active_run_owner(db, run_id)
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
            result = {**dict(row), "historical_steps": [dict(step) for step in steps]}
            result["job_state"] = None
            result["read_decisions"] = []
            if db.execute("PRAGMA user_version").fetchone()[0] >= 2:
                state = db.execute("""
                    SELECT open_questions_json, model_calls, model_output_tokens_reserved, model_output_token_limit
                    FROM inspection_job_state WHERE run_id = ?
                """, (run_id,)).fetchone()
                if state is not None:
                    job_state = dict(state)
                    job_state["open_questions"] = json.loads(job_state.pop("open_questions_json"))
                    result["job_state"] = job_state
                decisions = db.execute("""
                    SELECT step_id, batch_id, action_id, action_fingerprint, policy_fingerprint,
                           operation, outcome, risk, recorded_at
                    FROM inspection_read_decisions WHERE run_id = ? ORDER BY rowid
                """, (run_id,))
                result["read_decisions"] = [dict(decision) for decision in decisions]
            return result

    def recent(self) -> list[dict[str, object]]:
        """Find recent run IDs after the demo or host process exits."""
        with self._transaction(write=False) as db:
            rows = db.execute("""
                SELECT run_id, status, started_at, finished_at
                FROM inspection_runs ORDER BY rowid DESC LIMIT 20
            """)
            return [dict(row) for row in rows]
