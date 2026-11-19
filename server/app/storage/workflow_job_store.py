# ============================================================================
# ROBLOXAI | GENERAL WORKFLOW JOB HISTORY
# File: server/app/storage/workflow_job_store.py
# Purpose: Private plans, append-only receipts, current decisions and ownership.
# Security: History is never an execution grant; no write replay or budget reset.
# ============================================================================
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import stat
from uuid import UUID, uuid4

from app.services.local_editor_session import private_directory
from app.services.write_target_lock import StudioTargetLock
from app.storage.inspection_runtime_store import InspectionRuntimeStoreMixin


APPLICATION_ID = 0x5241574A  # RAWJ: distinct from chat and inspection history.
SCHEMA_VERSION = 2
EVENT_KINDS = frozenset({'inspected', 'draft_intent', 'drafted', 'edit_preview', 'edit_result',
    'test_intent', 'test_result', 'diagnosed', 'step_verified', 'recovered', 'completed',
    'review_requested', 'decision', 'stopped'})
STATUSES = frozenset({'active', 'interrupted', 'awaiting_decision', 'completed', 'failed',
    'blocked', 'cancelled', 'budget_exhausted', 'unknown'})


class WorkflowStoreError(RuntimeError):
    """Source-free durable workflow failure."""


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def digest(value):
    return sha256(encoded(value).encode('ascii')).hexdigest()


def identifier(value):
    try:
        if type(value) is not str or str(UUID(value)) != value:
            raise ValueError
    except (ValueError, AttributeError):
        raise WorkflowStoreError('workflow_uuid_required') from None
    return value


