# ============================================================================
# ROBLOXAI | STEP 18.5I3B PHASE 2 NON-MUTATION / LEGACY STATIC GUARDS
# File: server/tests/test_step18_5i3b2_shadow_static.py
# Version: 0.1.0
# Purpose: Refuse drift in known shadow and read-only source boundaries.
# Security: READS ONLY. No Studio or HTTP pairing, journal or source changes.
# ============================================================================
from __future__ import annotations

from hashlib import sha1
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]


def _source(relative: str):
    file = ROOT / relative
    if not file.is_file():
        pytest.skip('Full repository source absent: ' + relative)
    return file.read_bytes().replace(b'\r\n', b'\n')


def _git_blob_sha1(data: bytes) -> str:
    return sha1(f'blob {len(data)}\0'.encode('ascii') + data).hexdigest()


def test_existing_shadow_transport_remains_exact_reviewed_version():
    raw = _source('server/app/tools/scoped_v2_shadow_transport.py')
    assert _git_blob_sha1(raw) == '4f057f83dad75d46a4a3fe18d16e3372304b9770'
    text = raw.decode('utf-8')
    assert 'shadow_enabled: bool = False' in text
    assert 'self.path not in ("/pair", "/poll", "/disconnect")' in text
    assert '"commands_enabled": False' in text
    assert 'def queue(' not in text
    assert 'def write(' not in text


def test_existing_luau_shadow_still_hard_disabled():
    raw = _source('studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua')
    assert _git_blob_sha1(raw) == '9065ccfd6185aa803937e8ea9abf0bcca3f1c0d4'
    text = raw.decode('utf-8')
    assert 'local ENABLE_SHADOW_TRANSPORT = false' in text
    assert 'ScriptEditorService' not in text
    assert 'UpdateSourceAsync' not in text


def test_readonly_bridge_remains_read_only():
    raw = _source('server/app/tools/studio_bridge.py')
    assert _git_blob_sha1(raw) == '4b7d30dfea76b0b847668c3ac5729333fe9eeb9e'
    text = raw.decode('utf-8')
    assert 'def enqueue_read(' in text
    assert 'def _current_session(' in text
    assert 'def queue_reviewed_from_local_cli(' not in text


def test_existing_inert_continuity_guard_remains_non_authorizing():
    raw = _source('server/app/services/studio_session_continuity.py')
    assert _git_blob_sha1(raw) == '2f8cfa824cba634a44a3ffb03d167ac34f8f2e7f'
    text = raw.decode('utf-8')
    assert 'independently_attested: bool = False' in text
    assert 'permits_studio_mutation: bool = False' in text
    assert 'no_independent_studio_platform_attestation' in text


def test_new_continuity_model_has_no_executable_transport_surface():
    text = _source('server/app/services/scoped_v2_shadow_continuity.py').decode('utf-8')
    for forbidden in ('from http.', 'import requests', 'import socket',
                      'UpdateSourceAsync', 'def queue(', 'def write(',
                      'def commit(', 'def retry(', 'def rollback(',
                      'open(', 'subprocess.', 'studio.replace_script_source'):
        assert forbidden not in text
    assert 'permits_studio_mutation: bool = False' in text
    assert 'can_deliver_commands: bool = False' in text
