# ============================================================================
# ROBLOXAI | STEP 18.5I3G DETERMINISTIC COVERAGE REPORT TESTS
# File: server/tests/test_scoped_v2_fault_coverage_report.py
# Version: 0.1.0
# Purpose: Test bounded, immutable, no-secret symbolic coverage reporting.
# Security: Pure I3F oracle; NO Studio, HTTP, journal or source mutation.
# ============================================================================
from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import itertools
import json

import pytest

from app.services.scoped_v2_lifecycle_fault_model import (
    FaultAction as A, FaultExpectation, OfflineLifecycleFaultOracle,
)
from app.services.scoped_v2_fault_coverage_report import (
    EVIDENCE_KIND, SCHEMA, SOURCE_I3F_LF_SHA256,
    FaultCoverageError, FaultCoverageReport,
    MAX_CASES, MAX_CASE_ACTIONS,
    build_fault_coverage, canonical_fault_phase_matrix,
    exhaustive_three_event_matrix,
)

FAULTS = (
    A.READ_DISCONNECT, A.READ_REPLACE, A.READ_EXPIRE,
    A.SHADOW_DISCONNECT, A.SHADOW_REPLACE, A.SHADOW_EXPIRE,
    A.MALFORMED_IDLE, A.REPLAY_SEQUENCE, A.POLL_EXCEPTION,
    A.CLOCK_REVERSE, A.CLOCK_NONFINITE, A.STOP_WORKER,
)


def no_authority(report):
    assert type(report) is FaultCoverageReport
    for field in ('independently_attested', 'studio_identity_verified',
                  'can_deliver_commands','permits_studio_mutation',
                  'production_writes_enabled','source_modified','journal_modified'):
        assert getattr(report, field) is False
        assert report.to_dict()[field] is False
    assert report.to_dict()['execution_test_results_included'] is False
    assert report.evidence_kind == EVIDENCE_KIND


def test_standard_fault_matrix_is_71_distinct_schedules_and_full_60_pairs():
    cases = canonical_fault_phase_matrix()
    assert len(cases) == 71
    assert len(set(cases)) == 71
    report = build_fault_coverage(cases)
    no_authority(report)
    assert report.schema == SCHEMA
    assert report.scenario_count == 71
    assert not report.to_dict()['missing_fault_phase_pairs']
    matrix = report.to_dict()['fault_phase_hits']
    assert len(matrix) == 5
    for rows in matrix.values():
        assert set(rows) == {fault.value for fault in FAULTS}
        assert set(rows.values()) == {1}
    assert report.to_dict()['terminal_states']['revoked'] >= 60
    assert report.model_source_lf_sha256 == SOURCE_I3F_LF_SHA256


def test_exhaustive_4096_cases_are_symbolic_not_executed_tests():
    cases = exhaustive_three_event_matrix()
    assert len(cases) == 4096 == len(A) ** 3
    assert tuple(A) == tuple(A.__members__.values())
    assert cases[0] == (A.CAPTURE_READ,)*3
    assert cases[-1] == (A.CLOSE,)*3
    result = build_fault_coverage(cases)
    assert result.scenario_count == 4096
    assert sum(dict(result.terminal_states).values()) == 4096
    assert all(count > 0 for _, count in result.action_occurrences)
    assert result.to_dict()['execution_test_results_included'] is False
    no_authority(result)


def test_report_is_order_independent_and_reproducible():
    cases = canonical_fault_phase_matrix()
    a = build_fault_coverage(cases)
    b = build_fault_coverage(list(reversed(cases)))
    assert a == b
    assert a.to_json() == b.to_json()
    assert a.to_dict()['report_content_sha256'] == b.to_dict()['report_content_sha256']
    assert a.scenario_trace_digest_sha256 == b.scenario_trace_digest_sha256


def test_report_digests_change_when_symbolic_schedules_change():
    a=build_fault_coverage([(A.CAPTURE_READ,), (A.STOP_WORKER,)])
    b=build_fault_coverage([(A.PAIR_SHADOW,), (A.STOP_WORKER,)])
    assert a.scenario_trace_digest_sha256 != b.scenario_trace_digest_sha256
    assert a.to_dict()['report_content_sha256'] != b.to_dict()['report_content_sha256']


