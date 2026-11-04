# ============================================================================
# ROBLOXAI | STEP 18.5I EXECUTED EVIDENCE REGRESSION
# File: server/tests/test_scoped_v2_execution_evidence.py
# Version: 0.1.0
# Purpose: Check actual quarantine, isolation, deterministic output and redaction.
# ============================================================================
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import socket
import subprocess
import pytest
from offline_checks import scoped_v2_execution as evidence


@pytest.mark.parametrize('case', evidence.execution_cases(),
                         ids=lambda c: f'{c.phase}-{c.timing}-{c.fault}')
def test_each_real_class_fault_quarantines_and_denies_reentry(case):
    result = evidence.run_execution_case(case)
    assert result['terminal_state'] == 'revoked'
    assert result['checked_decisions'] >= 7
    assert set(result) == {'phase', 'fault', 'timing', 'terminal_state', 'checked_decisions'}


def test_matrix_covers_probe_and_pair_races():
    cases = evidence.execution_cases()
    assert len(cases) == len(set(cases)) == 61
    for timing, count in [('before_probe', 36), ('during_probe', 15),
                          ('before_pair', 5), ('during_pair', 5)]:
        assert sum(c.timing == timing for c in cases) == count


def test_report_reproducible_despite_random_sessions():
    first = evidence.build_execution_evidence()
    assert first == evidence.build_execution_evidence()
    assert first['scenario_count'] == 76 and first['checked_decisions'] == 685
    assert first['terminal_states'] == {'closed': 5, 'correlated': 2, 'new': 3,
                                        'paired': 1, 'read_observed': 2, 'revoked': 63}
    digest = first.pop('report_content_sha256')
    assert sha256(evidence.canonical(first).encode('ascii')).hexdigest() == digest


def test_symbolic_unpaired_cases_are_not_mislabeled_as_executed():
    report = evidence.build_execution_evidence()
    excluded = report['symbolic_pairs_without_identical_runtime_interpretation']
    assert len(excluded) == 19
    assert sum(phase == 'unpaired' for phase, _ in excluded) == 12
    assert all(row['phase'] != 'unpaired' for row in report['executed_fault_matrix'])


def test_harness_never_opens_network_process_files_or_read_requests(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail('offline harness attempted external effect')
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)
    monkeypatch.setattr(subprocess, 'Popen', denied)
    monkeypatch.setattr(Path, 'open', denied)
    monkeypatch.setattr(evidence.StudioBridge, 'enqueue_read', denied)
    assert evidence.build_execution_evidence()['all_fixed_execution_cases_passed']


def test_broken_quarantine_never_produces_green_evidence(monkeypatch):
    monkeypatch.setattr(evidence.ScopedV2HostRoleCorrelation, '_revoke', lambda self: None)
    with pytest.raises(evidence.ExecutionEvidenceError):
        evidence.build_execution_evidence()


def test_false_authority_is_rejected(monkeypatch):
    original = evidence.ScopedV2HostRoleCorrelation.capture_readonly
    def escalated(self):
        return replace(original(self), can_deliver_commands=True)
    monkeypatch.setattr(evidence.ScopedV2HostRoleCorrelation, 'capture_readonly', escalated)
    with pytest.raises(evidence.ExecutionEvidenceError, match='authority_invariant_failed'):
        evidence.build_execution_evidence()


def test_exception_redacted_and_objects_closed(monkeypatch):
    created = []
    init = evidence._SyntheticRig.__init__
    def remember(self, **kwargs):
        init(self, **kwargs)
        created.append(self)
    def fail(*args, **kwargs):
        raise RuntimeError('DO-NOT-EXPOSE-synthetic-secret')
    monkeypatch.setattr(evidence._SyntheticRig, '__init__', remember)
    monkeypatch.setattr(evidence._SyntheticRig, 'inject', fail)
    with pytest.raises(evidence.ExecutionEvidenceError) as caught:
        evidence.run_execution_case(evidence.execution_cases()[0])
    assert str(caught.value) == 'synthetic_execution_failed'
    assert caught.value.__suppress_context__
    assert all(rig.pilot.state == 'closed' and rig.shadow.status().closed for rig in created)
    assert all(not rig.bridge.connected for rig in created)


@pytest.mark.parametrize('case', [None, {}, ('paired', 'read_expire', 'before_probe'),
    evidence.ExecutionCase('unpaired', 'read_expire', 'before_probe'),
    evidence.ExecutionCase('paired', 'custom-input', 'before_probe')])
def test_arbitrary_execution_requests_rejected(case):
    with pytest.raises(evidence.ExecutionEvidenceError, match='fixed_execution_case_required'):
        evidence.run_execution_case(case)


def test_aggregate_contains_no_secrets_sources_or_machine_paths():
    report = evidence.build_execution_evidence()
    serialized = evidence.canonical(report)
    for item in ('synthetic-private-exception', 'session_id', 'session_tag',
                 'pairing_token', '/workspace/', 'ServerStorage/', 'C:\\Users\\'):
        assert item not in serialized
    assert all(report[field] is False for field in evidence.FLAGS)
    assert report['real_process_interruption_tested'] is False
    assert report['atomic_crash_fence_proven'] is False