class WorkflowJobStore(InspectionRuntimeStoreMixin):
    """Own database, same cumulative reservation engine as inspection jobs.

    The caller holds a kernel job lock across an attempt. BEGIN IMMEDIATE
    serializes stop, reservations, decisions and completion across processes.
    Fresh attempts never restore Python capabilities or old approvals.
    """
    _runtime_event_table = 'workflow_runtime_events'
    _runtime_job_table = 'workflow_jobs'
    _runtime_attempt_table = 'workflow_attempts'
    _runtime_min_schema = 1

    def __init__(self, directory):
        self.root = private_directory(directory)
        self._path = self.root / 'workflow.sqlite3'
        self.locks = self.root / 'locks'
        self.locks.mkdir(mode=0o700, exist_ok=True)
        private_directory(self.locks)

    def ownership(self, job_id):
        identifier(job_id)
        return StudioTargetLock(self.locks, project='RobloxAI_WorkflowJob', target=('ServerStorage', 'Job_' + job_id.replace('-', '')))

    def _paths(self):
        private_directory(self.root)
        for path in (self._path, self._path.with_name(self._path.name + '-journal')):
            try:
                info = path.lstat()
            except FileNotFoundError:
                # SQLite removes its rollback journal on commit. Do not turn
                # that normal concurrent lifecycle into a controller failure.
                # Existing-only connection modes still refuse a missing DB.
                continue
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400 or info.st_nlink != 1:
                raise WorkflowStoreError('linked_workflow_database_refused')
            if not stat.S_ISREG(info.st_mode) or info.st_size > 128 * 1024**2:
                raise WorkflowStoreError('workflow_database_size_limit')

    @contextmanager
    def _transaction(self, *, write, minimum_schema=1, existing_only=False, schema_version=None):
        self._paths()
        mode = 'ro' if not write else 'rw' if existing_only or schema_version is not None else 'rwc'
        try:
            with closing(sqlite3.connect(self._path.as_uri() + '?mode=' + mode, uri=True, timeout=2)) as db:
                db.row_factory = sqlite3.Row
                db.execute('PRAGMA foreign_keys=ON')
                if write:
                    db.execute('PRAGMA synchronous=FULL')
                with db:
                    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                    app, version = db.execute('PRAGMA application_id').fetchone()[0], db.execute('PRAGMA user_version').fetchone()[0]
                    if write and (app, version) == (0, 0):
                        if db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone():
                            raise WorkflowStoreError('dedicated_workflow_database_required')
                        self._initialize(db)
                        version = 1
                    elif app != APPLICATION_ID or version not in (1, 2):
                        raise WorkflowStoreError('unsupported_workflow_database')
                    target = schema_version if schema_version is not None else max(version, minimum_schema)
                    if write and version == 1 and target == 2:
                        db.execute('''CREATE TABLE workflow_decisions (
                            request_id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES workflow_jobs(job_id),
                            attempt_id TEXT NOT NULL REFERENCES workflow_attempts(attempt_id),
                            subject TEXT NOT NULL, context_json TEXT NOT NULL, context_sha256 TEXT NOT NULL,
                            decision TEXT NOT NULL, answer_json TEXT, predecessor TEXT,
                            created_at REAL NOT NULL, expires_at REAL NOT NULL)''')
                        db.execute('PRAGMA user_version=2')
                    elif write and version == 2 and target == 1:
                        if db.execute('SELECT 1 FROM workflow_decisions LIMIT 1').fetchone():
                            raise WorkflowStoreError('downgrade_would_discard_decision_history')
                        db.execute('DROP TABLE workflow_decisions')
                        db.execute('PRAGMA user_version=1')
                    yield db
        except (sqlite3.Error, json.JSONDecodeError) as exc:
            raise WorkflowStoreError('workflow_database_unavailable') from exc

    @staticmethod
    def _initialize(db):
        for sql in (
            '''CREATE TABLE workflow_jobs (job_id TEXT PRIMARY KEY, intent_fingerprint TEXT NOT NULL,
                created_at TEXT NOT NULL, definition_json TEXT NOT NULL)''',
            '''CREATE TABLE workflow_attempts (attempt_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL REFERENCES workflow_jobs(job_id), ordinal INTEGER NOT NULL,
                status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, reason TEXT,
                UNIQUE(job_id,ordinal))''',
            '''CREATE TABLE workflow_runtime_events (job_id TEXT NOT NULL REFERENCES workflow_jobs(job_id),
                sequence INTEGER NOT NULL CHECK(sequence BETWEEN 1 AND 2048),
                attempt_id TEXT NOT NULL REFERENCES workflow_attempts(attempt_id),
                state_json TEXT NOT NULL, state_sha256 TEXT NOT NULL, PRIMARY KEY(job_id,sequence))''',
            '''CREATE TABLE workflow_events (job_id TEXT NOT NULL REFERENCES workflow_jobs(job_id),
                sequence INTEGER NOT NULL CHECK(sequence BETWEEN 1 AND 2048),
                attempt_id TEXT NOT NULL REFERENCES workflow_attempts(attempt_id), kind TEXT NOT NULL,
                payload_json TEXT NOT NULL, previous_sha256 TEXT, sha256 TEXT NOT NULL,
                PRIMARY KEY(job_id,sequence))''',
            '''CREATE TABLE workflow_stops (job_id TEXT PRIMARY KEY REFERENCES workflow_jobs(job_id),
                requested_at TEXT NOT NULL, sha256 TEXT NOT NULL)''',
        ):
            db.execute(sql)
        db.execute(f'PRAGMA application_id={APPLICATION_ID}')
        db.execute('PRAGMA user_version=1')

    def migrate(self, version):
        if type(version) is not int or version not in (1, 2):
            raise WorkflowStoreError('supported_workflow_schema_required')
        with self._transaction(write=True, schema_version=version):
            pass

    def create(self, definition, *, job_id=None):
        job_id = str(uuid4()) if job_id is None else identifier(job_id)
        raw = encoded(definition)
        if type(definition) is not dict or not 1 <= len(raw) <= 262144:
            raise WorkflowStoreError('bounded_workflow_definition_required')
        with self._transaction(write=True, minimum_schema=2) as db:
            if db.execute('SELECT COUNT(*) FROM workflow_jobs').fetchone()[0] >= 10000:
                raise WorkflowStoreError('workflow_history_job_limit')
            db.execute('INSERT INTO workflow_jobs VALUES (?,?,?,?)',
                (job_id, digest(definition), datetime.now(timezone.utc).isoformat(), raw))
        return job_id

    def open_attempt(self, job_id, intent_fingerprint, *, owner):
        identifier(job_id)
        if (type(owner) is not StudioTargetLock or not owner.held or owner.root != self.locks
                or owner.target != ('ServerStorage', 'Job_' + job_id.replace('-', '')) or owner.project != 'RobloxAI_WorkflowJob'):
            raise WorkflowStoreError('current_workflow_kernel_ownership_required')
        attempt = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._transaction(write=True, minimum_schema=2, existing_only=True) as db:
            job = db.execute('SELECT * FROM workflow_jobs WHERE job_id=?', (job_id,)).fetchone()
            if job is None or job['intent_fingerprint'] != intent_fingerprint or digest(json.loads(job['definition_json'])) != intent_fingerprint:
                raise WorkflowStoreError('workflow_intent_changed_or_unknown')
            if self._cancellation(db, job_id):
                raise WorkflowStoreError('durable_stop_blocks_workflow_restart')
            previous = db.execute('SELECT * FROM workflow_attempts WHERE job_id=? ORDER BY ordinal DESC LIMIT 1', (job_id,)).fetchone()
            ordinal = 1 if previous is None else previous['ordinal'] + 1
            if ordinal > 10:
                raise WorkflowStoreError('workflow_attempt_limit')
            if previous:
                if previous['status'] not in ('active', 'interrupted', 'awaiting_decision'):
                    raise WorkflowStoreError('terminal_workflow_cannot_restart')
                db.execute("UPDATE workflow_attempts SET status='interrupted',finished_at=? WHERE attempt_id=? AND status='active'", (now, previous['attempt_id']))
            db.execute('INSERT INTO workflow_attempts VALUES (?,?,?,?,?,?,?)', (attempt, job_id, ordinal, 'active', now, None, None))
        return attempt

    @staticmethod
    def _cancellation(db, job_id):
        row = db.execute('SELECT * FROM workflow_stops WHERE job_id=?', (job_id,)).fetchone()
        if row is not None and row['sha256'] != digest([job_id, row['requested_at'], 'operator_stop']):
            raise WorkflowStoreError('damaged_workflow_stop')
        return dict(row) if row else None

    def stop(self, job_id):
        identifier(job_id)
        with self._transaction(write=True, existing_only=True) as db:
            if not db.execute('SELECT 1 FROM workflow_jobs WHERE job_id=?', (job_id,)).fetchone():
                raise WorkflowStoreError('unknown_workflow_job')
            now = datetime.now(timezone.utc).isoformat()
            if not self._cancellation(db, job_id):
                db.execute('INSERT INTO workflow_stops VALUES (?,?,?)', (job_id, now, digest([job_id, now, 'operator_stop'])))
            return {'requested': True, 'job_id': job_id, 'quiescence_confirmed': False, 'can_authorize_execution': False}

    def cancelled(self, job_id):
        with self._transaction(write=False) as db:
            return self._cancellation(db, identifier(job_id)) is not None

    @staticmethod
    def _events(db, job_id):
        previous, result = None, []
        for row in db.execute('SELECT * FROM workflow_events WHERE job_id=? ORDER BY sequence', (job_id,)):
            payload = json.loads(row['payload_json'])
            check = [job_id, row['sequence'], row['attempt_id'], row['kind'], payload, previous]
            if (row['sequence'] != len(result) + 1 or row['previous_sha256'] != previous
                    or row['sha256'] != digest(check) or row['kind'] not in EVENT_KINDS):
                raise WorkflowStoreError('damaged_workflow_receipt_chain')
            result.append({**dict(row), 'payload': payload})
            previous = row['sha256']
        return result

    @classmethod
    def _append(cls, db, owner, kind, payload):
        if kind not in EVENT_KINDS or type(payload) is not dict or len(encoded(payload)) > 32768:
            raise WorkflowStoreError('bounded_registered_workflow_event_required')
        rows = cls._events(db, owner['job_id'])
        sequence, previous = len(rows) + 1, rows[-1]['sha256'] if rows else None
        if sequence > 2048:
            raise WorkflowStoreError('workflow_event_limit')
        value = digest([owner['job_id'], sequence, owner['attempt_id'], kind, payload, previous])
        db.execute('INSERT INTO workflow_events VALUES (?,?,?,?,?,?,?)',
            (owner['job_id'], sequence, owner['attempt_id'], kind, encoded(payload), previous, value))
        return value

    def append(self, attempt_id, kind, payload):
        with self._transaction(write=True, existing_only=True) as db:
            owner = self._runtime_owner(db, attempt_id)
            if self._cancellation(db, owner['job_id']):
                raise WorkflowStoreError('durable_stop_blocks_receipt_commit')
            return self._append(db, owner, kind, payload)

    def request_review(self, attempt_id, subject, context, *, predecessor=None, seconds=120):
        if subject not in ('plan', 'write', 'test', 'question') or type(seconds) is not int or not 1 <= seconds <= 600:
            raise WorkflowStoreError('bounded_registered_review_required')
        if type(context) is not dict or len(encoded(context)) > 32768:
            raise WorkflowStoreError('bounded_review_context_required')
        request_id, now = str(uuid4()), datetime.now(timezone.utc).timestamp()
        with self._transaction(write=True, minimum_schema=2, existing_only=True) as db:
            owner = self._runtime_owner(db, attempt_id)
            if self._cancellation(db, owner['job_id']):
                raise WorkflowStoreError('durable_stop_blocks_review')
            if predecessor is not None:
                old = db.execute('SELECT job_id FROM workflow_decisions WHERE request_id=?', (identifier(predecessor),)).fetchone()
                if old is None or old['job_id'] != owner['job_id']:
                    raise WorkflowStoreError('review_predecessor_mismatch')
            db.execute('INSERT INTO workflow_decisions VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                (request_id, owner['job_id'], attempt_id, subject, encoded(context), digest(context),
                 'pending', None, predecessor, now, now + seconds))
            self._append(db, owner, 'review_requested', {'request_id': request_id, 'subject': subject,
                                                        'context_sha256': digest(context), 'predecessor': predecessor})
        return request_id

    def decide(self, request_id, *, confirmation, context_sha256, approve, answers=None):
        identifier(request_id)
        if type(approve) is not bool:
            raise WorkflowStoreError('explicit_review_decision_required')
        with self._transaction(write=True, minimum_schema=2, existing_only=True) as db:
            row = db.execute('SELECT * FROM workflow_decisions WHERE request_id=?', (request_id,)).fetchone()
            phrase = ('APPROVE ' if approve else 'REJECT ') + request_id + ' ' + context_sha256
            if (row is None or row['decision'] != 'pending' or row['context_sha256'] != context_sha256
                    or digest(json.loads(row['context_json'])) != context_sha256 or confirmation != phrase
                    or not row['created_at'] <= datetime.now(timezone.utc).timestamp() < row['expires_at']):
                raise WorkflowStoreError('current_exact_review_confirmation_required')
            owner = self._runtime_owner(db, row['attempt_id'])
            if self._cancellation(db, row['job_id']):
                raise WorkflowStoreError('durable_stop_blocks_decision')
            if answers is not None and (row['subject'] != 'question' or type(answers) is not dict
                    or not 1 <= len(answers) <= 12 or len(encoded(answers)) > 32768
                    or any(type(k) is not str or not 1 <= len(k) <= 64 or type(v) is not str
                           or not 1 <= len(v) <= 2000 for k, v in answers.items())):
                raise WorkflowStoreError('bounded_question_answers_required')
            decision = 'approved' if approve else 'rejected'
            db.execute('UPDATE workflow_decisions SET decision=?,answer_json=? WHERE request_id=?',
                (decision, encoded(answers) if answers is not None else None, request_id))
            self._append(db, owner, 'decision', {'request_id': request_id, 'context_sha256': context_sha256,
                                               'decision': decision, 'answers_sha256': digest(answers) if answers else None})
        # This receipt is provenance, not a restored ApprovalService grant.
        return {'request_id': request_id, 'decision': decision, 'can_authorize_execution': False}

    def finish_attempt(self, attempt_id, status, *, reason):
        if status not in STATUSES - {'active'} or type(reason) is not str or not re.fullmatch('[a-z0-9_]{1,120}', reason):
            raise WorkflowStoreError('bounded_workflow_outcome_required')
        with self._transaction(write=True, existing_only=True) as db:
            owner = self._runtime_owner(db, attempt_id)
            if self._cancellation(db, owner['job_id']):
                status, reason = 'cancelled', 'operator_cancelled'
            if status == 'completed':
                events = self._events(db, owner['job_id'])
                if not events or events[-1]['kind'] != 'completed' or events[-1]['attempt_id'] != attempt_id:
                    raise WorkflowStoreError('durable_current_completion_receipt_required')
            db.execute('UPDATE workflow_attempts SET status=?,finished_at=?,reason=? WHERE attempt_id=?',
                (status, datetime.now(timezone.utc).isoformat(), reason, attempt_id))

    def complete(self, attempt_id, payload):
        """Commit the final receipt, runtime and attempt together against stop."""
        with self._transaction(write=True, existing_only=True) as db:
            owner = self._runtime_owner(db, attempt_id)
            state = self._runtime_read(db, owner['job_id'])
            now = self._runtime_now()
            if (self._cancellation(db, owner['job_id']) or state is None
                    or state['attempt_id'] != attempt_id or state['phase'] != 'running'):
                raise WorkflowStoreError('live_current_workflow_completion_required')
            self._runtime_live(state, now)
            receipt = self._append(db, owner, 'completed', payload)
            state.update(kind='phase', phase='completed', sequence=state['sequence'] + 1,
                         previous_sha256=state.pop('state_sha256'), last_seen_at=now)
            self._runtime_append(db, state)
            db.execute("UPDATE workflow_attempts SET status='completed',finished_at=?,reason='workflow_verified' WHERE attempt_id=?",
                       (datetime.now(timezone.utc).isoformat(), attempt_id))
        return receipt

    def get(self, job_id):
        with self._transaction(write=False) as db:
            job = db.execute('SELECT * FROM workflow_jobs WHERE job_id=?', (identifier(job_id),)).fetchone()
            if job is None:
                raise WorkflowStoreError('unknown_workflow_job')
            definition = json.loads(job['definition_json'])
            if digest(definition) != job['intent_fingerprint']:
                raise WorkflowStoreError('damaged_workflow_definition')
            events = self._events(db, job_id)
            attempts = [dict(row) for row in db.execute('SELECT * FROM workflow_attempts WHERE job_id=? ORDER BY ordinal', (job_id,))]
            decisions = []
            if db.execute('PRAGMA user_version').fetchone()[0] >= 2:
                for row in db.execute('SELECT * FROM workflow_decisions WHERE job_id=? ORDER BY created_at', (job_id,)):
                    context = json.loads(row['context_json'])
                    requests = [event for event in events if event['kind'] == 'review_requested'
                                and event['payload'].get('request_id') == row['request_id']]
                    decisions_for_request = [event for event in events if event['kind'] == 'decision'
                                             and event['payload'].get('request_id') == row['request_id']]
                    answers = json.loads(row['answer_json']) if row['answer_json'] is not None else None
                    valid = (digest(context) == row['context_sha256'] and row['subject'] in ('plan', 'write', 'test', 'question')
                             and row['decision'] in ('pending', 'approved', 'rejected') and len(requests) == 1
                             and requests[0]['attempt_id'] == row['attempt_id']
                             and requests[0]['payload'].get('subject') == row['subject']
                             and requests[0]['payload'].get('context_sha256') == row['context_sha256']
                             and requests[0]['payload'].get('predecessor') == row['predecessor'])
                    if row['decision'] == 'pending':
                        valid = valid and not decisions_for_request and answers is None
                    else:
                        valid = valid and len(decisions_for_request) == 1
                        if decisions_for_request:
                            saved = decisions_for_request[0]
                            valid = valid and saved['attempt_id'] == row['attempt_id']
                            valid = valid and saved['payload'].get('decision') == row['decision']
                            valid = valid and saved['payload'].get('context_sha256') == row['context_sha256']
                            valid = valid and saved['payload'].get('answers_sha256') == (digest(answers) if answers else None)
                    if not valid:
                        raise WorkflowStoreError('damaged_workflow_review_context')
                    decisions.append(dict(row) | {'context': context, 'can_authorize_execution': False})
            runtime = self._runtime_read(db, job_id)
            return {'job_id': job_id, 'intent_fingerprint': job['intent_fingerprint'], 'definition': definition,
                    'events': events, 'attempts': attempts, 'decisions': decisions,
                    'runtime': self._runtime_public(runtime, self._runtime_now()) if runtime else None,
                    'cancelled': self._cancellation(db, job_id) is not None, 'can_authorize_execution': False}
