# ============================================================================
# ROBLOXAI | STEP 18.5I EXECUTED IN-MEMORY LIFECYCLE EVIDENCE
# File: server/offline_checks/scoped_v2_execution.py
# Version: 0.1.0
# Purpose: Exercise real I3D/I3B/I3E classes with fixed synthetic fault cases.
# Notes: TEST HARNESS ONLY. Private-state access creates fake peers; it must
#        never be imported by application services or attached to a live peer.
#        No listener, Studio, source request, journal, process or writer runs.
# ============================================================================
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from uuid import uuid4

from app.services.readonly_bridge_snapshot import ReadonlyBridgeSnapshotAdapter
from app.services.scoped_v2_host_role_correlation import (
    HostRoleCorrelationDecision, ScopedV2HostRoleCorrelation,
)
from app.tools.scoped_v2_shadow_transport import PROTOCOL, V2ShadowCoordinator
from app.tools.studio_bridge import StudioBridge

PHASES = ('paired', 'correlated', 'repeated_idle')
READ_FAULTS = ('read_disconnect', 'read_replace', 'read_expire',
               'clock_reverse', 'clock_nonfinite')
FAULTS = READ_FAULTS + ('shadow_disconnect', 'shadow_replace', 'shadow_expire',
                       'malformed_idle', 'replay_sequence', 'poll_exception',
                       'stop_worker')
FLAGS = ('independently_attested', 'studio_identity_verified',
         'can_deliver_commands', 'permits_studio_mutation',
         'production_writes_enabled', 'source_modified', 'journal_modified')


class ExecutionEvidenceError(ValueError):
    """Only fixed codes leave this harness, never peer data or exception text."""


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False)


@dataclass(frozen=True)
class ExecutionCase:
    phase: str
    fault: str
    timing: str


def execution_cases() -> tuple[ExecutionCase, ...]:
    """61 actual faults: 36 pre-probe, 15 mid-probe, 10 pre/mid-pair.

    The symbolic oracle's 12 faults before capture, and seven shadow faults
    before pairing, have no identical runtime interpretation. We explicitly
    exclude those 19 symbolic pairs rather than forcibly calling revoke().
    """
    return tuple(
        [ExecutionCase(phase, fault, 'before_probe')
         for phase in PHASES for fault in FAULTS]
        + [ExecutionCase(phase, fault, 'during_probe')
           for phase in PHASES for fault in READ_FAULTS]
        + [ExecutionCase('read_observed', fault, timing)
           for timing in ('before_pair', 'during_pair') for fault in READ_FAULTS]
    )


