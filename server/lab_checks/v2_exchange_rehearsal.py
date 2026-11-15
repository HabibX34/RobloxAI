# ============================================================================
# ROBLOXAI | DURABLE V2 OFFER AND RESULT REHEARSAL
# File: server/lab_checks/v2_exchange_rehearsal.py
# Purpose: Correlate inert fixture exchanges with durable delivery uncertainty.
# Notes: Synthetic peers only. No approvals, leases, editor calls or readback.
# ============================================================================

from contextlib import closing
from hashlib import sha256
import hmac
import math
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import threading
import time
from uuid import uuid4

from app.services.v2_connection_evidence import checked_directory, checked_uuid
from app.tools.v2_session_prototype import decode
from offline_checks import v2_live_protocol_design as design


PROTOCOL = 'robloxai-v2-exchange-rehearsal-1'
JOURNAL_NAME = 'v2_exchange_rehearsal.sqlite'
BASE = ('protocol', 'kind')
CONTEXT = design.CONTEXT
IDENTITY = design.IDENTITY
FIELDS = {
    'hello': BASE + ('plugin_nonce', 'pair_challenge'),
    'poll': BASE + CONTEXT + ('seq',),
    'receipt': BASE + CONTEXT + IDENTITY + ('seq',),
    'result': BASE + CONTEXT + IDENTITY + ('seq', 'outcome', 'observed_sha256'),
    'disconnect': BASE + CONTEXT + ('seq',),
}
FLAGS = {'simulation_only': True, 'commands_enabled': False,
         'can_deliver_commands': False, 'permits_studio_mutation': False,
         'production_writes_enabled': False, 'native_gate_accepted': False,
         'independently_attested': False, 'atomic_crash_fence_proven': False}
IMMUTABLE = CONTEXT + IDENTITY + ('target', 'expected_sha256', 'proposed_sha256')
EVENT_KEYS = (*IMMUTABLE, 'schema', 'state', 'wire_sequence', 'outcome',
              'observed_sha256', 'reason', 'previous_sha256', 'event_sha256')
STATES = {'offer_intent': 'receipt_recorded', 'receipt_recorded': 'result_reported'}


class ExchangeRehearsalError(RuntimeError):
    """Fixed reason codes only. Peer data and credentials stay private."""


def _hash(value):
    return sha256(design.canonical(value).encode('ascii')).hexdigest()


def _fixture_offer(context, identity, *, target=design.TARGETS[0], sequence=1):
    offer = next(frame for frame in design.fixture_frames() if frame['kind'] == 'offer')
    offer.update(context)
    offer.update(identity)
    offer['target'] = target
    offer['seq'] = sequence
    offer['binding_sha256'] = design.binding_digest(offer)
    design.decode_proposal(design.canonical(offer).encode('ascii'))
    return offer


