# ============================================================================
# ROBLOXAI | STEP 18.5I3F IN-MEMORY I3E FAULT-INJECTION REGRESSION
# File: server/tests/test_scoped_v2_lifecycle_fault_injection.py
# Version: 0.1.0
# Purpose: Deterministic fail-closed fault tests of REAL I3D/I3B/I3E classes.
# Security: NO Studio, HTTP server, process kill, journal IO or source edits.
#           Private-field modifications exist ONLY in synthetic pytest tests.
# ============================================================================
from __future__ import annotations

from uuid import uuid4
import pytest

# Tests only: the real Windows checkout imports the actual production classes.
# An isolated model-only artifact deliberately skips until dependencies exist.
bridge_mod = pytest.importorskip('app.tools.studio_bridge')
shadow_mod = pytest.importorskip('app.tools.scoped_v2_shadow_transport')
read_mod = pytest.importorskip('app.services.readonly_bridge_snapshot')
correlation_mod = pytest.importorskip('app.services.scoped_v2_host_role_correlation')

StudioBridge = bridge_mod.StudioBridge
V2ShadowCoordinator = shadow_mod.V2ShadowCoordinator
PROTOCOL = shadow_mod.PROTOCOL
ReadonlyBridgeSnapshotAdapter = read_mod.ReadonlyBridgeSnapshotAdapter
ScopedV2HostRoleCorrelation = correlation_mod.ScopedV2HostRoleCorrelation


class Clock:
    def __init__(self):
        self.t = 1000.0
    def __call__(self):
        return self.t
    def advance(self, seconds):
        self.t += seconds


class Rig:
    """Synthetic host session. NOT a Studio connection or process launcher."""
    def __init__(self, *, ttl=2000, activity=2000, shadow_idle=10.0):
        self.clock = Clock()
        self.bridge = StudioBridge(clock=self.clock, session_idle_seconds=30)
        with self.bridge._lock:
            self.bridge._session_id = str(uuid4())
            self.bridge._last_seen = self.clock.t
        self.readonly = ReadonlyBridgeSnapshotAdapter(
            bridge=self.bridge, ttl_ms=ttl, max_activity_age_ms=activity)
        self.shadow = V2ShadowCoordinator(shadow_enabled=True,
                                          clock=self.clock, idle_seconds=shadow_idle)
        self.pilot = ScopedV2HostRoleCorrelation(readonly=self.readonly, shadow=self.shadow)

    def capture(self):
        result = self.pilot.capture_readonly()
        assert_observational(result)
        return result

    def pair(self):
        result = self.pilot.pair_shadow(
            private_token=self.shadow.pairing_token_for_local_console_only)
        assert_observational(result)
        return result

    def ready(self):
        self.capture()
        self.pair()
        return self

    def close(self):
        self.pilot.close()
        self.bridge.stop()


def invariant(result):
    assert type(result) is correlation_mod.HostRoleCorrelationDecision
    for attribute in ('independently_attested', 'studio_identity_verified',
                      'can_deliver_commands', 'permits_studio_mutation',
                      'production_writes_enabled', 'source_modified',
                      'journal_modified'):
        assert getattr(result, attribute) is False
    for attribute in ('session', 'source', 'token', 'read_epoch', 'generation'):
        assert not hasattr(result, attribute)


def assert_observational(result):
    invariant(result)
    assert result.status == 'observational_match'
    assert result.local_checks_matched is True


def assert_denied(result):
    invariant(result)
    assert result.status == 'blocked'
    assert result.local_checks_matched is False


def _read_replace(rig):
    with rig.bridge._lock:
        rig.bridge._session_id = str(uuid4())
        rig.bridge._last_seen = rig.clock.t


def _read_disconnect(rig):
    with rig.bridge._lock:
        rig.bridge._drop_session()


def _shadow_disconnect(rig):
    rig.shadow._drop()  # Test-only peer disappearance, not public production API.


def _shadow_replace(rig):
    _shadow_disconnect(rig)
    rig.shadow.pair(token=rig.shadow.pairing_token_for_local_console_only,
                    protocol=PROTOCOL)


