# ============================================================================
# ROBLOXAI | STEP 18.5I3A OFFLINE V2 FRAME / CALLBACK ADVERSARIAL TESTS
# File: server/tests/test_scoped_v2_wire_contract.py
# Version: 0.1.0
# Purpose: Reject malformed v2 frames and model non-authorizing callback gates.
# Security: No Studio/HTTP/OS files, journal, queue, or source mutation.
# ============================================================================
from __future__ import annotations

import json
from hashlib import sha256
from uuid import uuid4

import pytest
from app.services.scoped_v2_wire_contract import (
    PROTOCOL, SOURCE_HEADER, V2WireDesignError,
    OfflineV2ReviewHarness, decode_draft_command,
)

TX = '2f5403b5-446c-441d-80cf-5362dbe30220'
REQ = 'b44e419e-9dd6-43f7-b992-826d9ec51bb0'
TARGET = 'ServerStorage/RobloxAI_Scoped_Test_A'
BEFORE = SOURCE_HEADER + 'return {value=1}'
AFTER = SOURCE_HEADER + 'return {value=2}'


def payload(**changes):
    obj = dict(
        type='review_command', protocol=PROTOCOL, operation='scoped_cas',
        transaction_id=TX, request_id=REQ,
        read_epoch=4, scoped_epoch=9, target=TARGET, script_class='ModuleScript',
        expected_source=BEFORE, proposed_source=AFTER,
        expected_sha256=sha256(BEFORE.encode()).hexdigest(),
        proposed_sha256=sha256(AFTER.encode()).hexdigest(),
        expires_after_delivery_seconds=150,
        confirmation_required_in_studio=True,
        studio_confirmation='WRITE ' + sha256(AFTER.encode()).hexdigest()[:12].upper(),
    )
    obj.update(changes)
    return obj


def wire(obj=None):
    return json.dumps(payload() if obj is None else obj, ensure_ascii=True,
                      separators=(',', ':')).encode('utf-8')


def safe(out):
    assert not out.permits_studio_mutation
    assert not out.independently_attested
    assert not out.production_writes_enabled
    assert not out.journal_modified


def harness():
    m = OfflineV2ReviewHarness(expected_read_epoch=4, expected_scoped_epoch=9)
    result = m.receive(wire(), now_ms=10_000)
    assert result.status == 'observed_delivery'
    safe(result)
    return m


def check(**changes):
    obj = dict(now_ms=11_000, read_epoch=4, scoped_epoch=9,
               request_id=REQ, transaction_id=TX,
               target=TARGET, current_source=BEFORE)
    obj.update(changes)
    return obj


def reviewed(m, **changes):
    return m.approve(typed_confirmation=payload()['studio_confirmation'],
                     **check(**changes))


def test_parse_valid_source_redacts_printed_details():
    frame = decode_draft_command(wire())
    assert frame.expected_source == BEFORE
    assert frame.proposed_source == AFTER
    assert frame.request_id == REQ
    for secret in (BEFORE, AFTER, TX, REQ):
        assert secret not in repr(frame)


def test_valid_delivery_probe_review_callbacks_never_grant_writes():
    m = harness()
    safe(m.probe(now_ms=10_500, sequence=1, authenticated_idle=True,
                 read_epoch=4, scoped_epoch=9))
    first = reviewed(m)
    c1 = m.callback(**check(now_ms=11_100))
    c2 = m.callback(**check(now_ms=12_300))
    for result in (first, c1, c2):
        assert result.status == 'observed_guard_match'
        safe(result)
    assert m.phase == 'approval_consumed'
    for name in ('queue', 'retry', 'write', 'apply', 'report_success', 'reconcile', 'rollback'):
        assert not hasattr(m, name)


def test_receive_requires_separate_current_generations():
    m = OfflineV2ReviewHarness(expected_read_epoch=4, expected_scoped_epoch=10)
    out = m.receive(wire(), now_ms=10_000)
    assert out.status == 'blocked' and out.reason == 'session_generation_replaced_or_mismatched'
    assert m.phase == 'unknown'
    safe(out)
    assert m.receive(wire(), now_ms=10_000).status == 'blocked'


@pytest.mark.parametrize('changed', [
    {'protocol':'robloxai-scoped-cas-lab-v1'},
    {'protocol':'robloxai-scoped-cas-lab-v3'},
    {'type':'direct_write'},
    {'operation':'studio.replace_script_source'},
    {'script_class':'Script'},
    {'target':'Workspace/ImportantScript'},
    {'target':'ServerStorage/RobloxAI_Scoped_Test_C'},
    {'target':['ServerStorage','RobloxAI_Scoped_Test_A']},
    {'confirmation_required_in_studio':False},
    {'confirmation_required_in_studio':1},
    {'expires_after_delivery_seconds':149},
    {'expires_after_delivery_seconds':151},
    {'expires_after_delivery_seconds':True},
    {'studio_confirmation':'WRITE NOT_THE_REAL_HASH'},
    {'expected_source':'return 1'},
    {'proposed_source':'return 2'},
    {'expected_source':SOURCE_HEADER+'bad\x00source'},
    {'expected_sha256':'0'*64},
    {'proposed_sha256':'0'*64},
    {'transaction_id':REQ},
    {'transaction_id':'not-a-uuid'},
    {'request_id':'not-a-uuid'},
    {'read_epoch':0},
    {'read_epoch':True},
    {'scoped_epoch':2**63},
    {'scoped_epoch':'9'},
    {'proposed_source':BEFORE},
    {'proposed_source':SOURCE_HEADER+'x'*4200},
])
def test_invalid_known_field_rejected(changed):
    with pytest.raises(V2WireDesignError):
        decode_draft_command(wire(payload(**changed)))


