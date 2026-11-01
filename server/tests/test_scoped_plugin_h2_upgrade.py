# ============================================================================
# ROBLOXAI | H2 SCOPED PLUGIN GENERATOR CONTRACT TESTS
# File: server/tests/test_scoped_plugin_h2_upgrade.py
# Version: 0.1.1
# Purpose: Protect precise plugin patching and fail-closed session checks.
# Windows: Deterministic LF fixture bytes; bounded pytest IDs; correct repo root.
# ============================================================================
from __future__ import annotations

from pathlib import Path
from hashlib import sha256
import pytest
from app.services.scoped_plugin_h2_upgrade import (
    PluginUpgradeError, generate_h2_plugin, run_upgrade, V1_NAME, V2_NAME,
)


@pytest.fixture
def v1():
    # Fixture preserves the reviewed anchor text and ordering from the real V1
    # plugin. Windows integration separately verifies the entire real source.
    return '''-- ============================================================================
-- ROBLOXAI | SCOPED SOURCE CAS STUDIO LAB - STEP 18.5C PHASE 1
-- Version: 0.1.0
local PROTOCOL = "robloxai-scoped-cas-lab-v1"
local PORT = 8767
local LOCAL_TIMEOUT = 150
local MAX_SOURCE_BYTES = 4096
local toggle = toolbar:CreateButton("Scoped CAS Lab", "Show separate disposable scoped source lab", "")
"RobloxAIScopedCASLabV1",
widget.Title = "RobloxAI | Scoped CAS Lab (TEST ONLY)"
local completedSession = false
local function disconnect(message)
    pending = nil
    renderSource("(no pending source)")
end
local function nextSeq()
    seq += 1
    return seq
end
local function guardedUpdate(cmd)
    ScriptEditorService:UpdateSourceAsync(target, function(currentSource)
            if not safeMode() or findTarget(cmd.target) ~= target
                return nil
            end
    end)
end
approve.MouseButton1Click:Connect(function()
    if busy or pending == nil then return end
    local cmd = pending
    if confirm.Text ~= cmd.studio_confirmation then
        status("BLOCKED: type exact WRITE fingerprint shown above.", true)
        return
    end
    confirm.Text = ""
    pending = nil
    renderSource("(consumed; no pending source)")
    busy = true
    local outcome, code, digest
    if os.clock() - pendingAt > LOCAL_TIMEOUT then
        outcome, code, digest = "blocked", "timeout", nil
    elseif not validCommand(cmd) then
        outcome, code, digest = "blocked", "rejected", nil
    else
        outcome, code, digest = guardedUpdate(cmd)
    end
    report(cmd, outcome, code, digest)
    busy = false
end)

toggle.Click:Connect(function()
end)
task.spawn(function()
    while running do
        task.wait(0.75)
        if connectedSession and pending == nil and not busy and not everReceived then
            local value = post("/poll", { seq = nextSeq() }, false)
                    pending = value
                    pendingAt = os.clock()
                    status("PENDING — NO WRITE YET. Read full source then explicitly approve.", true)
        end
    end
end)
'''


def test_generates_h2(v1):
    new = generate_h2_plugin(v1)
    assert 'ROBLOXAI H2 LEASE WATCHDOG' in new
    assert 'RobloxAIScopedCASLabH2' in new
    assert 'Version: 0.2.0' in new
    assert 'pendingSession = connectedSession' in new


def test_generated_source_never_inserts_new_write_route(v1):
    new = generate_h2_plugin(v1)
    assert new.count('ScriptEditorService:UpdateSourceAsync') == 1
    assert 'post("/write"' not in new
    assert 'post("/queue"' not in new
    assert 'post("/apply"' not in new
    assert 'post("/cancel"' not in new
    assert 'post("/poll", { seq = nextSeq() }, false)' in new


def test_pending_liveness_and_callback_guard(v1):
    new = generate_h2_plugin(v1)
    assert 'local function validatePendingLease()' in new
    assert 'local value = post("/poll", { seq = nextSeq() }, false)' in new
    assert 'connectedSession ~= sessionBefore' in new
    assert 'pendingSession ~= sessionBefore' in new
    assert 'os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS' in new
    assert 'guardedUpdate(cmd, boundSession)' in new
    assert new.count('os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS') == 2


