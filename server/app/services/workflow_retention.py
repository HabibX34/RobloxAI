# ============================================================================
# ROBLOXAI | EXPLICIT PRIVATE DIAGNOSTIC RETENTION
# File: server/app/services/workflow_retention.py
# Purpose: Prune expired source/model artifacts and cleaned native worker files.
# Security: Never deletes jobs, budgets, reviews, editor journals or backups.
# ============================================================================
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import stat
import time

from app.services.local_editor_session import private_directory
from app.services.write_target_lock import StudioTargetLock
from app.storage.workflow_artifacts import WorkflowArtifacts
from app.storage.workflow_job_store import WorkflowJobStore, WorkflowStoreError, digest, encoded
from app.storage.local_editor_journal import LocalEditorJournal


@dataclass(frozen=True)
class DiagnosticRetention:
    days: int = 7
    enabled: bool = False

    def __post_init__(self):
        if type(self.days) is not int or not 0 <= self.days <= 3650 or type(self.enabled) is not bool:
            raise ValueError('Explicit bounded diagnostic retention required')


def owned_file(path, root, *, limit=2*1024**2):
    """Bounded exact-file access; never follow a link or recurse through trees."""
    path, root = Path(path), private_directory(root)
    path.relative_to(root)  # Absolute rooted paths only; no arbitrary input names.
    private_directory(path.parent)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit
            or getattr(info,'st_file_attributes',0) & 0x400):
        raise WorkflowStoreError('retention_link_or_file_refused')
    fd = os.open(path, os.O_RDONLY | getattr(os,'O_BINARY',0) | getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as handle:
        actual = os.fstat(handle.fileno())
        if (actual.st_dev,actual.st_ino,actual.st_nlink) != (info.st_dev,info.st_ino,1):
            raise WorkflowStoreError('retention_file_identity_changed')
        raw = handle.read(limit+1)
    if len(raw)>limit: raise WorkflowStoreError('retention_file_size_limit')
    return raw, (info.st_dev,info.st_ino,info.st_mtime_ns,sha256(raw).hexdigest())


class WorkflowRetention:
    """Operator-only maintenance: dry-run by default, no network/UI authority.

    A SQLite writer transaction prevents new jobs/attempt updates while kernel
    ownership locks exclude all existing live jobs. Interrupted/resumable job
    artifacts stay protected regardless of age. Each deletion has a durable
    hash-chained intent first and an outcome afterward. A crash never erases
    job history or claims that a removal finished.
    """
    def __init__(self, directory):
        self.root = private_directory(directory)
        self.store = WorkflowJobStore(self.root/'jobs')
        self.artifacts = WorkflowArtifacts(self.root/'jobs')
        self.tests = private_directory(self.root/'tests')
        self.ledger = self.store.root/'diagnostic-retention.jsonl'

    def _read_ledger(self):
        if not self.ledger.exists() and not self.ledger.is_symlink(): return []
        raw,_ = owned_file(self.ledger,self.store.root)
        rows, previous = [],None
        for line in raw.splitlines():
            row=json.loads(line)
            if (set(row)!={'sequence','previous_sha256','payload','sha256'}
                    or row['sequence']!=len(rows)+1 or row['previous_sha256']!=previous
                    or row['sha256']!=digest([row['sequence'],previous,row['payload']])):
                raise WorkflowStoreError('damaged_retention_ledger')
            rows.append(row);previous=row['sha256']
        if len(rows)>10000: raise WorkflowStoreError('retention_ledger_limit')
        return rows

    def _append(self,payload):
        rows=self._read_ledger()
        previous=rows[-1]['sha256'] if rows else None
        sequence=len(rows)+1
        row={'sequence':sequence,'previous_sha256':previous,'payload':payload,
             'sha256':digest([sequence,previous,payload])}
        raw=(encoded(row)+'\n').encode('ascii')
        if self.ledger.exists(): owned_file(self.ledger,self.store.root)
        flags=os.O_WRONLY|os.O_CREAT|os.O_APPEND|getattr(os,'O_BINARY',0)|getattr(os,'O_NOFOLLOW',0)
        fd=os.open(self.ledger,flags,0o600)
        with os.fdopen(fd,'ab') as handle:
            info=os.fstat(handle.fileno())
            disk=self.ledger.lstat()
            if info.st_nlink!=1 or (info.st_dev,info.st_ino)!=(disk.st_dev,disk.st_ino):
                raise WorkflowStoreError('retention_ledger_identity_changed')
            if info.st_size+len(raw)>2*1024**2: raise WorkflowStoreError('retention_ledger_limit')
            handle.write(raw);handle.flush();os.fsync(handle.fileno())
        return row['sha256']

    def prune(self, policy=DiagnosticRetention(), *, apply=False, now=None):
        if type(policy) is not DiagnosticRetention or type(apply) is not bool:
            raise ValueError('Operator retention policy required')
        if not policy.enabled:
            return {'enabled':False,'removed':0,'can_authorize_execution':False}
        now=time.time() if now is None else now
        if type(now) not in (int,float) or not math.isfinite(now): raise ValueError('Finite retention time required')
        cutoff=now-policy.days*86400
        candidates=[]
        lock=StudioTargetLock(self.store.locks,project='RobloxAI_WorkflowRetention',target=('ServerStorage','DiagnosticRetention'))
        with lock, self.store._transaction(write=True,existing_only=True) as db, ExitStack() as owners:
            editor_root=self.root/'editor'
            if (editor_root/'trusted_local_editor.sqlite3').exists() and LocalEditorJournal(editor_root).unresolved():
                raise WorkflowStoreError('unresolved_editor_history_blocks_retention')
            self._read_ledger()  # Corrupt metadata blocks all removals.
            jobs=[r[0] for r in db.execute('SELECT job_id FROM workflow_jobs ORDER BY job_id')]
            for job in jobs: owners.enter_context(self.store.ownership(job))
            protected=set()
            for job in jobs:
                history=self.store.get(job)
                last=history['attempts'][-1] if history['attempts'] else None
                terminal=(last is not None and last['status'] in ('completed','failed','blocked','cancelled','budget_exhausted')
                          and last['finished_at'] is not None and datetime.fromisoformat(last['finished_at']).timestamp()<cutoff)
                if not terminal:
                    for event in history['events']:
                        protected.update(v for k,v in event['payload'].items() if k in ('source_ref','response_ref','private_failure_ref') and type(v) is str)
            paths=list(self.artifacts.root.iterdir())
            if len(paths)>10000: raise WorkflowStoreError('retention_scan_limit')
            for path in paths:
                if not re.fullmatch('[0-9a-f]{64}\\.utf8',path.name):
                    raise WorkflowStoreError('unexpected_artifact_file_preserved')
                key=path.stem
                if key not in protected and path.lstat().st_mtime<cutoff:
                    self.artifacts.get(key)  # Verify content hash and ownership before planning deletion.
                    raw,identity=owned_file(path,self.artifacts.root,limit=262144)
                    candidates.append((path,self.artifacts.root,identity,'artifact',len(raw)))
            workers=list(self.tests.iterdir())
            if len(workers)>10000: raise WorkflowStoreError('retention_scan_limit')
            for worker in workers:
                if not worker.name.startswith('RobloxAI_OwnedTest_'): continue
                private_directory(worker)
                receipt=worker/'receipt.json'
                if not receipt.exists(): continue  # No cleanup proof: preserve everything.
                raw,_=owned_file(receipt,worker,limit=32768)
                value=json.loads(raw)
                if value.get('schema')!='robloxai-owned-native-module-test-v1' or value.get('cleanup_confirmed') is not True:
                    continue
                if receipt.lstat().st_mtime>=cutoff: continue
                # Keep the source-free receipt. No directories or unknown files
                # are removed, and a single cleanup-unconfirmed worker is intact.
                for name in ('trusted-bootstrap.luau','disposable.rbxlx','private-output.log'):
                    path=worker/name
                    if path.exists() or path.is_symlink():
                        raw,identity=owned_file(path,worker)
                        if path.lstat().st_mtime<cutoff:
                            candidates.append((path,worker,identity,'native_diagnostic',len(raw)))
            if len(candidates)>256 or sum(c[4] for c in candidates)>128*1024**2:
                raise WorkflowStoreError('retention_batch_limit')
            plan=[{'kind':kind,'relative_path':str(path.relative_to(self.root)), 'sha256':identity[3], 'bytes':size}
                  for path,_,identity,kind,size in candidates]
            result={'enabled':True,'days':policy.days,'eligible_files':len(plan),'eligible_bytes':sum(c[4] for c in candidates),
                    'plan_sha256':digest(plan),'applied':apply,'removed':0,'can_authorize_execution':False}
            if not apply or not candidates: return result
            intent=self._append({'kind':'removal_intent','time':now,'days':policy.days,'files':plan})
            outcomes=[]
            try:
                for path,root,identity,kind,size in candidates:
                    _,current=owned_file(path,root)
                    if current!=identity: raise WorkflowStoreError('retention_candidate_changed')
                    path.unlink()  # Exact verified file; never recursive or an operator-supplied path.
                    outcomes.append({'sha256':identity[3],'outcome':'removed','kind':kind})
                    result['removed']+=1
            finally:
                self._append({'kind':'removal_outcomes','intent_sha256':intent,'files':outcomes,
                              'complete':len(outcomes)==len(candidates)})
            return result
