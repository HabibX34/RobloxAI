# ============================================================================
# ROBLOXAI | STEP 18.5I3C IN-PROCESS V2 SHADOW BINDING ADVERSARIAL TESTS
# File: server/tests/test_scoped_v2_shadow_binding.py
# Version: 0.1.0
# Purpose: Test the real I3B idle-only coordinator with I3A's dry-run model.
# Security: No listener, localhost HTTP, Studio, journal, queue, or source write.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
import json
from dataclasses import replace

import pytest

from app.services.scoped_v2_wire_contract import SOURCE_HEADER, PROTOCOL as DESIGN_PROTOCOL
from app.services.scoped_v2_shadow_binding import (
    ScopedV2ShadowBindingPilot, ShadowBindingError, ShadowBindingResult,
)
from app.tools.scoped_v2_shadow_transport import (
    PROTOCOL as SHADOW_PROTOCOL, V2ShadowCoordinator,
)

TX = '123e4567-e89b-42d3-a456-426614174000'  # synthetic, not a real journal
REQ = '123e4567-e89b-42d3-a456-426614174001'
TARGET = 'ServerStorage/RobloxAI_Scoped_Test_A'
BEFORE = SOURCE_HEADER + 'return { value = 11 }'
AFTER = SOURCE_HEADER + 'return { value = 12 }'


class Clock:
    def __init__(self):
        self.now = 10.0
    def __call__(self):
        return self.now
    def advance(self, seconds):
        self.now += seconds


def frame(scoped_generation, **changes):
    payload = {
        'type': 'review_command', 'protocol': DESIGN_PROTOCOL,
        'operation': 'scoped_cas', 'transaction_id': TX, 'request_id': REQ,
        'read_epoch': 4, 'scoped_epoch': scoped_generation,
        'target': TARGET, 'script_class': 'ModuleScript',
        'expected_source': BEFORE, 'proposed_source': AFTER,
        'expected_sha256': sha256(BEFORE.encode()).hexdigest(),
        'proposed_sha256': sha256(AFTER.encode()).hexdigest(),
        'expires_after_delivery_seconds': 150,
        'confirmation_required_in_studio': True,
        'studio_confirmation': 'WRITE ' + sha256(AFTER.encode()).hexdigest()[:12].upper(),
    }
    payload.update(changes)
    return json.dumps(payload, separators=(',', ':'), ensure_ascii=True).encode('utf-8')


def params(**changes):
    fields = dict(transaction_id=TX, request_id=REQ, read_epoch=4,
                  scoped_epoch=9, target=TARGET, current_source=BEFORE)
    fields.update(changes)
    return fields


def invariant(result):
    assert type(result) is ShadowBindingResult
    assert result.independently_attested is False
    assert result.permits_studio_mutation is False
    assert result.production_writes_enabled is False
    assert result.journal_modified is False
    assert result.source_modified is False
    assert result.command_delivered is False


def rig(*, idle_seconds=1000.0):
    clock = Clock()
    coordinator = V2ShadowCoordinator(shadow_enabled=True, clock=clock,
                                      idle_seconds=idle_seconds)
    pilot = ScopedV2ShadowBindingPilot(coordinator=coordinator,
                                     hypothetical_read_epoch=4, clock=clock)
    result = pilot.pair_local_shadow(coordinator.pairing_token_for_local_console_only)
    assert result.status == 'observed_shadow_pair'
    invariant(result)
    generation = pilot.scoped_generation_for_local_test
    assert type(generation) is int
    return pilot, coordinator, clock, generation


def bound(*, idle_seconds=1000.0):
    pilot, coordinator, clock, generation = rig(idle_seconds=idle_seconds)
    result = pilot.bind_local_draft_frame(frame(generation))
    assert result.status == 'observed_offline_binding'
    invariant(result)
    return pilot, coordinator, clock, generation


def review(pilot, generation, **changes):
    args = params(scoped_epoch=generation, **changes)
    return pilot.simulate_review(typed_confirmation=frame_confirmation(), **args)


def callback(pilot, generation, **changes):
    args = params(scoped_epoch=generation, **changes)
    return pilot.simulate_callback(**args)


def frame_confirmation():
    return 'WRITE ' + sha256(AFTER.encode()).hexdigest()[:12].upper()


def test_default_shadow_coordinator_cannot_start_pilot():
    with pytest.raises(ShadowBindingError, match='explicit_enabled_shadow'):
        ScopedV2ShadowBindingPilot(coordinator=V2ShadowCoordinator(),
                                   hypothetical_read_epoch=4)


def test_enabled_pilot_without_pairing_cannot_bind_or_probe():
    c = V2ShadowCoordinator(shadow_enabled=True)
    p = ScopedV2ShadowBindingPilot(coordinator=c, hypothetical_read_epoch=4)
    assert p.state == 'new'
    assert p.scoped_generation_for_local_test is None
    invariant(p.bind_local_draft_frame(b'{}'))
    assert p.probe().status == 'blocked'
    invariant(p.probe())
    p.close()


