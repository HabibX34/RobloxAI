# ============================================================================
# ROBLOXAI | STEP 18.3 SANDBOX WRITE SESSION TESTS
# File: server/tests/test_sandbox_write_session.py
# Version: 0.1.0
# Purpose: Backup-first, exact read evidence, dual consent, plugin report,
#          post-write readback, unknown outcomes and read-only recovery.
# ============================================================================

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.backup_vault import BackupVault
from app.services.change_preview_service import ChangeConflictError, PreviewError
from app.services.sandbox_transaction_journal import JournalError, SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxWriteSession, SandboxWriteSessionError, inspect_after_restart
from app.tools import studio_contract as c
from app.tools.studio_bridge import StudioBridge
from app.tools.studio_cas_lab_contract import (
    APPLY_CONFIRMATION, RESTORE_CONFIRMATION, ORIGINAL_SOURCE, PROPOSED_SOURCE,
    ORIGINAL_SHA256, PROPOSED_SHA256, SANDBOX_TARGET,
)
from app.tools.studio_inspection import StudioInspector, InspectionReceipt
from app.tools.studio_sandbox_cas_transport import SandboxCASCoordinator, PROTOCOL, SandboxTransportError


def receipt(source, *, target=SANDBOX_TARGET, cls='ModuleScript', bad_hash=False):
    request=c.make_request('studio.read_script',target)
    response=c.decode_response(json.dumps({
        'type':'response','version':1,'request_id':request.request_id,
        'operation':'studio.read_script','status':'ok','error':None,
        'result':{'target':list(target),'class_name':cls,'source':source,
                  'sha256':'0'*64 if bad_hash else hashlib.sha256(source.encode()).hexdigest()}
    }),expected_request=request)
    return InspectionReceipt(request,response,datetime.now(timezone.utc))


@pytest.fixture
def env(tmp_path):
    backup=tmp_path/'private-backup';backup.mkdir()
    audit=tmp_path/'private-audit';audit.mkdir()
    vault=BackupVault(backup)
    journal=SandboxTransactionJournal(audit)
    bridge=StudioBridge()
    inspector=StudioInspector(bridge)
    source={'value':ORIGINAL_SOURCE,'class_name':'ModuleScript','reads':0}
    def read(target, *, timeout=20):
        source['reads']+=1
        return receipt(source['value'],cls=source['class_name'])
    inspector.read_script=read
    transport=SandboxCASCoordinator()
    paired=transport.pair(transport.pairing_token_for_local_console_only,PROTOCOL)
    s=SandboxWriteSession(inspector,transport,vault,journal)
    return SimpleNamespace(s=s,inspector=inspector,transport=transport,paired=paired,
                           source=source,journal=journal,vault=vault)


def dispatch(env, operation='apply'):
    phrase=APPLY_CONFIRMATION if operation=='apply' else RESTORE_CONFIRMATION
    s=env.s
    s.prepare(operation)
    request_id=s.queue(phrase)
    message=env.transport.poll(env.paired['session'],1)
    assert message['request_id']==request_id
    return request_id


def report(env, request_id, operation='apply', *, outcome='succeeded', code=None, digest=None):
    if code is None:code='applied' if operation=='apply' else 'restored'
    if digest is None:digest=PROPOSED_SHA256 if operation=='apply' else ORIGINAL_SHA256
    return env.transport.report(env.paired['session'],2,request_id=request_id,
                                outcome=outcome,code=code,observed_sha256=digest)


def test_constructor_rejects_fake_inspector(env):
    with pytest.raises(TypeError):
        SandboxWriteSession(object(),env.transport,env.vault,env.journal)


def test_prepare_first_backup_then_journal_without_enqueue(env):
    result=env.s.prepare('apply')
    assert result.state=='prepared' and result.backup_id in env.vault.list_ids()
    assert env.transport.status().state=='idle'
    assert env.vault.load(result.backup_id).original_source == ORIGINAL_SOURCE
    assert env.source['reads']==1
    assert env.journal.history(result.transaction_id)[0].state=='prepared'
    assert result.automatic_retry_allowed is False
    assert result.can_execute_general_studio_writes is False


def test_prepare_restore_uses_exact_proposed_fixture(env):
    env.source['value']=PROPOSED_SOURCE
    result=env.s.prepare('restore')
    assert result.expected_sha256==PROPOSED_SHA256
    assert env.vault.load(result.backup_id).original_source==PROPOSED_SOURCE


def test_prepare_refuses_unrecognized_source_without_backup(env):
    env.source['value']='return {value=999}'
    with pytest.raises(ChangeConflictError):
        env.s.prepare('apply')
    assert env.vault.list_ids()==()
    assert env.journal.list_ids()==()


