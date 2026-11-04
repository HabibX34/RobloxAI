# ============================================================================
# ROBLOXAI | STEP 18.5I3F OFFLINE LIFECYCLE FAULT ORACLE TESTS
# File: server/tests/test_scoped_v2_lifecycle_fault_model.py
# Version: 0.1.0
# Purpose: Prove bounded fail-closed state expectations without source or IO.
# ============================================================================
from __future__ import annotations

from dataclasses import FrozenInstanceError
import itertools
import pytest

from app.services.scoped_v2_lifecycle_fault_model import (
    FaultAction as A, FaultExpectation, FaultOracleError, OfflineLifecycleFaultOracle,
)


NORMAL = (A.CAPTURE_READ, A.PAIR_SHADOW, A.OBSERVE_IDLE)
FAULTS = (
    A.READ_DISCONNECT, A.READ_REPLACE, A.READ_EXPIRE,
    A.SHADOW_DISCONNECT, A.SHADOW_REPLACE, A.SHADOW_EXPIRE,
    A.MALFORMED_IDLE, A.REPLAY_SEQUENCE, A.POLL_EXCEPTION,
    A.CLOCK_REVERSE, A.CLOCK_NONFINITE, A.STOP_WORKER,
)


def no_authority(result):
    assert type(result) is FaultExpectation
    for name in (
        'independently_attested', 'can_deliver_commands',
        'permits_studio_mutation', 'production_writes_enabled',
        'source_modified', 'journal_modified',
    ):
        assert getattr(result, name) is False


def test_regular_stage_transitions_remain_nonauthorizing():
    m = OfflineLifecycleFaultOracle()
    for action, state in zip(NORMAL, ('read_observed', 'paired', 'correlated')):
        d = m.step(action)
        assert d.state == state and not d.quarantined
        no_authority(d)
    assert d.successful_observations == 1
    assert m.step(A.OBSERVE_IDLE).successful_observations == 2


@pytest.mark.parametrize('fault', FAULTS)
@pytest.mark.parametrize('prefix', ((), NORMAL[:1], NORMAL[:2], NORMAL))
def test_any_fault_at_any_stage_quarantines_and_cannot_recover(fault, prefix):
    m = OfflineLifecycleFaultOracle()
    result = m.run([*prefix, fault])
    assert result.state == 'revoked' and result.quarantined
    assert result.reason == 'interrupted_or_uncertain'
    no_authority(result)
    for event in (*NORMAL, A.OBSERVE_IDLE, fault):
        later = m.step(event)
        assert later.state == 'revoked' and later.reason == 'terminal_quarantine'
        no_authority(later)


@pytest.mark.parametrize('misordered', (
    (A.OBSERVE_IDLE,),
    (A.PAIR_SHADOW,),
    (A.CAPTURE_READ, A.OBSERVE_IDLE),
    (A.CAPTURE_READ, A.CAPTURE_READ),
    (A.CAPTURE_READ, A.PAIR_SHADOW, A.PAIR_SHADOW),
))
def test_invalid_sequence_is_blocked_without_escalation(misordered):
    result = OfflineLifecycleFaultOracle().run(list(misordered))
    assert result.reason == 'invalid_transition_blocked'
    assert not result.quarantined
    no_authority(result)


def test_close_is_terminal_and_non_authorizing():
    m = OfflineLifecycleFaultOracle()
    m.run(list(NORMAL))
    first = m.step(A.CLOSE)
    assert first.state == 'closed' and first.reason == 'terminal_close'
    for x in (A.CLOSE, A.CAPTURE_READ, A.OBSERVE_IDLE, A.READ_REPLACE):
        result = m.step(x)
        assert result.state == 'closed' and result.reason == 'already_closed'
        no_authority(result)


def test_close_after_quarantine_does_not_erase_history():
    m = OfflineLifecycleFaultOracle()
    m.step(A.STOP_WORKER)
    r = m.step(A.CLOSE)
    assert r.state == 'closed'
    assert r.successful_observations == 0
    no_authority(r)


def test_empty_schedule_does_not_change_state():
    m = OfflineLifecycleFaultOracle()
    result = m.run([])
    assert result.state == 'new' and result.transitions == 0
    no_authority(result)


@pytest.mark.parametrize('bad', [None, True, False, 0, 1, 'read_disconnect', {}, [], A.CLOSE.value])
def test_non_enum_events_rejected(bad):
    m = OfflineLifecycleFaultOracle()
    with pytest.raises(FaultOracleError, match='exact_fault_action_required'):
        m.step(bad)
    assert m.state == 'new'


@pytest.mark.parametrize('bad', [None, {}, set(), iter(NORMAL), 'read_disconnect', 42])
def test_unbounded_iterables_rejected(bad):
    m = OfflineLifecycleFaultOracle()
    with pytest.raises(FaultOracleError, match='bounded_list_or_tuple_required'):
        m.run(bad)
    assert m.state == 'new'


def test_strict_128_event_budget_and_no_partial_oversized_run():
    m = OfflineLifecycleFaultOracle()
    assert m.run([*NORMAL, *([A.OBSERVE_IDLE] * 125)]).transitions == 128
    with pytest.raises(FaultOracleError, match='budget_exhausted'):
        m.step(A.OBSERVE_IDLE)
    with pytest.raises(FaultOracleError, match='budget_exhausted'):
        m.run([A.CLOSE])
    assert m.state == 'correlated'
    m2 = OfflineLifecycleFaultOracle()
    with pytest.raises(FaultOracleError, match='budget_exhausted'):
        m2.run([A.CLOSE] * 129)
    assert m2.state == 'new'


def test_decisions_are_immutable():
    r = OfflineLifecycleFaultOracle().step(A.CAPTURE_READ)
    with pytest.raises(FrozenInstanceError):
        r.permits_studio_mutation = True
    no_authority(r)


def test_bounded_exhaustive_small_sequences_never_grant_authority():
    # 16^3 = 4096 deterministic, cheap test scenarios (no IO or randomness).
    actions = tuple(A)
    for case in itertools.product(actions, repeat=3):
        r = OfflineLifecycleFaultOracle().run(list(case))
        no_authority(r)
        assert r.state in {'new', 'read_observed', 'paired', 'correlated', 'revoked', 'closed'}


def test_no_live_operational_api():
    m = OfflineLifecycleFaultOracle()
    for name in ('queue', 'write', 'apply', 'send', 'listen', 'connect',
                 'pair', 'poll', 'retry', 'rollback', 'reconcile', 'journal',
                 'read_script', 'load_plugin', 'deliver', 'stop_process'):
        assert not hasattr(m, name)