class _Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class _SyntheticRig:
    """Fresh, exclusively owned objects; no server constructor is called."""
    def __init__(self, *, shadow_expiry: bool = False) -> None:
        self.clock = _Clock()
        self.bridge = StudioBridge(clock=self.clock, session_idle_seconds=30)
        # This is an artificial host session, not successful authentication
        # with Roblox Studio. UUIDs and local tokens never enter any report.
        with self.bridge._lock:
            self.bridge._session_id = str(uuid4())
            self.bridge._last_seen = self.clock.t
        self.readonly = ReadonlyBridgeSnapshotAdapter(
            bridge=self.bridge, ttl_ms=5000 if shadow_expiry else 2000,
            max_activity_age_ms=5000)
        self.shadow = V2ShadowCoordinator(
            shadow_enabled=True, clock=self.clock,
            idle_seconds=2.0 if shadow_expiry else 10.0)
        self.pilot = ScopedV2HostRoleCorrelation(
            readonly=self.readonly, shadow=self.shadow)
        self.decision_count = 0

    def check(self, result: object, *, allowed: bool) -> None:
        if type(result) is not HostRoleCorrelationDecision:
            raise ExecutionEvidenceError('unexpected_decision_type')
        if any(getattr(result, field) is not False for field in FLAGS):
            raise ExecutionEvidenceError('authority_invariant_failed')
        expected = 'observational_match' if allowed else 'blocked'
        if result.status != expected or result.local_checks_matched is not allowed:
            raise ExecutionEvidenceError('unexpected_decision')
        self.decision_count += 1

    def capture(self, *, allowed: bool = True) -> None:
        self.check(self.pilot.capture_readonly(), allowed=allowed)

    def pair(self, *, allowed: bool = True, wrong_token: bool = False) -> None:
        # Avoid consulting a closed coordinator on intentionally denied calls.
        token = ('invalid-synthetic-token' if wrong_token else
                 self.shadow.pairing_token_for_local_console_only)
        self.check(self.pilot.pair_shadow(private_token=token), allowed=allowed)

    def observe(self, *, allowed: bool = True) -> None:
        self.check(self.pilot.observe(), allowed=allowed)

    def prepare_phase(self, phase: str) -> None:
        self.capture()
        if phase != 'read_observed':
            self.pair()
        for _ in range({'read_observed': 0, 'paired': 0,
                        'correlated': 1, 'repeated_idle': 2}[phase]):
            self.observe()

    def inject(self, fault: str) -> None:
        if fault == 'read_disconnect':
            with self.bridge._lock:
                self.bridge._drop_session()
        elif fault == 'read_replace':
            with self.bridge._lock:
                self.bridge._session_id = str(uuid4())
                self.bridge._last_seen = self.clock.t
        elif fault in ('read_expire', 'shadow_expire'):
            self.clock.t += 2.0
            with self.bridge._lock:
                self.bridge._last_seen = self.clock.t
        elif fault in ('shadow_disconnect', 'shadow_replace'):
            with self.shadow._lock:
                self.shadow._drop()
            if fault == 'shadow_replace':
                self.shadow.pair(
                    token=self.shadow.pairing_token_for_local_console_only,
                    protocol=PROTOCOL)
        elif fault == 'replay_sequence':
            # Consume exactly the pilot's NEXT sequence at every phase,
            # including after two successful probes (not hard-coded seq=1).
            self.shadow.poll(session=self.shadow._session,
                             generation=self.shadow._generation,
                             sequence=self.pilot._sequence + 1)
        elif fault == 'malformed_idle':
            self.shadow.poll = lambda **_: {'type': 'unexpected'}
        elif fault == 'poll_exception':
            def fail(**_: object) -> dict:
                raise RuntimeError('synthetic-private-exception')
            self.shadow.poll = fail
        elif fault == 'clock_reverse':
            self.clock.t -= .01
        elif fault == 'clock_nonfinite':
            self.clock.t = float('nan')
        elif fault == 'stop_worker':
            self.shadow.close()  # Simulated liveness loss; no OS process stop.
        else:
            raise ExecutionEvidenceError('unknown_fixed_fault')

    def terminal_checks(self) -> None:
        if (self.pilot.state != 'revoked' or self.readonly.state != 'revoked'
                or self.shadow.status().closed is not True):
            raise ExecutionEvidenceError('terminal_quarantine_not_observed')
        for _ in range(3):
            self.observe(allowed=False)
        self.capture(allowed=False)
        self.pair(allowed=False, wrong_token=True)
        if self.pilot.state != 'revoked':
            raise ExecutionEvidenceError('terminal_quarantine_reopened')

    def close(self) -> None:
        # Closing all three is intentional even if the first close fails.
        try:
            self.pilot.close()
        finally:
            try:
                self.shadow.close()
            finally:
                self.bridge.stop()


def run_execution_case(case: ExecutionCase) -> dict[str, object]:
    """Only the fixed matrix is admissible; no arbitrary test payloads."""
    if type(case) is not ExecutionCase or case not in execution_cases():
        raise ExecutionEvidenceError('fixed_execution_case_required')
    rig = _SyntheticRig(shadow_expiry=case.fault == 'shadow_expire')
    try:
        rig.prepare_phase(case.phase)
        if case.timing in ('during_probe', 'during_pair'):
            method = 'poll' if case.timing == 'during_probe' else 'pair'
            original = getattr(rig.shadow, method)
            def interrupted(**kwargs: object) -> dict:
                answer = original(**kwargs)
                rig.inject(case.fault)
                return answer
            setattr(rig.shadow, method, interrupted)
        else:
            rig.inject(case.fault)
        if case.phase == 'read_observed':
            rig.pair(allowed=False)
        else:
            rig.observe(allowed=False)
        rig.terminal_checks()
        return {'phase': case.phase, 'fault': case.fault, 'timing': case.timing,
                'terminal_state': rig.pilot.state,
                'checked_decisions': rig.decision_count}
    except ExecutionEvidenceError:
        raise
    except Exception:
        raise ExecutionEvidenceError('synthetic_execution_failed') from None
    finally:
        rig.close()


