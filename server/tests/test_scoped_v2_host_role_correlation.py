# ============================================================================
# ROBLOXAI | STEP 18.5I3E HOST-BOUND DUAL-ROLE CORRELATION TESTS
# File: server/tests/test_scoped_v2_host_role_correlation.py
# Version: 0.1.0
# Purpose: Adversarial in-process read Bridge + shadow idle correlation.
# Security: Synthetic Bridge session; NO Studio, HTTP, writes or journal IO.
# ============================================================================
from __future__ import annotations

from dataclasses import FrozenInstanceError
from uuid import uuid4
import pytest

from app.tools.studio_bridge import StudioBridge
from app.tools.scoped_v2_shadow_transport import V2ShadowCoordinator, PROTOCOL
from app.services.readonly_bridge_snapshot import ReadonlyBridgeSnapshotAdapter
from app.services.scoped_v2_host_role_correlation import (
    ScopedV2HostRoleCorrelation, HostRoleCorrelationDecision, HostRoleCorrelationError,
)


class Clock:
    def __init__(self):
        self.t = 1000.0
    def __call__(self):
        return self.t
    def advance(self, t):
        self.t += t


def rig(*, paired=True, ttl_ms=2000, activity_ms=2000, shadow_idle=10.0,
        shadow_enabled=True):
    clock = Clock()
    bridge = StudioBridge(clock=clock, session_idle_seconds=30)
    if paired:
        with bridge._lock:
            bridge._session_id = str(uuid4())
            bridge._last_seen = clock.t
    readonly = ReadonlyBridgeSnapshotAdapter(
        bridge=bridge, ttl_ms=ttl_ms, max_activity_age_ms=activity_ms)
    shadow = V2ShadowCoordinator(
        shadow_enabled=shadow_enabled, clock=clock, idle_seconds=shadow_idle)
    if not shadow_enabled:
        return bridge, readonly, shadow, clock
    pilot = ScopedV2HostRoleCorrelation(readonly=readonly, shadow=shadow)
    return bridge, readonly, shadow, clock, pilot


def captured(**kwargs):
    b, r, s, c, p = rig(**kwargs)
    assert_passive(p.capture_readonly())
    assert p.state == "read_observed"
    return b, r, s, c, p


def paired(**kwargs):
    b, r, s, c, p = captured(**kwargs)
    assert_passive(p.pair_shadow(private_token=s.pairing_token_for_local_console_only))
    assert p.state == "paired"
    return b, r, s, c, p


def assert_passive(d):
    assert type(d) is HostRoleCorrelationDecision
    assert d.status == "observational_match"
    assert d.local_checks_matched is True
    assert not d.independently_attested
    assert not d.studio_identity_verified
    assert not d.can_deliver_commands
    assert not d.permits_studio_mutation
    assert not d.production_writes_enabled
    assert not d.source_modified
    assert not d.journal_modified


def assert_blocked(d):
    assert type(d) is HostRoleCorrelationDecision
    assert d.status == "blocked"
    assert d.local_checks_matched is False
    assert not d.independently_attested
    assert not d.studio_identity_verified
    assert not d.can_deliver_commands
    assert not d.permits_studio_mutation
    assert not d.production_writes_enabled
    assert not d.source_modified
    assert not d.journal_modified


def test_sequential_host_observation_never_grants_authority():
    b, r, s, c, p = paired()
    for _ in range(3):
        assert_passive(p.observe())
    assert p.state == "correlated"
    assert s.status().paired is True
    for name in (
        "queue", "write", "apply", "execute", "deliver", "retry",
        "commit", "reconcile", "rollback", "report_success", "open_source",
        "read_script", "enqueue_read", "install_plugin", "grant_execution",
    ):
        assert not hasattr(p, name)
    p.close()


def test_return_does_not_expose_credentials_or_snapshot():
    b, r, s, c, p = paired()
    d = p.observe()
    assert_passive(d)
    for secret in (b.pairing_token, b._session_id, s._session,
                   r._snapshot.session_tag, s.pairing_token_for_local_console_only):
        assert secret not in repr(d)
        assert secret not in repr(p)
        assert secret not in d.reason
    assert not hasattr(d, "session_id")
    assert not hasattr(d, "generation")
    assert not hasattr(d, "read_epoch")
    p.close()


def test_decision_is_frozen_and_nonauthorizing():
    d = paired()[-1].observe()
    with pytest.raises(FrozenInstanceError):
        d.permits_studio_mutation = True
    assert_passive(d)


@pytest.mark.parametrize("bad", [None, object(), 0, "bridge", [], {}])
def test_exact_readonly_adapter_type_required(bad):
    _, _, shadow, _, _ = rig()
    with pytest.raises(HostRoleCorrelationError, match="exact_readonly"):
        ScopedV2HostRoleCorrelation(readonly=bad, shadow=shadow)


