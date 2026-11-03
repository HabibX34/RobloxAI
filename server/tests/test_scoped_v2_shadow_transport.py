# ============================================================================
# ROBLOXAI | STEP 18.5I3B SHADOW TRANSPORT ADVERSARIAL TESTS
# File: server/tests/test_scoped_v2_shadow_transport.py
# Version: 0.1.0
# Purpose: Offline coordinator tests without Roblox, journal or source access.
# ============================================================================
from __future__ import annotations

import json
import pytest

from app.tools.scoped_v2_shadow_transport import (
    PROTOCOL, V2ShadowCoordinator, V2ShadowError, strict_json,
)


class Clock:
    def __init__(self): self.now = 100.0
    def __call__(self): return self.now


def pair(c):
    return c.pair(token=c.pairing_token_for_local_console_only, protocol=PROTOCOL)


def no_authority(c):
    status = c.status()
    assert status.permits_studio_mutation is False
    assert status.production_writes_enabled is False
    assert status.independently_attested is False
    assert status.journal_modified is False
    for name in ('queue', 'write', 'apply', 'read_script', 'report', 'retry',
                 'deliver', 'publish', 'reconcile', 'rollback', 'set_source'):
        assert not hasattr(c, name)


def test_default_disabled_pair_refused():
    c = V2ShadowCoordinator()
    with pytest.raises(V2ShadowError, match='shadow_not_available'):
        c.pair(token='guess', protocol=PROTOCOL)
    with pytest.raises(V2ShadowError):
        _ = c.pairing_token_for_local_console_only
    no_authority(c)


def test_explicit_shadow_pair_poll_and_disconnect():
    c = V2ShadowCoordinator(shadow_enabled=True)
    response = pair(c)
    assert response['protocol'] == PROTOCOL
    assert response['commands_enabled'] is False
    assert isinstance(response['scoped_generation'], int)
    result = c.poll(session=response['session'], generation=response['scoped_generation'], sequence=1)
    assert result == {'type': 'idle','protocol': PROTOCOL,
                      'scoped_generation':response['scoped_generation'], 'commands_enabled':False}
    assert c.disconnect(session=response['session'], generation=response['scoped_generation'], sequence=2) == {
        'type':'disconnected', 'commands_enabled':False}
    assert c.status().paired is False
    no_authority(c)


def test_repair_requires_new_token_and_new_generation():
    c = V2ShadowCoordinator(shadow_enabled=True)
    old_token = c.pairing_token_for_local_console_only
    a = pair(c)
    c.disconnect(session=a['session'], generation=a['scoped_generation'],sequence=1)
    with pytest.raises(V2ShadowError, match='authentication_failed'):
        c.pair(token=old_token,protocol=PROTOCOL)
    b = pair(c)
    assert a['scoped_generation'] != b['scoped_generation']
    assert a['session'] != b['session']
    with pytest.raises(V2ShadowError, match='session_mismatch'):
        c.poll(session=a['session'],generation=b['scoped_generation'],sequence=1)
    with pytest.raises(V2ShadowError, match='generation_mismatch'):
        c.poll(session=b['session'],generation=a['scoped_generation'],sequence=1)


def test_session_timeout_rotates_pairing_and_invalidates_old_epoch():
    clock = Clock()
    c = V2ShadowCoordinator(shadow_enabled=True,clock=clock,idle_seconds=2)
    token = c.pairing_token_for_local_console_only
    a = pair(c)
    clock.now += 2
    assert not c.status().paired
    with pytest.raises(V2ShadowError):
        c.poll(session=a['session'],generation=a['scoped_generation'],sequence=1)
    with pytest.raises(V2ShadowError):
        c.pair(token=token,protocol=PROTOCOL)
    b = pair(c)
    assert b['scoped_generation'] != a['scoped_generation']


@pytest.mark.parametrize('seq', [0, 2, True, '1', None, -1, 1.0, 1_000_001])
def test_invalid_first_sequence_rejected(seq):
    c=V2ShadowCoordinator(shadow_enabled=True)
    a=pair(c)
    with pytest.raises(V2ShadowError,match='invalid_sequence'):
        c.poll(session=a['session'],generation=a['scoped_generation'],sequence=seq)
    assert c.poll(session=a['session'],generation=a['scoped_generation'],sequence=1)['type']=='idle'


def test_sequence_replay_and_out_of_order():
    c=V2ShadowCoordinator(shadow_enabled=True)
    a=pair(c)
    c.poll(session=a['session'],generation=a['scoped_generation'],sequence=1)
    for n in (1, 3, 0):
        with pytest.raises(V2ShadowError):
            c.poll(session=a['session'],generation=a['scoped_generation'],sequence=n)
    assert c.poll(session=a['session'],generation=a['scoped_generation'],sequence=2)['type']=='idle'


@pytest.mark.parametrize('bad_protocol', ['robloxai-scoped-cas-lab-v1','robloxai-scoped-cas-lab-v2-design-only',
                                           'robloxai-scoped-cas-lab-v3','',None])
def test_no_protocol_downgrade(bad_protocol):
    c=V2ShadowCoordinator(shadow_enabled=True)
    with pytest.raises(V2ShadowError,match='strict_v2_shadow_protocol_required'):
        c.pair(token=c.pairing_token_for_local_console_only,protocol=bad_protocol)
    assert not c.status().paired


def test_double_pair_rejected_and_close_invalidates():
    c=V2ShadowCoordinator(shadow_enabled=True)
    a=pair(c)
    with pytest.raises(V2ShadowError,match='session_already_paired'):
        pair(c)
    c.close()
    assert c.status().closed and not c.status().paired
    with pytest.raises(V2ShadowError):
        c.poll(session=a['session'],generation=a['scoped_generation'],sequence=1)
    with pytest.raises(V2ShadowError):
        _=c.pairing_token_for_local_console_only


@pytest.mark.parametrize('bad', [1, 'true', None, [], {}])
def test_explicit_enable_must_be_boolean(bad):
    with pytest.raises(TypeError):V2ShadowCoordinator(shadow_enabled=bad)


@pytest.mark.parametrize('raw', [b'',b'{}',b'[]',b'null',b'not json',b'\xff',b'x'*1025,
                                 b'{"x":NaN}',b'{"x":1,"x":2}',b'{"x":{}}'])
def test_strict_json_refuses_bad_or_wrong_shape(raw):
    with pytest.raises(V2ShadowError):strict_json(raw,frozenset({'x'}))


def test_strict_json_requires_exact_fields():
    assert strict_json(b'{"type":"poll","seq":1}',frozenset({'type','seq'}))=={
        'type':'poll','seq':1}
    with pytest.raises(V2ShadowError):strict_json(b'{"type":"poll","seq":1,"write":true}',
                                                   frozenset({'type','seq'}))


def test_no_secrets_in_status_or_exception():
    c=V2ShadowCoordinator(shadow_enabled=True)
    token=c.pairing_token_for_local_console_only
    a=pair(c)
    assert token not in repr(c.status()) and a['session'] not in repr(c.status())
    try:c.poll(session='bad', generation=a['scoped_generation'], sequence=1)
    except V2ShadowError as e:
        assert token not in str(e) and a['session'] not in str(e)
    no_authority(c)