@pytest.mark.parametrize('bad', [None, object(), 1, 'shadow', V2ShadowCoordinator()])
def test_exact_coordinator_type_and_enable_required(bad):
    with pytest.raises(ShadowBindingError):
        ScopedV2ShadowBindingPilot(coordinator=bad, hypothetical_read_epoch=4)


@pytest.mark.parametrize('read', [True, 0, -1, '4', None, 2**63])
def test_invalid_hypothetical_read_generations_rejected(read):
    c = V2ShadowCoordinator(shadow_enabled=True)
    with pytest.raises(ShadowBindingError, match='invalid_hypothetical_read_generation'):
        ScopedV2ShadowBindingPilot(coordinator=c, hypothetical_read_epoch=read)


def test_valid_heartbeat_and_repeated_callbacks_never_grant_write():
    p, c, clock, gen = bound()
    r = p.probe()
    assert r.status == 'observed_idle_probe'
    assert r.local_checks_matched
    assert review(p, gen).status == 'simulated_guard_match'
    for seconds in (0.01, 0.3, 0.5):
        clock.advance(seconds)
        output = callback(p, gen)
        assert output.status == 'simulated_guard_match'
        invariant(output)
    assert p.state == 'review_simulated'
    assert c.status().paired is True
    assert c.poll.__name__ == 'poll'
    for name in ('queue', 'retry', 'rollback', 'write', 'apply', 'deliver', 'report_success', 'reconcile'):
        assert not hasattr(p, name)
    p.close()


def test_double_pairing_attempt_cannot_reinitialize_session():
    p, c, clock, gen = rig()
    r = p.pair_local_shadow(c.pairing_token_for_local_console_only)
    assert r.status == 'blocked' and p.state == 'paired'
    invariant(r)
    p.close()


def test_bad_pairing_token_is_terminal_for_pilot():
    c = V2ShadowCoordinator(shadow_enabled=True)
    p = ScopedV2ShadowBindingPilot(coordinator=c, hypothetical_read_epoch=4)
    assert p.pair_local_shadow('incorrect').status == 'blocked'
    assert p.state == 'unknown'
    assert p.pair_local_shadow(c.pairing_token_for_local_console_only).status == 'blocked'
    p.close()


def test_valid_pairing_response_is_not_studio_identity_attestation():
    p, c, clock, gen = rig()
    assert 'Studio' not in repr(p)
    r = p.bind_local_draft_frame(frame(gen))
    assert r.status == 'observed_offline_binding'
    invariant(r)
    p.close()


@pytest.mark.parametrize('change', [
    {'read_epoch': 5}, {'scoped_epoch': 0}, {'scoped_epoch': True},
    {'transaction_id': REQ}, {'request_id': TX},
    {'target': 'Workspace/ServerScript'},
    {'expected_source': 'return 1'},
    {'proposed_source': BEFORE},
    {'proposed_sha256': '0' * 64},
    {'protocol': SHADOW_PROTOCOL},
    {'confirmation_required_in_studio': False},
    {'unexpected_key': 'MUTATE'},
])
def test_malformed_or_unbound_draft_frame_quarantined(change):
    p, c, clock, gen = rig()
    r = p.bind_local_draft_frame(frame(gen, **change))
    assert r.status == 'blocked' and p.state == 'unknown'
    assert p.bind_local_draft_frame(frame(gen)).status == 'blocked'
    invariant(r)
    p.close()


def test_bind_requires_exact_newly_paired_scoped_generation():
    p, c, clock, gen = rig()
    r = p.bind_local_draft_frame(frame(gen + 1))
    assert r.status == 'blocked' and p.state == 'unknown'
    p.close()


def test_second_frame_cannot_rebind_existing_session():
    p, c, clock, gen = bound()
    denied = p.bind_local_draft_frame(frame(gen))
    assert denied.status == 'blocked'
    assert p.state == 'bound'
    p.close()


def test_force_closed_coordinator_fences_next_probe():
    p, c, clock, gen = bound()
    c.close()
    r = p.probe()
    assert r.status == 'blocked' and r.reason == 'shadow_session_lost_or_replaced'
    assert p.state == 'unknown'
    assert p.probe().status == 'blocked'
    invariant(r)


def test_forced_session_replacement_refuses_old_generation():
    p, c, clock, gen = bound()
    # The test directly simulates an unexpected peer disconnect/rotation.
    c._drop()
    new_pair = c.pair(token=c.pairing_token_for_local_console_only, protocol=SHADOW_PROTOCOL)
    assert new_pair['scoped_generation'] != gen
    r = p.probe()
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_idle_timeout_revokes_even_if_local_review_might_still_be_fresh():
    p, c, clock, gen = bound(idle_seconds=2.0)
    clock.advance(2.0)
    r = p.probe()
    assert r.status == 'blocked'
    assert p.state == 'unknown'
    invariant(r)
    p.close()


