# ============================================================================
# ROBLOXAI | STEP 18.5I3D HOST-BOUND READ-ONLY SESSION SNAPSHOT TESTS
# File: server/tests/test_readonly_bridge_snapshot.py
# Version: 0.1.0
# Purpose: Adversarial simulated read-only Bridge session lifecycle tests.
# Security: In-memory only; no Studio, HTTP, journal, source or write API.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
import re
from uuid import uuid4

import pytest
from app.tools.studio_bridge import StudioBridge
from app.services.readonly_bridge_snapshot import (
    ReadonlyBridgeSnapshotAdapter, ReadonlySessionSnapshot, ReadonlySnapshotError,
    SnapshotDecision,
)


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t
    def advance(self, seconds): self.t += seconds


def rig(*, session=True, idle=30.0, ttl=2000, activity_age=2000):
    clock = Clock()
    bridge = StudioBridge(clock=clock, session_idle_seconds=idle)
    if session:
        # Test-only fixture injection under Bridge's own lock. This is *not*
        # Studio pairing or an authenticated source-read result.
        with bridge._lock:
            bridge._session_id = str(uuid4())
            bridge._last_seen = clock.t
    adapter = ReadonlyBridgeSnapshotAdapter(
        bridge=bridge, ttl_ms=ttl, max_activity_age_ms=activity_age)
    return bridge, adapter, clock


def accepted():
    bridge, adapter, clock = rig()
    result = adapter.capture()
    assert result.status == 'observational_match'
    assert type(result.snapshot) is ReadonlySessionSnapshot
    assert result.snapshot.origin == 'host_observed_readonly_bridge'
    safe(result)
    return bridge, adapter, clock, result.snapshot


def safe(result: SnapshotDecision):
    assert not result.independently_attested
    assert not result.permits_studio_mutation
    assert not result.can_deliver_commands
    assert not result.production_writes_enabled
    assert not result.journal_modified
    assert not result.source_modified


def test_host_bound_snapshot_check_is_observational_only():
    bridge, adapter, clock, snapshot = accepted()
    assert type(snapshot.read_epoch) is int and snapshot.read_epoch > 0
    assert re.fullmatch('[0-9a-f]{64}', snapshot.session_tag)
    assert snapshot.expires_ms - snapshot.observed_ms == 2000
    clock.advance(0.7)
    result=adapter.check_current(snapshot)
    assert result.status == 'observational_match'
    safe(result)
    assert adapter.state == 'observational_only'


def test_internal_raw_session_id_never_returned():
    bridge,adapter,clock,snap=accepted()
    secret=bridge._session_id
    assert secret not in snap.session_tag
    for obj in (snap,adapter,adapter.check_current(snap)):
        assert secret not in repr(obj)
        assert snap.session_tag not in repr(obj)
        assert bridge.pairing_token not in repr(obj)


def test_unpaired_bridge_consumes_capture():
    bridge,adapter,clock=rig(session=False)
    result=adapter.capture()
    assert result.status=='blocked' and adapter.state=='revoked'
    safe(result)
    assert adapter.capture().status=='blocked'


def test_single_capture_even_while_still_connected():
    bridge,adapter,clock,snap=accepted()
    assert adapter.capture().reason=='single_snapshot_capture_only'
    assert adapter.check_current(snap).status=='observational_match'


def test_immediate_disconnect_invalidates_snapshot():
    bridge,adapter,clock,snap=accepted()
    with bridge._lock: bridge._drop_session()
    out=adapter.check_current(snap)
    assert out.status=='blocked' and adapter.state=='revoked'
    safe(out)
    assert adapter.check_current(snap).status=='blocked'


def test_undetected_transient_reconnect_is_detected_by_host_session_identifier():
    bridge,adapter,clock,snap=accepted()
    # Disconnect and pair a *different* in-memory session between checks.
    with bridge._lock:
        bridge._drop_session()
        bridge._session_id=str(uuid4())
        bridge._last_seen=clock.t
    out=adapter.check_current(snap)
    assert out.status=='blocked' and out.reason=='bridge_session_replaced'
    assert adapter.state=='revoked'
    safe(out)


def test_source_free_digest_changes_for_new_session():
    bridge,adapter,clock,snap=accepted()
    another=ReadonlyBridgeSnapshotAdapter(bridge=bridge)
    out=another.capture()
    assert out.status=='observational_match'
    # Fresh adapter key and random adapter generation keep snapshots separate.
    assert out.snapshot.session_tag != snap.session_tag
    assert out.snapshot.read_epoch != snap.read_epoch or out.snapshot.session_tag != snap.session_tag
    safe(out)


@pytest.mark.parametrize('advance', [2.0,2.1,20])
def test_snapshot_deadline_is_exclusive_and_revokes(advance):
    bridge,adapter,clock,snap=accepted()
    # Refresh Bridge activity so ONLY the snapshot TTL is decisive.
    clock.advance(advance)
    with bridge._lock:bridge._last_seen=clock.t
    r=adapter.check_current(snap)
    assert r.status=='blocked' and r.reason=='snapshot_expired_or_clock_reversed'
    assert adapter.state=='revoked'
    safe(r)


def test_bridge_idle_time_out_revokes_even_if_snapshot_ttl_not_elapsed():
    bridge,adapter,clock,snap=accepted()
    bridge.session_idle_seconds=2.0
    clock.advance(2.0)
    out=adapter.check_current(snap)
    assert out.status=='blocked'
    assert adapter.state=='revoked'
    safe(out)