def _read_expire(rig):
    rig.clock.advance(2.0)
    with rig.bridge._lock:
        rig.bridge._last_seen = rig.clock.t  # Still connected; original snapshot expired.


def _shadow_expire(rig):
    rig.clock.advance(2.0)
    with rig.bridge._lock:
        rig.bridge._last_seen = rig.clock.t


def _replay_sequence(rig):
    # A different synthetic observer consumed the sequence the pilot needs.
    rig.shadow.poll(session=rig.shadow._session,
                    generation=rig.shadow._generation, sequence=1)


def _clock_reverse(rig):
    rig.clock.advance(-0.01)


def _clock_nonfinite(rig):
    rig.clock.t = float('nan')


def _stop_worker_simulation(rig):
    # Modeling loss of liveness only. DOES NOT kill any OS process.
    rig.shadow.close()


@pytest.mark.parametrize('fault', [
    _read_replace, _read_disconnect, _shadow_disconnect, _shadow_replace,
    _read_expire, _replay_sequence, _clock_reverse, _clock_nonfinite,
    _stop_worker_simulation,
])
def test_fault_before_idle_probe_quarantines_both(fault):
    rig = Rig().ready()
    try:
        fault(rig)
        outcome = rig.pilot.observe()
        assert_denied(outcome)
        assert rig.pilot.state == 'revoked'
        assert rig.shadow.status().closed
        assert rig.readonly.state == 'revoked'
        for _ in range(3):
            assert_denied(rig.pilot.observe())
    finally:
        rig.close()


def test_shadow_idle_expiry_independent_of_live_read_snapshot():
    rig = Rig(ttl=5000, activity=5000, shadow_idle=2.0).ready()
    try:
        _shadow_expire(rig)
        denied = rig.pilot.observe()
        assert_denied(denied)
        assert denied.reason == 'shadow_session_expired_or_replaced'
    finally:
        rig.close()


@pytest.mark.parametrize('fault', [_read_replace, _read_disconnect, _read_expire,
                                  _clock_reverse, _clock_nonfinite])
def test_fault_during_shadow_poll_detected_on_second_read_check(monkeypatch, fault):
    rig = Rig().ready()
    try:
        normal = rig.shadow.poll
        def faulted_poll(**kwargs):
            result = normal(**kwargs)
            fault(rig)
            return result
        monkeypatch.setattr(rig.shadow, 'poll', faulted_poll)
        denied = rig.pilot.observe()
        assert_denied(denied)
        assert denied.reason == 'read_session_changed_during_shadow_probe'
        assert rig.pilot.state == 'revoked'
    finally:
        rig.close()


@pytest.mark.parametrize('reply', [
    None, {}, [], 'idle',
    {'type':'command','operation':'apply'},
    {'type':'idle','protocol':'robloxai-scoped-cas-lab-v1',
     'scoped_generation':8,'commands_enabled':False},
    {'type':'idle','protocol':PROTOCOL,'scoped_generation':8,
     'commands_enabled':True},
    {'type':'idle','protocol':PROTOCOL,'scoped_generation':8,
     'commands_enabled':False,'extra':'surprise'},
])
def test_malformed_or_non_idle_reply_does_not_produce_authority(monkeypatch, reply):
    rig = Rig().ready()
    try:
        monkeypatch.setattr(rig.shadow, 'poll', lambda **_: reply)
        denied = rig.pilot.observe()
        assert_denied(denied)
        assert denied.reason == 'shadow_reply_not_idle_or_mismatched'
        assert rig.pilot.state == 'revoked'
    finally:
        rig.close()


def test_exception_text_never_leaks_from_poll(monkeypatch):
    rig = Rig().ready()
    try:
        sentinel = 'secret-synthetic-token-not-to-be-disclosed'
        def fail(**_):
            raise RuntimeError(sentinel)
        monkeypatch.setattr(rig.shadow, 'poll', fail)
        denied = rig.pilot.observe()
        assert_denied(denied)
        assert denied.reason == 'shadow_observation_failure'
        assert sentinel not in repr(denied)
    finally:
        rig.close()


