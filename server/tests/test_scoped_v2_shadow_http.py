# ============================================================================
# ROBLOXAI | STEP 18.5I3B LOCALHOST SHADOW HTTP CONTRACT TESTS
# File: server/tests/test_scoped_v2_shadow_http.py
# Version: 0.1.0
# Purpose: Synthetic ephemeral loopback HTTP, never connects to Roblox Studio.
# ============================================================================
from __future__ import annotations

from contextlib import contextmanager
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from app.tools.scoped_v2_shadow_transport import (
    PROTOCOL, LocalV2ShadowTransport, V2ShadowCoordinator, V2ShadowError,
)


@contextmanager
def fixture_server():
    c=V2ShadowCoordinator(shadow_enabled=True)
    srv=LocalV2ShadowTransport(coordinator=c,port=0)
    try:
        srv.start()
        yield srv,c
    finally:
        srv.close()


def req(port,path,body,headers=None,method='POST'):
    payload=json.dumps(body,separators=(',',':')).encode() if type(body) is dict else body
    h={'Content-Type':'application/json'}
    if headers:h.update(headers)
    r=Request(f'http://127.0.0.1:{port}{path}',data=payload,method=method,headers=h)
    try:
        with urlopen(r,timeout=3) as response:
            return response.status,json.load(response)
    except HTTPError as e:
        return e.code,json.load(e)


def test_only_three_routes_and_no_commands():
    with fixture_server() as (s,c):
        for path in ('/queue','/write','/apply','/result','/execute','/restore','/retry','/cancel'):
            code,answer=req(s.port,path,{'type':'write'})
            assert code==404 and answer['code']=='route_not_available'
        assert c.status().paired is False


def test_exact_pair_poll_disconnect_http():
    with fixture_server() as (s,c):
        code,a=req(s.port,'/pair',{'type':'pair','protocol':PROTOCOL},
                   {'X-RobloxAI-Token':c.pairing_token_for_local_console_only})
        assert code==200 and a['type']=='paired' and a['commands_enabled'] is False
        headers={'X-RobloxAI-Session':a['session']}
        code,b=req(s.port,'/poll',{'type':'poll','seq':1,'scoped_generation':a['scoped_generation']},headers)
        assert code==200 and b['type']=='idle' and not b['commands_enabled']
        code,d=req(s.port,'/disconnect',{'type':'disconnect','seq':2,'scoped_generation':a['scoped_generation']},headers)
        assert code==200 and d['type']=='disconnected'
        assert not c.status().paired


def test_wrong_protocol_never_falls_back():
    with fixture_server() as (s,c):
        for p in ('robloxai-scoped-cas-lab-v1','robloxai-scoped-cas-lab-v2-design-only'):
            code,_=req(s.port,'/pair',{'type':'pair','protocol':p},
                       {'X-RobloxAI-Token':c.pairing_token_for_local_console_only})
            assert code==400
        assert not c.status().paired


def test_bad_pairing_token_and_extra_json_fields():
    with fixture_server() as (s,c):
        code,_=req(s.port,'/pair',{'type':'pair','protocol':PROTOCOL},
                   {'X-RobloxAI-Token':'incorrect'})
        assert code==400
        code,_=req(s.port,'/pair',{'type':'pair','protocol':PROTOCOL,'command':'write'},
                   {'X-RobloxAI-Token':c.pairing_token_for_local_console_only})
        assert code==400
        assert not c.status().paired


def test_wrong_generation_replay_and_invalid_shape():
    with fixture_server() as (s,c):
        _,a=req(s.port,'/pair',{'type':'pair','protocol':PROTOCOL},
                {'X-RobloxAI-Token':c.pairing_token_for_local_console_only})
        h={'X-RobloxAI-Session':a['session']}
        bad={'type':'poll','seq':1,'scoped_generation':a['scoped_generation']+1}
        assert req(s.port,'/poll',bad,h)[0]==400
        valid={'type':'poll','seq':1,'scoped_generation':a['scoped_generation']}
        assert req(s.port,'/poll',valid,h)[0]==200
        assert req(s.port,'/poll',valid,h)[0]==400
        assert req(s.port,'/poll',{**valid,'seq':2,'source':'not allowed'},h)[0]==400
        assert req(s.port,'/poll',{**valid,'seq':2},h)[0]==200


def test_wrong_host_and_origin_header_are_denied():
    with fixture_server() as (s,c):
        p={'type':'pair','protocol':PROTOCOL}
        token={'X-RobloxAI-Token':c.pairing_token_for_local_console_only}
        assert req(s.port,'/pair',p,{**token,'Origin':'http://evil.example'})[0]==403
        assert req(s.port,'/pair',p,{**token,'Referer':'http://evil.example'})[0]==403


def test_http_bad_json_and_post_only():
    with fixture_server() as (s,c):
        h={'X-RobloxAI-Token':c.pairing_token_for_local_console_only}
        assert req(s.port,'/pair',b'{"type":"pair","type":"pair","protocol":"'+PROTOCOL.encode()+b'"}',h)[0]==400
        assert req(s.port,'/pair',b'{"type":"pair","protocol":NaN}',h)[0]==400
        assert req(s.port,'/pair',b'[]',h)[0]==400
        assert req(s.port,'/pair',b'not json',h)[0]==400
        assert req(s.port,'/pair',b'X'*1025,h)[0]==400
        assert req(s.port,'/pair',b'{}',h,method='GET')[0]==405


def test_disabled_coordinator_cannot_host_listener():
    with pytest.raises(V2ShadowError):
        LocalV2ShadowTransport(coordinator=V2ShadowCoordinator(),port=0)


def test_listener_shutdown_invalidates_pairing():
    c=V2ShadowCoordinator(shadow_enabled=True)
    s=LocalV2ShadowTransport(coordinator=c,port=0)
    s.start()
    s.close()
    assert c.status().closed and not c.status().paired