@pytest.mark.parametrize("bad", [None, object(), 0, "shadow", [], {}])
def test_exact_shadow_coordinator_type_required(bad):
    _, adapter, _, _, _ = rig()
    with pytest.raises(HostRoleCorrelationError, match="exact_shadow"):
        ScopedV2HostRoleCorrelation(readonly=adapter, shadow=bad)


def test_disabled_shadow_refused_before_capture():
    b, r, s, c = rig(shadow_enabled=False)
    with pytest.raises(HostRoleCorrelationError, match="enabled_shadow"):
        ScopedV2HostRoleCorrelation(readonly=r, shadow=s)
    assert r.state == "new"


def test_closed_shadow_refused_before_capture():
    b, r, s, c, p = rig()
    s.close()
    with pytest.raises(HostRoleCorrelationError, match="enabled_shadow"):
        ScopedV2HostRoleCorrelation(readonly=r, shadow=s)


def test_paired_shadow_refused_before_capture():
    b, r, s, c, p = rig()
    s.pair(token=s.pairing_token_for_local_console_only, protocol=PROTOCOL)
    with pytest.raises(HostRoleCorrelationError, match="exclusive_unpaired"):
        ScopedV2HostRoleCorrelation(readonly=r, shadow=s)


def test_previously_consumed_readonly_adapter_refused():
    b, r, s, c, p = captured()
    with pytest.raises(HostRoleCorrelationError, match="fresh_uncaptured"):
        ScopedV2HostRoleCorrelation(readonly=r, shadow=V2ShadowCoordinator(shadow_enabled=True))


def test_default_unpaired_bridge_fails_closed_without_shadow_pair():
    b, r, s, c, p = rig(paired=False)
    out = p.capture_readonly()
    assert_blocked(out)
    assert p.state == "revoked"
    assert s.status().closed
    assert_blocked(p.pair_shadow(private_token="bad"))
    assert_blocked(p.observe())


def test_capture_once_no_resurrection_or_repair():
    b, r, s, c, p = captured()
    assert_blocked(p.capture_readonly())
    assert p.state == "read_observed"
    p.revoke()
    assert_blocked(p.capture_readonly())
    assert p.state == "revoked"


def test_pair_before_capture_denied_without_consuming_token():
    b, r, s, c, p = rig()
    assert_blocked(p.pair_shadow(private_token=s.pairing_token_for_local_console_only))
    assert not s.status().paired
    assert_passive(p.capture_readonly())
    p.close()


def test_wrong_private_pair_token_fails_terminal_and_sanitized():
    b, r, s, c, p = captured()
    d = p.pair_shadow(private_token="incorrect private token")
    assert_blocked(d)
    assert d.reason == "shadow_pair_failed"
    assert p.state == "revoked"
    assert s.status().closed
    assert "incorrect" not in repr(d)
    assert_blocked(p.pair_shadow(private_token="correct later"))


@pytest.mark.parametrize("bad", [None, True, 123, {}, [], ""])
def test_invalid_token_shape_fails_closed(bad):
    b, r, s, c, p = captured()
    assert_blocked(p.pair_shadow(private_token=bad))
    assert p.state == "revoked"
    assert s.status().closed


def test_double_pair_cannot_rebind_but_keeps_current_local_observation():
    b, r, s, c, p = paired()
    assert_blocked(p.pair_shadow(private_token="anything"))
    assert p.state == "paired"
    assert_passive(p.observe())
    p.close()


def test_readonly_disconnected_before_pair_revokes():
    b, r, s, c, p = captured()
    with b._lock:
        b._drop_session()
    out = p.pair_shadow(private_token=s.pairing_token_for_local_console_only)
    assert_blocked(out)
    assert out.reason == "read_snapshot_expired_before_shadow_pair"
    assert s.status().closed


def test_readonly_replaced_before_pair_revokes():
    b, r, s, c, p = captured()
    with b._lock:
        b._session_id = str(uuid4())
        b._last_seen = c.t
    out = p.pair_shadow(private_token=s.pairing_token_for_local_console_only)
    assert_blocked(out)
    assert p.state == "revoked"


def test_readonly_ttl_expired_before_pair_revokes_even_if_recent_activity():
    b, r, s, c, p = captured()
    c.advance(2)
    with b._lock:
        b._last_seen = c.t
    out = p.pair_shadow(private_token=s.pairing_token_for_local_console_only)
    assert_blocked(out)
    assert p.state == "revoked"


def test_readonly_disconnected_after_pair_before_observe():
    b, r, s, c, p = paired()
    with b._lock:
        b._drop_session()
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "read_session_expired_or_replaced"
    assert s.status().closed


