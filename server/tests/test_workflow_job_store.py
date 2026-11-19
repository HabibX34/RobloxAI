# ============================================================================
# ROBLOXAI | GENERAL JOB STORAGE ACCEPTANCE
# File: server/tests/test_workflow_job_store.py
# Purpose: Real SQLite ownership, recovery, budgets, decisions and migrations.
# Security: No fake Studio receipt is presented as native execution evidence.
# ============================================================================
from contextlib import closing
from hashlib import sha256
import json
import sqlite3

import pytest

from app.services.job_runtime import DurableJobRuntime, JobRuntimeBudgetError, JobRuntimeLimits
from app.storage.workflow_artifacts import WorkflowArtifacts
from app.storage.workflow_job_store import WorkflowJobStore, WorkflowStoreError, digest


@pytest.fixture
def owned_job(tmp_path):
    store = WorkflowJobStore(tmp_path)
    definition = {'schema': 1, 'goal': 'Private task', 'target': ['ServerStorage', 'Module']}
    job = store.create(definition)
    with store.ownership(job) as owner:
        attempt = store.open_attempt(job, digest(definition), owner=owner)
        yield store, job, attempt, owner


def test_same_budget_engine_preserves_charges_and_deadline_across_recovery(owned_job):
    store, job, attempt, owner = owned_job
    limits = JobRuntimeLimits(actions=3, model_calls=2, output_tokens=200, input_characters=1000)
    runtime = DurableJobRuntime(store, attempt, limits)
    runtime.transition('running')
    runtime.reserve_actions(1)
    runtime.reserve_model('private source', 'system', 100)
    runtime.record_retry('S3')
    first = runtime.snapshot()
    store.append(attempt, 'inspected', {'source_sha256': 'a' * 64})
    runtime.transition('interrupted')
    store.finish_attempt(attempt, 'interrupted', reason='controlled_interruption')
    owner.release()
    with store.ownership(job) as resumed:
        second = store.open_attempt(job, store.get(job)['intent_fingerprint'], owner=resumed)
        recovered = DurableJobRuntime(store, second, limits)
        state = recovered.snapshot()
        assert state['actions_reserved'] == state['model_calls'] == 1
        assert state['retries'] == {'S3': 1}
        assert state['deadline_at'] == first['deadline_at']
        recovered.reserve_actions(2)
        with pytest.raises(JobRuntimeBudgetError): recovered.reserve_actions(1)
        assert store.get(job)['events'][0]['kind'] == 'inspected'


def test_kernel_ownership_and_exact_intent_are_required(owned_job):
    store, job, _, owner = owned_job
    with pytest.raises(Exception, match='locked|busy'):
        store.ownership(job).acquire()
    with pytest.raises(WorkflowStoreError, match='intent_changed'):
        store.open_attempt(job, 'b' * 64, owner=owner)
    owner.release()
    with pytest.raises(WorkflowStoreError, match='kernel_ownership'):
        store.open_attempt(job, store.get(job)['intent_fingerprint'], owner=owner)


def test_disappearing_sqlite_rollback_journal_is_not_a_damaged_database(owned_job,monkeypatch):
    from pathlib import Path
    store,job,_,_=owned_job
    original=Path.lstat
    seen=[]
    def during_commit(path,*args,**kwargs):
        if path.name=='workflow.sqlite3-journal':
            seen.append(path)
            raise FileNotFoundError('SQLite committed and removed its journal')
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'lstat',during_commit)
    assert store.get(job)['job_id']==job and seen


def test_durable_stop_fences_reservation_receipt_decision_and_restart(owned_job):
    store, job, attempt, owner = owned_job
    runtime = DurableJobRuntime(store, attempt, JobRuntimeLimits())
    context = {'source_sha256': 'a' * 64, 'policy_sha256': 'b' * 64}
    request = store.request_review(attempt, 'write', context)
    assert store.stop(job)['quiescence_confirmed'] is False
    assert store.stop(job)['requested'] is True
    with pytest.raises(Exception, match='stop'): runtime.reserve_actions(1)
    with pytest.raises(WorkflowStoreError, match='stop'): store.append(attempt, 'inspected', {})
    with pytest.raises(WorkflowStoreError, match='stop'):
        store.decide(request, context_sha256=digest(context), approve=True,
                     confirmation='APPROVE ' + request + ' ' + digest(context))
    owner.release()
    with store.ownership(job) as resumed:
        with pytest.raises(WorkflowStoreError, match='stop'):
            store.open_attempt(job, store.get(job)['intent_fingerprint'], owner=resumed)


