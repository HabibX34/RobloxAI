# ============================================================================
# ROBLOXAI | V2 HOST-OWNED READ BINDING AND CORRELATION
# File: server/app/services/v2_host_binding.py
# Version: 0.1.0
# Purpose: Bind command-free sessions to current host Bridge observations.
# Notes: No source read, Studio mutation, listener, authority or recovery API.
# ============================================================================
from __future__ import annotations
import json
import os
from pathlib import Path
import sqlite3
import threading
from uuid import UUID,uuid4
from app.services.readonly_bridge_snapshot import (
    ReadonlyBridgeSnapshotAdapter,ReadonlySessionSnapshot,SnapshotDecision,
)

CONTEXT=('host_epoch','read_binding','scoped_epoch','plugin_nonce')


class HostBindingError(RuntimeError):
    """Fixed source/credential-free diagnostic codes."""


def _uuid(value):
    try:
        if type(value) is not str or str(UUID(value))!=value or UUID(value).version!=4:raise ValueError()
    except (ValueError,TypeError,AttributeError):raise HostBindingError('uuid4_required') from None


def _context(value):
    if type(value) is not dict or set(value)!=set(CONTEXT):raise HostBindingError('exact_context_required')
    for v in value.values():_uuid(v)
    if len(set(value.values()))!=4:raise HostBindingError('distinct_context_required')
    return json.dumps(value,sort_keys=True,separators=(',',':'))


class HostReadBinding:
    """One-owner mapping from an opaque UUID to the existing I3D snapshot.

    Snapshot internals never cross the wire or enter the journal. Validation
    is sequential, not atomic with a peer response or editor callback.
    """
    def __init__(self,adapter):
        if type(adapter) is not ReadonlyBridgeSnapshotAdapter or adapter.state!='new':
            raise HostBindingError('fresh_exact_snapshot_adapter_required')
        self._lock=threading.RLock();self._adapter=adapter
        self._label=str(uuid4());self._claimed=False;self._revoked=False
        try:
            decision=adapter.capture()
            if not self._valid(decision):raise HostBindingError('snapshot_unavailable')
            self._snapshot=decision.snapshot
        except Exception:
            adapter.revoke()
            raise HostBindingError('snapshot_unavailable') from None

    @staticmethod
    def _valid(decision):
        return (type(decision) is SnapshotDecision and decision.status=='observational_match'
            and type(decision.snapshot) is ReadonlySessionSnapshot
            and all(getattr(decision,key) is False for key in ('independently_attested',
                'permits_studio_mutation','can_deliver_commands','production_writes_enabled',
                'journal_modified','source_modified'))
            and decision.snapshot.origin=='host_observed_readonly_bridge'
            and decision.snapshot.independently_attested is False
            and decision.snapshot.permits_studio_mutation is False
            and decision.snapshot.can_deliver_commands is False)

    def __repr__(self):return 'HostReadBinding(<snapshot and label redacted; no authority>)'

    def claim(self):
        with self._lock:
            if self._claimed or not self.current():raise HostBindingError('binding_unavailable')
            self._claimed=True
            return self._label

    def current(self):
        with self._lock:
            if self._revoked:return False
            try:
                result=self._adapter.check_current(self._snapshot)
                good=self._valid(result) and result.snapshot==self._snapshot
            except Exception:good=False
            if not good:self.revoke()
            return good

    def revoke(self):
        with self._lock:
            self._revoked=True
            self._adapter.revoke()


