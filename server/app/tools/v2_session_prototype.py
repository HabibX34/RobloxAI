# ============================================================================
# ROBLOXAI | COMMAND-FREE V2 SESSION PROTOTYPE
# File: server/app/tools/v2_session_prototype.py
# Version: 0.2.0
# Purpose: Authenticated synthetic sessions and durable diagnostic uncertainty.
# Notes: DEFAULT DISABLED. No sources, offers, grants, results or Studio APIs.
#        This separate protocol cannot activate the v2 design or legacy writer.
# ============================================================================
from __future__ import annotations
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time
from uuid import UUID, uuid4

from app.services.v2_host_binding import HostReadBinding, CorrelationJournal

PROTOCOL = 'robloxai-v2-session-prototype-1'
CONTEXT = ('host_epoch', 'read_binding', 'scoped_epoch', 'plugin_nonce')
MAX_BYTES = 4096
MAX_SEQUENCE = 1_000_000


class PrototypeError(RuntimeError):
    """Sanitized codes only; no private paths, credentials or payloads."""


def _uuid(value):
    try:
        if type(value) is not str or str(UUID(value)) != value or UUID(value).version != 4:
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise PrototypeError('uuid4_required') from None


def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise PrototypeError('duplicate_key')
        out[key] = value
    return out


def decode(raw):
    if type(raw) is not bytes or not 2 <= len(raw) <= MAX_BYTES:
        raise PrototypeError('invalid_size')
    def bad_constant(_):
        raise PrototypeError('nonfinite_json')
    try:
        out = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=bad_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise PrototypeError('invalid_json') from None
    if type(out) is not dict or any(type(v) in (dict, list) for v in out.values()):
        raise PrototypeError('flat_object_required')
    return out


class PrototypeJournal:
    """Dedicated synthetic journal. Never opens/migrates a legacy journal.

    SQLite exclusive locking mode holds ownership across commits. FULL sync
    commits diagnostic intent before the coordinator returns to its caller.
    Pending/unknown rows are permanently quarantined in this prototype; there
    is no resolve/delete/retry API. Trusted local filesystem is assumed.
    """
    def __init__(self, directory: Path):
        self._lock = threading.RLock()
        self._db = None
        root = Path(directory).absolute()
        if not root.is_dir():
            raise PrototypeError('existing_private_directory_required')
        for p in (root, *root.parents):
            if p.is_symlink() or (p / '.git').exists():
                raise PrototypeError('private_off_git_directory_required')
        path = root / 'v2_session_prototype.sqlite'
        try:
            if not path.exists():
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            for candidate in (path, Path(str(path)+'-journal')):
                if candidate.is_symlink() or (candidate.exists() and candidate.stat().st_nlink != 1):
                    raise PrototypeError('linked_journal_refused')
            db = sqlite3.connect(path, timeout=0, check_same_thread=False, isolation_level=None)
            self._db = db
            db.execute('PRAGMA locking_mode=EXCLUSIVE')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA journal_mode=DELETE')
            db.execute('BEGIN EXCLUSIVE')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if version == 0 and not tables:
                db.execute("CREATE TABLE intents (id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN ('pending','unknown')))")
                db.execute('PRAGMA user_version=1')
            elif version != 1 or tables != [('intents',)]:
                raise PrototypeError('unsupported_journal')
            # Validate the shape before trusting persisted quarantine state.
            columns = db.execute('PRAGMA table_info(intents)').fetchall()
            if [(r[1], r[2]) for r in columns] != [('id','TEXT'),('state','TEXT')]:
                raise PrototypeError('unsupported_journal')
            for row in db.execute('SELECT id,state FROM intents'):
                _uuid(row[0])
                if row[1] not in ('pending','unknown'):
                    raise PrototypeError('corrupt_journal')
            db.execute('COMMIT')
        except Exception:
            if self._db is not None:
                self._db.close()
                self._db = None
            raise PrototypeError('journal_unavailable_or_busy') from None

    def __repr__(self):
        return 'PrototypeJournal(<private path redacted>)'

    def unresolved(self):
        with self._lock:
            if self._db is None:
                raise PrototypeError('journal_closed')
            try:
                return self._db.execute('SELECT COUNT(*) FROM intents').fetchone()[0]
            except sqlite3.Error:
                raise PrototypeError('journal_read_failed') from None

    def record_diagnostic_intent(self, identity):
        _uuid(identity)
        with self._lock:
            if self._db is None:
                raise PrototypeError('journal_closed')
            try:
                self._db.execute('BEGIN EXCLUSIVE')
                if self._db.execute('SELECT COUNT(*) FROM intents').fetchone()[0]:
                    raise PrototypeError('quarantined')
                self._db.execute('INSERT INTO intents VALUES (?,?)', (identity,'pending'))
                self._db.execute('COMMIT')
            except Exception:
                try:
                    self._db.execute('ROLLBACK')
                except sqlite3.Error:
                    pass
                raise PrototypeError('intent_not_available') from None

    def mark_unknown(self):
        with self._lock:
            if self._db is None:
                raise PrototypeError('journal_closed')
            try:
                self._db.execute("UPDATE intents SET state='unknown'")
            except sqlite3.Error:
                raise PrototypeError('journal_update_failed') from None

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None


