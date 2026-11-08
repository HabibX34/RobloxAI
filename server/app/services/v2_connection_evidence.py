# ============================================================================
# ROBLOXAI | CONNECTION-ONLY HOST EVIDENCE
# File: server/app/services/v2_connection_evidence.py
# Purpose: Record bounded redacted host facts without changing the V2 protocol.
# Notes: Local source pins and operator labels are not native identity proof.
# ============================================================================

from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import stat
import time
from uuid import UUID, uuid4

from app.services.v2_connection_lab import ConnectionLab, ConnectionLabError
from app.services.v2_host_binding import _context


SOURCE_PINS = {'server/app/services/v2_connection_lab.py': '4a2277d841198b7ad4d8858ca8e367e98aee8ae951810caa30937ad7712711d7', 'server/app/services/v2_host_binding.py': '893c22b67506c55315b5a459d72360639ecc5e91dcb35a8ee8003b4cfae71bb4', 'server/app/services/readonly_bridge_snapshot.py': 'aa48c960a220a432300ca12eaafc23bfedacd81c4714f7531f9642b0449104c7', 'server/app/tools/studio_bridge.py': '2e1ff91e7dc1a6dd6366b3163060a119faf87ac8e00cc2e4e0e615aa3bcdb80c', 'server/app/tools/studio_contract.py': '4f498761b4ab9e2fa06d7a5daabee626f12d79b88bfa2e70a80eba11269e5b73', 'server/app/tools/v2_session_prototype.py': '236aaf11d61f2ad9ea0b3dbde163d84ae39ff5c0454f007fc187175cb5a6c1d2', 'server/try_v2_connection_peer_source.py': '8344d22d1d7f57c33f64a4cf29c7114fd47240a59b0e35abc6f64a6608cfba10', 'studio_plugin/RobloxAI_V2_Connection_Peer_Disabled.lua': 'acb4292339962772fa1a972ac568462672cf093340c4e509deeb136ea514025c', 'studio_plugin/RobloxAI_Bridge.lua': '12a3ebf155d22767c713bb750ae18e690d95ba400b5e38058af3778f9fec240e', 'server/try_v2_connection_lab.py': '8a425abe70a3211f7f1e5e5f78aeebda7aea09e1d1ac2a61c6bf0a576967b9cd'}
SCENARIOS = ('idle_timeout', 'v2_disconnect', 'read_disconnect', 'peer_unload', 'pending_expiry')
SAFETY_FLAGS = ('commands_enabled', 'can_deliver_commands', 'permits_studio_mutation',
                'production_writes_enabled', 'lease_granted', 'independently_attested',
                'atomic_crash_fence_proven', 'native_gate_accepted')
ROOT = Path(__file__).resolve().parents[3]


