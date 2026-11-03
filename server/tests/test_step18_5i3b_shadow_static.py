# ============================================================================
# ROBLOXAI | STEP 18.5I3B STATIC SHADOW SAFETY AND LEGACY GUARDS
# File: server/tests/test_step18_5i3b_shadow_static.py
# Version: 0.1.0
# Purpose: Reject write surfaces / version drift without Studio or networking.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
PINNED_H22 = '40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6'


def read_source(relative, *, require=True):
    f = ROOT / relative
    if not f.is_file():
        if require:
            pytest.fail('Required I3B source missing: ' + relative)
        pytest.skip('Full-repo legacy file absent in isolated package: ' + relative)
    return f.read_text(encoding='utf-8')


def test_disabled_lua_plugin_is_nonaltering_shadow_only():
    lua=read_source('studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua')
    assert 'local ENABLE_SHADOW_TRANSPORT = false' in lua
    assert 'robloxai-scoped-cas-lab-v2-shadow' in lua
    assert 'local PORT = 8768' in lua
    assert 'if not ENABLE_SHADOW_TRANSPORT then' in lua
    for forbidden in (
        'ScriptEditorService','UpdateSourceAsync','Source =','loadstring(',
        'RunService','InsertService','require(', 'GetDescendants(',
        'post("/write"', 'post("/apply"','post("/queue"',
        '"/result"','"/execute"','"/restore"',
    ):
        assert forbidden not in lua, forbidden
    assert '"/pair"' in lua and '"/poll"' in lua and '"/disconnect"' in lua
    assert 'commands_enabled ~= false' in lua


def test_no_hidden_source_write_in_python_transport():
    src=read_source('server/app/tools/scoped_v2_shadow_transport.py')
    assert 'DEFAULT_PORT = 8768' in src
    assert 'shadow_enabled: bool = False' in src
    assert 'self.path not in ("/pair", "/poll", "/disconnect")' in src
    for dangerous in ('UpdateSourceAsync','studio.replace_script_source','open(',
                      'subprocess', 'eval(', 'exec(', 'def queue(', 'def write(',
                      'def apply(', 'def rollback(', 'def retry('):
        assert dangerous not in src, dangerous


def test_cli_defaults_no_listener_or_studio():
    src=read_source('server/try_scoped_v2_shadow.py')
    assert 'if not args.serve_shadow:' in src
    assert 'if not args.acknowledge_connection_only:' in src
    assert 'if args.port != DEFAULT_PORT:' in src
    assert 'Only status | exit supported.' in src


def test_original_h22_sha256_unchanged_if_available():
    f=ROOT/'studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua'
    if not f.is_file():
        pytest.skip('Existing generated H2.2 Lua absent in isolated artifact')
    data=f.read_bytes().replace(b'\r\n', b'\n')
    assert sha256(data).hexdigest()==PINNED_H22


def test_legacy_scoped_v1_unchanged_if_available():
    src=read_source('server/app/tools/scoped_cas_transport.py',require=False)
    assert 'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"' in src
    assert 'PORT = 8767' in src
    assert 'def queue_reviewed_from_local_cli(' in src
    assert 'v2-shadow' not in src


def test_draft_v2_design_remains_separate_if_available():
    src=read_source('server/app/services/scoped_v2_wire_contract.py',require=False)
    assert 'robloxai-scoped-cas-lab-v2-design-only' in src
    assert 'class OfflineV2ReviewHarness:' in src
    assert 'v2-shadow' not in src


def test_readonly_bridge_remains_separate_if_available():
    src=read_source('server/app/tools/studio_bridge.py', require=False)
    assert 'def enqueue_read(' in src
    assert 'def _current_session(' in src
    assert 'DEFAULT_PORT = 8768' not in src
