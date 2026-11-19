# ============================================================================
# ROBLOXAI | INSPECTION ADAPTER FOR SHARED JOB RUNTIME
# File: server/app/storage/inspection_runtime_store.py
# Purpose: Persist source-free lifecycle and reservations before dispatch.
# ============================================================================

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import re

from app.services.job_runtime import JobRuntimeBudgetError, JobRuntimeLimits


PHASES = frozenset({'planning', 'running', 'awaiting_decision', 'interrupted',
                    'completed', 'blocked', 'failed', 'cancelled', 'budget_exhausted'})
TERMINAL = PHASES - {'planning', 'running', 'awaiting_decision', 'interrupted'}
MAX_EVENTS = 2048


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def _error(message):
    # Local import avoids a storage mixin/checkpoint-store import cycle.
    from app.storage.inspection_checkpoint_store import InspectionCheckpointError
    return InspectionCheckpointError(message)


class InspectionRuntimeStoreMixin:
    """Schema 11 adapter; callers still hold the existing job ownership lock.

    Every reservation and phase change appends an immutable source-free event.
    SQLite serializes competing reservations, stop records and owner changes.
    Hash chaining detects inconsistent history, not a hostile machine owner.
    """

    # Trusted class-level storage adapters only. General jobs reuse the exact
    # reservation/validation engine in their own database; no model input can
    # select a SQL identifier, ledger, owner or schema version.
    _runtime_event_table = 'inspection_runtime_events'
    _runtime_job_table = 'inspection_jobs'
    _runtime_attempt_table = 'inspection_job_attempts'
    _runtime_min_schema = 11

    @staticmethod
    def _upgrade_runtime(db):
        db.execute('''CREATE TABLE inspection_runtime_events (
            job_id TEXT NOT NULL REFERENCES inspection_jobs(job_id),
            sequence INTEGER NOT NULL CHECK(sequence BETWEEN 1 AND 2048),
            attempt_id TEXT NOT NULL REFERENCES inspection_job_attempts(attempt_id),
            state_json TEXT NOT NULL, state_sha256 TEXT NOT NULL,
            PRIMARY KEY(job_id, sequence)
        )''')
        db.execute('PRAGMA user_version = 11')

    @staticmethod
    def _downgrade_runtime(db):
        if db.execute('SELECT 1 FROM inspection_runtime_events LIMIT 1').fetchone():
            raise _error('Downgrade would discard cumulative job runtime history.')
        db.execute('DROP TABLE inspection_runtime_events')
        db.execute('PRAGMA user_version = 10')

    @classmethod
    def _runtime_owner(cls, db, attempt_id):
        owner = db.execute(f'''SELECT a.*, j.intent_fingerprint FROM {cls._runtime_attempt_table} a
            JOIN {cls._runtime_job_table} j ON j.job_id = a.job_id WHERE a.attempt_id = ?''', (attempt_id,)).fetchone()
        if owner is None or owner['status'] != 'active' or db.execute(
            f'SELECT MAX(ordinal) FROM {cls._runtime_attempt_table} WHERE job_id = ?', (owner['job_id'],)
        ).fetchone()[0] != owner['ordinal']:
            raise _error('Runtime requires the current active job attempt.')
        return owner

    @classmethod
    def _runtime_read(cls, db, job_id):
        if db.execute('PRAGMA user_version').fetchone()[0] < cls._runtime_min_schema:
            return None
        job = db.execute(f'SELECT intent_fingerprint FROM {cls._runtime_job_table} WHERE job_id = ?', (job_id,)).fetchone()
        previous = None
        for row in db.execute(f'SELECT * FROM {cls._runtime_event_table} WHERE job_id = ? ORDER BY sequence', (job_id,)):
            try:
                state = json.loads(row['state_json'])
                limits = JobRuntimeLimits(**state['limits'])
                expected = sha256(_json(state).encode('ascii')).hexdigest()
                prior_sha = previous['state_sha256'] if previous else None
                valid = (expected == row['state_sha256'] and state['job_id'] == job_id
                         and state['intent_fingerprint'] == job['intent_fingerprint']
                         and state['attempt_id'] == row['attempt_id']
                         and state['sequence'] == row['sequence'] == (previous['sequence'] + 1 if previous else 1)
                         and state['previous_sha256'] == prior_sha and state['phase'] in PHASES
                         and state['kind'] in {'begin', 'phase', 'actions', 'model', 'retry'}
                         and all(type(state[k]) in (int, float) and math.isfinite(state[k])
                                 for k in ('created_at', 'deadline_at', 'last_seen_at'))
                         and state['deadline_at'] == state['created_at'] + limits.seconds
                         and state['created_at'] <= state['last_seen_at'])
                for key, cap in (('actions_reserved', limits.actions), ('model_calls', limits.model_calls),
                                 ('output_tokens_reserved', limits.output_tokens),
                                 ('input_characters_reserved', limits.input_characters)):
                    valid = valid and type(state[key]) is int and 0 <= state[key] <= cap
                    if previous:
                        valid = valid and state[key] >= previous[key]
                retries = state['retries']
                valid = valid and type(retries) is dict and len(retries) <= 500
                valid = valid and all(re.fullmatch(r'S[1-9][0-9]{0,3}', key)
                                      and type(value) is int and 1 <= value <= limits.retries_per_step
                                      for key, value in retries.items())
                if previous:
                    valid = valid and all(state[key] == previous[key]
                                          for key in ('limits', 'created_at', 'deadline_at'))
                    valid = valid and state['last_seen_at'] >= previous['last_seen_at']
                    valid = valid and all(retries.get(key, 0) >= value for key, value in previous['retries'].items())
                if not valid:
                    raise ValueError('Invalid runtime event')
                previous = {**state, 'state_sha256': expected}
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise _error('Cumulative job runtime history is damaged.') from exc
        return previous

    @staticmethod
    def _runtime_now():
        return datetime.now(timezone.utc).timestamp()

    @staticmethod
    def _runtime_public(state, now):
        return {key: state[key] for key in (
            'job_id', 'attempt_id', 'limits', 'sequence', 'phase', 'actions_reserved',
            'model_calls', 'output_tokens_reserved', 'input_characters_reserved', 'retries',
            'created_at', 'deadline_at', 'state_sha256',
        )} | {'remaining_seconds': max(0.0, state['deadline_at'] - now),
             'input_accounting': 'unicode_characters_not_tokens',
             'deadline_includes_downtime': True, 'can_authorize_execution': False,
             'quiescence_confirmed': False}

    @classmethod
    def _runtime_append(cls, db, state):
        if state['sequence'] > MAX_EVENTS:
            raise JobRuntimeBudgetError('job_event_limit')
        encoded = _json(state)
        digest = sha256(encoded.encode('ascii')).hexdigest()
        db.execute(f'INSERT INTO {cls._runtime_event_table} VALUES (?, ?, ?, ?, ?)', (
            state['job_id'], state['sequence'], state['attempt_id'], encoded, digest,
        ))
        return {**state, 'state_sha256': digest}

    def runtime_begin(self, attempt_id, limits):
        limits = JobRuntimeLimits(**limits)
        with self._transaction(write=True, minimum_schema=self._runtime_min_schema, existing_only=True) as db:
            owner = self._runtime_owner(db, attempt_id)
            if self._cancellation(db, owner['job_id']) is not None:
                from app.storage.inspection_checkpoint_store import InspectionJobStopped
                raise InspectionJobStopped('A durable operator stop prevents runtime work.')
            state = self._runtime_read(db, owner['job_id'])
            now = self._runtime_now()
            if type(now) not in (int, float) or not math.isfinite(now):
                raise JobRuntimeBudgetError('job_clock_invalid')
            if state is None:
                if owner['ordinal'] != 1:
                    raise _error('Cannot retrofit cumulative limits onto historical attempts.')
                state = {'job_id': owner['job_id'], 'intent_fingerprint': owner['intent_fingerprint'],
                         'limits': limits.__dict__, 'created_at': now, 'deadline_at': now + limits.seconds,
                         'last_seen_at': now, 'actions_reserved': 0, 'model_calls': 0,
                         'output_tokens_reserved': 0, 'input_characters_reserved': 0, 'retries': {},
                         'sequence': 1, 'previous_sha256': None}
            else:
                if state['limits'] != limits.__dict__:
                    raise _error('Cumulative job limits differ from the original limits.')
                self._runtime_live(state, now)
                if state['phase'] in TERMINAL:
                    raise _error('A terminal runtime cannot be restarted.')
                if state['attempt_id'] == attempt_id:
                    raise _error('Runtime is already bound to this attempt.')
                previous_sha = state.pop('state_sha256')
                state.update(sequence=state['sequence'] + 1, previous_sha256=previous_sha)
            state.update(attempt_id=attempt_id, phase='planning', kind='begin', last_seen_at=now)
            state = self._runtime_append(db, state)
            return self._runtime_public(state, now)

    @staticmethod
    def _runtime_live(state, now):
        if not math.isfinite(now) or now < state['last_seen_at']:
            raise JobRuntimeBudgetError('job_clock_invalid')
        if now >= state['deadline_at']:
            raise JobRuntimeBudgetError('job_deadline_exhausted')

    def runtime_update(self, attempt_id, kind, **values):
        shapes = {'check': set(), 'model': {'count', 'output_tokens'}, 'actions': {'count'},
                  'retry': {'step_id'}, 'phase': {'phase'}}
        if type(kind) is not str or kind not in shapes or set(values) != shapes[kind]:
            raise ValueError('Invalid runtime event fields')
        if kind == 'phase' and type(values['phase']) is not str:
            raise ValueError('Invalid runtime transition')
        with self._transaction(write=True, minimum_schema=self._runtime_min_schema, existing_only=True) as db:
            owner = self._runtime_owner(db, attempt_id)
            state = self._runtime_read(db, owner['job_id'])
            if state is None or state['attempt_id'] != attempt_id:
                raise _error('Runtime is not bound to the current attempt.')
            now = self._runtime_now()
            if type(now) not in (int, float) or not math.isfinite(now):
                raise JobRuntimeBudgetError('job_clock_invalid')
            closing = kind == 'phase' and values.get('phase') in TERMINAL | {'interrupted', 'awaiting_decision'}
            cancelled = self._cancellation(db, owner['job_id']) is not None
            if cancelled and not closing:
                from app.storage.inspection_checkpoint_store import InspectionJobStopped
                raise InspectionJobStopped('A durable operator stop prevents runtime work.')
            if cancelled:
                values = {'phase': 'cancelled'}
            if not closing:
                self._runtime_live(state, now)
                if state['phase'] in TERMINAL | {'awaiting_decision', 'interrupted'}:
                    raise _error('The attempt runtime is already stopped.')
            if kind == 'check':
                return self._runtime_public(state, now)
            limits = JobRuntimeLimits(**state['limits'])
            if kind in {'model', 'actions'}:
                count = values.get('count')
                if type(count) is not int or count < (0 if kind == 'model' else 1):
                    raise ValueError('Invalid reservation count')
                if kind == 'actions':
                    if state['actions_reserved'] + count > limits.actions:
                        raise JobRuntimeBudgetError('job_action_budget_exhausted')
                    state['actions_reserved'] += count
                else:
                    output = values.get('output_tokens')
                    if type(output) is not int or output < 1:
                        raise ValueError('Invalid output reservation')
                    if state['model_calls'] + 1 > limits.model_calls:
                        raise JobRuntimeBudgetError('job_model_call_budget_exhausted')
                    if state['output_tokens_reserved'] + output > limits.output_tokens:
                        raise JobRuntimeBudgetError('job_output_budget_exhausted')
                    if state['input_characters_reserved'] + count > limits.input_characters:
                        raise JobRuntimeBudgetError('job_input_budget_exhausted')
                    state['model_calls'] += 1
                    state['output_tokens_reserved'] += output
                    state['input_characters_reserved'] += count
            elif kind == 'retry':
                step = values.get('step_id')
                if type(step) is not str or not re.fullmatch(r'S[1-9][0-9]{0,3}', step):
                    raise ValueError('Invalid retry step')
                used = state['retries'].get(step, 0)
                if step not in state['retries'] and len(state['retries']) >= 500:
                    raise JobRuntimeBudgetError('job_retry_step_limit')
                if used >= limits.retries_per_step:
                    raise JobRuntimeBudgetError('job_retry_budget_exhausted')
                state['retries'][step] = used + 1
            elif kind == 'phase':
                phase = values.get('phase')
                if phase not in PHASES or phase == 'planning':
                    raise ValueError('Invalid runtime transition')
                if state['phase'] in TERMINAL and phase != state['phase']:
                    raise _error('A terminal runtime cannot be reopened.')
                state['phase'] = phase
            else:
                raise ValueError('Unknown runtime event')
            state.update(kind=kind, sequence=state['sequence'] + 1,
                         previous_sha256=state.pop('state_sha256'),
                         last_seen_at=max(now, state['last_seen_at']))
            state = self._runtime_append(db, state)
            return self._runtime_public(state, now)
