# ============================================================================
# ROBLOXAI | INSPECTION CHECKPOINT STORE
# File: server/app/storage/inspection_checkpoint_store.py
# Purpose: Persist source-free inspection history at completed step boundaries.
# ============================================================================

from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from app.storage.inspection_runtime_store import InspectionRuntimeStoreMixin
from app.storage.inspection_schedule_store import InspectionScheduleStoreMixin
from app.storage.inspection_operation_review_store import InspectionOperationReviewStoreMixin

if TYPE_CHECKING:
    from app.services.action_service import ActionBatch
    from app.services.autonomy_policy import PolicyDecision
    from app.services.read_only_executor import InspectionRunResult, ReadStepCompletion


_APPLICATION_ID = 0x52414943  # RAIC, dedicated to the inspection checkpoint database.
_SCHEMA_VERSION = 13
_MAX_RESUME_PLAN_CHARS = 262144


@dataclass(frozen=True)
class ModelBudgetCheckpoint:
    """Cumulative reserved output budget, distinct from measured token usage."""

    calls: int
    output_tokens_reserved: int
    output_token_limit: int


@dataclass(frozen=True)
class QuestionReviewSource:
    """Operator clarification data, never an execution approval."""

    run_id: str
    plan_sha256: str
    questions: tuple[str, ...]
    answers: tuple[str, ...]
    model_budget: ModelBudgetCheckpoint
    prior_clarifications: tuple[tuple[str, str], ...] = ()
    plan_json: str | None = None
    module_choice: tuple[str, ...] | None = None


@dataclass(frozen=True)
class SavedReadCheckpoint:
    action_json: str
    evidence_sha256: str


# Retain the v0.6 import name for existing callers and checkpoint tests.
SavedS2Read = SavedReadCheckpoint


@dataclass(frozen=True)
class DiscoveryCheckpoint:
    run_id: str
    hierarchy_sha256: str
    model_plan_json: str | None = None
    model_budget: ModelBudgetCheckpoint | None = None
    s2: SavedReadCheckpoint | None = None
    later_reads: tuple[tuple[str, SavedReadCheckpoint], ...] = ()
    module_choice: tuple[str, ...] | None = None

    def read_checkpoints(self) -> dict[str, SavedReadCheckpoint]:
        return {**({"S2": self.s2} if self.s2 is not None else {}), **dict(self.later_reads)}


class InspectionCheckpointError(RuntimeError):
    """Checkpoint storage is unavailable, incompatible, or out of sequence."""


class InspectionJobStopped(InspectionCheckpointError):
    """A committed operator stop fences additional checkpoint work."""


