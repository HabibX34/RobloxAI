# ============================================================================
# ROBLOXAI | STEP 18.5H2.2 OFFLINE SOURCE-FREE DIAGNOSTIC TESTS
# File: server/tests/test_scoped_plugin_h22_upgrade.py
# Version: 0.1.0
# Purpose: Check trace instrumentation, pinned input and no CAS policy change.
# Security: Static tests do not run Roblox Studio or Luau editor callbacks.
# ============================================================================
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import pytest

from app.services.scoped_plugin_h2_upgrade import generate_h2_plugin
from app.services.scoped_plugin_h21_upgrade import generate_h21_plugin
from app.services.scoped_plugin_h22_upgrade import (
    H22UpgradeError, H21_NAME, H22_NAME, PINNED_H21_SHA256,
    generate_h22_plugin, run_h22_upgrade,
)

FIXTURE = Path(__file__).parent / "fixtures" / "H22_reviewer_V1_minimal.lua"


@pytest.fixture
def h21():
    return generate_h21_plugin(generate_h2_plugin(FIXTURE.read_text(encoding="utf-8")))


@pytest.fixture
def h22(h21):
    return generate_h22_plugin(h21)


def test_distinct_file_version_ui_and_marker(h22):
    for s in (
        "File: studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua",
        "Version: 0.2.2 (Step 18.5H2.2",
        "ROBLOXAI H2.2 SOURCE-FREE WATCHDOG TIMING",
        '"RobloxAIScopedCASLabH22"',
        "Scoped CAS Lab H2.2 (TEST ONLY)",
    ):
        assert s in h22


def test_only_explicit_sanitized_evidence_fields(h22):
    trace = h22.split('local function watchdogTiming(event)', 1)[1].split('local function disconnect(message)', 1)[0]
    assert 'TIMING_EVENTS[event] ~= true' in trace
    assert 'DateTime.now():ToIsoDate()' in trace
    assert 'pending_age_ms=%d remaining_ms=%d' in trace
    for bad in ('cmd.', 'token', 'session', 'request_id', 'expected_sha256',
                'proposed_sha256', 'HttpService', 'post(', 'io.', 'writefile', 'FileSystem'):
        assert bad.lower() not in trace.lower(), bad
    assert trace.count('warn(') == 1
    assert trace.count('pcall(function()') == 1


def test_capture_delivery_time_before_receipt_event(h22):
    a = 'pendingAt = os.clock()\n                    pendingDeadline = pendingAt + LOCAL_TIMEOUT\n                    watchdogTiming("pending_received")'
    assert a in h22


def test_trace_distinguishes_failure_from_deadline(h22):
    lease = h22.split('local function validatePendingLease()', 1)[1].split('local function guardedUpdate(cmd, boundSession, boundDeadline)',1)[0]
    mapping = (
        ('pending_session_invalid', 'STALE: no matching live pending session'),
        ('expired_before_probe', 'EXPIRED: old pending command invalidated'),
        ('pending_probe_failed', 'STALE: pending lease probe failed'),
        ('expired_during_probe', 'EXPIRED: pending deadline reached during lease probe'),
    )
    for event, label in mapping:
        assert lease.count('watchdogTiming("'+event+'")') == 1
        assert lease.index('watchdogTiming("'+event+'")') < lease.index(label)
    assert lease.count('post("/poll", { seq = nextSeq() }, false)') == 1
    assert lease.count('if pendingDeadline == nil or os.clock() >= pendingDeadline') == 2


def test_callback_and_approval_logic_byte_for_byte_unchanged(h21,h22):
    def body(src):
        return src.split('local function guardedUpdate(cmd, boundSession, boundDeadline)',1)[1].split('approve.MouseButton1Click:Connect(function()',1)[0]
    assert body(h21) == body(h22)
    def approval(src):
        return src.split('approve.MouseButton1Click:Connect(function()',1)[1].split('toggle.Click:',1)[0]
    assert approval(h21) == approval(h22)
    assert h22.count('ScriptEditorService:UpdateSourceAsync(target, function(currentSource)') == 1
    assert h22.count('post("/poll", { seq = nextSeq() }, false)') == h21.count('post("/poll", { seq = nextSeq() }, false)')
    for s in ('local LOCAL_TIMEOUT = 150', 'local APPROVAL_LEASE_SECONDS = 2.0',
              'local PORT = 8767', 'RobloxAI_Scoped_Test_A', 'RobloxAI_Scoped_Test_B',
              'type(boundDeadline) ~= "number" or os.clock() >= boundDeadline'):
        assert s in h22


def test_deterministic_source_and_original_unchanged(h21):
    digest = sha256(h21.encode()).hexdigest()
    assert generate_h22_plugin(h21) == generate_h22_plugin(h21)
    assert sha256(h21.encode()).hexdigest() == digest


@pytest.mark.parametrize('bad',[None,b"no",[],14,"", 'a\x00b',pytest.param('x'*100_001,id='oversize')])
def test_bad_source_refused(bad):
    with pytest.raises(H22UpgradeError):generate_h22_plugin(bad)