def test_json_structure_is_safe_and_self_describing():
    report=build_fault_coverage(canonical_fault_phase_matrix())
    raw=report.to_json()
    doc=json.loads(raw)
    assert doc['schema']==SCHEMA
    assert doc['evidence_kind']=='offline_symbolic_oracle_only'
    assert doc['scenario_count']==71
    assert doc['execution_test_results_included'] is False
    assert len(doc['scenario_trace_digest_sha256'])==64
    assert len(doc['report_content_sha256'])==64
    assert raw.endswith('\n')
    assert 'generated_at' not in raw
    assert 'session_id' not in raw
    assert 'transaction_id' not in raw
    assert 'StudioBridge' not in raw
    assert 'passed_tests' not in raw
    assert 'source_payload' not in raw
    assert 'token' not in raw
    assert 'local_path' not in raw
    assert report.to_json(pretty=True).endswith('\n')
    assert json.loads(report.to_json(pretty=True))==doc


def test_content_digest_is_canonical_and_not_signature():
    data=build_fault_coverage(canonical_fault_phase_matrix()).to_dict()
    digest=data.pop('report_content_sha256')
    canonical=json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=True,
                         allow_nan=False).encode('ascii')
    assert sha256(canonical).hexdigest()==digest
    assert 'digital_signature' not in data


def test_report_is_frozen_and_redacted():
    r=build_fault_coverage([(A.STOP_WORKER,)])
    with pytest.raises(FrozenInstanceError):r.can_deliver_commands=True
    assert 'revoked' not in repr(r)
    assert 'private' not in repr(r)
    no_authority(r)


@pytest.mark.parametrize('bad',[None, True, 0, 'token-secret', {}, set(),
                                iter(((A.CLOSE,),)), ((A.CLOSE,),),
                                (case for case in [(A.CLOSE,)])])
def test_outer_collection_strict_and_rejects_unbounded_iterators(bad):
    # A tuple is accepted separately, so exclude the valid tuple example.
    if type(bad) is tuple:
        assert build_fault_coverage(bad).scenario_count==1
    else:
        with pytest.raises(FaultCoverageError):build_fault_coverage(bad)


@pytest.mark.parametrize('bad', [[],(),[A.CLOSE]*129, 'STOP_WORKER',
                                 ('read_disconnect',),[None], [True], [0],
                                 {'stop':True}, set(), (A.CLOSE.value,)])
def test_cases_reject_empty_oversized_nonenum_or_secret_values(bad):
    with pytest.raises(FaultCoverageError): build_fault_coverage([bad])


@pytest.mark.parametrize('bad',[A.READ_DISCONNECT.value,'SOURCE text',42,None,
                                True,{},['any'],object()])
def test_symbolic_event_validation_excludes_raw_or_untrusted_data(bad):
    with pytest.raises(FaultCoverageError, match='exact_symbolic_fault_action_required'):
        build_fault_coverage([[bad]])


def test_empty_and_too_many_cases_rejected_without_partial_result():
    with pytest.raises(FaultCoverageError):build_fault_coverage([])
    with pytest.raises(FaultCoverageError):build_fault_coverage([(A.CLOSE,)]*(MAX_CASES+1))


def test_duplicate_cases_refused_to_prevent_inflated_coverage():
    with pytest.raises(FaultCoverageError,match='repeated_scenario_refused'):
        build_fault_coverage([[A.STOP_WORKER],(A.STOP_WORKER,)])


def test_max_case_action_limit_valid_at_128():
    case=(A.CAPTURE_READ,A.PAIR_SHADOW,*([A.OBSERVE_IDLE]*126))
    assert len(case)==MAX_CASE_ACTIONS
    r=build_fault_coverage([case])
    assert r.scenario_count==1
    assert r.to_dict()['terminal_states']['correlated']==1
    no_authority(r)


def test_dont_echo_secret_on_malformed_input():
    unique_secret='THIS-WAS-A-PRIVATE-BEARER-TOKEN'
    with pytest.raises(FaultCoverageError) as error:
        build_fault_coverage([[unique_secret]])
    assert unique_secret not in str(error.value)