def test_prepare_wrong_class_cannot_back_up(env):
    env.source['class_name']='Script'
    with pytest.raises(ChangeConflictError):
        env.s.prepare('apply')
    assert env.vault.list_ids()==()


def test_prepare_wrong_target_read_rejected(env):
    env.inspector.read_script=lambda *a,**kw:receipt(ORIGINAL_SOURCE,target=('Workspace','Wrong'))
    with pytest.raises(PreviewError):
        env.s.prepare('apply')


def test_prepare_bad_hash_rejected_before_vault(env):
    with pytest.raises(c.StudioProtocolError):
        receipt(ORIGINAL_SOURCE,bad_hash=True)
    assert env.vault.list_ids()==()


def test_prepare_requires_valid_operation(env):
    with pytest.raises(SandboxWriteSessionError):
        env.s.prepare('script.delete')


def test_prepare_is_one_attempt(env):
    env.s.prepare('apply')
    with pytest.raises(SandboxWriteSessionError,match='one_attempt'):
        env.s.prepare('apply')


def test_queue_before_prepare_refused(env):
    with pytest.raises(SandboxWriteSessionError,match='prepare'):
        env.s.queue(APPLY_CONFIRMATION)


@pytest.mark.parametrize('bad',[None,'','apply sandbox','RESTORE SANDBOX','YES','APPLY SANDBOX '],ids=['none','empty','lower','restore','yes','trailing'])
def test_queue_requires_exact_local_consent(env,bad):
    p=env.s.prepare('apply')
    with pytest.raises(SandboxWriteSessionError):
        env.s.queue(bad)
    assert env.journal.load(p.transaction_id).state=='prepared'
    assert env.transport.status().state=='idle'


def test_queue_requires_paired_plugin(env):
    s=env.s
    s.prepare('apply')
    env.transport._session=None
    with pytest.raises(SandboxWriteSessionError,match='not_paired'):
        s.queue(APPLY_CONFIRMATION)


def test_concurrent_edit_after_backup_refuses_delivery(env):
    p=env.s.prepare('apply')
    env.source['value']='-- new human edits'
    with pytest.raises(ChangeConflictError):
        env.s.queue(APPLY_CONFIRMATION)
    assert env.journal.load(p.transaction_id).state=='prepared'
    assert env.transport.status().state=='idle'
    assert env.vault.load(p.backup_id).original_source==ORIGINAL_SOURCE


def test_queue_twice_refused_even_while_waiting(env):
    dispatch(env)
    with pytest.raises(SandboxWriteSessionError,match='one_shot'):
        env.s.queue(APPLY_CONFIRMATION)


def test_queue_records_intent_before_enqueue_and_correlation(env):
    request_id=dispatch(env)
    p=env.journal.load(env.s._transaction_id)
    assert p.state=='queued' and p.request_id==request_id
    assert [e.state for e in env.journal.history(p.transaction_id)]==['prepared','queue_intent','queued']


def test_success_requires_separate_studio_readback(env):
    request_id=dispatch(env)
    report(env,request_id)
    result=env.s.progress()
    assert result.state=='unknown'  # plugin said applied, but read-only Studio still reports OLD
    assert result.observed_sha256 is None
    assert env.journal.load(result.transaction_id).state=='unknown'


def test_success_verified_only_after_readback(env):
    request_id=dispatch(env)
    env.source['value']=PROPOSED_SOURCE
    report(env,request_id)
    result=env.s.progress()
    assert result.state=='verified'
    assert result.observed_sha256==PROPOSED_SHA256
    assert env.source['reads']==3  # prepare, prequeue, postwrite
    assert [x.state for x in env.journal.history(result.transaction_id)][-3:]==['delivered','plugin_succeeded','verified']
    assert result.independently_attested is False


def test_restoration_end_to_end(env):
    env.source['value']=PROPOSED_SOURCE
    request_id=dispatch(env,'restore')
    env.source['value']=ORIGINAL_SOURCE
    report(env,request_id,'restore')
    result=env.s.progress()
    assert result.state=='verified' and result.observed_sha256==ORIGINAL_SHA256


def test_intermediate_delivery_is_not_success(env):
    dispatch(env)
    result=env.s.progress()
    assert result.state=='delivered'
    assert env.journal.needs_human_reconciliation(result.transaction_id)


def test_expired_unknown_report_never_auto_retried(env):
    dispatch(env)
    env.transport._transaction.state='unknown'
    env.transport._transaction.outcome='unknown'
    result=env.s.progress()
    assert result.state=='unknown'
    with pytest.raises(SandboxWriteSessionError):
        env.s.queue(APPLY_CONFIRMATION)


