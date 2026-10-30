# ============================================================================
# ROBLOXAI | STEP 18.3 REAL LOOPBACK HTTP INTEGRATION TESTS (FAKE PEERS)
# File: server/tests/test_sandbox_write_session_http.py
# Version: 0.1.0
# Purpose: Exercise BOTH localhost listeners + strict receipts + journal.
# Security: Simulated plugin data, not actual Roblox Studio or Lua execution.
# ============================================================================

from __future__ import annotations

import hashlib
import http.client
import json
import threading
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.backup_vault import BackupVault
from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.services.sandbox_write_session import SandboxWriteSession
from app.tools import studio_contract as c
from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
from app.tools.studio_cas_lab_contract import (
    ORIGINAL_SOURCE, PROPOSED_SOURCE, ORIGINAL_SHA256, PROPOSED_SHA256,
    APPLY_CONFIRMATION, RESTORE_CONFIRMATION, SANDBOX_TARGET,
)
from app.tools.studio_inspection import StudioInspector
from app.tools.studio_sandbox_cas_transport import LocalSandboxCASTransport, PROTOCOL


def post(port, path, data, *, token=None, nonce=None, session=None, header_session=False):
    headers={'Content-Type':'application/json'}
    if token is not None: headers['X-RobloxAI-Token']=token
    if nonce is not None: headers['X-RobloxAI-Nonce']=nonce
    if session is not None and header_session: headers['X-RobloxAI-Session']=session
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
    try:
        conn.request('POST',path,body=json.dumps(data).encode(),headers=headers)
        response=conn.getresponse()
        return response.status,json.loads(response.read())
    finally:conn.close()


@pytest.fixture
def env(tmp_path):
    backup=tmp_path/'backups';backup.mkdir()
    audit=tmp_path/'journal';audit.mkdir()
    bridge=StudioBridge()
    read=LocalStudioBridgeServer(bridge,port=0);read.start()
    lab=LocalSandboxCASTransport(port=0);lab.start()
    state={'source':ORIGINAL_SOURCE,'seq':1}
    inspector=StudioInspector(bridge)
    original_read=inspector.read_script
    # A negative fake-plugin response may never satisfy the bridge ticket.
    # Keep timeout short in tests so the worker exits deterministically.
    inspector.read_script=lambda target, *, timeout=20: original_read(target, timeout=1.5)
    session=SandboxWriteSession(inspector,lab.coordinator,
                                BackupVault(backup),SandboxTransactionJournal(audit))
    e=SimpleNamespace(bridge=bridge,read=read,lab=lab,session=session,state=state,
                      journal=session._journal,vault=session._vault)
    try:yield e
    finally:
        lab.stop()
        read.close()


def pair_read(e):
    code,reply=post(e.read.port,'/v1/connect',{
        'type':'hello','versions':[1],'capabilities':sorted(c.READ_OPERATIONS),
        'plugin_version':'fake-step18-3-read-only',
    },token=e.bridge.pairing_token,nonce=str(uuid4()))
    assert code==200
    return reply['session_id']


def pair_lab(e):
    code,reply=post(e.lab.port,'/pair',{'protocol':PROTOCOL},
                    token=e.lab.coordinator.pairing_token_for_local_console_only)
    assert code==200
    return reply['session']


def read_exchange(e, sid, *, invalid_hash=False):
    # Start a trusted Python source read and respond using *real* HTTP routes.
    # Each fake plugin poll/result must obey the paired session sequence.
    result={}
    def work():
        try: result['value']=e.session.prepare('apply') if e.session._transaction_id is None else e.session.queue(APPLY_CONFIRMATION)
        except Exception as ex:result['error']=ex
    th=threading.Thread(target=work,daemon=True);th.start()
    for _ in range(90):
        code,packet=post(e.read.port,'/v1/poll',{
            'type':'poll','session_id':sid,'sequence':e.state['seq']},token=e.bridge.pairing_token)
        e.state['seq']+=1
        assert code==200
        if packet['type']=='request':break
        time.sleep(0.008)
    else: pytest.fail('No source read request')
    assert packet['operation']=='studio.read_script'
    assert packet['target']==list(SANDBOX_TARGET)
    response={'type':'response','version':1,'request_id':packet['request_id'],
              'operation':'studio.read_script','status':'ok','error':None,
              'result':{'target':packet['target'],'class_name':'ModuleScript',
                        'source':e.state['source'],
                        'sha256':'0'*64 if invalid_hash else hashlib.sha256(e.state['source'].encode()).hexdigest()}}
    code,reply=post(e.read.port,'/v1/result',{
        'type':'result','session_id':sid,'sequence':e.state['seq'],'response':response,
    },token=e.bridge.pairing_token)
    e.state['seq']+=1
    th.join(timeout=4)
    assert not th.is_alive()
    return result,code


