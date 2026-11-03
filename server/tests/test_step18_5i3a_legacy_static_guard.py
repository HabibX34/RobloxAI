# ============================================================================
# ROBLOXAI | STEP 18.5I3A LEGACY SOURCE NO-DRIFT STATIC GUARDS
# File: server/tests/test_step18_5i3a_legacy_static_guard.py
# Version: 0.1.0
# Purpose: Read legacy transport/plugin and I2 contracts without modification.
# Security: These tests MUST NOT pair Studio, start servers or queue mutations.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
PINNED_H22 = '40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6'


def source(path):
    f=ROOT/path
    if not f.is_file():
        pytest.skip('Full GitHub checkout absent: '+path)
    return f.read_text(encoding='utf-8')


def test_prior_h22_bytes_still_reviewed():
    p=ROOT/'studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua'
    if not p.is_file():pytest.skip('Full H2.2 Lua is not present in this isolated package')
    raw=p.read_bytes().replace(b'\r\n',b'\n')
    assert sha256(raw).hexdigest()==PINNED_H22
    lua=raw.decode('utf-8')
    for anchor in ('local LOCAL_TIMEOUT = 150',
                   'local APPROVAL_LEASE_SECONDS = 2.0',
                   'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)',
                   'connectedSession ~= boundSession',
                   'pendingDeadline = pendingAt + LOCAL_TIMEOUT',
                   'watchdogTiming("pending_probe_failed")'):
        assert anchor in lua


def test_legacy_scoped_transport_v1_only():
    src=source('server/app/tools/scoped_cas_transport.py')
    for x in ('SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"',
              'PORT = 8767','def queue_reviewed_from_local_cli(',
              'def poll(self, session: str, seq: Any)',
              'def report(self, session: str, seq: Any'):
        assert x in src
    assert 'v2-design-only' not in src


def test_readonly_bridge_separate_and_no_write_api():
    bridge=source('server/app/tools/studio_bridge.py')
    assert 'def enqueue_read(' in bridge
    assert 'def _current_session(' in bridge
    assert 'def queue_reviewed_from_local_cli(' not in bridge


def test_i2_contract_remains_separate():
    src=source('server/app/services/scoped_epoch_envelope_model.py')
    assert 'class ScopedEpochEnvelopeModel:' in src
    assert 'permits_studio_mutation: bool = False' in src
    assert 'production_writes_enabled: bool = False' in src
    assert 'journal_modified: bool = False' in src
