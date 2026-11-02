# ============================================================================
# ROBLOXAI | STEP 18.5I1 READ-ONLY H2.2 CALLBACK CONTRACT REGRESSION
# File: server/tests/test_step18_5i1_h22_static_guard.py
# Version: 0.1.0
# Purpose: Refuse unreviewed Lua drift; inspect exact known callback anchors.
# Security: Reads existing source, NEVER connects to Studio or edits any file.
# ============================================================================
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import pytest

PINNED_H22 = '40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6'


def test_h22_known_callback_contract_when_repo_source_present():
    source_file = Path(__file__).resolve().parents[2] / 'studio_plugin' / 'RobloxAI_Scoped_CAS_Lab_H22.lua'
    if not source_file.is_file():
        pytest.skip('H2.2 generated Luau candidate absent in isolated test environment')
    data = source_file.read_bytes().replace(b'\r\n', b'\n')
    assert sha256(data).hexdigest() == PINNED_H22, 'Unreviewed Luau change: review again before running tests'
    code = data.decode('utf-8')
    lease = code.split('local function validatePendingLease()', 1)[1].split('local function validCommand(cmd)', 1)[0]
    callback = code.split('local function guardedUpdate(cmd, boundSession, boundDeadline)', 1)[1].split('pairButton.MouseButton1Click:Connect', 1)[0]
    approval = code.split('approve.MouseButton1Click:Connect(function()', 1)[1].split('toggle.Click:Connect', 1)[0]
    assert 'post("/poll", { seq = nextSeq() }, false)' in lease
    assert 'pendingSession ~= sessionBefore' in lease
    assert 'watchdogTiming("pending_probe_failed")' in lease
    assert 'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)' in callback
    assert 'os.clock() >= boundDeadline' in callback
    assert 'connectedSession ~= boundSession' in callback
    assert 'os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS' in callback
    assert 'currentSource ~= cmd.expected_source' in callback
    assert 'sha256(currentSource) ~= cmd.expected_sha256' in callback
    assert 'return nil' in callback
    assert 'validatePendingLease()' in approval
    assert 'pending = nil' in approval
    for dangerous in ('post("/write"', 'post("/queue"', 'post("/apply"', 'post("/cancel"'):
        assert dangerous not in code