@pytest.mark.parametrize('anchor',[
    'local pendingDeadline = nil\n',
    '        disconnect("STALE: pending lease probe failed. Approval invalidated.")',
    '        disconnect("EXPIRED: old pending command invalidated.")',
    '        disconnect("EXPIRED: pending deadline reached during lease probe.")',
    '        disconnect("STALE: no matching live pending session. Approval invalidated.")',
    '                    pendingDeadline = pendingAt + LOCAL_TIMEOUT',
    'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)',
])
def test_modified_anchors_fail_closed(h21,anchor):
    assert anchor in h21
    with pytest.raises(H22UpgradeError):
        generate_h22_plugin(h21.replace(anchor,'BROKEN_ANCHOR'))


def test_double_upgrading_refused(h22):
    with pytest.raises(H22UpgradeError):generate_h22_plugin(h22)


def test_separate_output_preserves_h21_and_v1(tmp_path,h21):
    plugin=tmp_path/'studio_plugin';plugin.mkdir()
    (plugin/H21_NAME).write_bytes(h21.encode('utf-8'))
    (plugin/'RobloxAI_Scoped_CAS_Lab.lua').write_bytes(b'ORIGINAL V1')
    old=(plugin/H21_NAME).read_bytes()
    check=run_h22_upgrade(repository_root=tmp_path,enforce_known_hash=False)
    assert check.created is False and not (plugin/H22_NAME).exists()
    new=run_h22_upgrade(repository_root=tmp_path,generate=True,enforce_known_hash=False)
    assert new.created and new.studio_connected is False and new.writes_enabled is False
    assert (plugin/H22_NAME).read_bytes()==generate_h22_plugin(h21).encode('utf-8')
    assert (plugin/H21_NAME).read_bytes()==old
    assert (plugin/'RobloxAI_Scoped_CAS_Lab.lua').read_bytes()==b'ORIGINAL V1'
    again=run_h22_upgrade(repository_root=tmp_path,generate=True,enforce_known_hash=False)
    assert again.created is False and again.output_sha256==new.output_sha256


def test_default_pinned_h21_refuses_fixture(tmp_path,h21):
    base=tmp_path/'studio_plugin';base.mkdir()
    (base/H21_NAME).write_bytes(h21.encode())
    assert sha256(h21.encode()).hexdigest()!=PINNED_H21_SHA256
    with pytest.raises(H22UpgradeError,match='h21_unreviewed_hash_refused'):
        run_h22_upgrade(repository_root=tmp_path,generate=True)
    assert not (base/H22_NAME).exists()


def test_refuses_existing_divergent_candidate(tmp_path,h21):
    base=tmp_path/'studio_plugin';base.mkdir()
    (base/H21_NAME).write_bytes(h21.encode())
    (base/H22_NAME).write_bytes(b'HUMAN EDITED')
    with pytest.raises(H22UpgradeError,match='existing_h22_conflict_refused'):
        run_h22_upgrade(repository_root=tmp_path,generate=True,enforce_known_hash=False)
    assert (base/H22_NAME).read_bytes()==b'HUMAN EDITED'


def test_crlf_h21_input_canonicalized_preserve_bytes(tmp_path,h21):
    base=tmp_path/'studio_plugin';base.mkdir()
    raw=h21.encode().replace(b'\n',b'\r\n')
    (base/H21_NAME).write_bytes(raw)
    report=run_h22_upgrade(repository_root=tmp_path,generate=True,enforce_known_hash=False)
    assert report.created and (base/H21_NAME).read_bytes()==raw
    assert (base/H22_NAME).read_bytes()==generate_h22_plugin(h21).encode()


def test_mixed_newlines_refused(tmp_path,h21):
    base=tmp_path/'studio_plugin';base.mkdir()
    (base/H21_NAME).write_bytes(h21.encode()+b'\r')
    with pytest.raises(H22UpgradeError,match='h21_mixed_line_endings'):
        run_h22_upgrade(repository_root=tmp_path,enforce_known_hash=False)


@pytest.mark.parametrize('file_name',[H21_NAME,H22_NAME])
def test_symlink_files_refused(tmp_path,h21,file_name):
    base=tmp_path/'studio_plugin';base.mkdir()
    (base/H21_NAME).write_bytes(h21.encode())
    path=base/file_name
    if path.exists():path.unlink()
    try:path.symlink_to(tmp_path/'external.lua')
    except (OSError,NotImplementedError):pytest.skip('symlinks not supported on platform')
    with pytest.raises(H22UpgradeError):
        run_h22_upgrade(repository_root=tmp_path,enforce_known_hash=False)


def test_full_repo_h21_hash_and_check_when_present():
    root=Path(__file__).resolve().parents[2]
    source=root/'studio_plugin'/H21_NAME
    if not source.is_file():pytest.skip('Full repo H2.1 candidate not present in isolated artifact')
    canonical=source.read_bytes().replace(b'\r\n',b'\n')
    assert sha256(canonical).hexdigest()==PINNED_H21_SHA256
    report=run_h22_upgrade(repository_root=root)
    assert report.created is False
    assert report.input_sha256==sha256(source.read_bytes()).hexdigest()