class SessionPrototype:
    def __init__(self, *, enabled=False, journal=None, clock=time.monotonic, idle_seconds=10, host_binding=None, correlation=None):
        if type(enabled) is not bool or not callable(clock):
            raise PrototypeError('invalid_configuration')
        if type(idle_seconds) not in (int,float) or not math.isfinite(idle_seconds) or not 2 <= idle_seconds <= 3600:
            raise PrototypeError('invalid_idle_window')
        if enabled and (type(journal) is not PrototypeJournal or journal.unresolved()):
            raise PrototypeError('fresh_owned_journal_required')
        if host_binding is not None or correlation is not None:
            if not enabled or type(host_binding) is not HostReadBinding or type(correlation) is not CorrelationJournal or correlation.unresolved():
                raise PrototypeError('fresh_host_binding_and_correlation_required')
        self._binding, self._correlation = host_binding, correlation
        self._binding_label = host_binding.claim() if host_binding is not None else None
        self._correlation_attempted = False
        self._lock = threading.RLock()
        self._enabled, self._journal, self._clock = enabled, journal, clock
        self._idle = idle_seconds
        self._token, self._challenge = secrets.token_urlsafe(32), str(uuid4())
        self._session = None
        self._context = None
        self._seq, self._last, self._spent, self._closed, self._intent = 0, None, False, False, False

    def __repr__(self):
        return 'SessionPrototype(<private credentials redacted; command-free>)'

    def local_pairing_material(self):
        with self._lock:
            if not self._enabled or self._closed or self._spent:
                raise PrototypeError('pairing_unavailable')
            return self._token, self._challenge

    def status(self):
        with self._lock:
            return {'enabled':self._enabled, 'closed':self._closed,
                    'paired':self._session is not None, 'diagnostic_intent_recorded':self._intent,
                    'commands_enabled':False, 'permits_studio_mutation':False,
                    'independently_attested':False, 'atomic_crash_fence_proven':False}

    def _revoke(self):
        if self._closed:
            return
        self._closed = True
        self._session, self._context = None, None
        self._token = secrets.token_urlsafe(32)
        try:
            if self._intent:
                self._journal.mark_unknown()
        finally:
            if self._binding is not None:
                self._binding.revoke()
                if self._correlation_attempted:
                    self._correlation.mark_unknown()

    def _check_host_binding(self):
        if self._binding is not None and not self._binding.current():
            raise PrototypeError('host_read_binding_expired_or_changed')

    def _now(self):
        value = self._clock()
        if type(value) not in (int,float) or not math.isfinite(value) or value < 0 or (self._last is not None and value < self._last):
            self._revoke()
            raise PrototypeError('clock_rejected')
        return value

    def pair(self, token, data):
        with self._lock:
            if not self._enabled or self._closed or self._spent:
                raise PrototypeError('pairing_unavailable')
            if type(token) is not str or not token.isascii() or not hmac.compare_digest(token, self._token):
                raise PrototypeError('authentication_failed')
            self._spent = True  # First authenticated attempt is consumed.
            try:
                if set(data) != {'protocol','kind','plugin_nonce','pair_challenge'} or data['protocol'] != PROTOCOL or data['kind'] != 'hello' or data['pair_challenge'] != self._challenge:
                    raise PrototypeError('handshake_rejected')
                self._check_host_binding()
                _uuid(data['plugin_nonce'])
                self._last = self._now()
                self._context = dict(zip(CONTEXT, (str(uuid4()),str(uuid4()),str(uuid4()),data['plugin_nonce'])))
                if self._binding is not None:
                    self._context['read_binding'] = self._binding_label
                    self._correlation_attempted = True
                    self._correlation.begin(self._context)
                    self._check_host_binding()
                self._session = secrets.token_urlsafe(32)
                return ({'protocol':PROTOCOL,'kind':'paired',**self._context,
                         'pair_challenge':self._challenge,'commands_enabled':False}, self._session)
            except Exception:
                self._revoke()
                raise PrototypeError('handshake_rejected') from None

    def exchange(self, session, kind, data):
        with self._lock:
            if self._closed or self._session is None:
                raise PrototypeError('session_unavailable')
            if type(session) is not str or not session.isascii() or not hmac.compare_digest(session, self._session):
                raise PrototypeError('authentication_failed')
            try:
                self._check_host_binding()
                now = self._now()
                if now - self._last >= self._idle:
                    raise PrototypeError('session_expired')
                if kind not in ('poll','probe','disconnect') or set(data) != {'protocol','kind','seq',*CONTEXT}:
                    raise PrototypeError('frame_rejected')
                if data['protocol'] != PROTOCOL or data['kind'] != kind or any(data[k] != self._context[k] for k in CONTEXT):
                    raise PrototypeError('context_rejected')
                seq = data['seq']
                if type(seq) is not int or seq != self._seq+1 or seq > MAX_SEQUENCE:
                    raise PrototypeError('sequence_rejected')
                self._seq, self._last = seq, now
                response = {'protocol':PROTOCOL,'kind':'idle',**self._context,'seq':seq,
                            'commands_enabled':False,'lease_granted':False}
                if self._binding is not None and kind != 'disconnect':
                    self._correlation.observe(self._context,seq)
                    self._check_host_binding()
                if kind == 'disconnect':
                    self._revoke()
                    response['kind'] = 'disconnected'
                return response
            except Exception:
                self._revoke()
                raise PrototypeError('session_revoked') from None

    def record_diagnostic_intent(self):
        """Host-only synthetic intent; never accepts peer source/capability data.

        There is no HTTP route for this operation. It records a fresh UUID,
        not an offer, permission, target or command. Restart remains blocked.
        """
        with self._lock:
            if self._closed or self._session is None or self._intent:
                raise PrototypeError('intent_unavailable')
            if self._binding is not None:
                raise PrototypeError('bound_session_already_has_durable_intent')
            try:
                self._intent = True  # Poison first if commit outcome is uncertain.
                self._journal.record_diagnostic_intent(str(uuid4()))
            except Exception:
                self._revoke()
                raise PrototypeError('intent_failed') from None

    def close(self):
        with self._lock:
            self._revoke()


