# ============================================================================
# ROBLOXAI | CONNECTION LAB LIFECYCLE AND REAL HTTP TESTS
# File: server/tests/test_v2_connection_lab.py
# Version: 0.1.0
# Purpose: Public read handshake, bound idle exchange and resource/quarantine tests.
# Notes: Python synthetic peers only; no Studio or Luau execution claimed.
# ============================================================================
import http.client
import json
import socket
import subprocess
import sys
from pathlib import Path
from uuid import uuid4
import pytest
from app.services.v2_connection_lab import ConnectionLab,ConnectionLabError
from app.services.v2_host_binding import CorrelationJournal
from app.tools.v2_session_prototype import PROTOCOL,CONTEXT
from app.tools.studio_contract import StudioHello,encode_hello,READ_OPERATIONS
import try_v2_connection_lab as cli


def connect_read(lab):
    return lab.bridge.connect(encode_hello(StudioHello((1,),tuple(sorted(READ_OPERATIONS)),
        'synthetic-connection-lab-test')),nonce=str(uuid4()),token=lab.bridge.pairing_token)['session_id']


def request(lab,kind,body,secret,header='X-RobloxAI-Session'):
    conn=http.client.HTTPConnection('127.0.0.1',lab.peer.port,timeout=3)
    try:
        conn.request('POST','/v2/'+kind,json.dumps(body),{'Content-Type':'application/json',header:secret})
        res=conn.getresponse()
        return res.status,json.loads(res.read()),res.getheader('X-RobloxAI-Session')
    finally:conn.close()


def pair(lab):
    token,challenge=lab.arm()
    status,body,secret=request(lab,'pair',{'protocol':PROTOCOL,'kind':'hello',
        'plugin_nonce':str(uuid4()),'pair_challenge':challenge},token,'X-RobloxAI-Token')
    assert status==200
    return {key:body[key] for key in CONTEXT},secret


def event(context,seq=1,kind='poll'):
    return {'protocol':PROTOCOL,'kind':kind,'seq':seq,**context}


def test_public_handshake_then_real_http_idle_disconnect_and_restart(tmp_path):
    with ConnectionLab(tmp_path,read_port=0,peer_port=0) as lab:
        connect_read(lab);context,secret=pair(lab)
        for seq,kind in ((1,'poll'),(2,'probe')):
            status,body,_=request(lab,kind,event(context,seq,kind),secret)
            assert status==200 and body['kind']=='idle'
            assert body['commands_enabled'] is False and body['lease_granted'] is False
        assert lab.trace.summary()['last_sequence']==2
        assert request(lab,'disconnect',event(context,3,'disconnect'),secret)[0]==200
        assert lab.finished()
        report=lab.finish()
        assert report['state']=='unknown' and report['unresolved']==1
        assert secret not in json.dumps(report) and not any(report[k] for k in
            ('commands_enabled','lease_granted','independently_attested','atomic_crash_fence_proven'))
    with pytest.raises(ConnectionLabError):
        with ConnectionLab(tmp_path,read_port=0,peer_port=0):pytest.fail('quarantine bypass')


def test_read_disconnect_revokes_http_context(tmp_path):
    with ConnectionLab(tmp_path,read_port=0,peer_port=0) as lab:
        read=connect_read(lab);context,secret=pair(lab)
        lab.bridge.disconnect({'type':'disconnect','session_id':read,'sequence':1})
        assert request(lab,'poll',event(context),secret)[0]==400
        assert lab.finished() and lab.finish()['state']=='unknown'


def test_idle_deadline_closes_without_finished_polling(tmp_path):
    with ConnectionLab(tmp_path,read_port=0,peer_port=0,run_seconds=1) as lab:
        connect_read(lab);context,secret=pair(lab)
        lab.watchdog.join(timeout=3)
        assert not lab.watchdog.is_alive() and lab.coordinator.status()['closed']
        assert request(lab,'poll',event(context),secret)[0]==400
        assert lab.trace.summary()['state']=='unknown'


def test_arm_requires_existing_read_session_and_is_one_shot(tmp_path):
    with ConnectionLab(tmp_path,read_port=0,peer_port=0) as lab:
        with pytest.raises(ConnectionLabError):lab.arm()
        assert lab.peer is None
        connect_read(lab);lab.arm()
        with pytest.raises(ConnectionLabError):lab.arm()
        assert lab.finish()['state']=='empty'


def test_existing_uncertainty_is_checked_before_any_listener(tmp_path,monkeypatch):
    import app.services.v2_connection_lab as module
    journal=CorrelationJournal(tmp_path)
    journal.begin({key:str(uuid4()) for key in CONTEXT});journal.close()
    def forbidden(*args,**kwargs):pytest.fail('listener constructed despite quarantine')
    monkeypatch.setattr(module,'LocalStudioBridgeServer',forbidden)
    with pytest.raises(ConnectionLabError):
        with ConnectionLab(tmp_path):pass


@pytest.mark.parametrize('which',['read','peer'])
def test_port_conflict_no_fallback_and_releases_journal(tmp_path,which):
    with socket.socket() as occupied:
        occupied.bind(('127.0.0.1',0));occupied.listen()
        port=occupied.getsockname()[1]
        if which=='read':
            with pytest.raises(ConnectionLabError):
                with ConnectionLab(tmp_path,read_port=port,peer_port=0):pass
        else:
            with ConnectionLab(tmp_path,read_port=0,peer_port=port) as lab:
                connect_read(lab)
                with pytest.raises(ConnectionLabError):lab.arm()
                assert lab._stack is None
    reopened=CorrelationJournal(tmp_path)
    try:assert reopened.unresolved()==0
    finally:reopened.close()


@pytest.mark.parametrize('seconds',[0,21,-1,True,1.5,None])
def test_invalid_window(tmp_path,seconds):
    with pytest.raises(ConnectionLabError):ConnectionLab(tmp_path,run_seconds=seconds)


def test_default_cli_creates_nothing_from_unrelated_directory(tmp_path):
    result=subprocess.run([sys.executable,str(Path(cli.__file__))],cwd=tmp_path,
        capture_output=True,text=True,timeout=10)
    assert result.returncode==0 and 'DISABLED' in result.stdout and not list(tmp_path.iterdir())


@pytest.mark.parametrize('args',[['--serve'],['--journal-dir','unused'],['--write'],['--resolve']])
def test_cli_rejects_incomplete_or_writer_flags(tmp_path,args):
    result=subprocess.run([sys.executable,str(Path(cli.__file__)),*args],cwd=tmp_path,
        capture_output=True,text=True,timeout=10)
    assert result.returncode==2 and not list(tmp_path.iterdir())


@pytest.mark.parametrize('answer',['ARM CONNECTION ONLY','arm connection only','','ARM CONNECTION ONLY '])
def test_exact_arm_phrase(monkeypatch,answer):
    monkeypatch.setattr('builtins.input',lambda _:answer)
    assert cli.bounded_arm_input(.5)==(answer=='ARM CONNECTION ONLY')


def test_arm_input_timeout_does_not_authorize(monkeypatch):
    import threading
    gate=threading.Event()
    def delayed(_):gate.wait(1);return 'ARM CONNECTION ONLY'
    monkeypatch.setattr('builtins.input',delayed)
    try:assert cli.bounded_arm_input(.01) is False
    finally:gate.set()