class InspectionCheckpointStore(InspectionRuntimeStoreMixin, InspectionScheduleStoreMixin, InspectionOperationReviewStoreMixin):
    """Store historical evidence references independently of chat and authority."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path).expanduser().absolute()

    @contextmanager
    def _transaction(
        self, *, write: bool, schema_version: int | None = None, minimum_schema: int = 2,
        existing_only: bool = False,
    ):
        # Use a fresh connection for each operation. BEGIN IMMEDIATE serializes
        # schema initialization and updates across multiple local processes.
        mode = "ro" if not write else "rw" if schema_version is not None or existing_only else "rwc"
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
                    elif application_id != _APPLICATION_ID or not 1 <= version <= _SCHEMA_VERSION:
                        raise InspectionCheckpointError("Unsupported inspection checkpoint database.")
                    if write:
                        target = max(version, minimum_schema) if schema_version is None else schema_version
                        if version == 1 and target >= 2:
                            self._upgrade(db)
                            version = 2
                        if version == 2 and target >= 3:
                            self._upgrade_jobs(db)
                            version = 3
                        if version == 3 and target >= 4:
                            self._upgrade_discovery(db)
                            version = 4
                        if version == 4 and target >= 5:
                            self._upgrade_resume_plans(db)
                            version = 5
                        if version == 5 and target >= 6:
                            self._upgrade_s2(db)
                            version = 6
                        if version == 6 and target >= 7:
                            self._upgrade_read_checkpoints(db)
                            version = 7
                        if version == 7 and target >= 8:
                            self._upgrade_questions(db)
                            version = 8
                        if version == 8 and target >= 9:
                            self._upgrade_module_choices(db)
                            version = 9
                        if version == 9 and target >= 10:
                            self._upgrade_cancellations(db)
                            version = 10
                        if version == 10 and target >= 11:
                            self._upgrade_runtime(db)
                            version = 11
                        if version == 11 and target >= 12:
                            self._upgrade_schedules(db)
                            version = 12
                        if version == 12 and target >= 13:
                            self._upgrade_operation_reviews(db)
                            version = 13
                        if version == 13 and target < 13:
                            self._downgrade_operation_reviews(db)
                            version = 12
                        if version == 12 and target < 12:
                            self._downgrade_schedules(db)
                            version = 11
                        if version == 11 and target < 11:
                            self._downgrade_runtime(db)
                            version = 10
                        if version == 10 and target < 10:
                            self._downgrade_cancellations(db)
                            version = 9
                        if version == 9 and target < 9:
                            self._downgrade_module_choices(db)
                            version = 8
                        if version == 8 and target < 8:
                            self._downgrade_questions(db)
                            version = 7
                        if version == 7 and target < 7:
                            self._downgrade_read_checkpoints(db)
                            version = 6
                        if version == 6 and target < 6:
                            self._downgrade_s2(db)
                            version = 5
                        if version == 5 and target < 5:
                            self._downgrade_resume_plans(db)
                            version = 4
                        if version == 4 and target < 4:
                            self._downgrade_discovery(db)
                            version = 3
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

    @staticmethod
    def _upgrade_discovery(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE inspection_discovery_checkpoints (
                run_id TEXT PRIMARY KEY REFERENCES inspection_runs(run_id),
                hierarchy_sha256 TEXT NOT NULL,
                refreshed_from_run_id TEXT REFERENCES inspection_discovery_checkpoints(run_id)
            )
        """)
        db.execute("PRAGMA user_version = 4")

    @staticmethod
    def _downgrade_discovery(db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM inspection_discovery_checkpoints LIMIT 1").fetchone():
            raise InspectionCheckpointError("Cannot downgrade a database with discovery checkpoints.")
        db.execute("DROP TABLE inspection_discovery_checkpoints")
        db.execute("PRAGMA user_version = 3")

    @staticmethod
    def _upgrade_resume_plans(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE inspection_resume_plans (
                run_id TEXT PRIMARY KEY REFERENCES inspection_discovery_checkpoints(run_id),
                plan_json TEXT NOT NULL,
                plan_sha256 TEXT NOT NULL
            )
        """)
        db.execute("PRAGMA user_version = 5")

    @staticmethod
    def _downgrade_resume_plans(db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM inspection_resume_plans LIMIT 1").fetchone():
            raise InspectionCheckpointError("Cannot downgrade a database with saved resume plans.")
        db.execute("DROP TABLE inspection_resume_plans")
        db.execute("PRAGMA user_version = 4")

    @staticmethod
    def _upgrade_s2(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE inspection_s2_checkpoints (
                run_id TEXT PRIMARY KEY REFERENCES inspection_resume_plans(run_id),
                action_json TEXT NOT NULL,
                evidence_sha256 TEXT NOT NULL,
                checkpoint_sha256 TEXT NOT NULL
            )
        """)
        db.execute("PRAGMA user_version = 6")

    @staticmethod
    def _downgrade_s2(db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM inspection_s2_checkpoints LIMIT 1").fetchone():
            raise InspectionCheckpointError("Cannot downgrade a database with S2 checkpoints.")
        db.execute("DROP TABLE inspection_s2_checkpoints")
        db.execute("PRAGMA user_version = 5")

    @staticmethod
    def _upgrade_read_checkpoints(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE inspection_read_checkpoints (
                run_id TEXT NOT NULL REFERENCES inspection_resume_plans(run_id),
                step_id TEXT NOT NULL CHECK (step_id IN ('S3','S4','S5','S6','S7','S8')),
                action_json TEXT NOT NULL,
                evidence_sha256 TEXT NOT NULL,
                checkpoint_sha256 TEXT NOT NULL,
                PRIMARY KEY (run_id, step_id),
                FOREIGN KEY (run_id, step_id) REFERENCES inspection_steps(run_id, step_id)
            )
        """)
        db.execute("PRAGMA user_version = 7")

    @staticmethod
    def _downgrade_read_checkpoints(db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM inspection_read_checkpoints LIMIT 1").fetchone():
            raise InspectionCheckpointError("Cannot downgrade a database with later read checkpoints.")
        db.execute("DROP TABLE inspection_read_checkpoints")
        db.execute("PRAGMA user_version = 6")

    @staticmethod
    def _upgrade_cancellations(db: sqlite3.Connection) -> None:
        db.execute('''
            CREATE TABLE inspection_job_cancellations (
                job_id TEXT PRIMARY KEY REFERENCES inspection_jobs(job_id),
                requested_at TEXT NOT NULL,
                reason TEXT NOT NULL CHECK (reason = 'operator_cancelled'),
                provenance TEXT NOT NULL CHECK (provenance = 'operator_cli'),
                context_sha256 TEXT NOT NULL
            )
        ''')
        db.execute('PRAGMA user_version = 10')

    @staticmethod
    def _downgrade_cancellations(db: sqlite3.Connection) -> None:
        if db.execute('SELECT 1 FROM inspection_job_cancellations LIMIT 1').fetchone():
            raise InspectionCheckpointError('Cannot downgrade a database with durable stop history.')
        db.execute('DROP TABLE inspection_job_cancellations')
        db.execute('PRAGMA user_version = 9')

    @staticmethod
    def _cancel_digest(job_id: str, intent: str, requested_at: str) -> str:
        raw = json.dumps([job_id, intent, requested_at, 'operator_cancelled', 'operator_cli'], separators=(',', ':'))
        return sha256(raw.encode('utf-8')).hexdigest()

    @staticmethod
    def _cancellation(db: sqlite3.Connection, job_id: str) -> dict | None:
        if db.execute('PRAGMA user_version').fetchone()[0] < 10:
            return None
        row = db.execute('''
            SELECT c.*, j.intent_fingerprint FROM inspection_job_cancellations c
            JOIN inspection_jobs j ON j.job_id = c.job_id WHERE c.job_id = ?
        ''', (job_id,)).fetchone()
        if row is None:
            return None
        if (row['reason'] != 'operator_cancelled' or row['provenance'] != 'operator_cli'
                or InspectionCheckpointStore._cancel_digest(job_id, row['intent_fingerprint'], row['requested_at']) != row['context_sha256']):
            raise InspectionCheckpointError('Durable stop history is damaged.')
        return {key: row[key] for key in ('job_id', 'requested_at', 'reason', 'provenance', 'context_sha256')}

    def request_job_cancel(self, job_id: str) -> dict:
        """Request a durable stop; never claim an in-flight operation is quiescent."""
        try:
            job_id = str(UUID(job_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise InspectionCheckpointError('Invalid inspection job UUID.') from exc
        # Open rw without forcing a downgrade: a typo never creates a DB.
        with self._transaction(write=True, minimum_schema=10, existing_only=True) as db:
            job = db.execute('SELECT intent_fingerprint FROM inspection_jobs WHERE job_id = ?', (job_id,)).fetchone()
            if job is None:
                raise InspectionCheckpointError('Unknown inspection job.')
            record = self._cancellation(db, job_id)
            if record is None:
                last = db.execute('''
                    SELECT a.status, r.status AS run_status, r.reason FROM inspection_job_attempts a
                    LEFT JOIN inspection_runs r ON r.run_id = a.run_id
                    WHERE a.job_id = ? ORDER BY a.ordinal DESC LIMIT 1
                ''', (job_id,)).fetchone()
                active = last is not None and last['status'] in {'active', 'interrupted'} and last['run_status'] in {None, 'unfinished'}
                pending = last is not None and last['run_status'] == 'blocked' and last['reason'] == 'open_questions'
                if not active and not pending:
                    raise InspectionCheckpointError('The inspection job already has a terminal outcome.')
                now = datetime.now(timezone.utc).isoformat()
                db.execute('INSERT INTO inspection_job_cancellations VALUES (?, ?, ?, ?, ?)', (
                    job_id, now, 'operator_cancelled', 'operator_cli', self._cancel_digest(job_id, job[0], now),
                ))
                record = self._cancellation(db, job_id)
        return {**record, 'cancel_requested': True, 'quiescence_confirmed': False, 'can_authorize_execution': False}

    def job_cancel_requested(self, job_id: str) -> bool:
        with self._transaction(write=False) as db:
            if db.execute('PRAGMA user_version').fetchone()[0] < 3 or not db.execute(
                'SELECT 1 FROM inspection_jobs WHERE job_id = ?', (job_id,),
            ).fetchone():
                raise InspectionCheckpointError('Unknown inspection job for stop check.')
            return self._cancellation(db, job_id) is not None

    def attempt_cancel_requested(self, attempt_id: str) -> bool:
        with self._transaction(write=False) as db:
            if db.execute('PRAGMA user_version').fetchone()[0] < 3:
                raise InspectionCheckpointError('A durable stop check requires an inspection attempt.')
            owner = db.execute('SELECT job_id FROM inspection_job_attempts WHERE attempt_id = ?', (attempt_id,)).fetchone()
            if owner is None:
                raise InspectionCheckpointError('Unknown inspection attempt for stop check.')
            return self._cancellation(db, owner[0]) is not None

    @staticmethod
    def _run_cancelled(db: sqlite3.Connection, run_id: str) -> bool:
        if db.execute('PRAGMA user_version').fetchone()[0] < 10:
            return False
        owner = db.execute('SELECT job_id FROM inspection_job_attempts WHERE run_id = ?', (run_id,)).fetchone()
        return owner is not None and InspectionCheckpointStore._cancellation(db, owner[0]) is not None

    @staticmethod
    def _require_live_run(db: sqlite3.Connection, run_id: str) -> None:
        if InspectionCheckpointStore._run_cancelled(db, run_id):
            raise InspectionJobStopped('A durable operator stop prevents new checkpoint work.')

    @staticmethod
    def _upgrade_module_choices(db: sqlite3.Connection) -> None:
        db.execute('''
            CREATE TABLE inspection_question_module_choices (
                attempt_id TEXT PRIMARY KEY REFERENCES inspection_job_attempts(attempt_id),
                question_run_id TEXT NOT NULL REFERENCES inspection_question_reviews(run_id),
                target_json TEXT NOT NULL,
                choice_sha256 TEXT NOT NULL
            )
        ''')
        db.execute('PRAGMA user_version = 9')

    @staticmethod
    def _downgrade_module_choices(db: sqlite3.Connection) -> None:
        if db.execute('SELECT 1 FROM inspection_question_module_choices LIMIT 1').fetchone():
            raise InspectionCheckpointError('Cannot downgrade a database with explicit module choice history.')
        db.execute('DROP TABLE inspection_question_module_choices')
        db.execute('PRAGMA user_version = 8')

    @staticmethod
    def _module_choice_digest(intent: str, attempt_id: str, question_run: str, plan_sha: str, target: tuple[str, ...]) -> str:
        raw = json.dumps([intent, attempt_id, question_run, plan_sha, target], ensure_ascii=True, separators=(',', ':'))
        return sha256(raw.encode('ascii')).hexdigest()

    @staticmethod
    def _module_choice(db: sqlite3.Connection, attempt_id: str, intent: str) -> dict | None:
        if db.execute('PRAGMA user_version').fetchone()[0] < 9:
            return None
        row = db.execute('''
            SELECT c.*, q.plan_sha256, q.plan_json FROM inspection_question_module_choices c
            JOIN inspection_question_reviews q ON q.run_id = c.question_run_id WHERE c.attempt_id = ?
        ''', (attempt_id,)).fetchone()
        if row is None:
            return None
        from app.tools import studio_contract as contract
        try:
            raw_target = json.loads(row['target_json'])
            if type(raw_target) is not list:
                raise ValueError('Invalid choice path.')
            target = contract.make_request('studio.read_script', tuple(raw_target)).target
        except (ValueError, TypeError) as exc:
            raise InspectionCheckpointError('Saved module choice path is invalid.') from exc
        if (type(row['plan_json']) is not str or len(row['plan_json']) > _MAX_RESUME_PLAN_CHARS
                or sha256(row['plan_json'].encode('utf-8')).hexdigest() != row['plan_sha256']
                or InspectionCheckpointStore._module_choice_digest(
                    intent, attempt_id, row['question_run_id'], row['plan_sha256'], target,
                ) != row['choice_sha256']):
            raise InspectionCheckpointError('Saved module choice context is damaged.')
        return {'target': target, 'question_run_id': row['question_run_id'],
                'plan_sha256': row['plan_sha256'], 'choice_sha256': row['choice_sha256']}

    @staticmethod
    def _upgrade_questions(db: sqlite3.Connection) -> None:
        db.execute("""
            CREATE TABLE inspection_question_reviews (
                run_id TEXT PRIMARY KEY REFERENCES inspection_runs(run_id),
                plan_json TEXT NOT NULL,
                plan_sha256 TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE inspection_question_answers (
                attempt_id TEXT PRIMARY KEY REFERENCES inspection_job_attempts(attempt_id),
                source_run_id TEXT NOT NULL REFERENCES inspection_question_reviews(run_id),
                answers_json TEXT NOT NULL,
                context_sha256 TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                provenance TEXT NOT NULL CHECK (provenance = 'operator_answer_file'),
                model_calls INTEGER NOT NULL,
                output_tokens_reserved INTEGER NOT NULL,
                output_token_limit INTEGER NOT NULL
            )
        """)
        db.execute("PRAGMA user_version = 8")

    @staticmethod
    def _downgrade_questions(db: sqlite3.Connection) -> None:
        if (db.execute("SELECT 1 FROM inspection_question_reviews LIMIT 1").fetchone()
                or db.execute("SELECT 1 FROM inspection_question_answers LIMIT 1").fetchone()):
            raise InspectionCheckpointError("Cannot downgrade a database with question review history.")
        db.execute("DROP TABLE inspection_question_answers")
        db.execute("DROP TABLE inspection_question_reviews")
        db.execute("PRAGMA user_version = 7")

    def save_question_review(self, run_id: str, plan_json: str) -> None:
        from app.assistant.planner import Planner
        plan = Planner(None).parse_plan(plan_json)
        if not plan.open_questions or any(step.kind != 'inspect' for step in plan.steps):
            raise InspectionCheckpointError("Question review requires an inspection plan with questions.")
        with self._transaction(write=True, minimum_schema=8) as db:
            self._assert_active_run_owner(db, run_id)
            row = db.execute("""
                SELECT s.open_questions_json FROM inspection_job_state s
                JOIN inspection_runs r ON r.run_id = s.run_id
                JOIN inspection_job_attempts a ON a.run_id = r.run_id
                WHERE r.run_id = ? AND r.status = 'unfinished' AND a.status = 'active'
            """, (run_id,)).fetchone()
            if row is None or tuple(json.loads(row[0])) != plan.open_questions:
                raise InspectionCheckpointError("Question checkpoint differs from the active plan.")
            db.execute("INSERT INTO inspection_question_reviews VALUES (?, ?, ?)", (
                run_id, plan_json, sha256(plan_json.encode('utf-8')).hexdigest(),
            ))

    @staticmethod
    def _question_source(
        db: sqlite3.Connection, run_id: str, answers: dict[str, str], *, seen: tuple[str, ...] = (),
    ) -> QuestionReviewSource:
        from app.assistant.planner import Planner, PlannerValidationError
        if run_id in seen or len(seen) >= 3:
            raise InspectionCheckpointError('Question review lineage is invalid.')
        row = db.execute("""
            SELECT q.plan_json, q.plan_sha256, s.*, r.status, r.reason, r.actions_reserved
            FROM inspection_question_reviews q
            JOIN inspection_job_state s ON s.run_id = q.run_id
            JOIN inspection_runs r ON r.run_id = q.run_id WHERE q.run_id = ?
        """, (run_id,)).fetchone()
        if row is None or row['status'] != 'blocked' or row['reason'] != 'open_questions':
            raise InspectionCheckpointError("Only a run blocked on saved planning questions can be reviewed.")
        if (row['actions_reserved'] != 0
                or db.execute("SELECT 1 FROM inspection_steps WHERE run_id = ?", (run_id,)).fetchone()
                or db.execute("SELECT 1 FROM inspection_read_decisions WHERE run_id = ?", (run_id,)).fetchone()):
            raise InspectionCheckpointError("Question review requires no prior Studio dispatch.")
        raw = row['plan_json']
        if (type(raw) is not str or len(raw) > _MAX_RESUME_PLAN_CHARS
                or sha256(raw.encode('utf-8')).hexdigest() != row['plan_sha256']):
            raise InspectionCheckpointError("Saved question plan is damaged.")
        try:
            plan = Planner(None).parse_plan(raw)
        except PlannerValidationError as exc:
            raise InspectionCheckpointError("Saved question plan is invalid.") from exc
        if (not plan.open_questions or tuple(json.loads(row['open_questions_json'])) != plan.open_questions
                or any(step.kind != 'inspect' for step in plan.steps)):
            raise InspectionCheckpointError("Saved question context differs from its plan.")
        ids = [f'Q{index}' for index in range(1, len(plan.open_questions) + 1)]
        if (type(answers) is not dict or set(answers) != set(ids)
                or any(type(answer) is not str or not 1 <= len(answer.strip()) <= 500 for answer in answers.values())):
            raise InspectionCheckpointError("Provide exactly one bounded answer for every saved question ID.")
        prior = ()
        parent = db.execute("""
            SELECT q.*, j.intent_fingerprint FROM inspection_question_answers q
            JOIN inspection_job_attempts a ON a.attempt_id = q.attempt_id
            JOIN inspection_jobs j ON j.job_id = a.job_id WHERE a.run_id = ?
        """, (run_id,)).fetchone()
        if parent is not None:
            values = json.loads(parent['answers_json'])
            parent_source = InspectionCheckpointStore._question_source(
                db, parent['source_run_id'], {f'Q{i}': value for i, value in enumerate(values, 1)}, seen=(*seen, run_id),
            )
            if InspectionCheckpointStore._answer_digest(parent['intent_fingerprint'], parent_source) != parent['context_sha256']:
                raise InspectionCheckpointError('Question answer lineage is damaged.')
            prior = (*parent_source.prior_clarifications, *zip(parent_source.questions, parent_source.answers))
        current = tuple(zip(plan.open_questions, (answers[key] for key in ids)))
        # Include prior rounds so follow-up questions do not erase earlier
        # operator input. Keep the complete context within the existing planner bound.
        encoded_context = json.dumps([{'question': q, 'answer': a} for q, a in (*prior, *current)], ensure_ascii=False)
        if len(encoded_context) > 4800:
            raise InspectionCheckpointError("Question answers exceed the bounded replanning context.")
        budget = ModelBudgetCheckpoint(row['model_calls'], row['model_output_tokens_reserved'], row['model_output_token_limit'])
        if (any(type(value) is not int for value in (budget.calls, budget.output_tokens_reserved, budget.output_token_limit))
                or budget.calls < 1 or not 0 < budget.output_tokens_reserved <= budget.output_token_limit):
            raise InspectionCheckpointError("Saved question model budget is invalid.")
        return QuestionReviewSource(run_id, row['plan_sha256'], plan.open_questions,
                                    tuple(answers[key].strip() for key in ids), budget, prior, raw)

    @staticmethod
    def _answer_digest(intent: str, source: QuestionReviewSource) -> str:
        raw = json.dumps([intent, source.run_id, source.plan_sha256, source.questions, source.answers, source.prior_clarifications],
                         ensure_ascii=True, separators=(',', ':'))
        return sha256(raw.encode('ascii')).hexdigest()

    def reserve_question_output(self, attempt_id: str, budget: ModelBudgetCheckpoint) -> None:
        """Record review replanning reservations before contacting the provider."""
        with self._transaction(write=True, minimum_schema=8) as db:
            updated = db.execute("""
                UPDATE inspection_question_answers SET model_calls = ?, output_tokens_reserved = ?
                WHERE attempt_id = ? AND model_calls + 1 = ?
                  AND output_tokens_reserved < ? AND output_token_limit = ? AND ? <= output_token_limit
                  AND EXISTS (SELECT 1 FROM inspection_job_attempts a
                              WHERE a.attempt_id = ? AND a.status = 'active' AND a.run_id IS NULL)
            """, (budget.calls, budget.output_tokens_reserved, attempt_id, budget.calls,
                  budget.output_tokens_reserved, budget.output_token_limit, budget.output_tokens_reserved, attempt_id))
            if updated.rowcount != 1:
                raise InspectionCheckpointError("Question review reservation is stale or unavailable.")

    @staticmethod
    def _read_digest(step_id: str, checkpoint: SavedReadCheckpoint) -> str:
        payload = json.dumps(
            [step_id, checkpoint.action_json, checkpoint.evidence_sha256],
            ensure_ascii=True, separators=(",", ":"),
        )
        return sha256(payload.encode("ascii")).hexdigest()

    @staticmethod
    def _s2_digest(s2: SavedS2Read) -> str:
        payload = json.dumps([s2.action_json, s2.evidence_sha256], ensure_ascii=True, separators=(",", ":"))
        return sha256(payload.encode("ascii")).hexdigest()

    def _resume_source(self, db: sqlite3.Connection, run_id: str, hierarchy_sha256: str) -> DiscoveryCheckpoint:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version >= 5:
            model = db.execute("""
                SELECT p.plan_json, p.plan_sha256, s.model_calls,
                       s.model_output_tokens_reserved, s.model_output_token_limit
                FROM inspection_resume_plans p JOIN inspection_job_state s ON s.run_id = p.run_id
                WHERE p.run_id = ?
            """, (run_id,)).fetchone()
            if model is not None:
                plan_json = model["plan_json"]
                if (type(plan_json) is not str or len(plan_json) > _MAX_RESUME_PLAN_CHARS
                        or not plan_json.isascii()
                        or sha256(plan_json.encode("ascii")).hexdigest() != model["plan_sha256"]):
                    raise InspectionCheckpointError("Saved inspection plan failed its integrity check.")
                budget = ModelBudgetCheckpoint(
                    model["model_calls"], model["model_output_tokens_reserved"], model["model_output_token_limit"],
                )
                s2 = None
                if version >= 6:
                    saved = db.execute(
                        "SELECT * FROM inspection_s2_checkpoints WHERE run_id = ?", (run_id,),
                    ).fetchone()
                    if saved is not None:
                        s2 = SavedS2Read(saved["action_json"], saved["evidence_sha256"])
                        if (type(s2.action_json) is not str or len(s2.action_json) > 32768
                                or self._s2_digest(s2) != saved["checkpoint_sha256"]):
                            raise InspectionCheckpointError("Saved S2 checkpoint failed its integrity check.")
                later_reads = []
                if version >= 7:
                    for saved in db.execute(
                        "SELECT * FROM inspection_read_checkpoints WHERE run_id = ? ORDER BY step_id", (run_id,),
                    ):
                        checkpoint = SavedReadCheckpoint(saved["action_json"], saved["evidence_sha256"])
                        if (type(checkpoint.action_json) is not str or len(checkpoint.action_json) > 32768
                                or self._read_digest(saved["step_id"], checkpoint) != saved["checkpoint_sha256"]):
                            raise InspectionCheckpointError("Saved read checkpoint failed its integrity check.")
                        later_reads.append((saved["step_id"], checkpoint))
                return DiscoveryCheckpoint(run_id, hierarchy_sha256, plan_json, budget, s2, tuple(later_reads))
        return DiscoveryCheckpoint(run_id, hierarchy_sha256)

    def _mixed_review_schedule(self, db, source):
        if source.model_plan_json is None:
            return None
        from app.assistant.planner import Planner, PlannerValidationError
        from app.services.inspection_review_workflow import supported_review_plan
        try:
            plan = Planner(None).parse_plan(source.model_plan_json)
        except PlannerValidationError as exc:
            raise InspectionCheckpointError('Saved inspection plan is invalid.') from exc
        if not any(s.kind == 'review' for s in plan.steps):
            return None
        if not supported_review_plan(plan):
            raise InspectionCheckpointError('Unsupported saved review workflow.')
        # Preserve the accepted terminal-review recovery behavior unchanged.
        if not supported_review_plan(plan, followup_only=True):
            return None
        state = self._schedule_read(db, source.run_id)
        expected = [{'id':s.id, 'kind':s.kind, 'depends_on':list(s.depends_on)} for s in plan.steps]
        if state is None or state['definition']['steps'] != expected:
            raise InspectionCheckpointError('Mixed recovery requires the original durable step graph.')
        return state

    def open_job_attempt(
        self, job_id: str, intent_fingerprint: str, *, restart: bool, resume: bool = False,
        model_planned_resume: bool = False,
        answer_questions: bool = False, answers: dict[str, str] | None = None,
        module_choice: tuple[str, ...] | None = None,
    ) -> tuple[str, DiscoveryCheckpoint | QuestionReviewSource | None]:
        """Claim an attempt while the caller holds the job's kernel lock."""
        if sum(bool(value) for value in (restart, resume, answer_questions)) > 1:
            raise InspectionCheckpointError('Choose one job recovery mode.')
        if module_choice is not None and not answer_questions:
            raise InspectionCheckpointError('An explicit module choice requires question review.')
        now = datetime.now(timezone.utc).isoformat()
        attempt_id = str(uuid4())
        source = None
        choice = None
        with self._transaction(write=True, minimum_schema=9 if module_choice is not None else 8 if answer_questions else 4 if resume else 3) as db:
            ordinal = 1
            if restart or resume or answer_questions:
                job = db.execute("SELECT * FROM inspection_jobs WHERE job_id = ?", (job_id,)).fetchone()
                if job is None:
                    raise InspectionCheckpointError("Unknown inspection job.")
                if self._cancellation(db, job_id) is not None:
                    raise InspectionCheckpointError('A durable operator stop prevents further job attempts.')
                if job["intent_fingerprint"] != intent_fingerprint:
                    raise InspectionCheckpointError("Restart intent or configuration differs from the original job.")
                last = db.execute("""
                    SELECT a.attempt_id, a.ordinal, a.status, a.run_id, r.status AS run_status
                    FROM inspection_job_attempts a LEFT JOIN inspection_runs r ON r.run_id = a.run_id
                    WHERE a.job_id = ? ORDER BY a.ordinal DESC LIMIT 1
                """, (job_id,)).fetchone()
                if answer_questions:
                    if last is None or last['status'] not in {'blocked', 'active', 'interrupted'}:
                        raise InspectionCheckpointError("Only a blocked question job can be reviewed.")
                    source = self._question_source(db, last['run_id'], answers)
                    if module_choice is not None:
                        from app.assistant.planner import Planner
                        from app.tools import studio_contract as contract
                        plan = Planner(None).parse_plan(source.plan_json)
                        if (len(plan.steps) != 2 or [step.id for step in plan.steps] != ['S1', 'S2']
                                or plan.steps[0].depends_on or plan.steps[1].depends_on != ('S1',)):
                            raise InspectionCheckpointError('Explicit module review requires an S1 then S2 inspection plan.')
                        try:
                            target = contract.make_request('studio.read_script', module_choice).target
                        except (ValueError, TypeError) as exc:
                            raise InspectionCheckpointError('Invalid explicit module choice.') from exc
                        source = replace(source, module_choice=target)
                        choice = {'target': target, 'question_run_id': source.run_id, 'plan_sha256': source.plan_sha256}
                elif last is None or last["status"] not in {"active", "interrupted"}:
                    raise InspectionCheckpointError("Only an interrupted inspection job can be restarted.")
                if not answer_questions and last["run_status"] not in {None, "unfinished"}:
                    raise InspectionCheckpointError("The linked inspection already has a terminal outcome.")
                previous_choice = self._module_choice(db, last['attempt_id'], intent_fingerprint)
                if previous_choice is not None and restart:
                    raise InspectionCheckpointError('Explicit module review requires checkpoint resume, not restart.')
                if (not answer_questions and last['run_id'] is None
                        and db.execute('PRAGMA user_version').fetchone()[0] >= 8
                        and db.execute('SELECT 1 FROM inspection_question_answers WHERE attempt_id = ?',
                                       (last['attempt_id'],)).fetchone()):
                    raise InspectionCheckpointError('Question replanning without a saved run cannot be replayed.')
                ordinal = last["ordinal"] + 1
                if ordinal > 3:
                    raise InspectionCheckpointError("Inspection job attempt limit reached.")
                if resume:
                    evidence = db.execute("""
                        SELECT d.run_id, d.hierarchy_sha256 FROM inspection_discovery_checkpoints d
                        JOIN inspection_steps s ON s.run_id = d.run_id AND s.step_id = 'S1'
                        WHERE d.run_id = ? AND s.action_count = 1
                    """, (last["run_id"],)).fetchone()
                    if evidence is None:
                        raise InspectionCheckpointError("Resume requires a saved S1 and no later read decisions.")
                    source = self._resume_source(db, evidence["run_id"], evidence["hierarchy_sha256"])
                    completed = db.execute(
                        "SELECT step_id, action_count FROM inspection_steps WHERE run_id = ? ORDER BY step_id",
                        (source.run_id,),
                    ).fetchall()
                    checkpoints = source.read_checkpoints()
                    expected_ids = [f"S{index}" for index in range(2, 2 + len(checkpoints))]
                    mixed = self._mixed_review_schedule(db, source)
                    if mixed is not None:
                        read_ids = [s['id'] for s in mixed['steps'] if s['kind'] == 'inspect' and s['id'] != 'S1']
                        expected_ids = read_ids[:len(checkpoints)]
                    if list(checkpoints) != expected_ids:
                        raise InspectionCheckpointError("Saved read checkpoints are not a contiguous prefix.")
                    expected = [("S1", 1)] + [(step_id, 1) for step_id in expected_ids]
                    decisions = db.execute(
                        "SELECT step_id FROM inspection_read_decisions WHERE run_id = ? ORDER BY step_id",
                        (source.run_id,),
                    ).fetchall()
                    decision_ids = [row['step_id'] for row in decisions]
                    expected_decisions = [step for step, _ in expected]
                    # The only relaxed dispatch boundary is an interrupted,
                    # authenticated read after the verified mid-run review.
                    # It is read-only and must be redone under fresh review.
                    if (mixed is not None and 'S4' not in checkpoints
                            and mixed['steps'][2]['state'] == 'verified'
                            and mixed['steps'][3]['state'] == 'running'
                            and decision_ids == [*expected_decisions, 'S4']):
                        pending = db.execute('SELECT operation, outcome FROM inspection_read_decisions WHERE run_id = ? AND step_id = ?',
                                             (source.run_id, 'S4')).fetchall()
                        if len(pending) == 1 and tuple(pending[0]) == ('studio.read_script', 'unattended'):
                            expected_decisions.append('S4')
                    if ([tuple(row) for row in completed] != expected
                            or decision_ids != expected_decisions):
                        raise InspectionCheckpointError("Resume requires a saved S1 and no later read decisions beyond the checkpoint.")
                    if (source.model_plan_json is not None) != model_planned_resume:
                        raise InspectionCheckpointError("Resume requires a saved checkpoint for the original plan mode.")
                    if previous_choice is not None:
                        choice = previous_choice
                        source = replace(source, module_choice=choice['target'])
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
            if answer_questions:
                budget = source.model_budget
                db.execute("INSERT INTO inspection_question_answers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                    attempt_id, source.run_id, json.dumps(source.answers),
                    self._answer_digest(intent_fingerprint, source), now, 'operator_answer_file',
                    budget.calls, budget.output_tokens_reserved, budget.output_token_limit,
                ))
            if choice is not None:
                db.execute('INSERT INTO inspection_question_module_choices VALUES (?, ?, ?, ?)', (
                    attempt_id, choice['question_run_id'], json.dumps(choice['target']),
                    self._module_choice_digest(intent_fingerprint, attempt_id, choice['question_run_id'],
                                               choice['plan_sha256'], choice['target']),
                ))
        return attempt_id, source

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
            entries = [dict(row) for row in attempts]
            for entry in entries:
                reviews = self._operation_reviews(db, entry['run_id']) if entry['run_id'] is not None else []
                if reviews:
                    entry['operation_reviews'] = reviews
                choice = self._module_choice(db, entry['attempt_id'], job['intent_fingerprint'])
                if choice is not None:
                    entry['operator_module_choice'] = {
                        **choice, 'mode': 'exact_module_after_fresh_hierarchy', 'can_authorize_execution': False,
                    }
            if db.execute('PRAGMA user_version').fetchone()[0] >= 8:
                for entry in entries:
                    pending = db.execute("""
                        SELECT s.open_questions_json FROM inspection_question_reviews q
                        JOIN inspection_job_state s ON s.run_id = q.run_id WHERE q.run_id = ?
                    """, (entry['run_id'],)).fetchone()
                    if pending is not None:
                        entry['planning_questions'] = {
                            f'Q{index}': question for index, question in enumerate(json.loads(pending[0]), 1)
                        }
                    answer = db.execute("""
                        SELECT source_run_id, answers_json, recorded_at, provenance, context_sha256,
                               model_calls, output_tokens_reserved, output_token_limit
                        FROM inspection_question_answers WHERE attempt_id = ?
                    """, (entry['attempt_id'],)).fetchone()
                    if answer is not None:
                        record = dict(answer)
                        raw_answers = json.loads(record.pop('answers_json'))
                        source = self._question_source(db, answer['source_run_id'],
                                                      {f'Q{i}': value for i, value in enumerate(raw_answers, 1)})
                        if self._answer_digest(job['intent_fingerprint'], source) != record['context_sha256']:
                            raise InspectionCheckpointError('Saved operator answer provenance is damaged.')
                        record['answers'] = {f'Q{i}': value for i, value in enumerate(raw_answers, 1)}
                        record['can_authorize_execution'] = False
                        entry['question_review'] = record
            result = {**dict(job), "attempts": entries}
            runtime = self._runtime_read(db, job_id)
            if runtime is not None:
                result['runtime'] = self._runtime_public(runtime, self._runtime_now())
                # Last persisted phase is history, not proof of a live owner.
                result['runtime']['attempt_status'] = next(
                    entry['status'] for entry in entries if entry['attempt_id'] == runtime['attempt_id'])
                result['runtime']['latest_attempt_status'] = entries[-1]['status']
            cancellation = self._cancellation(db, job_id)
            if cancellation is not None:
                result['cancellation'] = {**cancellation, 'cancel_requested': True,
                                          'quiescence_confirmed': False, 'can_authorize_execution': False}
            return result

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
        if type(version) is not int or not 1 <= version <= _SCHEMA_VERSION:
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
            self._require_live_run(db, run_id)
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
            self._require_live_run(db, run_id)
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

    def save_step(
        self, run_id: str, step: ReadStepCompletion, *, discovery_sha256: str | None = None,
        resume_source: DiscoveryCheckpoint | None = None,
        model_plan_json: str | None = None,
        s2: SavedS2Read | None = None,
        read_checkpoint: SavedReadCheckpoint | None = None,
    ) -> None:
        # Bind the evidence to the original run and its exact plan. Commit each
        # step before the executor proceeds to the next Studio action.
        if resume_source is not None and (
            discovery_sha256 != resume_source.hierarchy_sha256 or model_plan_json != resume_source.model_plan_json
        ):
            raise InspectionCheckpointError("Refreshed evidence does not match the source checkpoint.")
        if model_plan_json is not None and (
            discovery_sha256 is None or len(model_plan_json) > _MAX_RESUME_PLAN_CHARS or not model_plan_json.isascii()
        ):
            raise InspectionCheckpointError("Saved inspection plan exceeds checkpoint limits.")
        if s2 is not None and read_checkpoint is not None:
            raise InspectionCheckpointError("Provide one read checkpoint per step.")
        if read_checkpoint is not None and step.step_id == "S2":
            s2, read_checkpoint = read_checkpoint, None
        minimum_schema = 5 if model_plan_json is not None else 4 if discovery_sha256 is not None else 2
        if read_checkpoint is not None:
            if (step.step_id not in {f"S{index}" for index in range(3, 9)}
                    or step.action_count != 1 or len(read_checkpoint.action_json) > 32768):
                raise InspectionCheckpointError("Read checkpoint requires one bounded inspection read.")
            minimum_schema = 7
        if s2 is not None:
            if step.step_id != "S2" or step.action_count != 1 or len(s2.action_json) > 32768:
                raise InspectionCheckpointError("S2 checkpoint requires one bounded read.")
            minimum_schema = 6
        with self._transaction(write=True, minimum_schema=minimum_schema) as db:
            self._assert_active_run_owner(db, run_id)
            self._require_live_run(db, run_id)
            schedule = self._schedule_before_save(db, run_id, step)
            inserted = db.execute("""
                INSERT INTO inspection_steps
                    (run_id, step_id, manifest_fingerprint, action_count, recorded_at)
                SELECT run_id, ?, ?, ?, ? FROM inspection_runs
                WHERE run_id = ? AND proposal_id = ? AND plan_fingerprint = ? AND status = 'unfinished'
            """, (step.step_id, step.manifest_fingerprint, step.action_count,
                  step.recorded_at.isoformat(), run_id, step.proposal_id, step.plan_fingerprint))
            if inserted.rowcount != 1:
                raise InspectionCheckpointError("Step evidence does not match an unfinished run.")

            if discovery_sha256 is not None:
                if step.step_id != "S1" or step.action_count != 1:
                    raise InspectionCheckpointError("Discovery evidence requires a single S1 read.")
                source_run = resume_source.run_id if resume_source else None
                saved = db.execute("""
                    INSERT INTO inspection_discovery_checkpoints
                    SELECT current.run_id, ?, ? FROM inspection_job_attempts current
                    WHERE current.run_id = ? AND (? IS NULL OR EXISTS (
                        SELECT 1 FROM inspection_job_attempts previous
                        JOIN inspection_discovery_checkpoints d ON d.run_id = previous.run_id
                        WHERE previous.job_id = current.job_id AND previous.ordinal = current.ordinal - 1
                          AND previous.status = 'interrupted' AND d.run_id = ? AND d.hierarchy_sha256 = ?
                    ))
                """, (discovery_sha256, source_run, run_id, source_run, source_run, discovery_sha256))
                if saved.rowcount != 1:
                    raise InspectionCheckpointError("Discovery evidence does not match this job attempt.")
                if model_plan_json is not None:
                    db.execute("INSERT INTO inspection_resume_plans VALUES (?, ?, ?)", (
                        run_id, model_plan_json, sha256(model_plan_json.encode("ascii")).hexdigest(),
                    ))

            if s2 is not None:
                db.execute("INSERT INTO inspection_s2_checkpoints VALUES (?, ?, ?, ?)", (
                    run_id, s2.action_json, s2.evidence_sha256, self._s2_digest(s2),
                ))

            if read_checkpoint is not None:
                expected_ids = [f"S{index}" for index in range(1, int(step.step_id[1:]))]
                if schedule is not None and any(s['kind'] == 'review' for s in schedule['steps']):
                    preceding = [s for s in schedule['steps'] if int(s['id'][1:]) < int(step.step_id[1:])]
                    if any(s['state'] != 'verified' for s in preceding):
                        raise InspectionCheckpointError('Read checkpoint lacks current verified review prerequisites.')
                    expected_ids = [s['id'] for s in preceding if s['kind'] == 'inspect']
                saved_ids = [
                    row["step_id"] for row in db.execute(
                        "SELECT step_id FROM inspection_steps WHERE run_id = ? AND step_id < ? ORDER BY step_id",
                        (run_id, step.step_id),
                    )
                ]
                if saved_ids != expected_ids:
                    raise InspectionCheckpointError("Read checkpoint lacks prior completed steps.")
                db.execute("INSERT INTO inspection_read_checkpoints VALUES (?, ?, ?, ?, ?)", (
                    run_id, step.step_id, read_checkpoint.action_json, read_checkpoint.evidence_sha256,
                    self._read_digest(step.step_id, read_checkpoint),
                ))
            # The verified event and existing receipt/checkpoint become
            # durable together, or the entire transaction rolls back.
            self._schedule_commit_verified(db, run_id, step, schedule)

    def finish(self, run_id: str, result: InspectionRunResult) -> InspectionRunResult:
        with self._transaction(write=True) as db:
            self._assert_active_run_owner(db, run_id)
            # Serialize terminal completion against operator stop requests.
            # A request committed first wins; an already completed run makes
            # a later stop command refuse rather than claim successful cancellation.
            if self._run_cancelled(db, run_id):
                result = replace(result, status='cancelled', reason='operator_cancelled',
                                 budget=replace(result.budget, cancelled=True))
            self._schedule_close(db, run_id, result)
            updated = db.execute("""
                UPDATE inspection_runs SET status = ?, finished_at = ?, reason = ?, stopped_at = ?,
                    read_failure = ?, actions_reserved = ?, elapsed_seconds = ?
                WHERE run_id = ? AND proposal_id = ? AND status = 'unfinished'
            """, (result.status, datetime.now(timezone.utc).isoformat(), result.reason, result.stopped_at,
                  result.read_failure, result.budget.actions_reserved, result.budget.elapsed_seconds,
                  run_id, result.proposal_id))
            if updated.rowcount != 1:
                raise InspectionCheckpointError("Run is already finalized or unavailable.")
        return result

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
            schedule = self._schedule_public(db, run_id)
            if schedule is not None:
                result['schedule'] = schedule
            operation_reviews = self._operation_reviews(db, run_id)
            if operation_reviews:
                result['operation_reviews'] = operation_reviews
            result["job_state"] = None
            result["read_decisions"] = []
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version >= 4:
                discovery = db.execute("""
                    SELECT hierarchy_sha256, refreshed_from_run_id FROM inspection_discovery_checkpoints
                    WHERE run_id = ?
                """, (run_id,)).fetchone()
                if discovery is not None:
                    result["discovery_checkpoint"] = dict(discovery)
                    if version >= 5:
                        plan = db.execute("""
                            SELECT plan_sha256 FROM inspection_resume_plans WHERE run_id = ?
                        """, (run_id,)).fetchone()
                        if plan is not None:
                            result["discovery_checkpoint"]["model_plan_sha256"] = plan["plan_sha256"]
            if version >= 6:
                s2 = db.execute(
                    "SELECT checkpoint_sha256 FROM inspection_s2_checkpoints WHERE run_id = ?", (run_id,),
                ).fetchone()
                if s2 is not None:
                    result["s2_checkpoint_sha256"] = s2["checkpoint_sha256"]
            if version >= 7:
                checkpoints = db.execute(
                    "SELECT step_id, checkpoint_sha256 FROM inspection_read_checkpoints WHERE run_id = ? ORDER BY step_id",
                    (run_id,),
                )
                digests = {row["step_id"]: row["checkpoint_sha256"] for row in checkpoints}
                if digests:
                    result["read_checkpoint_sha256"] = digests
            if version >= 2:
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