def _validate_events(events):
    if len(events) > 4:
        raise ExchangeRehearsalError('journal_event_limit')
    previous = None
    for event in events:
        if type(event) is not dict or set(event) != set(EVENT_KEYS):
            raise ExchangeRehearsalError('invalid_journal_event')
        if event['schema'] != 'robloxai-v2-rehearsal-event-v1':
            raise ExchangeRehearsalError('invalid_journal_schema')
        for name in CONTEXT + IDENTITY[:-1]:
            checked_uuid(event[name])
        if (type(event['wire_sequence']) is not int or not 1 <= event['wire_sequence'] <= 4
                or event['target'] not in design.TARGETS):
            raise ExchangeRehearsalError('invalid_journal_scope_or_sequence')
        offer = _fixture_offer({key: event[key] for key in CONTEXT},
                               {key: event[key] for key in IDENTITY[:-1]}, target=event['target'])
        if any(event[key] != offer[key] for key in IMMUTABLE):
            raise ExchangeRehearsalError('journal_fixture_binding_mismatch')
        material = {key: value for key, value in event.items() if key != 'event_sha256'}
        if event['event_sha256'] != _hash(material):
            raise ExchangeRehearsalError('journal_event_digest_mismatch')
        if previous is None:
            valid = (event['state'] == 'offer_intent' and event['wire_sequence'] == 1
                     and event['previous_sha256'] is None)
        else:
            if event['state'] == 'unknown':
                transition_matches = event['wire_sequence'] in (previous['wire_sequence'], previous['wire_sequence'] + 1)
            else:
                transition_matches = (event['state'] == STATES.get(previous['state'])
                                      and event['wire_sequence'] == previous['wire_sequence'] + 1)
            valid = (all(event[key] == previous[key] for key in IMMUTABLE)
                     and event['previous_sha256'] == previous['event_sha256']
                     and previous['state'] != 'unknown' and transition_matches)
        reasons = {'offer_intent': ('offer_prepared',), 'receipt_recorded': ('peer_receipt',),
                   'result_reported': ('peer_result',), 'unknown': ('closed', 'fault')}
        if not valid or event['reason'] not in reasons.get(event['state'], ()):
            raise ExchangeRehearsalError('journal_transition_mismatch')
        if event['state'] in ('offer_intent', 'receipt_recorded'):
            if event['outcome'] is not None or event['observed_sha256'] is not None:
                raise ExchangeRehearsalError('premature_result_claim')
        elif event['state'] == 'result_reported':
            observation = {key: offer[key] for key in design.BASE + CONTEXT + IDENTITY}
            observation.update(kind='result', seq=event['wire_sequence'],
                               outcome=event['outcome'], observed_sha256=event['observed_sha256'])
            frame = design.decode_proposal(design.canonical(observation).encode('ascii'))
            parsed_offer = design.decode_proposal(design.canonical(offer).encode('ascii'))
            if design.correlate_proposal(parsed_offer, frame, expected_seq=event['wire_sequence']).status != 'local_guard_match':
                raise ExchangeRehearsalError('journal_result_binding_mismatch')
        elif (event['outcome'], event['observed_sha256']) != (previous['outcome'], previous['observed_sha256']):
            raise ExchangeRehearsalError('journal_result_history_changed')
        previous = event
    return events


def _load_events(database):
    if (database.execute('PRAGMA user_version').fetchone()[0] != 1
            or database.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() != [('events',)]
            or [(row[1], row[2]) for row in database.execute('PRAGMA table_info(events)')]
            != [('position', 'INTEGER'), ('payload', 'TEXT')]):
        raise ExchangeRehearsalError('unsupported_journal')
    rows = database.execute('SELECT position,payload FROM events ORDER BY position LIMIT 5').fetchall()
    if [row[0] for row in rows] != list(range(1, len(rows) + 1)):
        raise ExchangeRehearsalError('journal_event_gap')
    return _validate_events([decode(row[1].encode('ascii')) for row in rows])


def _journal_path(directory):
    path = checked_directory(directory) / JOURNAL_NAME
    for candidate in (path, *(Path(str(path) + suffix) for suffix in ('-journal', '-wal', '-shm'))):
        if candidate.is_symlink():
            raise ExchangeRehearsalError('linked_journal_refused')
        if candidate.exists() and (not stat.S_ISREG(candidate.stat().st_mode)
                                   or candidate.stat().st_nlink != 1 or candidate.stat().st_size > 65536):
            raise ExchangeRehearsalError('regular_bounded_journal_required')
    if any(Path(str(path) + suffix).exists() for suffix in ('-journal', '-wal', '-shm')):
        raise ExchangeRehearsalError('journal_recovery_or_owner_review_required')
    return path


