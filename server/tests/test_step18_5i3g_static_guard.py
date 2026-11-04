# ============================================================================
# ROBLOXAI | STEP 18.5I3G STATIC OFFLINE EVIDENCE AND LEGACY SAFETY GUARDS
# File: server/tests/test_step18_5i3g_static_guard.py
# Version: 0.1.0
# Purpose: Prevent source/writer/network drift and pin reviewed I3F baseline.
# Security: Source inspection only; never launches Studio or modifies journals.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    'server/app/services/scoped_v2_lifecycle_fault_model.py':
        '36ae5194cafa1105ff51eaee696fbe1a67b44123e926bd659558a4b4b4a2df75',
    'server/app/services/readonly_bridge_snapshot.py':
        'aa48c960a220a432300ca12eaafc23bfedacd81c4714f7531f9642b0449104c7',
    'server/app/services/scoped_v2_host_role_correlation.py':
        'a6b1ce49e5fc3af55d81278dcf5a4e8669ecb2ec1ffc74fe71bc6fa28b9eacb0',
    'server/app/tools/scoped_v2_shadow_transport.py':
        '909ddd01e58dc78222407c655e4d04f1f7fb901ea938cc709ad257a3a231c32e',
    'studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua':
        '7b043b54ba8ad2363602b535f20116893482e0061754fbd9e063844bc3896208',
    'studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua':
        '40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6',
}


def source(relative_path: str, *, required: bool = True) -> str:
    path = ROOT / relative_path
    if not path.is_file():
        if required:
            pytest.fail('Required I3G source missing: ' + relative_path)
        pytest.skip('Full GitHub checkout missing: ' + relative_path)
    return path.read_text(encoding='utf-8')


@pytest.mark.parametrize('relative_path,digest', sorted(PINS.items()))
def test_reviewed_ancestors_pinned_to_lf_normalized_sha(relative_path, digest):
    path = ROOT / relative_path
    if not path.is_file():
        if relative_path.endswith('scoped_v2_lifecycle_fault_model.py'):
            pytest.fail('I3F fault oracle is a required dependency for I3G')
        pytest.skip('Full repository dependency absent in isolated package: ' + relative_path)
    assert sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == digest, (
        'Reviewed source changed; inspect and repin only after independent review: '
        + relative_path)


@pytest.mark.parametrize('file', [
    'server/app/services/scoped_v2_fault_coverage_report.py',
    'server/try_scoped_v2_fault_coverage.py',
    'server/tests/test_scoped_v2_fault_coverage_report.py',
    'server/tests/test_scoped_v2_fault_coverage_cli.py',
])
def test_new_files_have_decorative_header_and_no_Studio_transport(file):
    code = source(file)
    assert code.startswith('# ============================================================================')
    assert 'ROBLOXAI | STEP 18.5I3G' in code
    for forbidden in (
        'ScriptEditorService', 'UpdateSourceAsync',
        'LocalStudioBridgeServer(', 'LocalV2ShadowTransport(',
        'ThreadingHTTPServer(', 'socket.connect(',
        'os.kill(', 'subprocess.Popen(', 'subprocess.run(',
        'requests.post(', 'def queue(', 'def write(', 'def apply(',
        'def retry(', 'def rollback(', 'def reconcile(', 'def deliver(',
        'def report_success(', 'def stop_process(',
    ):
        assert forbidden not in code, (file, forbidden)


def test_report_core_imports_only_symbolic_i3f_not_bridge_or_writer():
    code = source('server/app/services/scoped_v2_fault_coverage_report.py')
    assert 'from app.services.scoped_v2_lifecycle_fault_model import (' in code
    assert 'OfflineLifecycleFaultOracle' in code
    assert 'source_modified: bool = False' in code
    assert 'journal_modified: bool = False' in code
    assert 'permits_studio_mutation: bool = False' in code
    for forbidden in ('studio_bridge', 'scoped_cas_transport',
                      'studio_sandbox_cas_transport', 'trusted_scoped_dispatch_adapter',
                      'scoped_cas_lab_session', 'sqlite3', 'import os',
                      'import subprocess', 'import socket', 'import requests',
                      'open(', 'eval(', 'exec('):
        assert forbidden not in code, forbidden


def test_report_is_oracle_symbolic_only_not_execution_evidence():
    code = source('server/app/services/scoped_v2_fault_coverage_report.py')
    assert "EVIDENCE_KIND: Final = 'offline_symbolic_oracle_only'" in code
    assert "'execution_test_results_included': False" in code
    assert 'MAX_CASES: Final = 4096' in code
    assert 'MAX_CASE_ACTIONS: Final = 128' in code
    assert "'report_content_sha256'" in code
    assert 'canonical_fault_phase_matrix()' in code
    assert 'exhaustive_three_event_matrix()' in code


def test_cli_has_no_external_file_input_and_only_two_suites():
    code = source('server/try_scoped_v2_fault_coverage.py')
    assert "choices=('fault-phases', 'three-event-exhaustive')" in code
    assert "default='fault-phases'" in code
    assert 'print(report.to_json(pretty=args.pretty)' in code
    for forbidden in ('--input', '--output', '--journal', '--serve-shadow',
                      'LocalV2ShadowTransport', 'import socket',
                      'FileHandler', 'open('):
        assert forbidden not in code, forbidden


def test_shadow_still_default_disabled_and_command_free():
    code = source('server/app/tools/scoped_v2_shadow_transport.py', required=False)
    assert 'shadow_enabled: bool = False' in code
    assert 'DEFAULT_PORT = 8768' in code
    assert 'self.path not in ("/pair", "/poll", "/disconnect")' in code
    assert '"commands_enabled": False' in code


def test_studio_plugin_still_hard_disabled():
    lua = source('studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua', required=False)
    assert 'local ENABLE_SHADOW_TRANSPORT = false' in lua
    assert 'ScriptEditorService' not in lua
    assert 'UpdateSourceAsync' not in lua


def test_scoped_v1_separate():
    code = source('server/app/tools/scoped_cas_transport.py', required=False)
    assert 'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"' in code
    assert 'PORT = 8767' in code
    assert 'v2-shadow' not in code
