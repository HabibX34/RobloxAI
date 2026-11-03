# ============================================================================
# ROBLOXAI | STEP 18.5I3D READ-ONLY BRIDGE SNAPSHOT STATIC SAFETY CHECKS
# File: server/tests/test_step18_5i3d_static_guard.py
# Version: 0.1.0
# Purpose: Ensure no inherited Studio writer/HTTP/dispatched shadow paths.
# Security: Read-only source checks; never opens Studio or modifies journals.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[2]


def read(path, *, required=True):
    p=ROOT/path
    if not p.is_file():
        if required:pytest.fail('Required I3D source absent: '+path)
        pytest.skip('Full GitHub checkout absent: '+path)
    return p.read_text(encoding='utf-8')


def test_new_adapter_has_no_write_queue_or_network_surface():
    text=read('server/app/services/readonly_bridge_snapshot.py')
    for forbidden in ('ThreadingHTTPServer', 'HTTPServer(', 'RequestAsync(',
                      'ScriptEditorService', 'UpdateSourceAsync',
                      'LocalStudioBridgeServer(', 'LocalV2ShadowTransport(',
                      'subprocess', 'socket', 'urllib.request',
                      'open(', 'eval(', 'exec(',
                      'def queue(', 'def write(', 'def apply(',
                      'def rollback(', 'def retry(', 'def reconcile(',
                      'def deliver(', 'def report_success(', 'def enqueue_read('):
        assert forbidden not in text, forbidden
    assert 'class ReadonlyBridgeSnapshotAdapter:' in text
    assert 'type(bridge) is not StudioBridge' in text
    assert 'with self._bridge._lock:' in text
    assert 'if not bridge.connected:' in text
    assert 'session_id = bridge._session_id' in text
    assert 'hmac.new(self._local_key' in text
    assert 'bridge._last_seen' in text
    for flag in ('independently_attested: bool = False',
                 'permits_studio_mutation: bool = False',
                 'can_deliver_commands: bool = False',
                 'production_writes_enabled: bool = False',
                 'journal_modified: bool = False',
                 'source_modified: bool = False'):
        assert flag in text


def test_existing_readonly_bridge_separate_and_private_contract_stable():
    text=read('server/app/tools/studio_bridge.py',required=False)
    for anchor in ('class StudioBridge:',
                   'self._session_id: str | None = None',
                   'self._last_seen = 0.0',
                   'self._clock = clock or time.monotonic',
                   'self._lock = threading.RLock()',
                   'def _expire_idle_session(self) -> None:',
                   'def _drop_session(self) -> None:',
                   'def connected(self) -> bool:',
                   'self._expire_idle_session()',
                   'def connect(self, hello_wire: bytes, *, nonce: str, token: str) -> dict:',
                   'def disconnect(self, envelope: dict) -> dict:'):
        assert anchor in text, anchor


def test_shadow_stays_command_free_and_default_disabled():
    text=read('server/app/tools/scoped_v2_shadow_transport.py',required=False)
    assert 'shadow_enabled: bool = False' in text
    assert 'DEFAULT_PORT = 8768' in text
    assert 'self.path not in ("/pair", "/poll", "/disconnect")' in text
    assert 'commands_enabled": False' in text


def test_existing_disabled_plugin_never_has_update_source():
    lua=read('studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua',required=False)
    assert 'local ENABLE_SHADOW_TRANSPORT = false' in lua
    assert 'UpdateSourceAsync' not in lua
    assert 'ScriptEditorService' not in lua


def test_legacy_v1_remains_isolated():
    src=read('server/app/tools/scoped_cas_transport.py',required=False)
    assert 'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"' in src
    assert 'PORT = 8767' in src
    assert 'v2-shadow' not in src


def test_no_adapter_import_in_legacy_write_or_dispatchers():
    for path in ('server/app/services/trusted_scoped_dispatch_adapter.py',
                 'server/app/services/scoped_cas_lab_session.py'):
        src=read(path,required=False)
        assert 'readonly_bridge_snapshot' not in src
        assert 'ReadonlyBridgeSnapshotAdapter' not in src