class ExchangeJournal:
    """One owned SQLite history, with no migration or resolution operation.

    Offer intent commits with FULL synchronization before it can be returned.
    Any prior event blocks another exchange, including a reported result.
    """

    def __init__(self, directory):
        self._mutex = threading.RLock()
        self._database = None
        path = _journal_path(directory)
        if path.exists():
            if audit_exchange(directory)['quarantined']:
                raise ExchangeRehearsalError('prior_exchange_quarantined')
        else:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
        try:
            database = sqlite3.connect(path, timeout=0, check_same_thread=False, isolation_level=None)
            self._database = database
            database.execute('PRAGMA locking_mode=EXCLUSIVE')
            database.execute('PRAGMA synchronous=FULL')
            database.execute('PRAGMA journal_mode=DELETE')
            database.execute('BEGIN EXCLUSIVE')
            if database.execute('PRAGMA user_version').fetchone()[0] == 0:
                if database.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                    raise ExchangeRehearsalError('unsupported_journal')
                database.execute('CREATE TABLE events (position INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
                database.execute('PRAGMA user_version=1')
            if _load_events(database):
                raise ExchangeRehearsalError('prior_exchange_quarantined')
            database.execute('COMMIT')
        except BaseException:
            self.close()
            raise ExchangeRehearsalError('journal_unavailable_busy_or_quarantined') from None

    def append(self, offer, state, sequence, *, outcome=None, observed_sha256=None, reason):
        with self._mutex:
            if self._database is None:
                raise ExchangeRehearsalError('journal_closed')
            try:
                self._database.execute('BEGIN EXCLUSIVE')
                events = _load_events(self._database)
                event = {key: offer[key] for key in IMMUTABLE}
                event.update(schema='robloxai-v2-rehearsal-event-v1', state=state, wire_sequence=sequence,
                             outcome=outcome, observed_sha256=observed_sha256, reason=reason,
                             previous_sha256=events[-1]['event_sha256'] if events else None)
                event['event_sha256'] = _hash(event)
                _validate_events([*events, event])
                self._database.execute('INSERT INTO events VALUES (?,?)',
                                       (len(events) + 1, design.canonical(event)))
                self._database.execute('COMMIT')
            except BaseException:
                try:
                    self._database.execute('ROLLBACK')
                except sqlite3.Error:
                    pass
                raise ExchangeRehearsalError('exchange_record_not_committed') from None

    def close(self):
        with self._mutex:
            if self._database is not None:
                self._database.close()
                self._database = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def audit_exchange(directory):
    path = _journal_path(directory)
    if not path.is_file():
        raise ExchangeRehearsalError('existing_journal_required')
    before = sha256(path.read_bytes()).hexdigest()
    try:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=0)) as database:
            database.execute('PRAGMA query_only=ON')
            events = _load_events(database)
    except Exception:
        raise ExchangeRehearsalError('closed_journal_audit_refused') from None
    if sha256(path.read_bytes()).hexdigest() != before:
        raise ExchangeRehearsalError('journal_changed_during_audit')
    last = events[-1] if events else None
    return {'events': len(events), 'state': last['state'] if last else 'empty',
            'last_wire_sequence': last['wire_sequence'] if last else 0,
            'peer_reported_outcome': last['outcome'] if last else None,
            'quarantined': bool(events), 'journal_modified': False, **FLAGS}


