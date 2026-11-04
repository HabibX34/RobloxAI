# ============================================================================
# ROBLOXAI | STEP 18.5I3G OFFLINE LIFECYCLE FAULT COVERAGE REPORT
# File: server/app/services/scoped_v2_fault_coverage_report.py
# Version: 0.1.0
# Purpose: Deterministic source-free evidence of I3F symbolic schedule coverage.
# Security: NO Studio, HTTP, filesystem, tokens, journal, command delivery, or
#           source mutation; reported coverage is NOT executed integration
#           evidence, Studio identity attestation, or crash-safe write fencing.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
from typing import Final

from app.services.scoped_v2_lifecycle_fault_model import (
    FaultAction, FaultExpectation, FaultOracleError, OfflineLifecycleFaultOracle,
)

SCHEMA: Final = 'robloxai-step18.5-i3g-symbolic-fault-coverage-v1'
EVIDENCE_KIND: Final = 'offline_symbolic_oracle_only'
SOURCE_STAGE: Final = 'I3F-lifecycle-fault-oracle'
SOURCE_I3F_LF_SHA256: Final = (
    '36ae5194cafa1105ff51eaee696fbe1a67b44123e926bd659558a4b4b4a2df75'
)
MAX_CASES: Final = 4096
MAX_CASE_ACTIONS: Final = 128

_FAULTS: Final = (
    FaultAction.READ_DISCONNECT, FaultAction.READ_REPLACE, FaultAction.READ_EXPIRE,
    FaultAction.SHADOW_DISCONNECT, FaultAction.SHADOW_REPLACE,
    FaultAction.SHADOW_EXPIRE, FaultAction.MALFORMED_IDLE,
    FaultAction.REPLAY_SEQUENCE, FaultAction.POLL_EXCEPTION,
    FaultAction.CLOCK_REVERSE, FaultAction.CLOCK_NONFINITE,
    FaultAction.STOP_WORKER,
)
_PHASES: Final = (
    ('unpaired', ()),
    ('read_observed', (FaultAction.CAPTURE_READ,)),
    ('paired', (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW)),
    ('correlated', (
        FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW,
        FaultAction.OBSERVE_IDLE,
    )),
    ('repeated_idle', (
        FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW,
        FaultAction.OBSERVE_IDLE, FaultAction.OBSERVE_IDLE,
    )),
)
_VALID_REASONS: Final = frozenset({
    'already_closed', 'terminal_close', 'terminal_quarantine',
    'interrupted_or_uncertain', 'host_read_observed_not_attested',
    'in_process_shadow_paired_not_studio', 'sequential_idle_observed_not_atomic',
    'invalid_transition_blocked', 'no_event',
})
_VALID_STATES: Final = frozenset({
    'new', 'read_observed', 'paired', 'correlated', 'revoked', 'closed',
})


class FaultCoverageError(ValueError):
    """Fixed, sanitized failure code; never interpolates caller material."""


def _canonical(payload: object) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(',', ':'), allow_nan=False)


def _validate_case(scenario: object) -> tuple[FaultAction, ...]:
    if type(scenario) not in (list, tuple):
        raise FaultCoverageError('exact_bounded_action_sequence_required')
    if not 1 <= len(scenario) <= MAX_CASE_ACTIONS:
        raise FaultCoverageError('invalid_action_sequence_length')
    if any(type(action) is not FaultAction for action in scenario):
        raise FaultCoverageError('exact_symbolic_fault_action_required')
    return tuple(scenario)


