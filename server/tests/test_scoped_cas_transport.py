# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 1 SCOPED TRANSPORT SECURITY TESTS
# File: server/tests/test_scoped_cas_transport.py
# Version: 0.1.0
# ============================================================================
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from app.tools.scoped_cas_transport import (
    ALLOWED_TARGETS, PROJECT, SCOPED_PROTOCOL, SOURCE_HEADER, MAX_SOURCE_BYTES,
    ScopedCASIntent, ScopedCASCoordinator, ScopedCASLabError, LocalScopedCASTransport,
)
from app.tools.studio_sandbox_cas_transport import SandboxTransportError

OLD = SOURCE_HEADER + "return { value = 1 }"
NEW = SOURCE_HEADER + "return { value = 9, color = 'blue' }"

def intent(which=0):
    return ScopedCASIntent.for_disposable_test(ALLOWED_TARGETS[which], OLD, NEW)

def paired():
    coordinator = ScopedCASCoordinator()
    session = coordinator.pair(coordinator.pairing_token_for_local_console_only, SCOPED_PROTOCOL)["session"]
    return coordinator, session

@pytest.mark.parametrize('which', [0, 1])
def test_exact_two_disposable_targets(which):
    value = intent(which)
    assert value.target == ALLOWED_TARGETS[which]
    assert value.can_execute_general_studio_writes is False
    assert value.expected_sha256 == sha256(OLD.encode()).hexdigest()
    assert value.proposed_sha256 == sha256(NEW.encode()).hexdigest()
    assert value.console_confirmation.startswith('QUEUE ')
    assert value.studio_confirmation.startswith('WRITE ')

@pytest.mark.parametrize('target', [
    ('ServerScriptService','Game'), ('ServerStorage','Other'),
    ('ServerStorage','RobloxAI_Scoped_Test_A','Nested'),
    ('Workspace','RobloxAI_Scoped_Test_A'),
    ['ServerStorage','RobloxAI_Scoped_Test_A'],
    ('ServerStorage','RobloxAI_Scoped_Test_A/../B'),
])
def test_reject_unauthorized_paths(target):
    with pytest.raises(ScopedCASLabError): ScopedCASIntent.for_disposable_test(target, OLD, NEW)

@pytest.mark.parametrize('src', [
    '', 'return {}', '\n' + OLD, OLD.replace('SCOPED LAB','SCOPE LAB'),
    SOURCE_HEADER + ('x'*MAX_SOURCE_BYTES), SOURCE_HEADER + 'return {}\x00',
    SOURCE_HEADER + '\ud800',
])
def test_invalid_source_fail_closed(src):
    with pytest.raises(ScopedCASLabError): ScopedCASIntent.for_disposable_test(ALLOWED_TARGETS[0], OLD, src)

def test_no_change_refused():
    with pytest.raises(ScopedCASLabError): ScopedCASIntent.for_disposable_test(ALLOWED_TARGETS[0], OLD, OLD)

@pytest.mark.parametrize('field,value', [
    ('project','production'), ('target',('ServerStorage','Other')),
    ('expected_sha256','0'*64), ('proposed_sha256','0'*64),
    ('proposed_source',SOURCE_HEADER+'return {value=999}'),
])
def test_mutated_intent_detected(field,value):
    modified = replace(intent(), **{field:value})
    with pytest.raises(ScopedCASLabError): modified.validate()

def test_protocol_pairing_and_replay():
    c = ScopedCASCoordinator()
    with pytest.raises(ScopedCASLabError): c.pair(c.pairing_token_for_local_console_only,'robloxai-sandbox-cas-v1')
    with pytest.raises(SandboxTransportError): c.pair('wrong', SCOPED_PROTOCOL)
    token = c.pairing_token_for_local_console_only
    session = c.pair(token, SCOPED_PROTOCOL)['session']
    with pytest.raises(SandboxTransportError): c.pair(token, SCOPED_PROTOCOL)
    assert c.poll(session, 1) == {'type':'idle'}
    with pytest.raises(SandboxTransportError): c.poll(session, 1)
    with pytest.raises(SandboxTransportError): c.poll('wrong', 2)


def test_one_shot_queue_and_full_source_delivery():
    c,session=paired()
    i=intent()
    with pytest.raises(ScopedCASLabError): c.queue_reviewed_from_local_cli(i, 'QUEUE BAD')
    transaction=c.queue_reviewed_from_local_cli(i,i.console_confirmation)
    with pytest.raises(ScopedCASLabError): c.queue_reviewed_from_local_cli(i,i.console_confirmation)
    data=c.poll(session,1)
    assert data['request_id']==transaction
    assert data['target']=='/'.join(i.target)
    assert data['expected_source']==OLD and data['proposed_source']==NEW
    assert data['expected_sha256']==i.expected_sha256
    assert data['studio_confirmation']==i.studio_confirmation
    assert data['script_class']=='ModuleScript'
    assert data['confirmation_required_in_studio'] is True
    assert c.poll(session,2)=={'type':'idle'}
    assert c.status().state=='delivered'


def test_report_success_requires_exact_sha_and_code():
    c,s=paired();i=intent();t=c.queue_reviewed_from_local_cli(i,i.console_confirmation);c.poll(s,1)
    result=c.report(s,2,request_id=t,outcome='succeeded',code='written',observed_sha256=i.proposed_sha256)
    assert result=={'type':'acknowledged','result':'finished'}
    assert c.status().outcome=='succeeded'
    with pytest.raises(ScopedCASLabError):c.report(s,3,request_id=t,outcome='succeeded',code='written',observed_sha256=i.proposed_sha256)