@pytest.mark.parametrize('raw', [
    b'[]', b'{}', b'not json', b'\xff\xfe', b'x'*12_289,
    json.dumps({'x': float('nan')}).encode(),
    wire({**payload(), 'extra': 'writer'}),
    wire({key:value for key,value in payload().items() if key!='target'}),
])
def test_bad_json_and_schema_rejected(raw):
    with pytest.raises(V2WireDesignError):decode_draft_command(raw)


def test_duplicate_json_keys_rejected():
    raw=wire().decode('utf-8').replace('"target":', '"target":"Workspace/Other","target":',1).encode('utf-8')
    with pytest.raises(V2WireDesignError, match='duplicate_json_key'):
        decode_draft_command(raw)


def test_attempted_second_delivery_revokes_first():
    m=harness()
    out=m.receive(wire(), now_ms=10_001)
    assert out.reason=='single_delivery_attempt_only'
    assert m.phase=='unknown'
    safe(out)


def test_missing_probe_blocks_and_quarantines():
    m=harness()
    r=reviewed(m)
    assert r.status=='blocked' and r.reason=='fresh_probe_required'
    assert m.phase=='unknown'
    safe(r)


def test_invalid_probe_quarantines():
    m=harness()
    r=m.probe(now_ms=10_500,sequence=1,authenticated_idle=False,
              read_epoch=4, scoped_epoch=9)
    assert r.status=='blocked' and m.phase=='unknown'
    safe(r)


def test_sequence_replay_quarantines():
    m=harness()
    assert m.probe(now_ms=10_500,sequence=1,authenticated_idle=True,
                   read_epoch=4,scoped_epoch=9).local_checks_matched
    r=m.probe(now_ms=10_700,sequence=1,authenticated_idle=True,
              read_epoch=4,scoped_epoch=9)
    assert r.status=='blocked' and r.reason=='invalid_sequence'
    assert m.phase=='unknown'


def test_invalid_human_phrase_revokes():
    m=harness()
    m.probe(now_ms=10_500,sequence=1,authenticated_idle=True,read_epoch=4,scoped_epoch=9)
    r=m.approve(typed_confirmation='WRITE WRONG',**check())
    assert r.status=='blocked' and r.reason=='incorrect_human_confirmation'
    assert m.phase=='unknown'


@pytest.mark.parametrize('change', [
    {'read_epoch':5}, {'scoped_epoch':8}, {'request_id':TX},
    {'transaction_id':REQ}, {'target':'ServerStorage/RobloxAI_Scoped_Test_B'},
    {'current_source':AFTER}, {'current_source':SOURCE_HEADER+'return {value=9}'},
    {'now_ms':160_000}, {'now_ms':12_501},
])
def test_approval_boundary_mismatch_revokes(change):
    m=harness()
    m.probe(now_ms=10_500,sequence=1,authenticated_idle=True,read_epoch=4,scoped_epoch=9)
    r=reviewed(m,**change)
    assert r.status=='blocked' and m.phase=='unknown'
    safe(r)


@pytest.mark.parametrize('change', [
    {'read_epoch':5}, {'scoped_epoch':8}, {'request_id':TX},
    {'transaction_id':REQ}, {'target':'ServerStorage/RobloxAI_Scoped_Test_B'},
    {'current_source':AFTER}, {'current_source':SOURCE_HEADER+'return {value=9}'},
    {'now_ms':160_000}, {'now_ms':12_501},
])
def test_callback_boundary_mismatch_revokes(change):
    m=harness()
    m.probe(now_ms=10_500,sequence=1,authenticated_idle=True,read_epoch=4,scoped_epoch=9)
    assert reviewed(m).status=='observed_guard_match'
    r=m.callback(**check(**change))
    assert r.status=='blocked' and m.phase=='unknown'
    safe(r)


def test_disconnect_between_review_and_callback():
    m=harness()
    m.probe(now_ms=10_500,sequence=1,authenticated_idle=True,read_epoch=4,scoped_epoch=9)
    reviewed(m)
    m.disconnect()
    assert m.callback(**check()).status=='blocked'
    assert m.phase=='unknown'


def test_reconnect_does_not_resurrect_command():
    m=harness()
    m.replace_session()
    assert m.phase=='unknown'
    assert m.receive(wire(),now_ms=10_000).status=='blocked'


def test_second_approval_not_allowed():
    m=harness()
    m.probe(now_ms=10_500,sequence=1,authenticated_idle=True,read_epoch=4,scoped_epoch=9)
    reviewed(m)
    assert reviewed(m).status=='blocked'


def test_invalid_first_frame_consumes_session():
    m=OfflineV2ReviewHarness(expected_read_epoch=4,expected_scoped_epoch=9)
    assert m.receive(b'[]',now_ms=10_000).status=='blocked'
    assert m.receive(wire(),now_ms=10_000).status=='blocked'


def test_invalid_now_ms_consumes_frame():
    m=OfflineV2ReviewHarness(expected_read_epoch=4,expected_scoped_epoch=9)
    assert m.receive(wire(),now_ms=True).status=='blocked'
    assert m.phase=='unknown'


@pytest.mark.parametrize('kwargs',[
    {'expected_read_epoch':0,'expected_scoped_epoch':9},
    {'expected_read_epoch':4,'expected_scoped_epoch':True},
    {'expected_read_epoch':4,'expected_scoped_epoch':2**63},
])
def test_invalid_constructor(kwargs):
    with pytest.raises(V2WireDesignError):OfflineV2ReviewHarness(**kwargs)