class CorrelationJournal:
    """New file/schema; never migrates/resolves the prior diagnostic journal.

    One durable diagnostic transaction binds fresh host-generated transaction
    and request UUIDs to the four public context labels and observed sequence.
    Every persisted state is unresolved; restart cannot reopen a session.
    """
    def __init__(self,directory):
        self._lock=threading.RLock();self._db=None;self._identity=None
        root=Path(directory).absolute()
        if not root.is_dir():raise HostBindingError('existing_private_directory_required')
        for part in (root,*root.parents):
            if part.is_symlink() or (part/'.git').exists():raise HostBindingError('off_git_directory_required')
        path=root/'v2_host_correlation.sqlite'
        try:
            if not path.exists():
                fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
            for candidate in (path,Path(str(path)+'-journal')):
                if candidate.is_symlink() or (candidate.exists() and candidate.stat().st_nlink!=1):raise HostBindingError('linked_file')
            if path.stat().st_size>1024*1024:raise HostBindingError('oversize_journal')
            db=sqlite3.connect(path,timeout=0,check_same_thread=False,isolation_level=None);self._db=db
            db.execute('PRAGMA locking_mode=EXCLUSIVE');db.execute('PRAGMA synchronous=FULL');db.execute('PRAGMA journal_mode=DELETE')
            db.execute('BEGIN EXCLUSIVE')
            version=db.execute('PRAGMA user_version').fetchone()[0]
            tables=db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if version==0 and not tables:
                db.execute('CREATE TABLE correlation (transaction_id TEXT PRIMARY KEY, request_id TEXT NOT NULL UNIQUE, context TEXT NOT NULL, state TEXT NOT NULL, seq INTEGER NOT NULL)')
                db.execute('PRAGMA user_version=1')
            elif version!=1 or tables!=[('correlation',)]:raise HostBindingError('unsupported_schema')
            cols=[(r[1],r[2]) for r in db.execute('PRAGMA table_info(correlation)')]
            if cols!=[('transaction_id','TEXT'),('request_id','TEXT'),('context','TEXT'),('state','TEXT'),('seq','INTEGER')]:raise HostBindingError('unsupported_schema')
            rows=db.execute('SELECT * FROM correlation LIMIT 2').fetchall()
            if len(rows)>1:raise HostBindingError('invalid_row_count')
            for tx,req,context,state,seq in rows:
                _uuid(tx);_uuid(req)
                if tx==req or len(context)>1024 or _context(json.loads(context))!=context or state not in ('pending','correlated','unknown') or type(seq) is not int or not 0<=seq<=1_000_000:raise HostBindingError('invalid_record')
            db.execute('COMMIT')
        except Exception:
            if self._db is not None:self._db.close();self._db=None
            raise HostBindingError('journal_unavailable_or_busy') from None

    def __repr__(self):return 'CorrelationJournal(<private path and correlation redacted>)'

    def unresolved(self):
        with self._lock:
            if self._db is None:raise HostBindingError('journal_closed')
            try:return self._db.execute('SELECT COUNT(*) FROM correlation').fetchone()[0]
            except sqlite3.Error:raise HostBindingError('journal_read_failed') from None

    def begin(self,context):
        encoded=_context(context)
        with self._lock:
            if self._db is None:raise HostBindingError('journal_closed')
            try:
                self._db.execute('BEGIN EXCLUSIVE')
                if self._db.execute('SELECT COUNT(*) FROM correlation').fetchone()[0]:raise HostBindingError('quarantined')
                tx,req=str(uuid4()),str(uuid4())
                self._db.execute('INSERT INTO correlation VALUES (?,?,?,?,?)',(tx,req,encoded,'pending',0))
                self._db.execute('COMMIT');self._identity=(tx,req,encoded)
            except Exception:
                try:self._db.execute('ROLLBACK')
                except sqlite3.Error:pass
                raise HostBindingError('begin_failed') from None

    def observe(self,context,seq):
        encoded=_context(context)
        if type(seq) is not int or not 1<=seq<=1_000_000:raise HostBindingError('sequence_rejected')
        with self._lock:
            if self._db is None or self._identity is None:raise HostBindingError('no_owned_transaction')
            try:
                self._db.execute('BEGIN EXCLUSIVE')
                rows=self._db.execute('SELECT * FROM correlation').fetchall()
                if len(rows)!=1:raise HostBindingError('missing_transaction')
                tx,req,saved,state,last=rows[0]
                if (tx,req,saved)!=self._identity or saved!=encoded or state=='unknown' or seq!=last+1:raise HostBindingError('correlation_mismatch')
                self._db.execute("UPDATE correlation SET state='correlated',seq=?",(seq,));self._db.execute('COMMIT')
            except Exception:
                try:self._db.execute('ROLLBACK')
                except sqlite3.Error:pass
                raise HostBindingError('observation_failed') from None

    def mark_unknown(self):
        with self._lock:
            if self._db is None:raise HostBindingError('journal_closed')
            try:self._db.execute("UPDATE correlation SET state='unknown'")
            except sqlite3.Error:raise HostBindingError('unknown_record_failed') from None

    def summary(self):
        with self._lock:
            if self._db is None:raise HostBindingError('journal_closed')
            try:
                rows=self._db.execute('SELECT state,seq FROM correlation').fetchall()
                return {'unresolved':len(rows),'state':rows[0][0] if rows else 'empty',
                    'last_sequence':rows[0][1] if rows else 0,'commands_enabled':False}
            except sqlite3.Error:raise HostBindingError('journal_read_failed') from None

    def close(self):
        with self._lock:
            if self._db is not None:self._db.close();self._db=None