def test_plugin_conflict_never_verified(env):
    request_id=dispatch(env)
    report(env,request_id,outcome='conflict',code='conflict',digest=ORIGINAL_SHA256)
    result=env.s.progress()
    assert result.state=='plugin_failed'
    assert env.source['value']==ORIGINAL_SOURCE


def test_inconsistent_success_downgraded_to_unknown(env):
    request_id=dispatch(env)
    env.transport.report(env.paired['session'],2,request_id=request_id,
                         outcome='succeeded',code='applied',observed_sha256=ORIGINAL_SHA256)
    assert env.s.progress().state=='unknown'


def test_verification_read_error_is_unknown(env):
    rid=dispatch(env)
    report(env,rid)
    def blocked(*a,**kw):raise TimeoutError('read_only_plugin_unavailable')
    env.inspector.read_script=blocked
    assert env.s.progress().state=='unknown'


def test_close_unfinished_is_recorded_unknown(env):
    dispatch(env)
    result=env.s.close_unfinished()
    assert result.state=='unknown'
    assert env.journal.mark_unknown_after_restart(result.transaction_id).state=='unknown'


def test_close_prepared_without_queuing_is_conservative_unknown(env):
    env.s.prepare('apply')
    assert env.s.close_unfinished().state=='unknown'


def test_recovery_annotates_desired_state_without_writing(env):
    p=env.s.prepare('apply')
    env.s.close_unfinished()
    env.source['value']=PROPOSED_SOURCE
    restored=inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id, old_session_stopped=True)
    assert restored.state=='observed_desired'
    assert restored.can_execute_general_studio_writes is False
    assert len(env.journal.history(p.transaction_id))==3  # prepared, unknown, observation


def test_recovery_annotates_original_state_without_claiming_no_write(env):
    p=env.s.prepare('apply')
    env.s.close_unfinished()
    restored=inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id, old_session_stopped=True)
    assert restored.state=='observed_expected'
    assert restored.automatic_retry_allowed is False


def test_recovery_rejects_backup_integrity_mismatch(env):
    p=env.s.prepare('apply')
    env.s.close_unfinished()
    path=env.vault.root/f'{p.backup_id}.json'
    path.write_text('corrupted')
    with pytest.raises(Exception):
        inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id, old_session_stopped=True)
    assert env.transport.status().state=='idle'


def test_recovery_uses_fresh_read_not_saved_source_as_current_state(env):
    p=env.s.prepare('apply')
    env.s.close_unfinished()
    env.source['value']='return {overwritten_by_human=true}'
    restored=inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id, old_session_stopped=True)
    assert restored.state=='observed_other'


def test_recovery_requires_old_session_shutdown_acknowledgement(env):
    p=env.s.prepare('apply')
    env.s.close_unfinished()
    with pytest.raises(SandboxWriteSessionError,match='explicit_old_session_shutdown'):
        inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id)


def test_recovery_after_queued_request_must_wait_for_pending_studio_confirmation(env):
    p=env.s.prepare('apply')
    env.s.queue(APPLY_CONFIRMATION)
    env.s.close_unfinished()
    with pytest.raises(SandboxWriteSessionError,match='confirmation_window_not_expired'):
        inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id,
                              old_session_stopped=True)
    # Advance only the trusted recovery deadline check, not the receipt clock.
    from datetime import timedelta
    checked=inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id,
                    old_session_stopped=True,clock=lambda:datetime.now(timezone.utc)+timedelta(seconds=250))
    assert checked.state=='observed_expected' and checked.automatic_retry_allowed is False


def test_recovery_does_not_create_write_request(env):
    p=env.s.prepare('apply')
    env.s.close_unfinished()
    inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id, old_session_stopped=True)
    assert env.transport.status().state=='idle'


def test_recovery_cannot_override_verified(env):
    rid=dispatch(env)
    env.source['value']=PROPOSED_SOURCE
    report(env,rid)
    p=env.s.progress()
    with pytest.raises(JournalError):
        inspect_after_restart(env.inspector,env.journal,env.vault,p.transaction_id, old_session_stopped=True)


def test_journal_stores_no_source_or_token_even_after_result(env):
    rid=dispatch(env)
    env.source['value']=PROPOSED_SOURCE
    report(env,rid)
    env.s.progress()
    all_data=''.join(f.read_text() for f in env.journal.root.rglob('*.json'))
    assert ORIGINAL_SOURCE not in all_data and PROPOSED_SOURCE not in all_data
    assert env.transport.pairing_token_for_local_console_only not in all_data


def test_journal_requires_private_distinct_dir_not_in_git(env,tmp_path):
    (tmp_path/'.git').mkdir()
    bad=tmp_path/'bad';bad.mkdir()
    journal=SandboxTransactionJournal(bad)
    with pytest.raises(JournalError):
        journal.list_ids()
