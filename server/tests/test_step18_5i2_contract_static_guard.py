# ============================================================================
# ROBLOXAI | STEP 18.5I2 READ-ONLY TRANSPORT / LUA STATIC CONTRACT CHECKS
# File: server/tests/test_step18_5i2_contract_static_guard.py
# Version: 0.1.0
# Purpose: Detect drift in known Step 18.5H2.2 and legacy scoped transport.
# Security: Inspect code ONLY; no Studio pairing, network or journal mutation.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
PINNED_H22 = "40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6"


def _read(path: str) -> str:
    file = ROOT / path
    if not file.is_file():
        pytest.skip('Full repository source absent in isolated offline package: ' + path)
    return file.read_text(encoding='utf-8')


def test_exact_h22_candidate_remains_untouched():
    path = ROOT / 'studio_plugin' / 'RobloxAI_Scoped_CAS_Lab_H22.lua'
    if not path.is_file():
        pytest.skip('Generated H2.2 plugin absent in isolated package')
    raw = path.read_bytes().replace(b'\r\n', b'\n')
    assert sha256(raw).hexdigest() == PINNED_H22
    source = raw.decode('utf-8')
    assert 'local APPROVAL_LEASE_SECONDS = 2.0' in source
    assert 'local LOCAL_TIMEOUT = 150' in source
    assert 'watchdogTiming("pending_probe_failed")' in source
    assert 'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)' in source
    assert 'os.clock() >= boundDeadline' in source
    assert 'connectedSession ~= boundSession' in source


def test_legacy_scoped_transport_not_inadvertently_upgraded():
    text = _read('server/app/tools/scoped_cas_transport.py')
    for marker in (
        'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"',
        'PORT = 8767',
        'ALLOWED_TARGETS = (',
        'def queue_reviewed_from_local_cli(',
        'def poll(self, session: str, seq: Any)',
        'def report(self, session: str, seq: Any',
        'self._authenticate(session, seq)',
    ):
        assert marker in text
    assert 'def write(' not in text
    assert 'def apply(' not in text


def test_bridge_and_scoped_transport_still_separate():
    scoped = _read('server/app/tools/scoped_cas_transport.py')
    bridge = _read('server/app/tools/studio_bridge.py')
    assert 'PORT = 8767' in scoped
    assert 'session_idle_seconds' in bridge
    assert 'def _current_session(' in bridge
    assert 'def enqueue_read(' in bridge
    assert 'def queue_reviewed_from_local_cli(' not in bridge


def test_continuity_guard_does_not_grant_platform_identity():
    text = _read('server/app/services/studio_session_continuity.py')
    assert "origin: str = 'plugin_reported'" in text
    assert 'independently_attested: bool = False' in text
    assert 'permits_studio_mutation: bool = False' in text
    assert 'no_independent_studio_platform_attestation' in text
