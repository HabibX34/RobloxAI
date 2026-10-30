# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 1 LOCKED SOURCE-TRANSACTION TESTS
# File: server/tests/test_scoped_cas_lab_session.py
# Version: 0.1.0
# ============================================================================
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.services.backup_vault import BackupVault
from app.services.scoped_cas_lab_journal import ScopedLabJournal, ScopedJournalError
from app.services.scoped_cas_lab_session import ScopedCASLabSession, ScopedLabSessionError
from app.services.write_target_lock import StudioTargetLock, TargetLockError
from app.tools import studio_contract as c
from app.tools.scoped_cas_transport import (
    ScopedCASIntent, ScopedCASCoordinator, SCOPED_PROTOCOL,
    SOURCE_HEADER, ALLOWED_TARGETS, PROJECT,
)
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_inspection import StudioInspector, InspectionReceipt

OLD=SOURCE_HEADER+'return {value=1}'
NEW=SOURCE_HEADER+'return {value=2, label="reviewed"}'

def receipt(source,target,cls='ModuleScript'):
    request=c.make_request('studio.read_script',target)
    response=c.decode_response(json.dumps({
        'type':'response','version':1,'request_id':request.request_id,
        'operation':'studio.read_script','status':'ok','error':None,
        'result':{'target':list(target),'class_name':cls,'source':source,
                  'sha256':sha256(source.encode()).hexdigest()},
    }),expected_request=request)
    return InspectionReceipt(request,response,datetime.now(timezone.utc))

@pytest.fixture
def env(tmp_path):
    roots=[tmp_path/n for n in ('backups','journals','locks')]
    for p in roots:p.mkdir()
    intent=ScopedCASIntent.for_disposable_test(ALLOWED_TARGETS[0],OLD,NEW)
    coordinator=ScopedCASCoordinator()
    pairing=coordinator.pair(coordinator.pairing_token_for_local_console_only,SCOPED_PROTOCOL)
    inspector=StudioInspector(StudioBridge())
    source={'text':OLD,'cls':'ModuleScript','reads':0}
    def read(target,*,timeout=20):
        source['reads']+=1
        return receipt(source['text'],target,source['cls'])
    inspector.read_script=read
    vault=BackupVault(roots[0]);journal=ScopedLabJournal(roots[1]);lock=StudioTargetLock(roots[2],project=PROJECT,target=intent.target)
    session=ScopedCASLabSession(inspector=inspector,coordinator=coordinator,backup=vault,
                                journal=journal,lock=lock,intent=intent)
    yield SimpleNamespace(session=session,coordinator=coordinator,pairing=pairing,
                          source=source,backup=vault,journal=journal,lock=lock,intent=intent)
    session.close()


def dispatch(e):
    e.session.prepare()
    tx=e.session.queue(e.intent.console_confirmation)
    assert e.coordinator.poll(e.pairing['session'],1)['request_id']==tx
    return tx


def report(e,tx,outcome='succeeded',code='written',hash=None):
    return e.coordinator.report(e.pairing['session'],2,request_id=tx,outcome=outcome,code=code,
                                observed_sha256=hash or e.intent.proposed_sha256)


def test_prepare_backups_source_before_queue(env):
    s=env.session;result=s.prepare()
    assert result.state=='prepared' and result.lock_held
    assert env.coordinator.status().state=='idle'
    backup_id=env.journal.history(result.transaction_id)[0]['backup_id']
    assert env.backup.load(backup_id).original_source==OLD
    assert env.source['reads']==1


def test_prepare_rejects_stale_source_before_backup(env):
    env.source['text']=NEW
    with pytest.raises(ScopedLabSessionError):env.session.prepare()
    assert not env.lock.held and env.backup.list_ids()==()
    assert env.journal.audit()==[]


def test_wrong_class_rejected_before_backup(env):
    env.source['cls']='Script'
    with pytest.raises(ScopedLabSessionError):env.session.prepare()
    assert env.backup.list_ids()==()


def test_os_lock_held_during_backup_and_queue(env):
    s=env.session;s.prepare()
    with pytest.raises(TargetLockError):
        competing=StudioTargetLock(env.lock.root,project=PROJECT,target=env.intent.target)
        competing.acquire()
    s.queue(env.intent.console_confirmation)
    assert env.lock.held


def test_queue_needs_review_confirmation(env):
    env.session.prepare()
    with pytest.raises(ScopedLabSessionError):env.session.queue('QUEUE WRONG')
    assert env.coordinator.status().state=='idle'
    assert env.journal.history(env.session.txid)[-1]['state']=='prepared'


