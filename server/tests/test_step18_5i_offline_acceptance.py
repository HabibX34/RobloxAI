# ============================================================================
# ROBLOXAI | STEP 18.5I COMBINED ACCEPTANCE REGRESSION
# File: server/tests/test_step18_5i_offline_acceptance.py
# Version: 0.1.0
# Purpose: Fail closed on drift, missing files, false evidence and incomplete cases.
# ============================================================================
from hashlib import sha256
from pathlib import Path
import shutil
import pytest
from offline_checks import scoped_v2_execution as execution
from offline_checks import step18_5i_acceptance as acceptance
from offline_checks.step18_5i_manifest import SOURCE_PINS
ROOT = Path(__file__).resolve().parents[2]


def copied_checkout(tmp_path):
    for name in SOURCE_PINS:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    return tmp_path


def test_checkout_combines_distinct_evidence_without_live_completion():
    result = acceptance.build_acceptance()
    assert result['offline_checks_passed'] is True
    assert result['source_inventory_matched'] is True
    assert result['symbolic_fault_phase_report']['scenario_count'] == 71
    assert result['symbolic_fault_phase_report']['missing_fault_phase_pairs'] == []
    assert result['symbolic_three_event_report']['scenario_count'] == 4096
    assert len(result['symbolic_three_event_report']['missing_fault_phase_pairs']) == 48
    assert result['executed_memory_report']['scenario_count'] == 76
    assert result['pytest_results_included'] is False
    assert result['windows_candidate_regression'] == 'pending_user_run'
    assert result['step18_complete'] is False and result['live_v2_ready'] is False
    assert len(result['live_gaps']) == 4


def test_deterministic_digest():
    first = acceptance.build_acceptance()
    assert first == acceptance.build_acceptance()
    digest = first.pop('report_content_sha256')
    assert sha256(acceptance.canonical(first).encode('ascii')).hexdigest() == digest


def test_missing_checkout_cannot_skip_to_pass(tmp_path):
    result = acceptance.build_acceptance(root=tmp_path)
    assert result['offline_checks_passed'] is False
    assert result['candidate_status'] == 'blocked_source_integrity'
    assert 'executed_memory_report' not in result


def test_drift_blocks_execution_first(tmp_path, monkeypatch):
    checkout = copied_checkout(tmp_path)
    name = 'server/app/services/scoped_v2_host_role_correlation.py'
    with (checkout / name).open('ab') as stream:
        stream.write(b'\n# unreviewed change\n')
    def forbidden():
        pytest.fail('drift must block before execution')
    monkeypatch.setattr(execution, 'build_execution_evidence', forbidden)
    result = acceptance.build_acceptance(root=checkout)
    assert result['candidate_status'] == 'blocked_source_integrity'
    assert {'path': name, 'status': 'source_drift'} in result['source_inventory']


def test_crlf_matches_lf_inventory(tmp_path):
    checkout = copied_checkout(tmp_path)
    for name in SOURCE_PINS:
        path = checkout / name
        path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
    assert all(row['status'] == 'matched' for row in acceptance.source_integrity(checkout))


def test_directory_in_place_of_source_rejected(tmp_path):
    name = next(iter(SOURCE_PINS))
    (tmp_path / name).mkdir(parents=True)
    assert {'path': name, 'status': 'missing_or_nonregular'} in acceptance.source_integrity(tmp_path)


def test_symlinked_source_rejected(tmp_path):
    name = next(iter(SOURCE_PINS))
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.symlink_to(ROOT / name)
    except OSError:
        pytest.skip('Windows symlink privilege unavailable')
    assert {'path': name, 'status': 'symlink_refused'} in acceptance.source_integrity(tmp_path)


def test_bad_execution_blocked_without_payload(monkeypatch):
    def failed():
        raise RuntimeError('DO-NOT-EXPOSE-private-data')
    monkeypatch.setattr(execution, 'build_execution_evidence', failed)
    result = acceptance.build_acceptance()
    assert result['candidate_status'] == 'blocked_offline_execution'
    assert result['offline_checks_passed'] is False
    assert 'DO-NOT-EXPOSE' not in acceptance.canonical(result)


@pytest.mark.parametrize('bad_count', [0, 75, True])
def test_incomplete_execution_count_rejected(monkeypatch, bad_count):
    original = execution.build_execution_evidence
    def incomplete():
        report = original()
        report['scenario_count'] = bad_count
        return report
    monkeypatch.setattr(execution, 'build_execution_evidence', incomplete)
    assert acceptance.build_acceptance()['offline_checks_passed'] is False


def test_inventory_covers_every_offline_stage_and_legacy_plugin():
    required = ('scoped_session_boundary_model.py', 'scoped_epoch_envelope_model.py',
                'scoped_v2_wire_contract.py', 'scoped_v2_shadow_transport.py',
                'scoped_v2_shadow_continuity.py', 'scoped_v2_shadow_binding.py',
                'readonly_bridge_snapshot.py', 'scoped_v2_host_role_correlation.py',
                'scoped_v2_lifecycle_fault_model.py', 'scoped_v2_fault_coverage_report.py',
                'RobloxAI_Scoped_CAS_Lab_H22.lua', 'RobloxAI_Scoped_V2_Shadow_Disabled.lua')
    assert set(required) <= {Path(name).name for name in SOURCE_PINS}


def test_valid_other_checkout_cannot_claim_execution_of_its_bytes(tmp_path):
    checkout = copied_checkout(tmp_path)
    report = acceptance.build_acceptance(root=checkout)
    assert report['source_inventory_matched'] is True
    assert report['runtime_checkout_matched'] is False
    assert report['candidate_status'] == 'blocked_runtime_checkout_mismatch'
    assert report['offline_checks_passed'] is False


@pytest.mark.parametrize('flag', execution.FLAGS)
def test_escalated_nested_evidence_cannot_be_reported_as_pass(monkeypatch, flag):
    original = execution.build_execution_evidence
    def escalated():
        report = original()
        report[flag] = True
        return report
    monkeypatch.setattr(execution, 'build_execution_evidence', escalated)
    assert acceptance.build_acceptance()['candidate_status'] == 'blocked_offline_execution'