def _validate_oracle(result: object) -> FaultExpectation:
    if type(result) is not FaultExpectation:
        raise FaultCoverageError('unexpected_fault_oracle_result')
    if result.state not in _VALID_STATES:
        raise FaultCoverageError('unknown_fault_oracle_state')
    if any(getattr(result, name) is not False for name in (
        'independently_attested', 'can_deliver_commands',
        'permits_studio_mutation', 'production_writes_enabled',
        'source_modified', 'journal_modified',
    )):
        raise FaultCoverageError('fault_oracle_attempted_authority_escalation')
    if (type(result.transitions) is not int or not 1 <= result.transitions <= MAX_CASE_ACTIONS
            or type(result.successful_observations) is not int
            or not 0 <= result.successful_observations <= result.transitions
            or type(result.quarantined) is not bool
            or result.quarantined != (result.state == 'revoked')
            or type(result.reason) is not str or result.reason not in _VALID_REASONS):
        raise FaultCoverageError('inconsistent_fault_oracle_result')
    return result


@dataclass(frozen=True, slots=True, repr=False)
class FaultCoverageReport:
    """Immutable, aggregate-only, source-free symbolic coverage evidence."""
    scenario_count: int
    action_occurrences: tuple[tuple[str, int], ...]
    terminal_states: tuple[tuple[str, int], ...]
    fault_phase_hits: tuple[tuple[str, tuple[tuple[str, int], ...]], ...]
    scenario_trace_digest_sha256: str
    schema: str = SCHEMA
    evidence_kind: str = EVIDENCE_KIND
    model_source_lf_sha256: str = SOURCE_I3F_LF_SHA256
    independently_attested: bool = False
    studio_identity_verified: bool = False
    can_deliver_commands: bool = False
    permits_studio_mutation: bool = False
    production_writes_enabled: bool = False
    source_modified: bool = False
    journal_modified: bool = False

    def __post_init__(self) -> None:
        if any(getattr(self, field) is not False for field in (
            'independently_attested', 'studio_identity_verified',
            'can_deliver_commands', 'permits_studio_mutation',
            'production_writes_enabled', 'source_modified', 'journal_modified',
        )):
            raise FaultCoverageError('report_authority_escalation_refused')

    def __repr__(self) -> str:
        return 'FaultCoverageReport(<aggregate symbolic coverage only; no authority>)'

    def to_dict(self) -> dict[str, object]:
        """No times, paths, secrets, source content, or arbitrary case metadata."""
        coverage = {phase: dict(hits) for phase, hits in self.fault_phase_hits}
        missing = [
            (phase, fault) for phase, hits in coverage.items()
            for fault, count in hits.items() if count == 0
        ]
        result: dict[str, object] = {
            'schema': self.schema,
            'evidence_kind': self.evidence_kind,
            'model_source_lf_sha256': self.model_source_lf_sha256,
            'scenario_count': self.scenario_count,
            'action_occurrences': dict(self.action_occurrences),
            'terminal_states': dict(self.terminal_states),
            'fault_phase_hits': coverage,
            'missing_fault_phase_pairs': [list(item) for item in missing],
            'scenario_trace_digest_sha256': self.scenario_trace_digest_sha256,
            'execution_test_results_included': False,
            'independently_attested': self.independently_attested,
            'studio_identity_verified': self.studio_identity_verified,
            'can_deliver_commands': self.can_deliver_commands,
            'permits_studio_mutation': self.permits_studio_mutation,
            'production_writes_enabled': self.production_writes_enabled,
            'source_modified': self.source_modified,
            'journal_modified': self.journal_modified,
        }
        # A content digest is for reproducibility, not provenance/authentication.
        result['report_content_sha256'] = sha256(_canonical(result).encode('ascii')).hexdigest()
        return result

    def to_json(self, *, pretty: bool = False) -> str:
        if type(pretty) is not bool:
            raise FaultCoverageError('pretty_must_be_boolean')
        if pretty:
            return json.dumps(self.to_dict(), sort_keys=True, indent=2,
                              ensure_ascii=True, allow_nan=False) + '\n'
        return _canonical(self.to_dict()) + '\n'