def test_readonly_reconnect_cannot_reuse_old_snapshot():
    b, r, s, c, p = paired()
    with b._lock:
        b._drop_session()
        b._session_id = str(uuid4())
        b._last_seen = c.t
    assert_blocked(p.observe())
    assert p.state == "revoked"


def test_readonly_idle_age_can_expire_before_session_idle_timeout():
    b, r, s, c, p = paired(ttl_ms=5000, activity_ms=1000)
    c.advance(1.001)
    assert_blocked(p.observe())
    assert s.status().closed


def test_readonly_ttl_exclusive_deadline():
    b, r, s, c, p = paired(ttl_ms=2000, activity_ms=5000)
    c.advance(2.0)
    with b._lock: b._last_seen = c.t
    assert_blocked(p.observe())
    assert p.state == "revoked"


def test_shadow_idle_expiration_independent_of_readonly_ttl():
    b, r, s, c, p = paired(ttl_ms=5000, activity_ms=5000, shadow_idle=2.0)
    c.advance(2.0)
    with b._lock: b._last_seen = c.t
    out = p.observe()
    assert_blocked(out)
    assert out.reason == "shadow_session_expired_or_replaced"
    assert p.state == "revoked"


def test_shadow_closed_before_observe():
    b, r, s, c, p = paired()
    s.close()
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "shadow_session_expired_or_replaced"


def test_shadow_session_replacement_before_observe():
    b, r, s, c, p = paired()
    s._drop()  # lab-only injection of unexpected shadow disconnect
    s.pair(token=s.pairing_token_for_local_console_only, protocol=PROTOCOL)
    d = p.observe()
    assert_blocked(d)
    assert p.state == "revoked"


def test_shadow_external_probe_causes_sequence_collision():
    b, r, s, c, p = paired()
    assert_passive(p.observe())
    # External host component consumes the next expected sequence.
    s.poll(session=s._session, generation=s._generation, sequence=2)
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "shadow_session_expired_or_replaced"
    assert p.state == "revoked"


@pytest.mark.parametrize("reply", [
    {},
    {"type": "command", "operation": "write"},
    {"type": "idle", "protocol": PROTOCOL, "scoped_generation": 5,
     "commands_enabled": False},
    {"type": "idle", "protocol": "robloxai-scoped-cas-lab-v1",
     "scoped_generation": 5, "commands_enabled": False},
    {"type": "idle", "protocol": PROTOCOL, "scoped_generation": 5,
     "commands_enabled": True},
    {"type": "idle", "protocol": PROTOCOL, "scoped_generation": 5,
     "commands_enabled": False, "extra": "source"},
    {"type": "idle", "protocol": PROTOCOL, "commands_enabled": False},
    None,
    "idle",
])
def test_malformed_or_command_shadow_reply_quarantines(monkeypatch, reply):
    b, r, s, c, p = paired()
    monkeypatch.setattr(s, "poll", lambda **kwargs: reply)
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "shadow_reply_not_idle_or_mismatched"
    assert p.state == "revoked"
    assert s.status().closed


def test_successful_shadow_poll_with_concurrent_read_disconnect_rejected(monkeypatch):
    b, r, s, c, p = paired()
    orig = s.poll
    def races(**kwargs):
        response = orig(**kwargs)
        with b._lock: b._drop_session()
        return response
    monkeypatch.setattr(s, "poll", races)
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "read_session_changed_during_shadow_probe"
    assert p.state == "revoked"


def test_successful_shadow_poll_with_concurrent_read_replacement_rejected(monkeypatch):
    b, r, s, c, p = paired()
    orig = s.poll
    def races(**kwargs):
        response = orig(**kwargs)
        with b._lock:
            b._session_id = str(uuid4())
            b._last_seen = c.t
        return response
    monkeypatch.setattr(s, "poll", races)
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "read_session_changed_during_shadow_probe"


def test_successful_shadow_poll_with_expiring_read_ttl_rejected(monkeypatch):
    b, r, s, c, p = paired()
    orig = s.poll
    def races(**kwargs):
        response = orig(**kwargs)
        c.advance(2.001)
        with b._lock: b._last_seen = c.t
        return response
    monkeypatch.setattr(s, "poll", races)
    d = p.observe()
    assert_blocked(d)
    assert p.state == "revoked"


def test_read_role_replaced_during_shadow_pair_rejected(monkeypatch):
    b, r, s, c, p = captured()
    orig = s.pair
    def race(**kwargs):
        response = orig(**kwargs)
        with b._lock:
            b._session_id = str(uuid4())
            b._last_seen = c.t
        return response
    monkeypatch.setattr(s, "pair", race)
    d = p.pair_shadow(private_token=s.pairing_token_for_local_console_only)
    assert_blocked(d)
    assert d.reason == "read_snapshot_changed_during_pair"
    assert p.state == "revoked"