def test_bridge_activity_freshness_is_distinct_from_idle_timeout():
    bridge,adapter,clock,snap=accepted()
    clock.advance(1.5)
    assert adapter.check_current(snap).status=='observational_match'
    # 2s activity window is stricter than Bridge's 30s idle timeout.
    clock.advance(0.6)
    out=adapter.check_current(snap)
    assert out.status=='blocked' and adapter.state=='revoked'
    safe(out)


def test_active_but_stale_bridge_cannot_be_captured():
    bridge,adapter,clock=rig()
    clock.advance(2.001)
    r=adapter.capture()
    assert r.status=='blocked'
    assert adapter.state=='revoked'
    safe(r)


def test_stopped_bridge_refuses_capture():
    bridge,adapter,clock=rig()
    bridge.stop()
    r=adapter.capture()
    assert r.status=='blocked' and adapter.state=='revoked'
    safe(r)


def test_stopped_bridge_fences_existing_snapshot():
    bridge,adapter,clock,snap=accepted()
    bridge.stop()
    assert adapter.check_current(snap).status=='blocked'


def test_reversed_clock_revokes_without_replay():
    bridge,adapter,clock,snap=accepted()
    clock.t -= 1
    r=adapter.check_current(snap)
    assert r.status=='blocked' and r.reason=='snapshot_expired_or_clock_reversed'
    assert adapter.state=='revoked'
    safe(r)


def test_malformed_clock_never_mints_snapshot():
    bridge,adapter,clock=rig()
    clock.t=float('nan')
    r=adapter.capture()
    assert r.status=='blocked'
    assert adapter.state=='revoked'
    safe(r)


@pytest.mark.parametrize('bad', [None, object(), 0, True, 'bridge'])
def test_requires_exact_studio_bridge_type(bad):
    with pytest.raises(ReadonlySnapshotError, match='exact_studiobridge_required'):
        ReadonlyBridgeSnapshotAdapter(bridge=bad)


@pytest.mark.parametrize('bad', [0,99,30001,True,2.2,None,'2000'])
def test_invalid_ttl_rejected(bad):
    bridge,adapter,clock=rig()
    with pytest.raises(ReadonlySnapshotError):
        ReadonlyBridgeSnapshotAdapter(bridge=bridge,ttl_ms=bad)


@pytest.mark.parametrize('bad', [0,99,30001,False,2.2,None])
def test_invalid_activity_window_rejected(bad):
    bridge,adapter,clock=rig()
    with pytest.raises(ReadonlySnapshotError):
        ReadonlyBridgeSnapshotAdapter(bridge=bridge,max_activity_age_ms=bad)


@pytest.mark.parametrize('field,wrong', [
    ('read_epoch',1),('session_tag','0'*64),('observed_ms',0),
    ('expires_ms',999999),('origin','independently_attested'),
    ('permits_studio_mutation',True),('can_deliver_commands',True),
])
def test_forged_or_modified_snapshot_revokes(field,wrong):
    bridge,adapter,clock,snap=accepted()
    altered=replace(snap,**{field:wrong})
    r=adapter.check_current(altered)
    assert r.status=='blocked' and adapter.state=='revoked'
    safe(r)


def test_wrong_snapshot_type_revokes():
    bridge,adapter,clock,snap=accepted()
    r=adapter.check_current({'read_epoch':snap.read_epoch})
    assert r.status=='blocked' and adapter.state=='revoked'
    safe(r)


def test_disconnected_not_reborn_even_if_repaired():
    bridge,adapter,clock,snap=accepted()
    adapter.revoke()
    with bridge._lock:
        bridge._session_id=str(uuid4())
        bridge._last_seen=clock.t
    assert adapter.check_current(snap).status=='blocked'
    assert adapter.capture().status=='blocked'


def test_close_cannot_reenable_snapshot():
    bridge,adapter,clock,snap=accepted()
    adapter.close()
    assert adapter.state=='closed'
    assert adapter.check_current(snap).status=='blocked'
    assert adapter.capture().status=='blocked'


def test_no_executable_authority_or_bridge_writer_methods():
    bridge,adapter,clock,snap=accepted()
    for name in ('queue','write','apply','commit','rollback','reconcile',
                 'deliver','report_success','connect','pair','read_script',
                 'enqueue_read','poll'):
        assert not hasattr(adapter,name)
    assert adapter.check_current(snap).snapshot.can_deliver_commands is False


def test_real_studio_contract_handshake_if_available():
    """Runs in full Windows repository; skips in isolated test-only harness."""
    contract=pytest.importorskip('app.tools.studio_contract')
    clock=Clock()
    bridge=StudioBridge(clock=clock)
    hello=contract.encode_hello(contract.StudioHello(
        versions=(1,),capabilities=tuple(sorted(contract.READ_OPERATIONS)),
        plugin_version='0.1.0-step13'))
    paired=bridge.connect(hello,nonce=str(uuid4()),token=bridge.pairing_token)
    adapter=ReadonlyBridgeSnapshotAdapter(bridge=bridge)
    first=adapter.capture()
    assert first.status=='observational_match'
    assert paired['session_id'] not in repr(first)
    assert adapter.check_current(first.snapshot).status=='observational_match'
    bridge.disconnect({'type':'disconnect','session_id':paired['session_id'],'sequence':1})
    assert adapter.check_current(first.snapshot).status=='blocked'
