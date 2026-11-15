# ============================================================================
# ROBLOXAI | V2 PROTOTYPE LOOPBACK TESTS
# File: server/tests/test_v2_session_prototype_http.py
# Version: 0.1.0
# Purpose: Validate actual HTTP framing, authentication and bounded IO.
# ============================================================================
import concurrent.futures
import http.client
import json
import socket
import subprocess
import sys
from pathlib import Path
from uuid import uuid4
import pytest
from app.tools import v2_session_prototype as p


@pytest.fixture
def server(tmp_path):
    j=p.PrototypeJournal(tmp_path);c=p.SessionPrototype(enabled=True,journal=j)
    host=p.LocalPrototypeServer(c,port=0);host.start();yield host,c
    host.close();j.close()


def request(host,path,body,headers=(),method='POST',*,raw=None):
    """Send a complete fixture in one write, retaining duplicate headers.

    These cases assert exact HTTP rejection statuses, not fragmented-input
    teardown behavior. A header-first/body-second send can race the pinned
    server's early rejection and reset on Windows. Slow-body and overload
    behavior remain separately exercised below with raw incomplete sockets.
    """
    raw = json.dumps(body).encode() if raw is None else raw
    fields = [('Host',f'127.0.0.1:{host.port}'),('Accept-Encoding','identity'),
              ('Content-Type','application/json'),('Content-Length',str(len(raw))),*headers]
    head = f'{method} {path} HTTP/1.1\r\n' + ''.join(f'{k}: {v}\r\n' for k,v in fields) + '\r\n'
    with socket.create_connection(('127.0.0.1',host.port),timeout=3) as connection:
        connection.sendall(head.encode('latin-1') + raw)
        with http.client.HTTPResponse(connection,method=method) as response:
            response.begin()
            return response.status,json.loads(response.read()),response.getheader('X-RobloxAI-Session')


def paired(host,c):
    t,h=c.local_pairing_material();status,body,s=request(host,'/v2/pair',{'protocol':p.PROTOCOL,'kind':'hello','plugin_nonce':str(uuid4()),'pair_challenge':h},[('X-RobloxAI-Token',t)])
    assert status==200 and s and 'session' not in body
    return s,{k:body[k] for k in p.CONTEXT}


def test_pair_poll_probe_disconnect(server):
    host,c=server;s,ctx=paired(host,c)
    for seq,kind in enumerate(('poll','probe','disconnect'),1):
        status,body,_=request(host,'/v2/'+kind,{'protocol':p.PROTOCOL,'kind':kind,'seq':seq,**ctx},[('X-RobloxAI-Session',s)])
        assert status==200 and body['commands_enabled'] is False and body['lease_granted'] is False
    assert c.status()['closed']


@pytest.mark.parametrize('route',['/queue','/v2/offer','/v2/result','/v2/receipt','/v2/poll?x=1','/pair'])
def test_unavailable_routes(server,route):assert request(server[0],route,{})[0]==404


@pytest.mark.parametrize('headers',[[('Origin','https://example.com')],[('Referer','https://example.com')],[('Host','evil')],[('Content-Length','2')],[('Content-Type','text/plain')],[('Transfer-Encoding','chunked')],[('Content-Encoding','gzip')],[('X-RobloxAI-Token','a'),('X-RobloxAI-Token','b')]],ids=['origin','referer','host','length','type','transfer','encoding','auth'])
def test_ambiguous_headers(server,headers):assert request(server[0],'/v2/pair',{},headers)[0] in (400,403)


def test_wrong_token_redacted(server):
    status,body,_=request(server[0],'/v2/pair',{},[('X-RobloxAI-Token','private-sentinel')]);assert status==400 and 'private-sentinel' not in str(body)


def test_http_concurrent_duplicate_sequence(server):
    host,c=server;s,ctx=paired(host,c);body={'protocol':p.PROTOCOL,'kind':'poll','seq':1,**ctx}
    with concurrent.futures.ThreadPoolExecutor(2) as pool:statuses=list(pool.map(lambda _:request(host,'/v2/poll',body,[('X-RobloxAI-Session',s)])[0],range(2)))
    assert sorted(statuses)==[200,400] and c.status()['closed']


def test_slow_body_timeout(server):
    host,c=server
    with socket.create_connection(('127.0.0.1',host.port),timeout=3) as sock:
        sock.settimeout(3);sock.sendall((f'POST /v2/pair HTTP/1.1\r\nHost: 127.0.0.1:{host.port}\r\nContent-Type: application/json\r\nContent-Length: 20\r\nX-RobloxAI-Token: fake\r\n\r\n{{').encode());assert sock.recv(1024)==b''
    assert request(host,'/unknown',{})[0]==404


def test_bind_conflict(server):
    with pytest.raises(OSError):p.LocalPrototypeServer(server[1],port=server[0].port)


def test_default_and_self_test_cli(tmp_path):
    cli=Path(__file__).resolve().parents[1]/'try_v2_session_prototype.py'
    r=subprocess.run([sys.executable,str(cli)],cwd=tmp_path,capture_output=True,text=True,timeout=10)
    assert r.returncode==0 and 'DISABLED' in r.stdout
    r=subprocess.run([sys.executable,str(cli),'--self-test'],cwd=tmp_path,capture_output=True,text=True,timeout=15)
    assert r.returncode==0,r.stdout+r.stderr
    result=json.loads(r.stdout);assert result['restart_quarantine_observed'] and result['commands_enabled'] is False


@pytest.mark.parametrize('raw',[b'{"protocol":1,"protocol":2}',b' '*4097,b'['*1200+b']'*1200],ids=['duplicate-json','oversize-body','deep-json'])
def test_real_http_malformed_body(server,raw):
    host,c=server;t,h=c.local_pairing_material()
    status,_,_=request(host,'/v2/pair',None,[('X-RobloxAI-Token',t)],raw=raw)
    assert status==400


def test_handler_pool_refuses_overload_without_extra_worker(server):
    host,c=server
    # Reserve every worker permit to deterministically simulate four slow peers.
    # The next actual accepted TCP request must be closed, not spawn a fifth.
    slots=host._server.slots
    for _ in range(4):assert slots.acquire(False)
    try:
        with socket.create_connection(('127.0.0.1',host.port),timeout=3) as sock:
            sock.settimeout(3)
            assert sock.recv(1)==b''
    finally:
        for _ in range(4):slots.release()
    assert request(host,'/unknown',{})[0]==404


def test_nonascii_auth_headers_fail_cleanly_without_consuming_session(server):
    host,c=server
    assert request(host,'/v2/pair',{},[('X-RobloxAI-Token','é')])[0]==400
    s,ctx=paired(host,c)
    body={'protocol':p.PROTOCOL,'kind':'poll','seq':1,**ctx}
    assert request(host,'/v2/poll',body,[('X-RobloxAI-Session','é')])[0]==400
    assert request(host,'/v2/poll',body,[('X-RobloxAI-Session',s)])[0]==200