def test_concurrent_source_change_blocks_transport(env):
    env.session.prepare()
    env.source['text']=SOURCE_HEADER+'return {other=1}'
    with pytest.raises(ScopedLabSessionError):env.session.queue(env.intent.console_confirmation)
    assert env.coordinator.status().state=='idle'


def test_queue_intent_is_durable_before_one_shot_transport(env):
    tx=dispatch(env)
    assert tx
    assert [x['state'] for x in env.journal.history(env.session.txid)]==['prepared','queue_intent','queued']
    with pytest.raises(ScopedLabSessionError):env.session.queue(env.intent.console_confirmation)


def test_intermediate_delivery_still_holds_lock(env):
    dispatch(env)
    result=env.session.progress()
    assert result.state=='delivered' and result.lock_held
    assert env.lock.held


def test_success_requires_separate_readback(env):
    tx=dispatch(env);report(env,tx)
    outcome=env.session.progress()
    assert outcome.state=='unknown' and outcome.lock_held
    assert env.lock.held


def test_verified_success_releases_lock(env):
    tx=dispatch(env)
    env.source['text']=NEW
    report(env,tx)
    result=env.session.progress()
    assert result.state=='verified' and result.observed_sha256==env.intent.proposed_sha256
    assert not result.lock_held and not env.lock.held
    assert env.source['reads']==3
    assert [x['state'] for x in env.journal.history(result.transaction_id)]==[
        'prepared','queue_intent','queued','delivered','plugin_succeeded','verified']
    assert result.independently_attested is False


def test_conflict_never_verifies(env):
    tx=dispatch(env)
    report(env,tx,outcome='conflict',code='conflict',hash=env.intent.expected_sha256)
    result=env.session.progress()
    assert result.state=='unknown'
    assert env.journal.history(env.session.txid)[-1]['state']=='unknown'


def test_exit_after_prepare_marks_unknown(env):
    env.session.prepare()
    txid=env.session.txid
    env.session.close()
    assert not env.lock.held
    assert env.journal.history(txid)[-1]['state']=='unknown'
    with pytest.raises(ScopedJournalError):env.journal.assert_clear('/'.join(env.intent.target))


def test_exit_after_delivery_is_unknown(env):
    dispatch(env)
    env.session.close()
    assert env.journal.history(env.session.txid)[-1]['state']=='unknown'


def test_no_auto_retries_after_unknown(env):
    dispatch(env)
    env.session.close()
    with pytest.raises(ScopedLabSessionError):env.session.queue(env.intent.console_confirmation)
    assert env.coordinator.status().transaction_id is not None


def test_recovered_unknown_prevents_next_prepare(env):
    dispatch(env)
    env.session.close()
    new_lock=StudioTargetLock(env.lock.root,project=PROJECT,target=env.intent.target)
    other=ScopedCASLabSession(inspector=env.session.inspector,coordinator=env.coordinator,
                              backup=env.backup,journal=env.journal,lock=new_lock,intent=env.intent)
    with pytest.raises(ScopedJournalError,match='unresolved_prior_scoped_write'):other.prepare()
    assert not new_lock.held


def test_constructor_wrong_lock_identity_rejected(env):
    other=StudioTargetLock(env.lock.root,project=PROJECT,target=ALLOWED_TARGETS[1])
    with pytest.raises(ScopedLabSessionError):
        ScopedCASLabSession(inspector=env.session.inspector,coordinator=env.coordinator,
                            backup=env.backup,journal=env.journal,lock=other,intent=env.intent)


def test_wrong_private_directory_rejected(env):
    with pytest.raises(ScopedLabSessionError):
        ScopedCASLabSession(inspector=env.session.inspector,coordinator=env.coordinator,
                            backup=env.backup,journal=ScopedLabJournal(env.backup.root),
                            lock=env.lock,intent=env.intent)


def test_close_without_transaction_is_safe(env):
    env.session.close()
    assert not env.lock.held
    assert env.journal.audit()==[]


def test_cli_is_only_disposable_and_off_git():
    script=(Path(__file__).resolve().parents[1]/'try_scoped_cas_lab.py').read_text()
    assert '--enable-disposable-scoped-lab' in script
    assert 'General Studio writes enabled: False' in script
    assert 'LAB WRITE POLICY: BLOCKED' in script
    assert 'read-only' in script.lower()
    assert 'lock.acquire()' in script
    assert 'proposed_source_file_must_be_outside_git' in script