def build_fault_coverage(scenarios: object) -> FaultCoverageReport:
    """Run a bounded I3F symbolic oracle, not I3E/Studio or pytest itself.

    Schedules are exact, allowlisted FaultAction enums; caller-supplied event
    details, human-readable labels, credentials and paths cannot enter reports.
    Duplicate schedules are refused so coverage cannot be inflated by replay.
    Invalid batch input is rejected before any oracle run; there is no I/O.
    """
    if type(scenarios) not in (list, tuple):
        raise FaultCoverageError('bounded_case_collection_required')
    if not 1 <= len(scenarios) <= MAX_CASES:
        raise FaultCoverageError('invalid_scenario_count')
    prepared = tuple(_validate_case(case) for case in scenarios)
    keys = tuple(tuple(event.value for event in case) for case in prepared)
    if len(set(keys)) != len(keys):
        raise FaultCoverageError('repeated_scenario_refused')
    # The report has no case identifiers at all; only symbolic trace digest.
    counts = {action.value: 0 for action in FaultAction}
    terminal = {state: 0 for state in sorted(_VALID_STATES)}
    phase = {name: {fault.value: 0 for fault in _FAULTS} for name, _ in _PHASES}
    traces: list[dict[str, object]] = []
    for case, key in zip(prepared, keys):
        oracle = OfflineLifecycleFaultOracle()
        try:
            outcome = _validate_oracle(oracle.run(case))
        except (FaultOracleError, ValueError, TypeError) as error:
            raise FaultCoverageError('fault_oracle_refused_scenario') from None
        terminal[outcome.state] += 1
        for action in case:
            counts[action.value] += 1
        for name, prefix in _PHASES:
            if len(case) == len(prefix) + 1 and case[:len(prefix)] == prefix and case[-1] in _FAULTS:
                if outcome.state != 'revoked' or outcome.quarantined is not True:
                    raise FaultCoverageError('phase_fault_did_not_quarantine')
                phase[name][case[-1].value] += 1
        traces.append({
            'actions': key,
            'terminal_state': outcome.state,
            'transitions': outcome.transitions,
            'successful_observations': outcome.successful_observations,
            'quarantined': outcome.quarantined,
            'reason': outcome.reason,
        })
    # Sort canonical symbolic traces, not caller order, so permutations of the
    # same independent cases have the same fingerprint and coverage report.
    trace_digest = sha256(_canonical(sorted(traces, key=lambda x: x['actions']))
                          .encode('ascii')).hexdigest()
    return FaultCoverageReport(
        scenario_count=len(prepared),
        action_occurrences=tuple(sorted(counts.items())),
        terminal_states=tuple(sorted(terminal.items())),
        fault_phase_hits=tuple((name, tuple(sorted(hits.items())))
                               for name, hits in sorted(phase.items())),
        scenario_trace_digest_sha256=trace_digest,
    )


def canonical_fault_phase_matrix() -> tuple[tuple[FaultAction, ...], ...]:
    """Fixed I3G 5-phase x 12-fault matrix plus baseline and close checks."""
    matrix: list[tuple[FaultAction, ...]] = [
        (*prefix, fault) for _, prefix in _PHASES for fault in _FAULTS
    ]
    matrix.extend((
        (FaultAction.CAPTURE_READ,),
        (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW),
        (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW, FaultAction.OBSERVE_IDLE),
        (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW,
         FaultAction.OBSERVE_IDLE, FaultAction.OBSERVE_IDLE),
        (FaultAction.OBSERVE_IDLE,),
        (FaultAction.PAIR_SHADOW,),
        (FaultAction.CLOSE,),
        (FaultAction.CAPTURE_READ, FaultAction.CLOSE),
        (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW, FaultAction.CLOSE),
        (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW,
         FaultAction.OBSERVE_IDLE, FaultAction.CLOSE),
        (FaultAction.CAPTURE_READ, FaultAction.PAIR_SHADOW,
         *([FaultAction.OBSERVE_IDLE] * 126)),
    ))
    return tuple(matrix)


def exhaustive_three_event_matrix() -> tuple[tuple[FaultAction, ...], ...]:
    """Exactly 16^3 = 4096 symbolic schedules, not 4096 integration tests."""
    return tuple(product(tuple(FaultAction), repeat=3))