def test_idle_observation_does_not_extend_original_snapshot():
    rig = Rig(ttl=2000, activity=5000, shadow_idle=10).ready()
    try:
        for _ in range(3):
            rig.clock.advance(.5)
            with rig.bridge._lock:
                rig.bridge._last_seen = rig.clock.t
            assert_observational(rig.pilot.observe())
        rig.clock.advance(.5)
        with rig.bridge._lock:
            rig.bridge._last_seen = rig.clock.t
        assert_denied(rig.pilot.observe())
        assert rig.pilot.state == 'revoked'
    finally:
        rig.close()


def test_read_disconnect_during_pair_is_terminal(monkeypatch):
    rig = Rig()
    try:
        rig.capture()
        pair = rig.shadow.pair
        def drop_on_pair(**kwargs):
            answer = pair(**kwargs)
            _read_disconnect(rig)
            return answer
        monkeypatch.setattr(rig.shadow, 'pair', drop_on_pair)
        denied = rig.pilot.pair_shadow(
            private_token=rig.shadow.pairing_token_for_local_console_only)
        assert_denied(denied)
        assert denied.reason == 'read_snapshot_changed_during_pair'
        assert rig.pilot.state == 'revoked'
    finally:
        rig.close()


def test_stealth_read_replacement_during_pair_is_terminal(monkeypatch):
    rig = Rig()
    try:
        rig.capture()
        original = rig.shadow.pair
        def replace_on_pair(**kwargs):
            answer = original(**kwargs)
            _read_replace(rig)
            return answer
        monkeypatch.setattr(rig.shadow, 'pair', replace_on_pair)
        assert_denied(rig.pilot.pair_shadow(
            private_token=rig.shadow.pairing_token_for_local_console_only))
        assert rig.pilot.state == 'revoked'
    finally:
        rig.close()


def test_unexpected_pair_response_makes_quarantine(monkeypatch):
    rig = Rig()
    try:
        rig.capture()
        original = rig.shadow.pair
        def wrong_reply(**kwargs):
            answer = original(**kwargs)
            answer['commands_enabled'] = True
            return answer
        monkeypatch.setattr(rig.shadow, 'pair', wrong_reply)
        denied = rig.pilot.pair_shadow(
            private_token=rig.shadow.pairing_token_for_local_console_only)
        assert_denied(denied)
        assert denied.reason == 'shadow_pair_response_rejected'
    finally:
        rig.close()


def test_single_invalid_pair_token_cannot_be_retried():
    rig = Rig()
    try:
        rig.capture()
        assert_denied(rig.pilot.pair_shadow(private_token='invalid'))
        assert rig.pilot.state == 'revoked'
        assert_denied(rig.pilot.pair_shadow(private_token='later'))
    finally:
        rig.close()


def test_close_blocks_all_future_observations():
    rig = Rig().ready()
    rig.pilot.close()
    assert rig.pilot.state == 'closed'
    assert_denied(rig.pilot.observe())
    assert_denied(rig.pilot.capture_readonly())
    assert_denied(rig.pilot.pair_shadow(private_token='anything'))
    rig.bridge.stop()


def test_normal_100_repeated_idle_probes_are_only_observations():
    # Time remains fixed, as in a deterministic same-instant replay harness.
    rig = Rig().ready()
    try:
        for _ in range(100):
            assert_observational(rig.pilot.observe())
        assert rig.pilot.state == 'correlated'
        assert rig.shadow.status().paired
    finally:
        rig.close()


def test_truncated_sequences_do_not_reenable_shadow_after_failure():
    rig = Rig().ready()
    try:
        assert_observational(rig.pilot.observe())
        _stop_worker_simulation(rig)
        assert_denied(rig.pilot.observe())
        assert rig.pilot.state == 'revoked'
        for _ in range(4):
            assert_denied(rig.pilot.observe())
    finally:
        rig.close()


def test_no_operational_writer_api_was_added_to_i3e():
    rig = Rig()
    try:
        for obj in (rig.pilot, rig.readonly):
            for name in ('write', 'queue', 'apply', 'execute', 'rollback',
                         'retry', 'deliver', 'reconcile', 'edit_source',
                         'report_success', 'request_mutation'):
                assert not hasattr(obj, name)
    finally:
        rig.close()
