# ============================================================================
# ROBLOXAI | STEP 18.5I3F OFFLINE LIFECYCLE FAULT ORACLE
# File: server/app/services/scoped_v2_lifecycle_fault_model.py
# Version: 0.1.0
# Purpose: Deterministic, source-free state expectation model for read-only
#          Bridge / idle-only v2 shadow lifecycle and interruption tests.
# Security: NO Studio, network, credentials, filesystem, queue, source, writer,
#           journal, authority, retry, recovery or production entry point.
#           Correlation is NOT Studio identity nor atomic crash fencing.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class FaultOracleError(ValueError):
    """Fixed validation reason only; no user payloads or session data."""


class FaultAction(str, Enum):
    CAPTURE_READ = "capture_read"
    PAIR_SHADOW = "pair_shadow"
    OBSERVE_IDLE = "observe_idle"
    READ_DISCONNECT = "read_disconnect"
    READ_REPLACE = "read_replace"
    READ_EXPIRE = "read_expire"
    SHADOW_DISCONNECT = "shadow_disconnect"
    SHADOW_REPLACE = "shadow_replace"
    SHADOW_EXPIRE = "shadow_expire"
    MALFORMED_IDLE = "malformed_idle"
    REPLAY_SEQUENCE = "replay_sequence"
    POLL_EXCEPTION = "poll_exception"
    CLOCK_REVERSE = "clock_reverse"
    CLOCK_NONFINITE = "clock_nonfinite"
    STOP_WORKER = "stop_worker"
    CLOSE = "close"


_FAIL_EVENTS = frozenset({
    FaultAction.READ_DISCONNECT, FaultAction.READ_REPLACE, FaultAction.READ_EXPIRE,
    FaultAction.SHADOW_DISCONNECT, FaultAction.SHADOW_REPLACE, FaultAction.SHADOW_EXPIRE,
    FaultAction.MALFORMED_IDLE, FaultAction.REPLAY_SEQUENCE, FaultAction.POLL_EXCEPTION,
    FaultAction.CLOCK_REVERSE, FaultAction.CLOCK_NONFINITE, FaultAction.STOP_WORKER,
})
_SUCCESS_EVENTS = frozenset({
    FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW, FaultAction.OBSERVE_IDLE,
})
_MAX_EVENTS = 128


@dataclass(frozen=True)
class FaultExpectation:
    """Only nonauthorizing states: new, read_observed, paired, correlated,
    revoked or closed. Even a normal observation has zero mutation authority.
    """
    state: str
    transitions: int
    successful_observations: int
    quarantined: bool
    reason: str
    independently_attested: bool = False
    can_deliver_commands: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    source_modified: bool = False
    journal_modified: bool = False


class OfflineLifecycleFaultOracle:
    """An event model, NOT a controller for the actual I3E implementation.

    Inputs are an explicit bounded sequence of allowlisted symbolic events.
    They never carry sources, paths, tokens, IDs or custom exception strings.
    After a fault, this oracle never recovers or silently reparis/renews.
    Tests compare this policy with actual I3E behavior separately.
    """

    def __init__(self) -> None:
        self._state = "new"
        self._count = 0
        self._successful = 0
        self._reason = "not_started"

    @property
    def state(self) -> str:
        return self._state

    def step(self, action: FaultAction) -> FaultExpectation:
        if type(action) is not FaultAction:
            raise FaultOracleError("exact_fault_action_required")
        if self._count >= _MAX_EVENTS:
            raise FaultOracleError("fault_sequence_budget_exhausted")
        self._count += 1
        if self._state == "closed":
            return self._result("already_closed")
        if action is FaultAction.CLOSE:
            self._state = "closed"
            return self._result("terminal_close")
        if self._state == "revoked":
            return self._result("terminal_quarantine")
        if action in _FAIL_EVENTS:
            self._state = "revoked"
            return self._result("interrupted_or_uncertain")
        if action is FaultAction.CAPTURE_READ and self._state == "new":
            self._state = "read_observed"
            return self._result("host_read_observed_not_attested")
        if action is FaultAction.PAIR_SHADOW and self._state == "read_observed":
            self._state = "paired"
            return self._result("in_process_shadow_paired_not_studio")
        if action is FaultAction.OBSERVE_IDLE and self._state in ("paired", "correlated"):
            self._state = "correlated"
            self._successful += 1
            return self._result("sequential_idle_observed_not_atomic")
        if action in _SUCCESS_EVENTS:
            # An invalid sequence is blocked, but like I3E's duplicate call it
            # need not revoke a still-sound existing observation.
            return self._result("invalid_transition_blocked")
        raise FaultOracleError("unreachable_fault_action")

    def run(self, actions: Iterable[FaultAction]) -> FaultExpectation:
        if type(actions) not in (list, tuple):
            raise FaultOracleError("bounded_list_or_tuple_required")
        if len(actions) > _MAX_EVENTS - self._count:
            raise FaultOracleError("fault_sequence_budget_exhausted")
        if not actions:
            return self._result("no_event")
        output: FaultExpectation | None = None
        for action in actions:
            output = self.step(action)
        assert output is not None
        return output

    def _result(self, reason: str) -> FaultExpectation:
        self._reason = reason
        return FaultExpectation(self._state, self._count, self._successful,
                                self._state == "revoked", reason)