def test_revocation_is_terminal_for_both_components():
    b, r, s, c, p = paired()
    p.revoke()
    assert p.state == "revoked"
    assert r.state == "revoked"
    assert s.status().closed
    assert_blocked(p.capture_readonly())
    assert_blocked(p.pair_shadow(private_token="anything"))
    assert_blocked(p.observe())


def test_close_is_terminal_and_clears_all_host_session_handles():
    b, r, s, c, p = paired()
    p.close()
    assert p.state == "closed"
    assert r.state == "closed"
    assert s.status().closed
    assert_blocked(p.observe())
    p.close()


def test_no_private_read_epoch_or_session_token_returned():
    b, r, s, c, p = paired()
    result = p.observe()
    snap = r._snapshot
    for value in (b.pairing_token, b._session_id, s._session,
                  snap.session_tag, str(s._generation), str(s.pairing_token_for_local_console_only)):
        if value and len(value) >= 30:
            assert value not in repr(p) and value not in repr(result)
    assert_passive(result)


def test_no_recreate_after_unexpected_read_adapter_close():
    b, r, s, c, p = paired()
    r.close()
    d = p.observe()
    assert_blocked(d)
    assert p.state == "revoked"


def test_actual_readonly_bridge_contract_handshake_if_available():
    """Full Windows checkout exercises the REAL Bridge hello/nonce and disconnect."""
    contract = pytest.importorskip('app.tools.studio_contract')
    clock = Clock()
    bridge = StudioBridge(clock=clock)
    hello = contract.encode_hello(contract.StudioHello(
        versions=(1,), capabilities=tuple(sorted(contract.READ_OPERATIONS)),
        plugin_version='0.1.0-step13',
    ))
    paired_bridge = bridge.connect(
        hello, nonce=str(uuid4()), token=bridge.pairing_token,
    )
    adapter = ReadonlyBridgeSnapshotAdapter(bridge=bridge)
    shadow = V2ShadowCoordinator(shadow_enabled=True, clock=clock)
    pilot = ScopedV2HostRoleCorrelation(readonly=adapter, shadow=shadow)
    assert_passive(pilot.capture_readonly())
    assert_passive(pilot.pair_shadow(private_token=shadow.pairing_token_for_local_console_only))
    assert_passive(pilot.observe())
    bridge.disconnect({
        'type': 'disconnect', 'session_id': paired_bridge['session_id'], 'sequence': 1,
    })
    assert_blocked(pilot.observe())
    assert shadow.status().closed
    assert bridge.connected is False


def test_clock_reversal_between_read_capture_and_shadow_pair_revokes():
    b, r, s, c, p = captured()
    c.advance(-0.001)
    d = p.pair_shadow(private_token=s.pairing_token_for_local_console_only)
    assert_blocked(d)
    assert p.state == "revoked"


def test_nonfinite_clock_at_observation_is_sanitized():
    b, r, s, c, p = paired()
    c.t = float('nan')
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "read_session_expired_or_replaced"
    assert p.state == "revoked"


def test_repeated_idle_polls_never_extend_original_read_snapshot_ttl():
    b, r, s, c, p = paired(ttl_ms=2000, activity_ms=5000, shadow_idle=10.0)
    for _ in range(3):
        c.advance(0.5)
        with b._lock: b._last_seen = c.t
        assert_passive(p.observe())
    c.advance(0.5)
    with b._lock: b._last_seen = c.t
    assert_blocked(p.observe())
    assert p.state == "revoked"


def test_unexpected_shadow_pair_reply_with_command_flag_rejected(monkeypatch):
    b, r, s, c, p = captured()
    orig = s.pair
    def bad_reply(**kwargs):
        result = orig(**kwargs)
        result['commands_enabled'] = True
        return result
    monkeypatch.setattr(s, "pair", bad_reply)
    d = p.pair_shadow(private_token=s.pairing_token_for_local_console_only)
    assert_blocked(d)
    assert d.reason == "shadow_pair_response_rejected"
    assert p.state == "revoked"
    assert s.status().closed


def test_runtime_shadow_exception_is_sanitized_and_terminal(monkeypatch):
    b, r, s, c, p = paired()
    def boom(**kwargs):
        raise RuntimeError('private-session-data-should-never-reach-client')
    monkeypatch.setattr(s, "poll", boom)
    d = p.observe()
    assert_blocked(d)
    assert d.reason == "shadow_observation_failure"
    assert "private-session" not in repr(d)
    assert p.state == "revoked"
