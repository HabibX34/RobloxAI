# ============================================================================
# ROBLOXAI | AUDIT REDACTION AND RETENTION REGRESSION
# File: server/tests/test_workflow_privacy.py
# Purpose: Real durable chains and exact-file retention; all data is synthetic.
# Security: Recovery state and live/shared content must survive maintenance.
# ============================================================================
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import time

import pytest

from app.services.job_runtime import DurableJobRuntime,JobRuntimeLimits
from app.services.workflow_audit import AuditExportPolicy,export_job
from app.services.workflow_retention import DiagnosticRetention,WorkflowRetention
from app.storage.workflow_artifacts import WorkflowArtifacts
from app.storage.workflow_job_store import WorkflowJobStore,WorkflowStoreError,digest


@pytest.fixture
def data(tmp_path):
    for name in ('editor','jobs','tests'): (tmp_path/name).mkdir()
    store=WorkflowJobStore(tmp_path/'jobs')
    artifacts=WorkflowArtifacts(tmp_path/'jobs')
    return tmp_path,store,artifacts


def job_with_content(store,artifacts,text,*,status='completed'):
    definition={'project':'PrivateProject','target':['ServerStorage','PrivateModule'],
        'request':'password=EXAMPLE_PRIVATE_PASSWORD', 'policy_sha256':'a'*64,
        'plan':{'steps':[{'id':'S1','kind':'inspect','depends_on':[]}]}}
    job=store.create(definition)
    with store.ownership(job) as owner:
        attempt=store.open_attempt(job,digest(definition),owner=owner)
        runtime=DurableJobRuntime(store,attempt,JobRuntimeLimits())
        runtime.transition('running')
        runtime.reserve_actions(1)
        key=artifacts.put(text)
        store.append(attempt,'drafted',{'source_ref':key,'source':text,'approved':True,'outcome':'source'})
        request=store.request_review(attempt,'question',{'question':'Private question','source_sha256':'b'*64})
        context=store.get(job)['decisions'][0]['context_sha256']
        store.decide(request,confirmation='APPROVE '+request+' '+context,context_sha256=context,approve=True,
            answers={'answer':'Private answer EXAMPLE_PRIVATE_PASSWORD'})
        if status=='completed': store.complete(attempt,{'final_source_sha256':key})
        else:
            runtime.transition('interrupted')
            store.finish_attempt(attempt,status,reason='fixture_interruption')
    return job,key


def age(path):
    then=time.time()-3*86400
    os.utime(path,(then,then))


def test_audit_connects_current_receipts_without_private_text_or_fake_grants(data):
    root,store,artifacts=data
    job,key=job_with_content(store,artifacts,'return {api_key="EXAMPLE_PRIVATE_PASSWORD"}')
    audit=export_job(store,job)
    raw=json.dumps(audit)
    for hidden in ('EXAMPLE_PRIVATE_PASSWORD','Private answer','Private question','PrivateProject','PrivateModule','return {'):
        assert hidden not in raw
    assert audit['events'][0]['details']['source_ref']==key
    assert audit['decisions'][0]['decision']=='approved'
    assert audit['runtime']['actions_reserved']==1
    assert audit['events'][-1]['details']['final_source_sha256']==key
    assert audit['can_authorize_execution'] is False and '"approved": true' not in raw
    named=export_job(store,job,policy=AuditExportPolicy(True,('PrivateProject',job)))
    assert named['project']=='[REDACTED]' and named['job_id']=='[REDACTED]'


def test_retention_dry_run_and_explicit_exact_file_removal_keep_history(data):
    root,store,artifacts=data
    job,key=job_with_content(store,artifacts,'PRIVATE_SOURCE')
    path=artifacts._path(key);age(path)
    # An old completion time is supplied by a future maintenance clock; no
    # database history is edited to fabricate an expiry or reset a budget.
    now=time.time()+3*86400
    retention=WorkflowRetention(root)
    before=store.get(job)
    assert retention.prune()['enabled'] is False and path.exists()
    plan=retention.prune(DiagnosticRetention(1,True),now=now)
    assert plan['eligible_files']==1 and path.exists() and not retention.ledger.exists()
    result=retention.prune(DiagnosticRetention(1,True),apply=True,now=now)
    assert result['removed']==1 and not path.exists()
    rows=retention._read_ledger()
    assert [r['payload']['kind'] for r in rows]==['removal_intent','removal_outcomes']
    assert rows[-1]['payload']['complete'] is True
    assert store.get(job)['events']==before['events']
    assert store.get(job)['runtime']['actions_reserved']==before['runtime']['actions_reserved']
    assert retention.prune(DiagnosticRetention(1,True),apply=True,now=now)['removed']==0