class ConnectionEvidenceError(RuntimeError):
    """Fixed codes only; never echo credentials, private paths or peer text."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode('ascii')).hexdigest()


def checked_directory(value):
    path = Path(value).absolute()
    if not path.is_dir() or any(p.is_symlink() or (p/'.git').exists() for p in (path, *path.parents)):
        raise ConnectionEvidenceError('existing_private_off_git_directory_required')
    return path


def checked_uuid(value):
    try:
        if type(value) is not str or str(UUID(value)) != value or UUID(value).version != 4:
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise ConnectionEvidenceError('uuid4_required') from None


def checked_sources():
    for name, expected in SOURCE_PINS.items():
        path = ROOT/name
        if (path.is_symlink() or not path.is_file() or path.stat().st_size > 200000
                or sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != expected):
            raise ConnectionEvidenceError('reviewed_dependency_source_drift')
    return dict(SOURCE_PINS)


def audit_journals(directory):
    """Read only CLOSED, regular journals. Never initialize, migrate or recover.

    Refuse hot/sidecar journals rather than allowing SQLite to mutate them.
    The audit emits no UUID/context/session values. A busy owner is a refusal,
    not successful quarantine evidence.
    """
    root = checked_directory(directory)
    results = {}
    for label, name, table, columns in (
        ('prototype', 'v2_session_prototype.sqlite', 'intents', [('id','TEXT'),('state','TEXT')]),
        ('correlation', 'v2_host_correlation.sqlite', 'correlation',
         [('transaction_id','TEXT'),('request_id','TEXT'),('context','TEXT'),('state','TEXT'),('seq','INTEGER')])):
        path = root/name
        if (path.is_symlink() or not path.is_file() or not stat.S_ISREG(path.stat().st_mode)
                or path.stat().st_nlink != 1 or path.stat().st_size > 1048576):
            raise ConnectionEvidenceError('regular_bounded_journal_required')
        if any(Path(str(path)+suffix).exists() or Path(str(path)+suffix).is_symlink()
               for suffix in ('-journal','-wal','-shm')):
            raise ConnectionEvidenceError('journal_recovery_or_owner_review_required')
        before = sha256(path.read_bytes()).hexdigest()
        try:
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=0)) as db:
                db.execute('PRAGMA query_only=ON')
                if (db.execute('PRAGMA user_version').fetchone()[0] != 1
                        or db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() != [(table,)]
                        or [(r[1],r[2]) for r in db.execute('PRAGMA table_info('+table+')')] != columns):
                    raise ValueError()
                rows = db.execute('SELECT * FROM '+table+' LIMIT 2').fetchall()
                if len(rows) > 1:
                    raise ValueError()
                state, sequence = 'empty', 0
                if rows:
                    if label == 'prototype':
                        identity, state = rows[0]
                        checked_uuid(identity)
                        if state not in ('pending','unknown'):
                            raise ValueError()
                    else:
                        transaction, request, context, state, sequence = rows[0]
                        checked_uuid(transaction); checked_uuid(request)
                        if (transaction == request or type(context) is not str or len(context) > 1024
                                or _context(json.loads(context)) != context
                                or state not in ('pending','correlated','unknown')
                                or type(sequence) is not int or not 0 <= sequence <= 1000000):
                            raise ValueError()
                results[label] = {'rows': len(rows), 'state': state, 'last_sequence': sequence}
        except (sqlite3.Error, ValueError, TypeError, KeyError, ConnectionEvidenceError):
            raise ConnectionEvidenceError('journal_unavailable_busy_or_invalid') from None
        except Exception:
            raise ConnectionEvidenceError('journal_unavailable_busy_or_invalid') from None
        if sha256(path.read_bytes()).hexdigest() != before:
            raise ConnectionEvidenceError('journal_changed_during_audit')
    return {**results, 'journal_modified': False, 'listener_started': False}


def probe_restart(directory, audit):
    """Exercise the existing quarantine path, only after a valid closed audit.

    A fresh/empty journal must never be used for a restart probe: that could
    start a listener. Source pins, audit and the postcondition all stay explicit.
    This is refusal evidence, not an inferred recovery or resolution decision.
    """
    checked_sources()
    if audit != audit_journals(directory):
        raise ConnectionEvidenceError('restart_audit_mismatch')
    if audit['prototype']['rows'] + audit['correlation']['rows'] == 0:
        return {'attempted': False, 'refused_before_listener': False}
    lab = ConnectionLab(directory, read_port=0, peer_port=0)
    try:
        lab.__enter__()
    except ConnectionLabError:
        refused = not hasattr(lab, 'bridge') and not hasattr(lab, 'read_server')
        return {'attempted': True, 'refused_before_listener': refused}
    finally:
        lab.close()
    raise ConnectionEvidenceError('quarantine_probe_unexpectedly_opened')


class ConnectionEvidenceSession:
    """A new observer around the exact existing command-free ConnectionLab.

    It never supplies operations, calls enqueue_read(), or changes peer code.
    Tokens are returned solely for the local console; no receipt field accepts
    them. The timer/window and host binding remain owned by ConnectionLab.
    """
    def __init__(self, directory, scenario, *, read_port=8765, peer_port=8769, run_seconds=20):
        if scenario not in SCENARIOS:
            raise ConnectionEvidenceError('unsupported_scenario')
        self.directory = checked_directory(directory)
        self.scenario = scenario
        self.lab = ConnectionLab(self.directory, read_port=read_port, peer_port=peer_port, run_seconds=run_seconds)
        self.id = str(uuid4())
        self.read_seen = self.pair_seen = self.read_lost = self.expired = False
        self.sequence = 0
        self.started = None
        self.elapsed = 0
        self.finished_receipt = None

    def __enter__(self):
        self.sources = checked_sources()
        self.lab.__enter__()
        return self

    def arm(self):
        material = self.lab.arm()
        self.read_seen = True
        self.started = time.monotonic()
        return material

    def observe(self):
        if self.started is None:
            return False
        read_current = self.lab.bridge.connected
        self.read_lost = self.read_lost or not read_current
        self.elapsed = max(self.elapsed, int((time.monotonic()-self.started)*1000))
        self.expired = self.expired or time.monotonic() >= self.lab.deadline
        before = self.lab.coordinator.status()
        trace = self.lab.trace.summary()
        if any(before[key] is not False for key in ('commands_enabled','permits_studio_mutation',
                                                    'independently_attested','atomic_crash_fence_proven')):
            raise ConnectionEvidenceError('unsafe_host_flags')
        self.sequence = max(self.sequence, trace['last_sequence'])
        self.pair_seen = self.pair_seen or before['paired'] or self.sequence > 0
        return self.lab.finished()

    def finish(self, *, interrupted=False):
        if self.finished_receipt is not None:
            raise ConnectionEvidenceError('receipt_already_finished')
        armed = self.started is not None
        summary = {'unresolved':0,'state':'empty','last_sequence':0}
        closed = False
        try:
            if armed:
                closed = self.observe()
                summary = {k:v for k,v in self.lab.finish().items() if k in summary}
                self.sequence = max(self.sequence, summary['last_sequence'])
                self.pair_seen = self.pair_seen or self.sequence > 0
        finally:
            # Close listeners/journal owners before a read-only audit or probe.
            self.lab.close()
        audit = audit_journals(self.directory)
        restart = probe_restart(self.directory, audit)
        reason = ('setup_incomplete' if not armed else 'operator_interrupted' if interrupted else
                  'window_expired' if self.expired else 'read_binding_lost' if self.read_lost else
                  'peer_or_protocol_closed' if closed else 'host_observation_incomplete')
        self.finished_receipt = {
            'schema':'robloxai-step18-connection-host-v1', 'experiment_id':self.id, 'scenario':self.scenario,
            'created_at':datetime.now(timezone.utc).isoformat(), 'peer_window_seconds':self.lab.run_seconds,
            'elapsed_window_ms':self.elapsed, 'armed':armed, 'read_pair_observed':self.read_seen,
            'v2_pair_observed':self.pair_seen, 'read_connection_lost':self.read_lost,
            'window_expired_observed':self.expired, 'host_closed_observed':closed,
            'max_idle_sequence':self.sequence, 'end_reason':reason,
            'summary':summary, 'audit':audit, 'restart':restart, 'sources':checked_sources(),
            **{key:False for key in SAFETY_FLAGS},
        }
        return self.finished_receipt

    def close(self):
        self.lab.close()

    def __exit__(self,*args):
        self.close()
