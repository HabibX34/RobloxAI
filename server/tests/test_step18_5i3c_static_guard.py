# ============================================================================
# ROBLOXAI | STEP 18.5I3C STATIC NO-DRIFT AND NO-WRITE CONTRACT CHECKS
# File: server/tests/test_step18_5i3c_static_guard.py
# Version: 0.1.0
# Purpose: Reject edits to reviewed I3A/I3B contracts and unauthorized APIs.
# Security: Pure source reads; no network, Studio, file writes or journal edits.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PINNED = {
    'server/app/tools/scoped_v2_shadow_transport.py':
        '909ddd01e58dc78222407c655e4d04f1f7fb901ea938cc709ad257a3a231c32e',
    'server/app/services/scoped_v2_wire_contract.py':
        '963f3639cb90419a11b418e416537c9961ab6fe4c12ad3b07bc121c9d46c1eca',
    'studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua':
        '7b043b54ba8ad2363602b535f20116893482e0061754fbd9e063844bc3896208',
}
H22_SHA256 = '40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6'


def _text(path: str) -> str:
    f = ROOT / path
    if not f.is_file():
        pytest.fail('Required I3C dependency missing: ' + path)
    return f.read_text(encoding='utf-8')


@pytest.mark.parametrize('path,digest', sorted(PINNED.items()))
def test_i3a_i3b_reviewed_sources_not_modified(path, digest):
    f = ROOT / path
    if not f.is_file():
        pytest.fail('Reviewed I3A/I3B dependency not present: ' + path)
    data = f.read_bytes().replace(b'\r\n', b'\n')
    assert sha256(data).hexdigest() == digest, 'Dependency changed; stop and review before I3C'


def test_new_i3c_module_cannot_start_network_listener_or_mutate_source():
    src = _text('server/app/services/scoped_v2_shadow_binding.py')
    for forbidden in (
        'ThreadingHTTPServer', 'HTTPServer(', 'RequestAsync', 'UpdateSourceAsync',
        'LocalV2ShadowTransport(', 'StudioInspector(', 'StudioBridge(',
        'subprocess', 'webbrowser', 'open(', 'eval(', 'exec(',
        'def queue(', 'def write(', 'def retry(', 'def rollback(',
        'def reconcile(', 'def deliver(', 'def report_success(',
    ):
        assert forbidden not in src, forbidden
    assert 'class ScopedV2ShadowBindingPilot:' in src
    assert 'OfflineV2ReviewHarness(' in src
    assert 'self._coordinator.poll(' in src
    assert 'commands_enabled' in src


def test_pilot_has_no_runtime_entry_point_or_model_write_grant():
    src = _text('server/app/services/scoped_v2_shadow_binding.py')
    assert 'if __name__ == "__main__"' not in src
    for flag in ('independently_attested: bool = False',
                 'permits_studio_mutation: bool = False',
                 'production_writes_enabled: bool = False',
                 'journal_modified: bool = False',
                 'source_modified: bool = False',
                 'command_delivered: bool = False'):
        assert flag in src


def test_existing_shadow_studio_plugin_still_disabled_and_command_free():
    src = _text('studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua')
    assert 'local ENABLE_SHADOW_TRANSPORT = false' in src
    assert 'ScriptEditorService' not in src
    assert 'UpdateSourceAsync' not in src
    assert '"/queue"' not in src
    assert '"/result"' not in src


def test_existing_v2_shadow_cli_defaults_to_no_listener():
    src = _text('server/try_scoped_v2_shadow.py')
    assert 'if not args.serve_shadow:' in src
    assert 'if not args.acknowledge_connection_only:' in src
    assert 'ROBLOXAI I3B: DISABLED.' in src


def test_existing_h22_sha_if_full_repo_present():
    src = ROOT / 'studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua'
    if not src.is_file():
        pytest.skip('H2.2 generated Lua absent in isolated artifact')
    assert sha256(src.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == H22_SHA256


def test_legacy_v1_transport_unchanged_if_full_repo_present():
    src = ROOT / 'server/app/tools/scoped_cas_transport.py'
    if not src.is_file():
        pytest.skip('Legacy v1 transport absent in isolated artifact')
    text = src.read_text(encoding='utf-8')
    assert 'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"' in text
    assert 'PORT = 8767' in text
    assert 'def queue_reviewed_from_local_cli(' in text
    assert 'v2-shadow' not in text
