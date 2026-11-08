# ============================================================================
# ROBLOXAI | DURABLE INSPECTION STEP STATE
# File: server/app/storage/inspection_schedule_store.py
# Purpose: Bind scheduled starts and verified checkpoints to an owned run.
# ============================================================================

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import re

from app.services.dependency_scheduler import ScheduledStep, checked_steps, is_digest


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _error(message):
    from app.storage.inspection_checkpoint_store import InspectionCheckpointError
    return InspectionCheckpointError(message)


class InspectionScheduleStoreMixin:
    """Schema 12 stores source-free metadata, never executable capabilities."""

    @staticmethod
    def _upgrade_schedules(db):
        db.execute('''CREATE TABLE inspection_schedules (
            run_id TEXT PRIMARY KEY REFERENCES inspection_runs(run_id),
            definition_json TEXT NOT NULL, definition_sha256 TEXT NOT NULL
        )''')
        db.execute('''CREATE TABLE inspection_schedule_events (
            run_id TEXT NOT NULL REFERENCES inspection_schedules(run_id),
            sequence INTEGER NOT NULL CHECK(sequence BETWEEN 1 AND 128),
            event_json TEXT NOT NULL, event_sha256 TEXT NOT NULL,
            PRIMARY KEY(run_id, sequence)
        )''')
        db.execute('PRAGMA user_version = 12')

    @staticmethod
    def _downgrade_schedules(db):
        if db.execute('SELECT 1 FROM inspection_schedules LIMIT 1').fetchone():
            raise _error('Downgrade would discard durable step-state history.')
        db.execute('DROP TABLE inspection_schedule_events')
        db.execute('DROP TABLE inspection_schedules')
        db.execute('PRAGMA user_version = 11')

    @staticmethod
    def _schedule_definition(value):
        if (type(value) is not dict or set(value) != {'schema', 'plan_fingerprint', 'steps'}
                or type(value['schema']) is not int or value['schema'] != 1
                or not is_digest(value['plan_fingerprint']) or type(value['steps']) is not list):
            raise ValueError('Invalid schedule definition')
        rows = []
        for row in value['steps']:
            if (type(row) is not dict or set(row) != {'id', 'kind', 'depends_on'}
                    or type(row['depends_on']) is not list):
                raise ValueError('Invalid scheduled step')
            rows.append(ScheduledStep(row['id'], row['kind'], tuple(row['depends_on'])))
        return checked_steps(tuple(rows))

    def _schedule_read(self, db, run_id):
        if db.execute('PRAGMA user_version').fetchone()[0] < 12:
            return None
        row = db.execute('SELECT * FROM inspection_schedules WHERE run_id = ?', (run_id,)).fetchone()
        if row is None:
            return None
        try:
            definition = json.loads(row['definition_json'])
            steps = self._schedule_definition(definition)
            if sha256(_json(definition).encode('ascii')).hexdigest() != row['definition_sha256']:
                raise ValueError('Definition digest differs')
            run = db.execute('SELECT * FROM inspection_runs WHERE run_id = ?', (run_id,)).fetchone()
            if run['plan_fingerprint'] != definition['plan_fingerprint']:
                raise ValueError('Plan binding differs')
            states = {s.id: {'id': s.id, 'kind': s.kind, 'depends_on': list(s.depends_on),
                             'state': 'pending', 'started': False, 'manifest_fingerprint': None} for s in steps}
            evidence = {row['step_id']: {**dict(row), 'evidence_kind': 'inspect'} for row in db.execute(
                'SELECT * FROM inspection_steps WHERE run_id = ?', (run_id,))}
            evidence.update(self._review_evidence(db, run_id))
            sequence, previous = 0, None
            active = None
            for event_row in db.execute('SELECT * FROM inspection_schedule_events WHERE run_id = ? ORDER BY sequence', (run_id,)):
                event = json.loads(event_row['event_json'])
                keys = {'run_id', 'sequence', 'previous_sha256', 'step_id', 'state',
                        'manifest_fingerprint', 'reason', 'recorded_at'}
                digest = sha256(_json(event).encode('ascii')).hexdigest()
                if (type(event) is not dict or set(event) != keys or event['run_id'] != run_id
                        or type(event['sequence']) is not int
                        or event['sequence'] != sequence + 1 or event_row['sequence'] != event['sequence']
                        or event['previous_sha256'] != previous or digest != event_row['event_sha256']):
                    raise ValueError('Invalid schedule event')
                timestamp = datetime.fromisoformat(event['recorded_at'])
                if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                    raise ValueError('Missing event timezone')
                step = states[event['step_id']]
                state, reason = event['state'], event['reason']
                if reason is not None and (type(reason) is not str or not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', reason)):
                    raise ValueError('Invalid stop reason')
                if state == 'running':
                    if (active is not None or step['state'] != 'pending' or event['manifest_fingerprint'] is not None
                            or reason is not None or not all(states[d]['state'] == 'verified' for d in step['depends_on'])):
                        raise ValueError('Step start lacks current prerequisites')
                    active, step['started'] = step['id'], True
                elif state == 'verified':
                    saved = evidence.get(step['id'])
                    if (active != step['id'] or step['state'] != 'running' or saved is None
                            or saved['evidence_kind'] != step['kind']
                            or not is_digest(event['manifest_fingerprint']) or reason is not None
                            or event['manifest_fingerprint'] != saved['manifest_fingerprint']
                            or event['recorded_at'] != saved['recorded_at']):
                        raise ValueError('Verification lacks matching checkpoint')
                    step['manifest_fingerprint'], active = event['manifest_fingerprint'], None
                elif state in {'blocked', 'failed', 'cancelled', 'budget_exhausted'}:
                    if step['state'] not in {'pending', 'running'} or event['manifest_fingerprint'] is not None:
                        raise ValueError('Invalid terminal step state')
                    if active == step['id']:
                        active = None
                else:
                    raise ValueError('Unknown step state')
                step['state'] = state
                sequence, previous = event['sequence'], digest
            verified = {key: value['manifest_fingerprint'] for key, value in states.items() if value['state'] == 'verified'}
            if set(evidence) != set(verified):
                raise ValueError('Checkpoint and step-state history differ')
            return {'definition': definition, 'definition_sha256': row['definition_sha256'],
                    'steps': list(states.values()), 'sequence': sequence, 'last_event_sha256': previous}
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise _error('Durable step-state history is damaged.') from exc

    def _schedule_public(self, db, run_id):
        state = self._schedule_read(db, run_id)
        if state is None:
            return None
        return {**state, 'historical_only': True, 'can_authorize_execution': False,
                'requires_fresh_verification_on_resume': True}

    def _require_schedule_live(self, db, run_id, *, allow_questions=False):
        self._assert_active_run_owner(db, run_id)
        self._require_live_run(db, run_id)
        row = db.execute('''SELECT r.status, a.attempt_id, a.job_id FROM inspection_runs r
            JOIN inspection_job_attempts a ON a.run_id = r.run_id WHERE r.run_id = ?''', (run_id,)).fetchone()
        if row is None or row['status'] != 'unfinished':
            raise _error('Scheduling requires an unfinished owned inspection run.')
        questions = db.execute('SELECT open_questions_json FROM inspection_job_state WHERE run_id = ?', (run_id,)).fetchone()
        if not allow_questions and questions is not None and json.loads(questions[0]):
            raise _error('Unresolved operator questions prevent starting scheduled work.')
        runtime = self._runtime_read(db, row['job_id'])
        if runtime is None or runtime['attempt_id'] != row['attempt_id']:
            raise _error('Durable scheduling requires the current cumulative runtime.')
        self._runtime_live(runtime, self._runtime_now())

    @staticmethod
    def _schedule_append(db, run_id, state, step_id, status, *, manifest=None, reason=None, recorded_at=None):
        event = {'run_id': run_id, 'sequence': state['sequence'] + 1,
                 'previous_sha256': state['last_event_sha256'], 'step_id': step_id,
                 'state': status, 'manifest_fingerprint': manifest, 'reason': reason,
                 'recorded_at': recorded_at or datetime.now(timezone.utc).isoformat()}
        encoded = _json(event)
        db.execute('INSERT INTO inspection_schedule_events VALUES (?, ?, ?, ?)', (
            run_id, event['sequence'], encoded, sha256(encoded.encode('ascii')).hexdigest()))

    def schedule_begin(self, run_id, definition):
        self._schedule_definition(definition)
        with self._transaction(write=True, minimum_schema=12, existing_only=True) as db:
            self._require_schedule_live(db, run_id, allow_questions=True)
            run = db.execute('SELECT plan_fingerprint FROM inspection_runs WHERE run_id = ?', (run_id,)).fetchone()
            if run['plan_fingerprint'] != definition['plan_fingerprint']:
                raise _error('Schedule does not match the current registered plan.')
            if db.execute('SELECT 1 FROM inspection_steps WHERE run_id = ?', (run_id,)).fetchone():
                raise _error('Schedule must be registered before completed work.')
            encoded = _json(definition)
            db.execute('INSERT INTO inspection_schedules VALUES (?, ?, ?)', (
                run_id, encoded, sha256(encoded.encode('ascii')).hexdigest()))

    def schedule_start(self, run_id, step_id, *, kind='inspect'):
        if kind not in {'inspect', 'review'}:
            raise _error('No supported operation adapter for this step kind.')
        with self._transaction(write=True, minimum_schema=13 if kind == 'review' else 12, existing_only=True) as db:
            self._require_schedule_live(db, run_id)
            state = self._schedule_read(db, run_id)
            if state is None:
                raise _error('Schedule is unavailable.')
            candidate = next((s for s in state['steps'] if s['state'] != 'verified'), None)
            if (candidate is None or candidate['id'] != step_id or candidate['kind'] != kind
                    or candidate['state'] != 'pending'
                    or any(s['state'] == 'running' for s in state['steps'])
                    or not all(next(s for s in state['steps'] if s['id'] == dep)['state'] == 'verified'
                               for dep in candidate['depends_on'])):
                raise _error('Step is unsupported, already started, or not dependency-ready.')
            self._schedule_append(db, run_id, state, step_id, 'running')

    def _schedule_before_save(self, db, run_id, step):
        state = self._schedule_read(db, run_id)
        if state is not None:
            self._require_schedule_live(db, run_id)
            row = next((s for s in state['steps'] if s['id'] == step.step_id), None)
            if (row is None or row['kind'] != 'inspect' or row['state'] != 'running' or not is_digest(step.manifest_fingerprint)
                    or state['definition']['plan_fingerprint'] != step.plan_fingerprint):
                raise _error('Verified checkpoint lacks a matching started step.')
        return state

    def _schedule_commit_verified(self, db, run_id, step, state):
        if state is not None:
            self._schedule_append(db, run_id, state, step.step_id, 'verified',
                                  manifest=step.manifest_fingerprint, recorded_at=step.recorded_at.isoformat())

    def _schedule_close(self, db, run_id, result):
        state = self._schedule_read(db, run_id)
        if state is None:
            return
        if result.status == 'completed':
            current = {s.step_id: s.manifest_fingerprint for s in result.completions}
            current.update({s.step_id: s.manifest_fingerprint for s in result.operation_completions})
            if (len(current) != len(state['steps'])
                    or any(s['state'] != 'verified' or current.get(s['id']) != s['manifest_fingerprint']
                           for s in state['steps'])):
                raise _error('Completed schedule lacks every verified step receipt.')
            return
        step = next((s for s in state['steps'] if s['id'] == result.stopped_at and s['state'] != 'verified'), None)
        if step is not None and step['state'] in {'pending', 'running'}:
            self._schedule_append(db, run_id, state, step['id'], result.status, reason=result.reason)
