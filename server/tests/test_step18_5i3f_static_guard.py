# ============================================================================
# ROBLOXAI | STEP 18.5I3F SOURCE-INTEGRITY / NO-WRITE REGRESSION GUARDS
# File: server/tests/test_step18_5i3f_static_guard.py
# Version: 0.1.0
# Purpose: Check fault-only additions and reviewed I3D/I3E/H2.2 boundaries.
# Security: Read source text only. No Studio, HTTP, writer or journals.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PINNED = {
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


def source(path: str, *, required: bool = True) -> str:
    file = ROOT / path
    if not file.is_file():
        if required:
            pytest.fail('Required Step 18.5I3F source absent: ' + path)
        pytest.skip('Full-repository dependency absent in isolated testing: ' + path)
    return file.read_text(encoding='utf-8')


@pytest.mark.parametrize('path,digest', sorted(PINNED.items()))
def test_reviewed_ancestors_unchanged(path: str, digest: str):
    file = ROOT / path
    if not file.is_file():
        pytest.skip('Full-repository reviewed ancestor absent: ' + path)
    canonical_bytes = file.read_bytes().replace(b'\r\n', b'\n')
    assert sha256(canonical_bytes).hexdigest() == digest, (
        'Reviewed file drift; stop and inspect before I3F: ' + path)


@pytest.mark.parametrize('path', [
    'server/app/services/scoped_v2_lifecycle_fault_model.py',
    'server/tests/test_scoped_v2_lifecycle_fault_model.py',
    'server/tests/test_scoped_v2_lifecycle_fault_injection.py',
])
def test_all_i3f_sources_have_decorative_header_and_no_operational_entrypoint(path):
    code = source(path)
    assert code.startswith('# ============================================================================')
    assert '# ROBLOXAI | STEP 18.5I3F ' in code
    assert 'if __name__ == "__main__"' not in code
    for forbidden in (
        'ScriptEditorService', 'UpdateSourceAsync', 'ThreadingHTTPServer',
        'LocalV2ShadowTransport(', 'LocalStudioBridgeServer(',
        'subprocess.run(', 'subprocess.Popen(', 'os.kill(', 'os.system(',
        'requests.post(', 'urllib.request', 'def queue(', 'def write(',
        'def apply(', 'def retry(', 'def rollback(', 'def reconcile(',
        'def deliver(', 'def report_success(',
    ):
        assert forbidden not in code, (path, forbidden)


def test_oracle_return_type_has_explicit_inert_authority_flags():
    code = source('server/app/services/scoped_v2_lifecycle_fault_model.py')
    for marker in (
        'class FaultAction(str, Enum):', 'class FaultExpectation:',
        'class OfflineLifecycleFaultOracle:', '_MAX_EVENTS = 128',
        'independently_attested: bool = False',
        'can_deliver_commands: bool = False',
        'permits_studio_mutation: bool = False',
        'production_writes_enabled: bool = False',
        'source_modified: bool = False',
        'journal_modified: bool = False',
    ):
        assert marker in code


def test_i3e_pilot_has_no_live_delivery_surface():
    src = source('server/app/services/scoped_v2_host_role_correlation.py', required=False)
    assert 'def observe(self) -> HostRoleCorrelationDecision:' in src
    assert 'self._readonly.check_current(self._read_snapshot)' in src
    assert 'response: Any = self._shadow.poll(' in src
    assert 'self._shadow.close()' in src
    assert 'def queue(' not in src and 'def write(' not in src
    assert 'permits_studio_mutation: bool = False' in src


def test_shadow_still_default_disabled_and_idle_only():
    src = source('server/app/tools/scoped_v2_shadow_transport.py', required=False)
    assert 'shadow_enabled: bool = False' in src
    assert 'DEFAULT_PORT = 8768' in src
    assert 'self.path not in ("/pair", "/poll", "/disconnect")' in src
    assert '"commands_enabled": False' in src


def test_studio_candidate_disabled_and_without_mutation_callback():
    lua = source('studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua', required=False)
    assert 'local ENABLE_SHADOW_TRANSPORT = false' in lua
    assert 'UpdateSourceAsync' not in lua
    assert 'ScriptEditorService' not in lua


def test_legacy_scoped_v1_preserved():
    code = source('server/app/tools/scoped_cas_transport.py', required=False)
    assert 'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"' in code
    assert 'PORT = 8767' in code
    assert 'v2-shadow' not in code


def test_i3f_has_no_import_from_legacy_write_dispatch_or_journal():
    code = source('server/app/services/scoped_v2_lifecycle_fault_model.py')
    for word in ('studio_bridge', 'studio_sandbox_cas_transport',
                 'trusted_scoped_dispatch_adapter', 'scoped_cas_lab_session',
                 'write_target_lock', 'scoped_cas_transport', 'sqlite3',
                 'multiprocessing', 'signal'):
        assert word not in code