def test_busy_before_network_request(v1):
    new = generate_h2_plugin(v1)
    approval = new.split('approve.MouseButton1Click:Connect(function()', 1)[1].split('toggle.Click:Connect', 1)[0]
    assert approval.index('busy = true') < approval.index('validatePendingLease()')
    assert approval.index('validatePendingLease()') < approval.index('guardedUpdate(cmd, boundSession)')
    assert approval.index('pending = nil') < approval.index('guardedUpdate(cmd, boundSession)')


def test_session_loss_clears_pending(v1):
    new = generate_h2_plugin(v1)
    clear = new.split('local function disconnect(message)', 1)[1].split('local function nextSeq()', 1)[0]
    for value in ('pending = nil', 'pendingSession = nil', 'lastLeaseAt = 0', 'info.Text'):
        assert value in clear


def test_original_source_not_modified_by_pure_generator(v1):
    baseline = v1
    _ = generate_h2_plugin(v1)
    assert v1 == baseline


def test_source_deterministic(v1):
    assert generate_h2_plugin(v1) == generate_h2_plugin(v1)


def test_reupgrading_denied(v1):
    with pytest.raises(PluginUpgradeError, match='already_upgraded'):
        generate_h2_plugin(generate_h2_plugin(v1))

@pytest.mark.parametrize('invalid', [None, 123, b'bytes', {}, [], ''])
def test_invalid_source_types_refused(invalid):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(invalid)


@pytest.mark.parametrize('anchor', [
    '-- Version: 0.1.0\n', 'local LOCAL_TIMEOUT = 150\n',
    'local completedSession = false\n',
    '    pending = nil\n    renderSource("(no pending source)")\n',
    'local function nextSeq()\n    seq += 1\n    return seq\nend\n',
    'local function guardedUpdate(cmd)\n',
    '            if not safeMode() or findTarget(cmd.target) ~= target\n',
    'approve.MouseButton1Click:Connect(function()\n',
    '\ntoggle.Click:Connect(function()\n',
    '                    pending = value\n                    pendingAt = os.clock()\n',
    '        task.wait(0.75)\n        if connectedSession and pending == nil and not busy and not everReceived then\n',
    'status("PENDING — NO WRITE YET. Read full source then explicitly approve.", true)',
    '"RobloxAIScopedCASLabV1",',
    'widget.Title = "RobloxAI | Scoped CAS Lab (TEST ONLY)"',
    'local toggle = toolbar:CreateButton("Scoped CAS Lab", "Show separate disposable scoped source lab", "")',
])
def test_required_anchor_missing_denied(v1, anchor):
    assert anchor in v1
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1.replace(anchor, ''))

@pytest.mark.parametrize('anchor', [
    '-- Version: 0.1.0\n',
    'local completedSession = false\n',
    'local function guardedUpdate(cmd)\n',
    'approve.MouseButton1Click:Connect(function()\n',
    '\ntoggle.Click:Connect(function()\n',
])
def test_duplicate_anchor_denied(v1, anchor):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1 + anchor)

@pytest.mark.parametrize('bad', ['\0', pytest.param('x' * 110_000, id='oversized_source_110k')])
def test_invalid_source_size_denied(v1,bad):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1+bad)


def test_wrong_header_denied(v1):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1.replace('STEP 18.5C PHASE 1','STEP WRONG'))


def test_wrong_protocol_denied(v1):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1.replace('robloxai-scoped-cas-lab-v1','unsafe-protocol'))


def test_missing_studio_callback_denied(v1):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1.replace('ScriptEditorService:UpdateSourceAsync(target, function(currentSource)', 'ScriptEditorService:UpdateSourceAsync(other, function(currentSource)'))


def test_unexpected_scoped_port_denied(v1):
    with pytest.raises(PluginUpgradeError):
        generate_h2_plugin(v1.replace('local PORT = 8767','local PORT = 2222'))


def fixture_repo(tmp_path,v1):
    root = tmp_path / 'testrepo'
    plugin = root / 'studio_plugin'
    plugin.mkdir(parents=True)
    # write_text() translates LF to CRLF on Windows; preserve exact fixture bytes.
    (plugin / V1_NAME).write_bytes(v1.encode('utf-8'))
    return root