def test_non_idle_shadow_reply_is_always_blocked(monkeypatch):
    p, c, clock, gen = bound()
    monkeypatch.setattr(c, 'poll', lambda **_: {'type': 'command', 'operation': 'scoped_cas'})
    r = p.probe()
    assert r.reason == 'non_idle_or_mismatched_shadow_reply'
    assert p.state == 'unknown'
    invariant(r)
    p.close()


@pytest.mark.parametrize('changed_reply', [
    {'type':'idle','protocol': SHADOW_PROTOCOL,'scoped_generation':10,'commands_enabled':False},
    {'type':'idle','protocol':SHADOW_PROTOCOL,'scoped_generation':9,'commands_enabled':True},
    {'type':'idle','protocol':'robloxai-scoped-cas-lab-v1','scoped_generation':9,'commands_enabled':False},
    {'type':'idle','protocol':SHADOW_PROTOCOL,'commands_enabled':False},
    {},
])
def test_unexpected_shadow_reply_never_feeds_authenticated_idle(monkeypatch, changed_reply):
    p, c, clock, gen = bound()
    monkeypatch.setattr(c, 'poll', lambda **_: changed_reply)
    r = p.probe()
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_disconnect_between_probe_and_review_revokes():
    p, c, clock, gen = bound()
    p.probe()
    p.disconnect()
    assert p.state == 'unknown'
    assert review(p, gen).status == 'blocked'
    p.close()


def test_read_only_generation_change_is_terminating():
    p, c, clock, gen = bound()
    p.note_read_generation_changed()
    assert p.state == 'unknown'
    assert p.probe().status == 'blocked'
    p.close()


def test_coordinator_dies_after_simulated_review_before_callback():
    p, c, clock, gen = bound()
    assert review(p, gen).status == 'simulated_guard_match'
    c.close()
    r = callback(p, gen)
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)


@pytest.mark.parametrize('changed', [
    {'read_epoch': 5}, {'read_epoch': True},
    {'request_id': TX}, {'transaction_id': REQ},
    {'target': 'ServerStorage/RobloxAI_Scoped_Test_B'},
    {'target': 'Workspace/Other'},
    {'current_source': AFTER},
    {'current_source': 'return 99'},
])
def test_simulated_review_guard_mismatch_quarantines(changed):
    p, c, clock, gen = bound()
    args = params(scoped_epoch=gen)
    args.update(changed)
    r = p.simulate_review(typed_confirmation=frame_confirmation(), **args)
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_bad_human_phrase_quarantines():
    p, c, clock, gen = bound()
    r = p.simulate_review(typed_confirmation='WRITE WRONG', **params(scoped_epoch=gen))
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_double_review_consumed_once_and_quarantines():
    p, c, clock, gen = bound()
    assert review(p, gen).status == 'simulated_guard_match'
    r = review(p, gen)
    assert r.status == 'blocked' and p.state == 'review_simulated'
    invariant(r)
    p.close()


@pytest.mark.parametrize('changed', [
    {'read_epoch': 5}, {'read_epoch': True},
    {'scoped_epoch': 12345}, {'request_id': TX},
    {'transaction_id': REQ},
    {'target': 'ServerStorage/RobloxAI_Scoped_Test_B'},
    {'current_source': AFTER},
    {'current_source': 'invalid'},
])
def test_each_simulated_callback_checks_exact_identity(changed):
    p, c, clock, gen = bound()
    review(p, gen)
    clock.advance(0.1)
    args = params(scoped_epoch=gen)
    args.update(changed)
    r = p.simulate_callback(**args)
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_callback_lease_timeout_quarantines_even_if_shadow_session_alive():
    p, c, clock, gen = bound(idle_seconds=1000)
    review(p, gen)
    clock.advance(2.001)
    r = callback(p, gen)
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_original_150_second_deadline_not_renewed_by_shadow_polling():
    p, c, clock, gen = bound(idle_seconds=1000)
    for _ in range(5):
        clock.advance(20)
        assert p.probe().status == 'observed_idle_probe'
    clock.advance(50)
    r = p.probe()
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_clock_reversed_quarantines_even_if_coordinator_idle(monkeypatch):
    p, c, clock, gen = bound()
    p.probe()
    clock.now -= 0.5
    r = p.probe()
    assert r.status == 'blocked' and p.state == 'unknown'
    invariant(r)
    p.close()


def test_no_secret_or_source_in_status_or_repr():
    p, c, clock, gen = rig()
    private = c.pairing_token_for_local_console_only
    r = p.bind_local_draft_frame(frame(gen))
    for sensitive in (BEFORE, AFTER, TX, REQ, private):
        assert sensitive not in repr(p)
        assert sensitive not in repr(r)
    invariant(r)
    p.close()


def test_close_is_final_and_cannot_rebind_or_write():
    p, c, clock, gen = bound()
    p.close()
    assert p.state == 'closed'
    assert c.status().closed
    assert p.probe().status == 'blocked'
    assert p.pair_local_shadow('anything').status == 'blocked'
    assert p.bind_local_draft_frame(frame(gen)).status == 'blocked'