def test_review_exact_confirmation_persists_as_data_and_is_reissued(owned_job):
    store, job, attempt, _ = owned_job
    context = {'target': ['ServerStorage', 'Module'], 'source_sha256': 'a' * 64}
    request = store.request_review(attempt, 'write', context)
    with pytest.raises(WorkflowStoreError, match='exact_review'):
        store.decide(request, confirmation='APPROVE', context_sha256=digest(context), approve=True)
    receipt = store.decide(request, confirmation='APPROVE ' + request + ' ' + digest(context),
                           context_sha256=digest(context), approve=True)
    assert receipt['can_authorize_execution'] is False
    with pytest.raises(WorkflowStoreError):
        store.decide(request, confirmation='APPROVE ' + request + ' ' + digest(context),
                     context_sha256=digest(context), approve=True)
    replacement = store.request_review(attempt, 'write', dict(context, source_sha256='b' * 64), predecessor=request)
    history = store.get(job)
    assert history['decisions'][0]['decision'] == 'approved'
    assert history['decisions'][1]['decision'] == 'pending'
    assert history['decisions'][1]['predecessor'] == request
    assert replacement != request


def test_upgrade_downgrade_preserve_job_budget_and_refuse_used_decision_loss(owned_job):
    store, job, attempt, _ = owned_job
    runtime = DurableJobRuntime(store, attempt, JobRuntimeLimits())
    runtime.reserve_actions(1)
    before = store.get(job)
    store.migrate(1)
    assert store.get(job)['runtime']['actions_reserved'] == 1
    store.migrate(2)
    assert store.get(job)['intent_fingerprint'] == before['intent_fingerprint']
    store.request_review(attempt, 'question', {'Q1': 'Choose the current module'})
    with pytest.raises(WorkflowStoreError, match='discard_decision'):
        store.migrate(1)
    assert len(store.get(job)['decisions']) == 1


def test_chain_corruption_is_detected_without_rewriting_history(owned_job):
    store, job, attempt, _ = owned_job
    store.append(attempt, 'inspected', {'source_sha256': 'a' * 64})
    with closing(sqlite3.connect(store._path)) as db:
        with db:
            db.execute("UPDATE workflow_events SET payload_json='{}'")
    original = store._path.read_bytes()
    with pytest.raises(WorkflowStoreError, match='damaged_workflow_receipt'):
        store.get(job)
    assert store._path.read_bytes() == original


def test_final_receipt_and_runtime_complete_atomically_and_cannot_restart(owned_job):
    store, job, attempt, owner = owned_job
    runtime = DurableJobRuntime(store, attempt, JobRuntimeLimits())
    runtime.transition('running')
    store.complete(attempt, {'final_source_sha256': 'a' * 64, 'native_result_sha256': 'b' * 64})
    history = store.get(job)
    assert history['events'][-1]['kind'] == 'completed'
    assert history['runtime']['phase'] == history['attempts'][-1]['status'] == 'completed'
    owner.release()
    with store.ownership(job) as resumed:
        with pytest.raises(WorkflowStoreError, match='terminal'):
            store.open_attempt(job, history['intent_fingerprint'], owner=resumed)


def test_private_artifacts_bind_exact_utf8_and_refuse_tampering(tmp_path):
    artifacts = WorkflowArtifacts(tmp_path)
    source = '-- مرحبا\nreturn {value=1}\n'
    key = artifacts.put(source)
    assert key == sha256(source.encode('utf-8')).hexdigest()
    assert artifacts.put(source) == key and artifacts.get(key) == source
    artifacts._path(key).write_text('tampered', encoding='utf-8')
    with pytest.raises(WorkflowStoreError, match='damaged'): artifacts.get(key)
    with pytest.raises(WorkflowStoreError): artifacts.get('../outside')


@pytest.mark.parametrize('change', ["decision='approved'", "answer_json='{}'", "subject='test'"])
def test_decision_row_cannot_disagree_with_immutable_provenance(owned_job, change):
    store, job, attempt, _ = owned_job
    store.request_review(attempt, 'question', {'question': 'Choose the current behavior'})
    with closing(sqlite3.connect(store._path)) as db:
        with db:
            db.execute('UPDATE workflow_decisions SET ' + change)
    with pytest.raises(WorkflowStoreError, match='damaged_workflow_review'):
        store.get(job)