def readback(e, sid):
    result={}
    def work():
        try: result['value']=e.session.progress()
        except Exception as ex:result['error']=ex
    th=threading.Thread(target=work,daemon=True);th.start()
    for _ in range(90):
        code,packet=post(e.read.port,'/v1/poll',{'type':'poll','session_id':sid,
                                                'sequence':e.state['seq']},token=e.bridge.pairing_token)
        e.state['seq']+=1
        assert code==200
        if packet['type']=='request':break
        time.sleep(0.008)
    else: pytest.fail('No independent readback')
    response={'type':'response','version':1,'request_id':packet['request_id'],
              'operation':'studio.read_script','status':'ok','error':None,
              'result':{'target':packet['target'],'class_name':'ModuleScript',
                        'source':e.state['source'],'sha256':hashlib.sha256(e.state['source'].encode()).hexdigest()}}
    code,_=post(e.read.port,'/v1/result',{'type':'result','session_id':sid,
                  'sequence':e.state['seq'],'response':response},token=e.bridge.pairing_token)
    e.state['seq']+=1
    th.join(timeout=4)
    assert not th.is_alive()
    return result,code


def test_dual_loopback_success_journaled_and_rechecked(env):
    sid=pair_read(env);lab=pair_lab(env)
    prepare,code=read_exchange(env,sid)
    assert code==200 and prepare['value'].state=='prepared'
    queue,code=read_exchange(env,sid)
    assert code==200 and 'value' in queue
    request_id=queue['value']
    code,command=post(env.lab.port,'/poll',{'seq':1},session=lab,header_session=True)
    assert code==200 and command['type']=='command'
    assert command['request_id']==request_id and 'source' not in command
    env.state['source']=PROPOSED_SOURCE
    code,ack=post(env.lab.port,'/result',{'seq':2,'request_id':request_id,
                'outcome':'succeeded','code':'applied',
                'observed_sha256':PROPOSED_SHA256},session=lab,header_session=True)
    assert code==200 and ack['result']=='finished'
    verified,code=readback(env,sid)
    assert code==200 and verified['value'].state=='verified'
    tx=env.journal.load(verified['value'].transaction_id)
    assert tx.observed_sha256==PROPOSED_SHA256
    assert env.vault.load(tx.backup_id).original_source==ORIGINAL_SOURCE


def test_acknowledgement_before_actual_source_change_remains_unknown(env):
    sid=pair_read(env);lab=pair_lab(env)
    read_exchange(env,sid)
    queue,_=read_exchange(env,sid)
    rid=queue['value']
    post(env.lab.port,'/poll',{'seq':1},session=lab,header_session=True)
    post(env.lab.port,'/result',{'seq':2,'request_id':rid,'outcome':'succeeded',
         'code':'applied','observed_sha256':PROPOSED_SHA256},session=lab,header_session=True)
    result,code=readback(env,sid)
    assert code==200 and result['value'].state=='unknown'
    assert env.state['source']==ORIGINAL_SOURCE


def test_localhost_poll_without_studio_confirmation_only_delivers(env):
    sid=pair_read(env);lab=pair_lab(env)
    read_exchange(env,sid)
    read_exchange(env,sid)
    code,command=post(env.lab.port,'/poll',{'seq':1},session=lab,header_session=True)
    assert code==200 and command['type']=='command'
    assert env.session.progress().state=='delivered'
    assert env.session.close_unfinished().state=='unknown'


def test_http_pair_secret_is_never_persisted(env):
    sid=pair_read(env);lab=pair_lab(env)
    read_exchange(env,sid)
    raw=''.join(f.read_text() for f in env.journal.root.rglob('*.json'))
    assert env.bridge.pairing_token not in raw
    assert env.lab.coordinator.pairing_token_for_local_console_only not in raw


def test_http_unpaired_lab_refuses_queue_without_creating_command(env):
    sid=pair_read(env)
    read_exchange(env,sid)
    with pytest.raises(Exception, match='not_paired'):
        env.session.queue(APPLY_CONFIRMATION)
    assert env.lab.coordinator.status().state=='idle'


def test_http_bad_source_digest_blocks_backup(env):
    sid=pair_read(env)
    result,code=read_exchange(env,sid,invalid_hash=True)
    assert code==400 and isinstance(result['error'],Exception)
    assert env.vault.list_ids()==()
    assert env.journal.list_ids()==()


def test_no_general_http_write_endpoint_exists(env):
    code,data=post(env.lab.port,'/write',{'source':'return {value=999}'})
    assert code==404
    code,data=post(env.read.port,'/v1/write',{'operation':'studio.replace_script_source'},token=env.bridge.pairing_token)
    assert code==404