BASELINES = ('new', 'capture', 'pair', 'idle', 'repeated_idle',
             'duplicate_capture', 'pair_before_capture', 'idle_before_pair',
             'close_new', 'close_read', 'close_paired', 'close_correlated',
             'calls_after_close', 'invalid_token', 'calls_after_revoke')


def _baseline(name: str) -> dict[str, object]:
    rig = _SyntheticRig()
    try:
        expected = 'new'
        if name in ('capture', 'duplicate_capture', 'close_read'):
            rig.capture()
            expected = 'read_observed'
        elif name in ('pair', 'idle', 'repeated_idle', 'close_paired',
                      'close_correlated'):
            rig.prepare_phase('paired')
            expected = 'paired'
        if name in ('idle', 'repeated_idle', 'close_correlated'):
            for _ in range(126 if name == 'repeated_idle' else 1):
                rig.observe()
            expected = 'correlated'
        if name == 'duplicate_capture':
            rig.capture(allowed=False)
        if name == 'pair_before_capture':
            rig.pair(allowed=False)
        if name == 'idle_before_pair':
            rig.observe(allowed=False)
        if name.startswith('close_') or name == 'calls_after_close':
            rig.pilot.close()
            expected = 'closed'
            if name == 'calls_after_close':
                rig.capture(allowed=False)
                rig.pair(allowed=False, wrong_token=True)
                rig.observe(allowed=False)
        if name in ('invalid_token', 'calls_after_revoke'):
            rig.capture()
            rig.pair(allowed=False, wrong_token=True)
            expected = 'revoked'
            if name == 'calls_after_revoke':
                rig.terminal_checks()
        if rig.pilot.state != expected:
            raise ExecutionEvidenceError('baseline_state_mismatch')
        return {'baseline': name, 'terminal_state': rig.pilot.state,
                'checked_decisions': rig.decision_count}
    except ExecutionEvidenceError:
        raise
    except Exception:
        raise ExecutionEvidenceError('synthetic_baseline_failed') from None
    finally:
        rig.close()


def build_execution_evidence() -> dict[str, object]:
    """Fail on the first mismatch; never turn an exception into a pass."""
    traces = [run_execution_case(case) for case in execution_cases()]
    traces.extend(_baseline(name) for name in BASELINES)
    # Random session identifiers and exception messages are never serialized.
    report: dict[str, object] = {
        'schema': 'robloxai-step18.5-i-executed-memory-evidence-v1',
        'evidence_kind': 'executed_real_classes_with_synthetic_peers',
        'scenario_count': len(traces), 'fault_scenario_count': 61,
        'baseline_scenario_count': len(BASELINES),
        'checked_decisions': sum(row['checked_decisions'] for row in traces),
        'terminal_states': dict(sorted(Counter(
            row['terminal_state'] for row in traces).items())),
        'executed_fault_matrix': [
            {'phase': case.phase, 'fault': case.fault, 'timing': case.timing}
            for case in execution_cases()],
        'symbolic_pairs_without_identical_runtime_interpretation': (
            [['unpaired', fault] for fault in FAULTS]
            + [['read_observed', fault] for fault in FAULTS if fault not in READ_FAULTS]),
        'all_fixed_execution_cases_passed': True,
        'trace_sha256': sha256(canonical(traces).encode('ascii')).hexdigest(),
        'studio_connected': False, 'listener_started': False,
        'real_process_interruption_tested': False,
        'atomic_crash_fence_proven': False,
    }
    report.update({flag: False for flag in FLAGS})
    report['report_content_sha256'] = sha256(canonical(report).encode('ascii')).hexdigest()
    return report