@pytest.mark.parametrize('code,digest', [('written','0'*64),('conflict','0'*64)])
def test_false_success_never_accepted(code,digest):
    c,s=paired();i=intent();t=c.queue_reviewed_from_local_cli(i,i.console_confirmation);c.poll(s,1)
    assert c.report(s,2,request_id=t,outcome='succeeded',code=code,observed_sha256=digest)['result']=='unknown'
    assert c.status().state=='unknown'

def test_conflict_not_success():
    c,s=paired();i=intent();t=c.queue_reviewed_from_local_cli(i,i.console_confirmation);c.poll(s,1)
    c.report(s,2,request_id=t,outcome='conflict',code='conflict',observed_sha256=i.expected_sha256)
    assert c.status().outcome=='conflict'

@pytest.mark.parametrize('wrong', [None,[],42,True,{},'bad'])
def test_queue_only_accepts_real_intent(wrong):
    c,s=paired()
    with pytest.raises((ScopedCASLabError,TypeError)):
        c.queue_reviewed_from_local_cli(wrong,'QUEUE ABC')

def test_invalid_sequence_and_report_identity():
    c,s=paired();i=intent();t=c.queue_reviewed_from_local_cli(i,i.console_confirmation)
    with pytest.raises(SandboxTransportError): c.poll(s,0)
    c.poll(s,1)
    with pytest.raises(ScopedCASLabError): c.report(s,2,request_id='bad',outcome='succeeded',code='written',observed_sha256=i.proposed_sha256)
    assert c.status().state=='delivered'


def test_missing_report_expires_unknown():
    tick=[0.0]
    c=ScopedCASCoordinator(clock=lambda:tick[0]);s=c.pair(c.pairing_token_for_local_console_only,SCOPED_PROTOCOL)['session']
    i=intent();c.queue_reviewed_from_local_cli(i,i.console_confirmation);c.poll(s,1)
    tick[0]=181.0
    assert c.status().state=='unknown'
    with pytest.raises(ScopedCASLabError): c.report(s,2,request_id=c.status().transaction_id,outcome='succeeded',code='written',observed_sha256=i.proposed_sha256)


def test_unknown_state_after_close():
    c,s=paired();i=intent();c.queue_reviewed_from_local_cli(i,i.console_confirmation);c.poll(s,1)
    c.close()
    assert c.status().state=='unknown'
    with pytest.raises(SandboxTransportError):c.poll(s,2)


def test_real_localhost_pair_poll_and_report():
    with LocalScopedCASTransport(port=0) as server:
        c=server.coordinator
        port=server.port
        def post(path,body,headers=None):
            raw=b'' if body is None else json.dumps(body).encode()
            h={'Content-Type':'application/json','Host':f'127.0.0.1:{port}'}
            if headers:h.update(headers)
            req=Request(f'http://127.0.0.1:{port}{path}',data=raw,headers=h,method='POST')
            with urlopen(req,timeout=3) as response:return json.load(response)
        pair=post('/pair',{'protocol':SCOPED_PROTOCOL},{'X-RobloxAI-Token':c.pairing_token_for_local_console_only})
        session=pair['session']; headers={'X-RobloxAI-Session':session}
        i=intent(1)
        tx=c.queue_reviewed_from_local_cli(i,i.console_confirmation)
        data=post('/poll',{'seq':1},headers)
        assert data['target']=='ServerStorage/RobloxAI_Scoped_Test_B'
        assert data['proposed_source']==NEW
        ack=post('/result',{'seq':2,'request_id':tx,'outcome':'succeeded','code':'written','observed_sha256':i.proposed_sha256},headers)
        assert ack=={'type':'acknowledged','result':'finished'}
        # These routes reject at the headers. An unread body can turn the
        # server's close into a Windows TCP reset before the 404 is observed.
        for endpoint in ('/queue','/write','/execute','/restore'):
            with pytest.raises(HTTPError) as error:
                post(endpoint,None)
            assert error.value.code==404


def test_luau_guards_exist():
    lua=Path(__file__).resolve().parents[2]/'studio_plugin'/'RobloxAI_Scoped_CAS_Lab.lua'
    assert lua.is_file(),str(lua)
    content=lua.read_text(encoding='utf-8')
    for guard in [
        'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)',
        'findTarget(cmd.target) ~= target',
        'currentSource ~= cmd.expected_source',
        'sha256(currentSource) ~= cmd.expected_sha256',
        'return nil', 'RunService:IsRunning()', 'SERVER_DELIVERY_TIMEOUT = 180',
        'MAX_SOURCE_BYTES = 4096', 'TYPE', 'FULL PROPOSED LUAU SOURCE',
        'RobloxAI_Scoped_Test_A', 'RobloxAI_Scoped_Test_B',
        'confirmation_required_in_studio', 'completedSession = true',
        'SourceScroll','TEST PLACE', 'http://127.0.0.1:',
    ]:
        if guard=='TYPE':continue
        assert guard in content, guard
    assert 'LoadString' not in content and 'loadstring' not in content
    assert 'SetAsync' not in content and 'GetAsync' not in content