class _BoundedServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 4
    allow_reuse_address = False
    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(4)
        super().__init__(*args)
    def process_request(self, request, address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except Exception:
            self.slots.release()
            raise
    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request,address)
        finally:
            self.slots.release()
    def handle_error(self, request, address):
        pass


class LocalPrototypeServer:
    """Explicit loopback-only constructor; never created by default CLI."""
    def __init__(self, coordinator, *, port=8769):
        if type(coordinator) is not SessionPrototype or not coordinator.status()['enabled'] or coordinator.status()['closed']:
            raise PrototypeError('enabled_coordinator_required')
        if type(port) is not int or not 0 <= port <= 65535:
            raise PrototypeError('invalid_port')
        owner = self
        class Handler(BaseHTTPRequestHandler):
            server_version = 'RobloxAI-CommandFree/0.1'
            sys_version = ''
            def setup(self):
                super().setup()
                self.connection.settimeout(1.0)
            def log_message(self, *args):
                pass
            def send_json(self, status, data, session=None):
                self.close_connection = True
                raw = json.dumps(data,separators=(',',':')).encode('ascii')
                self.send_response(status)
                self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(raw)))
                self.send_header('Connection','close')
                self.send_header('Cache-Control','no-store')
                if session:
                    self.send_header('X-RobloxAI-Session',session)
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                self.send_json(405,{'error':'post_required'})
            do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = do_GET
            def do_POST(self):
                try:
                    if (self.headers.get_all('Host',[]) not in ([f'127.0.0.1:{owner.port}'],[f'localhost:{owner.port}'])
                        or 'Origin' in self.headers or 'Referer' in self.headers):
                        self.send_json(403,{'error':'origin_rejected'});return
                    if self.path not in ('/v2/pair','/v2/poll','/v2/probe','/v2/disconnect'):
                        self.send_json(404,{'error':'route_unavailable'});return
                    lengths = self.headers.get_all('Content-Length',[])
                    if (self.headers.get_all('Content-Type',[]) != ['application/json']
                        or len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit()
                        or len(lengths[0])>5 or not 2 <= int(lengths[0]) <= MAX_BYTES
                        or 'Transfer-Encoding' in self.headers or 'Content-Encoding' in self.headers):
                        self.send_json(400,{'error':'framing_rejected'});return
                    pair = self.path == '/v2/pair'
                    header = 'X-RobloxAI-Token' if pair else 'X-RobloxAI-Session'
                    other = 'X-RobloxAI-Session' if pair else 'X-RobloxAI-Token'
                    auth = self.headers.get_all(header,[])
                    if len(auth)!=1 or other in self.headers:
                        self.send_json(400,{'error':'authentication_header_rejected'});return
                    raw = self.rfile.read(int(lengths[0]))
                    if len(raw)!=int(lengths[0]):
                        raise PrototypeError('truncated_body')
                    data = decode(raw)
                    if pair:
                        answer, session = coordinator.pair(auth[0],data)
                        self.send_json(200,answer,session)
                    else:
                        answer = coordinator.exchange(auth[0],self.path.rsplit('/',1)[1],data)
                        self.send_json(200,answer)
                except PrototypeError:
                    self.send_json(400,{'error':'request_rejected'})
                except (TimeoutError,OSError):
                    self.close_connection = True
        self.coordinator = coordinator
        self._server = _BoundedServer(('127.0.0.1',port),Handler)
        self.port = self._server.server_address[1]
        self._thread = None
    def start(self):
        if self._thread is not None:
            raise PrototypeError('already_started')
        self._thread = threading.Thread(target=self._server.serve_forever,kwargs={'poll_interval':.05},daemon=True)
        self._thread.start()
    def close(self):
        try:
            if self._thread is not None:
                self._server.shutdown()
            self._server.server_close()
        finally:
            self.coordinator.close()