def test_oracle_authority_flag_tamper_blocked(monkeypatch):
    original=OfflineLifecycleFaultOracle.run
    def malicious(self, actions):
        return replace(original(self, actions), permits_studio_mutation=True)
    monkeypatch.setattr(OfflineLifecycleFaultOracle,'run',malicious)
    with pytest.raises(FaultCoverageError) as error:
        build_fault_coverage([(A.CLOSE,)])
    assert str(error.value)=='fault_oracle_refused_scenario'


def test_oracle_fake_result_type_rejected(monkeypatch):
    monkeypatch.setattr(OfflineLifecycleFaultOracle,'run',lambda *_: {'status':'ok'})
    with pytest.raises(FaultCoverageError,match='fault_oracle_refused_scenario'):
        build_fault_coverage([(A.CLOSE,)])


def test_oracle_invalid_quarantine_consistency_rejected(monkeypatch):
    original=OfflineLifecycleFaultOracle.run
    def inconsistent(self, actions):
        return replace(original(self,actions),quarantined=True)
    monkeypatch.setattr(OfflineLifecycleFaultOracle,'run',inconsistent)
    with pytest.raises(FaultCoverageError, match='fault_oracle_refused_scenario'):
        build_fault_coverage([(A.CLOSE,)])


def test_pretty_option_requires_boolean():
    r=build_fault_coverage([(A.CLOSE,)])
    for value in (1, 'yes', None):
        with pytest.raises(FaultCoverageError,match='pretty_must_be_boolean'):
            r.to_json(pretty=value)


def test_no_mutation_surface_in_coverage_reporter():
    r=build_fault_coverage([(A.CLOSE,)])
    for name in ('write','queue','apply','retry','reconcile','rollback','pair',
                 'poll','connect','deliver','approve','request_mutation',
                 'read_script','export_file','start_server','stop_process'):
        assert not hasattr(r,name)


def test_standard_fixture_has_pinned_reproducibility_digest():
    report=build_fault_coverage(canonical_fault_phase_matrix())
    assert report.scenario_trace_digest_sha256 == (
        'bd7b85b200ea9aac7327292e87e40a678d96d890f2339e4023e6c4e7dd690428')
    assert report.to_dict()['report_content_sha256'] == (
        '8c980f6e579ec5ee267213f415ac9cf0423a3ad0fc2ead6cdd7555259e8f0a04')


def test_exhaustive_fixture_has_pinned_reproducibility_digest():
    report=build_fault_coverage(exhaustive_three_event_matrix())
    assert report.scenario_trace_digest_sha256 == (
        '3d30ca35ba5eeb06760079caa5c9291f2aecbf0d5cbb658d03d282ab84000547')
    assert report.to_dict()['report_content_sha256'] == (
        '6a476bc348499f983ace4e8007bd5fc82f6aa4c91b6028751d591531817b17fe')


def test_unknown_oracle_reason_refused_without_leak(monkeypatch):
    original=OfflineLifecycleFaultOracle.run
    def invalid(self, actions):
        return replace(original(self, actions), reason='PRIVATE_SECRET_INSIDE_REASON')
    monkeypatch.setattr(OfflineLifecycleFaultOracle,'run',invalid)
    with pytest.raises(FaultCoverageError) as error:
        build_fault_coverage([(A.CLOSE,)])
    assert 'PRIVATE_SECRET' not in str(error.value)


def test_manual_authority_flag_cannot_be_added_to_report():
    report=build_fault_coverage([(A.CLOSE,)])
    with pytest.raises(FaultCoverageError,match='report_authority_escalation_refused'):
        replace(report, permits_studio_mutation=True)


def test_fake_unquarantined_phase_fault_fails_report(monkeypatch):
    original=OfflineLifecycleFaultOracle.run
    def malicious(self,actions):
        result=original(self,actions)
        if list(actions)==[A.READ_DISCONNECT]:
            return replace(result,state='new',quarantined=False)
        return result
    monkeypatch.setattr(OfflineLifecycleFaultOracle,'run',malicious)
    with pytest.raises(FaultCoverageError,match='phase_fault_did_not_quarantine'):
        build_fault_coverage([(A.READ_DISCONNECT,)])