def test_check_no_files_created(tmp_path,v1):
    root = fixture_repo(tmp_path,v1)
    report=run_upgrade(repository_root=root)
    assert report.wrote_file is False
    assert not (root/'studio_plugin'/V2_NAME).exists()
    # The report hashes actual bytes from disk, not platform-translated text.
    assert report.original_sha256==sha256((root/'studio_plugin'/V1_NAME).read_bytes()).hexdigest()


def test_generate_creates_only_h2(tmp_path,v1):
    root = fixture_repo(tmp_path,v1)
    old=(root/'studio_plugin'/V1_NAME).read_bytes()
    report=run_upgrade(repository_root=root,generate=True)
    assert report.wrote_file is True
    assert (root/'studio_plugin'/V1_NAME).read_bytes()==old
    assert (root/'studio_plugin'/V2_NAME).read_bytes()==generate_h2_plugin(v1).encode()


def test_generator_idempotent_without_overwrite(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    assert run_upgrade(repository_root=root,generate=True).wrote_file
    assert not run_upgrade(repository_root=root,generate=True).wrote_file


def test_output_conflict_refused(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    (root/'studio_plugin'/V2_NAME).write_text('human edit')
    with pytest.raises(PluginUpgradeError,match='conflict'):
        run_upgrade(repository_root=root,generate=True)


def test_missing_original_refused(tmp_path):
    with pytest.raises(PluginUpgradeError):
        run_upgrade(repository_root=tmp_path)


def test_source_symlink_refused(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    p=root/'studio_plugin'/V1_NAME
    p.unlink()
    try:
        p.symlink_to(tmp_path/'missing.lua')
    except (OSError,NotImplementedError):
        pytest.skip('symlink unsupported')
    with pytest.raises(PluginUpgradeError):
        run_upgrade(repository_root=root)


def test_target_symlink_refused(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    p=root/'studio_plugin'/V2_NAME
    try:
        p.symlink_to(tmp_path/'missing.lua')
    except (OSError,NotImplementedError):
        pytest.skip('symlink unsupported')
    with pytest.raises(PluginUpgradeError):
        run_upgrade(repository_root=root)


def test_invalid_root_type_refused():
    with pytest.raises(PluginUpgradeError):
        run_upgrade(repository_root='not-a-path')


def test_generated_file_has_no_secrets(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    run_upgrade(repository_root=root,generate=True)
    result=(root/'studio_plugin'/V2_NAME).read_text()
    assert 'pairing_token_for_local_console_only' not in result
    assert 'http://127.0.0.1:8765' not in result


def test_real_repository_source_can_upgrade_when_available():
    # server/tests -> server -> repository root (parents[2], not parents[3]).
    path=Path(__file__).resolve().parents[2]/'studio_plugin'/V1_NAME
    if not path.exists():
        pytest.skip('Full git repository not mounted in isolated local run')
    actual=path.read_text('utf-8')
    new=generate_h2_plugin(actual)
    assert 'ROBLOXAI H2 LEASE WATCHDOG' in new
    assert new.count('ScriptEditorService:UpdateSourceAsync')==1


def test_crlf_checkout_supported(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    orig=root/'studio_plugin'/V1_NAME
    original=orig.read_bytes().replace(b'\n',b'\r\n')
    orig.write_bytes(original)
    # Ensure this fixture is genuinely consistent CRLF, not accidental CRCRLF.
    assert b'\r\r\n' not in original and b'\r\n' in original
    report=run_upgrade(repository_root=root,generate=True)
    assert report.wrote_file is True
    assert orig.read_bytes()==original
    assert (root/'studio_plugin'/V2_NAME).read_bytes()==generate_h2_plugin(v1).encode()


def test_bare_cr_refused(tmp_path,v1):
    root=fixture_repo(tmp_path,v1)
    orig=root/'studio_plugin'/V1_NAME
    orig.write_bytes(v1.encode()+b'\r')
    with pytest.raises(PluginUpgradeError, match='line_endings'):
        run_upgrade(repository_root=root,generate=True)


def test_unreviewed_approval_logic_change_refused(v1):
    # A modified legacy approval body must never be replaced silently.
    tampered=v1.replace('    busy = true\n    local outcome, code, digest',
                         '    -- unexpected new logic\n    busy = true\n    local outcome, code, digest')
    with pytest.raises(PluginUpgradeError,match='approval_body'):
        generate_h2_plugin(tampered)
