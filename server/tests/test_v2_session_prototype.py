# ============================================================================
# ROBLOXAI | V2 PROTOTYPE STATE AND DURABILITY TESTS
# File: server/tests/test_v2_session_prototype.py
# Version: 0.1.0
# Purpose: Validate replay, ownership, clock faults and persistent uncertainty.
# ============================================================================
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
import pytest
from app.tools import v2_session_prototype as p


@pytest.fixture
def rig(tmp_path):
    j=p.PrototypeJournal(tmp_path);c=p.SessionPrototype(enabled=True,journal=j)
    token,challenge=c.local_pairing_material()
    paired,s=c.pair(token,{'protocol':p.PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':challenge})
    yield c,j,s,{k:paired[k] for k in p.CONTEXT}
    c.close();j.close()


def frame(ctx,seq=1,kind='poll'):return {'protocol':p.PROTOCOL,'kind':kind,'seq':seq,**ctx}


def test_default_off():
    c=p.SessionPrototype();assert c.status()['enabled'] is False
    with pytest.raises(p.PrototypeError):c.local_pairing_material()
    with pytest.raises(p.PrototypeError):p.LocalPrototypeServer(c,port=0)


@pytest.mark.parametrize('seq',[0,2,True,1.0,1_000_001])
def test_bad_sequence_revokes(rig,seq):
    c,j,s,ctx=rig
    with pytest.raises(p.PrototypeError):c.exchange(s,'poll',frame(ctx,seq))
    assert c.status()['closed']


@pytest.mark.parametrize('key',p.CONTEXT)
def test_context_change(rig,key):
    c,j,s,ctx=rig
    with pytest.raises(p.PrototypeError):c.exchange(s,'poll',frame({**ctx,key:str(uuid4())}))
    assert c.status()['closed']


@pytest.mark.parametrize('protocol',['robloxai-scoped-cas-lab-v1','robloxai-scoped-cas-lab-v2-shadow','robloxai-scoped-cas-lab-v2-proposal-1'])
def test_wrong_protocol(rig,protocol):
    c,j,s,ctx=rig
    with pytest.raises(p.PrototypeError):c.exchange(s,'poll',{**frame(ctx),'protocol':protocol})


def test_wrong_auth_does_not_consume_sequence(rig):
    c,j,s,ctx=rig
    with pytest.raises(p.PrototypeError):c.exchange('wrong','poll',frame(ctx))
    out=c.exchange(s,'poll',frame(ctx));assert out['commands_enabled'] is False and out['lease_granted'] is False
    with pytest.raises(p.PrototypeError):c.exchange(s,'poll',frame(ctx))


def test_concurrent_duplicate_sequence(rig):
    c,j,s,ctx=rig
    def call(_):
        try:return c.exchange(s,'poll',frame(ctx))['kind']
        except p.PrototypeError:return 'denied'
    with concurrent.futures.ThreadPoolExecutor(8) as pool:out=list(pool.map(call,range(8)))
    assert out.count('idle')==1 and out.count('denied')==7 and c.status()['closed']


@pytest.mark.parametrize('value',[9.99,10.,-1.,float('nan'),float('inf')],ids=['alive','expired','reverse','nan','infinity'])
def test_clock(tmp_path,value):
    clock=[0.];j=p.PrototypeJournal(tmp_path);c=p.SessionPrototype(enabled=True,journal=j,clock=lambda:clock[0])
    token,h=c.local_pairing_material();paired,s=c.pair(token,{'protocol':p.PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':h})
    clock[0]=value
    try:
        if value==9.99:assert c.exchange(s,'poll',frame({k:paired[k] for k in p.CONTEXT}))['kind']=='idle'
        else:
            with pytest.raises(p.PrototypeError):c.exchange(s,'poll',frame({k:paired[k] for k in p.CONTEXT}))
    finally:c.close();j.close()


def test_intent_commit_before_return_and_close_unknown(rig):
    c,j,s,ctx=rig;c.record_diagnostic_intent();assert j.unresolved()==1
    c.close();assert j._db.execute('SELECT state FROM intents').fetchone()[0]=='unknown'


def test_process_ownership(tmp_path):
    j=p.PrototypeJournal(tmp_path)
    try:
        code='import sys;from pathlib import Path;from app.tools.v2_session_prototype import PrototypeJournal;PrototypeJournal(Path(sys.argv[1]))'
        r=subprocess.run([sys.executable,'-c',code,str(tmp_path)],capture_output=True,text=True,timeout=10)
        assert r.returncode!=0 and 'journal_unavailable_or_busy' in r.stderr
    finally:j.close()


def test_synthetic_child_crash_restart_quarantined(tmp_path):
    code='import sys,os;from pathlib import Path;from uuid import uuid4;from app.tools.v2_session_prototype import PrototypeJournal;j=PrototypeJournal(Path(sys.argv[1]));j.record_diagnostic_intent(str(uuid4()));os._exit(23)'
    r=subprocess.run([sys.executable,'-c',code,str(tmp_path)],capture_output=True,timeout=10);assert r.returncode==23
    j=p.PrototypeJournal(tmp_path)
    try:
        assert j.unresolved()==1
        with pytest.raises(p.PrototypeError):p.SessionPrototype(enabled=True,journal=j)
    finally:j.close()


@pytest.mark.parametrize('after_commit',[False,True])
def test_journal_failure_poisoning(rig,monkeypatch,after_commit):
    c,j,s,ctx=rig;original=j.record_diagnostic_intent
    def fail(identity):
        if after_commit:original(identity)
        raise OSError('private-sentinel')
    monkeypatch.setattr(j,'record_diagnostic_intent',fail)
    with pytest.raises(p.PrototypeError,match='intent_failed'):c.record_diagnostic_intent()
    assert c.status()['closed'] and j.unresolved()==int(after_commit)


def test_corrupt_journal(tmp_path):
    (tmp_path/'v2_session_prototype.sqlite').write_bytes(b'not sqlite')
    with pytest.raises(p.PrototypeError):p.PrototypeJournal(tmp_path)


def test_git_directory_refused(tmp_path):
    (tmp_path/'.git').mkdir()
    with pytest.raises(p.PrototypeError):p.PrototypeJournal(tmp_path)


def test_linked_journal(tmp_path):
    target=tmp_path/'other';target.write_bytes(b'')
    try:(tmp_path/'v2_session_prototype.sqlite').symlink_to(target)
    except OSError:pytest.skip('symlink privilege unavailable')
    with pytest.raises(p.PrototypeError):p.PrototypeJournal(tmp_path)


@pytest.mark.parametrize('raw',[b'[]',b'{',b'\xff',b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":[]}',b' '*4097],ids=['array','truncated','utf8','duplicate','nonfinite','nested','oversize'])
def test_decode_rejects(raw):
    with pytest.raises(p.PrototypeError):p.decode(raw)


def test_no_mutation_surface(rig):
    c,j,s,ctx=rig
    for name in ('queue','offer','apply','rollback','deliver','result','grant','resolve'):assert not hasattr(c,name)
    assert s not in repr(c)


@pytest.mark.parametrize('field,value',[('protocol','robloxai-scoped-cas-lab-v2-proposal-1'),('plugin_nonce','bad'),('pair_challenge','stale'),('approved',True)],ids=['version','nonce','challenge','extra-approval'])
def test_bad_authenticated_pair_consumed(tmp_path,field,value):
    j=p.PrototypeJournal(tmp_path);c=p.SessionPrototype(enabled=True,journal=j)
    t,h=c.local_pairing_material();hello={'protocol':p.PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':h}
    try:
        with pytest.raises(p.PrototypeError):c.pair(t,{**hello,field:value})
        with pytest.raises(p.PrototypeError):c.pair(t,hello)
        assert c.status()['closed']
    finally:c.close();j.close()


def test_pair_cannot_reuse_token_or_replace_peer(rig):
    c,j,s,ctx=rig
    with pytest.raises(p.PrototypeError):c.local_pairing_material()
    with pytest.raises(p.PrototypeError):c.pair('anything',{})
    assert c.exchange(s,'poll',frame(ctx))['kind']=='idle'