class RehearsalExchange:
    def __init__(self, *, enabled=False, journal=None, clock=time.monotonic):
        if enabled is not True or type(journal) is not ExchangeJournal or not callable(clock):
            raise ExchangeRehearsalError('explicit_rehearsal_and_owned_journal_required')
        self._journal = journal
        self._clock = clock
        self._mutex = threading.RLock()
        self._token = secrets.token_urlsafe(32)
        self._challenge = str(uuid4())
        self._session = None
        self._context = None
        self._offer = None
        self._sequence = 0
        self._phase = 'new'
        self._outcome = self._observed = None
        self._last_time = None
        self._deadline = None

    def local_pairing_material(self):
        with self._mutex:
            if self._phase != 'new':
                raise ExchangeRehearsalError('pairing_unavailable')
            return self._token, self._challenge

    def _now(self):
        now = self._clock()
        if (type(now) not in (int, float) or not math.isfinite(now) or now < 0
                or self._last_time is not None and now < self._last_time):
            raise ExchangeRehearsalError('invalid_monotonic_clock')
        self._last_time = now
        return now

    def _frame(self, data, kind):
        if (type(data) is not dict or set(data) != set(FIELDS[kind])
                or data['protocol'] != PROTOCOL or data['kind'] != kind):
            raise ExchangeRehearsalError('strict_rehearsal_frame_required')

    def pair(self, token, data):
        with self._mutex:
            try:
                self._frame(data, 'hello')
                checked_uuid(data['plugin_nonce'])
                if (self._phase != 'new' or type(token) is not str
                        or not hmac.compare_digest(self._token, token)
                        or data['pair_challenge'] != self._challenge):
                    raise ExchangeRehearsalError('pairing_refused')
                self._context = {key: str(uuid4()) for key in CONTEXT[:-1]}
                self._context['plugin_nonce'] = data['plugin_nonce']
                self._session = secrets.token_urlsafe(32)
                self._token = secrets.token_urlsafe(32)
                self._phase = 'paired'
                self._deadline = self._now() + 20
                return {'protocol': PROTOCOL, 'kind': 'paired', **self._context, **FLAGS}, self._session
            except Exception:
                self.close(reason='fault')
                raise ExchangeRehearsalError('pairing_refused') from None

    def exchange(self, session, kind, data):
        with self._mutex:
            try:
                self._frame(data, kind)
                if (self._phase in ('new', 'unknown', 'closed') or type(session) is not str
                        or self._session is None or not hmac.compare_digest(session, self._session)
                        or self._now() >= self._deadline
                        or any(data[key] != self._context[key] for key in CONTEXT)
                        or type(data['seq']) is not int or data['seq'] != self._sequence + 1):
                    raise ExchangeRehearsalError('session_context_sequence_or_deadline_refused')
                sequence = data['seq']
                if kind == 'poll' and self._phase == 'paired':
                    identity = {key: str(uuid4()) for key in IDENTITY[:-1]}
                    offer = _fixture_offer(self._context, identity, sequence=sequence)
                    self._journal.append(offer, 'offer_intent', sequence, reason='offer_prepared')
                    self._offer = offer
                    self._phase = 'offer_intent'
                    reply = {'protocol': PROTOCOL, 'kind': 'offer', **self._context, 'seq': sequence,
                             'proposal_json': design.canonical(offer), **FLAGS}
                elif kind in ('receipt', 'result') and self._phase == {'receipt': 'offer_intent', 'result': 'receipt_recorded'}[kind]:
                    observation = dict(data, protocol=design.PROTOCOL, design_only=True, commands_enabled=False)
                    parsed = design.decode_proposal(design.canonical(observation).encode('ascii'))
                    offered = design.decode_proposal(design.canonical(self._offer).encode('ascii'))
                    if design.correlate_proposal(offered, parsed, expected_seq=sequence).status != 'local_guard_match':
                        raise ExchangeRehearsalError('offer_result_correlation_refused')
                    state = 'receipt_recorded' if kind == 'receipt' else 'result_reported'
                    outcome, observed = data.get('outcome'), data.get('observed_sha256')
                    self._journal.append(self._offer, state, sequence, outcome=outcome,
                                         observed_sha256=observed, reason='peer_' + kind)
                    self._phase, self._outcome, self._observed = state, outcome, observed
                    reply = {'protocol': PROTOCOL, 'kind': 'ack', **self._context,
                             **{key: self._offer[key] for key in IDENTITY}, 'seq': sequence,
                             'acknowledged_kind': kind, **FLAGS}
                elif kind == 'disconnect':
                    self._sequence = sequence
                    self.close()
                    return {'protocol': PROTOCOL, 'kind': 'disconnected', 'seq': sequence, **FLAGS}
                else:
                    raise ExchangeRehearsalError('exchange_transition_refused')
                self._sequence = sequence
                if self._now() >= self._deadline:
                    raise ExchangeRehearsalError('exchange_deadline_reached')
                return reply
            except Exception:
                self.close(reason='fault')
                raise ExchangeRehearsalError('exchange_refused') from None

    def close(self, *, reason='closed'):
        with self._mutex:
            if self._phase in ('closed', 'unknown'):
                return
            self._session = None
            self._token = secrets.token_urlsafe(32)
            self._phase = 'unknown' if self._offer is not None else 'closed'
            if self._offer is not None:
                self._journal.append(self._offer, 'unknown', self._sequence,
                                     outcome=self._outcome, observed_sha256=self._observed, reason=reason)