def test_resumable_shared_content_and_live_job_are_protected(data):
    root,store,artifacts=data
    completed,key=job_with_content(store,artifacts,'SHARED_SOURCE')
    interrupted,other=job_with_content(store,artifacts,'SHARED_SOURCE',status='interrupted')
    assert key==other
    age(artifacts._path(key))
    retention=WorkflowRetention(root)
    assert retention.prune(DiagnosticRetention(1,True),apply=True,now=time.time()+3*86400)['removed']==0
    with store.ownership(interrupted):
        with pytest.raises(Exception,match='locked|busy'):
            retention.prune(DiagnosticRetention(1,True),apply=True,now=time.time()+3*86400)
    assert artifacts.get(key)=='SHARED_SOURCE'


def test_native_diagnostics_need_cleanup_proof_and_never_remove_receipts(data):
    root,store,artifacts=data
    job_with_content(store,artifacts,'new')
    for name,clean in (('clean',True),('unknown',False)):
        worker=root/'tests'/('RobloxAI_OwnedTest_'+name);worker.mkdir()
        (worker/'receipt.json').write_text(json.dumps({'schema':'robloxai-owned-native-module-test-v1','cleanup_confirmed':clean}),encoding='utf-8')
        for filename in ('disposable.rbxlx','private-output.log','trusted-bootstrap.luau'):
            (worker/filename).write_text('PRIVATE_DIAGNOSTIC',encoding='utf-8');age(worker/filename)
        age(worker/'receipt.json')
    retention=WorkflowRetention(root)
    result=retention.prune(DiagnosticRetention(1,True),apply=True)
    assert result['removed']==3
    assert (root/'tests/RobloxAI_OwnedTest_clean/receipt.json').exists()
    assert (root/'tests/RobloxAI_OwnedTest_unknown/disposable.rbxlx').exists()


def test_linked_candidate_and_damaged_ledger_refuse_before_any_removal(data):
    root,store,artifacts=data
    job,key=job_with_content(store,artifacts,'source')
    path=artifacts._path(key);age(path)
    external=root/'preserved.txt';os.link(path,external)
    retention=WorkflowRetention(root)
    with pytest.raises(WorkflowStoreError,match='invalid_workflow_artifact'):
        retention.prune(DiagnosticRetention(1,True),apply=True,now=time.time()+3*86400)
    assert path.exists() and external.exists() and not retention.ledger.exists()
    external.unlink()  # Only this test-created hard link, after the refusal assertion.
    retention.ledger.write_text('{"corrupt":true}\n',encoding='utf-8')
    with pytest.raises(WorkflowStoreError,match='damaged_retention'):
        retention.prune(DiagnosticRetention(1,True),apply=True,now=time.time()+3*86400)
    assert path.exists()


def test_audit_console_default_is_inert(monkeypatch,capsys):
    import workflow_audit
    monkeypatch.setattr(workflow_audit,'WorkflowJobStore',lambda *_: (_ for _ in ()).throw(AssertionError('disabled')))
    assert workflow_audit.main([])==0 and 'DISABLED' in capsys.readouterr().out


def test_changed_file_after_durable_removal_intent_is_preserved(data,monkeypatch):
    root,store,artifacts=data
    _,key=job_with_content(store,artifacts,'original')
    path=artifacts._path(key);age(path)
    retention=WorkflowRetention(root)
    append=retention._append
    def concurrent_change(payload):
        receipt=append(payload)
        if payload['kind']=='removal_intent': path.write_text('changed after intent',encoding='utf-8')
        return receipt
    monkeypatch.setattr(retention,'_append',concurrent_change)
    with pytest.raises(WorkflowStoreError,match='candidate_changed'):
        retention.prune(DiagnosticRetention(1,True),apply=True,now=time.time()+3*86400)
    assert path.read_text(encoding='utf-8')=='changed after intent'
    rows=retention._read_ledger()
    assert rows[-1]['payload']['complete'] is False and rows[-1]['payload']['files']==[]


def test_unresolved_editor_intent_blocks_retention_and_preserves_backups(data):
    from types import SimpleNamespace
    from uuid import uuid4
    from app.storage.local_editor_journal import LocalEditorJournal
    root,store,artifacts=data
    _,key=job_with_content(store,artifacts,'source')
    age(artifacts._path(key))
    journal=LocalEditorJournal(root/'editor')
    preview=SimpleNamespace(preview_id=str(uuid4()),project_name='Fixture',target=('ServerStorage','Module'),
        expected_sha256='a'*64,proposed_sha256='b'*64,plan_fingerprint='c'*64,action_fingerprint='d'*64)
    journal.begin(str(uuid4()),preview,str(uuid4()),'e'*64,'f'*64)
    backups=root/'editor/backups';backups.mkdir()
    backup=backups/'preserved-fixture.txt';backup.write_text('PRIVATE_BACKUP',encoding='utf-8')
    before=journal.path.read_bytes()
    with pytest.raises(WorkflowStoreError,match='unresolved_editor_history'):
        WorkflowRetention(root).prune(DiagnosticRetention(1,True),apply=True,now=time.time()+3*86400)
    assert journal.path.read_bytes()==before and artifacts.get(key)=='source' and backup.exists()
