# ============================================================================
# ROBLOXAI | STEP 18.5H2.1 OFFLINE DEADLINE FENCE TESTS
# File: server/tests/test_scoped_plugin_h21_upgrade.py
# Version: 0.1.0
# Purpose: Check anchored Luau transformation and synthetic timing boundaries.
# Security: Never invokes Studio, source writer, CAS network or journals.
# NOTE: Synthetic gate tests are NOT Luau runtime or Studio engine tests.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import pytest

from app.services.scoped_plugin_h2_upgrade import generate_h2_plugin
from app.services.scoped_plugin_h21_upgrade import (
    H21UpgradeError, generate_h21_plugin, run_h21_upgrade,
    H2_NAME, H21_NAME, PINNED_H2_SHA256,
)

FIXTURE = Path(__file__).parent / "fixtures" / "H21_reviewer_V1_minimal.lua"


@pytest.fixture
def h2():
    return generate_h2_plugin(FIXTURE.read_text("utf-8"))


@pytest.fixture
def h21(h2):
    return generate_h21_plugin(h2)


def test_expected_upstream_h2_version_and_outname(h2, h21):
    assert "-- Version: 0.2.0 (Step 18.5H2" in h2
    assert "-- Version: 0.2.1 (Step 18.5H2.1" in h21
    assert '"RobloxAIScopedCASLabH21"' in h21
    assert 'Scoped CAS Lab H2.1 (TEST ONLY)' in h21
    assert 'File: studio_plugin/RobloxAI_Scoped_CAS_Lab_H21.lua' in h21
    assert "ROBLOXAI H2.1 DEADLINE FENCE" in h21


def test_capture_original_deadline_at_command_receipt(h21):
    assert "pendingAt = os.clock()\n                    pendingDeadline = pendingAt + LOCAL_TIMEOUT" in h21
    assert "pendingDeadline = nil" in h21
    assert "local boundDeadline = pendingDeadline" in h21
    approval = h21.split("approve.MouseButton1Click:Connect(function()",1)[1].split("toggle.Click:",1)[0]
    assert approval.index("local boundDeadline = pendingDeadline") < approval.index("pendingDeadline = nil")
    assert approval.index("pendingDeadline = nil") < approval.index("guardedUpdate(cmd, boundSession, boundDeadline)")


def test_heartbeat_checks_deadline_before_and_after_network(h21):
    probe=h21.split("local function validatePendingLease()",1)[1].split("local function validCommand(cmd)",1)[0]
    assert probe.count("pendingDeadline == nil or os.clock() >= pendingDeadline") == 2
    assert probe.index("pendingDeadline == nil or os.clock() >= pendingDeadline") < probe.index('post("/poll"')
    assert probe.rindex("pendingDeadline == nil or os.clock() >= pendingDeadline") > probe.index('post("/poll"')
    assert 'EXPIRED: pending deadline reached during lease probe.' in probe
    assert 'STALE: pending lease probe failed. Approval invalidated.' in probe
    assert probe.index('lastLeaseAt = os.clock()') > probe.rindex('pendingDeadline == nil')


def test_update_entry_rechecks_original_bound_deadline(h21):
    region=h21.split("local function guardedUpdate(cmd, boundSession, boundDeadline)",1)[1].split("ScriptEditorService:UpdateSourceAsync",1)[0]
    assert 'type(boundDeadline) ~= "number" or os.clock() >= boundDeadline' in region
    assert 'return "blocked", "timeout", nil' in region
    assert 'os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS' in region
    assert 'connectedSession ~= boundSession' in region


def test_every_editor_callback_rechecks_deadline_and_identity(h21):
    region=h21.split("ScriptEditorService:UpdateSourceAsync(target, function(currentSource)",1)[1].split("end)",1)[0]
    for value in (
        'type(boundDeadline) ~= "number" or os.clock() >= boundDeadline',
        'connectedSession ~= boundSession',
        'os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS',
        'findTarget(cmd.target) ~= target',
        'currentSource ~= cmd.expected_source',
        'sha256(currentSource) ~= cmd.expected_sha256',
        'return nil',
    ):
        assert value in region, value
    assert region.index('os.clock() >= boundDeadline') < region.index('return cmd.proposed_source')
    assert 'expiredDuringUpdate = true' in region
    assert 'conflict = true' in region
    assert h21.count('ScriptEditorService:UpdateSourceAsync(target, function(currentSource)') == 1
    assert 'if expiredDuringUpdate and after == cmd.expected_source' in h21
    assert 'return \"blocked\", \"timeout\", digest' in h21


def test_same_session_and_old_scoped_policy_preserved(h2,h21):
    assert 'local PROTOCOL = "robloxai-scoped-cas-lab-v1"' in h21
    for s in ('local PORT = 8767','local LOCAL_TIMEOUT = 150',
              'local APPROVAL_LEASE_SECONDS = 2.0',
              'RobloxAI_Scoped_Test_A', 'RobloxAI_Scoped_Test_B',
              'RunService:IsRunning()',
              'report(cmd, outcome, code, digest)'):
        assert s in h21
    assert h21.count('post("/poll", { seq = nextSeq() }, false)') == h2.count('post("/poll", { seq = nextSeq() }, false)')
    for route in ('post("/write"','post("/queue"','post("/apply"','post("/cancel"'):
        assert route not in h21


def test_generator_deterministic_and_original_pure(h2):
    original=sha256(h2.encode()).hexdigest()
    assert generate_h21_plugin(h2) == generate_h21_plugin(h2)
    assert sha256(h2.encode()).hexdigest()==original


@pytest.mark.parametrize('bad',[None, b'x', [], 14, '', 'a\x00b', pytest.param('x'*100_001,id='oversize')])
def test_invalid_input_rejected(bad):
    with pytest.raises(H21UpgradeError):
        generate_h21_plugin(bad)


def test_wrong_h2_header_and_already_upgraded_denied(h2, h21):
    with pytest.raises(H21UpgradeError):
        generate_h21_plugin(h2.replace('STEP 18.5C PHASE 1','WRONG'))
    with pytest.raises(H21UpgradeError):
        generate_h21_plugin(h21)


@pytest.mark.parametrize('anchor', [
    'local pendingSession = nil\nlocal lastLeaseAt = 0\n',
    'local APPROVAL_LEASE_SECONDS = 2.0\n',
    'local function guardedUpdate(cmd, boundSession)\n',
    'if os.clock() - pendingAt > LOCAL_TIMEOUT then',
    'local boundSession = connectedSession\n',
    '        outcome, code, digest = guardedUpdate(cmd, boundSession)',
    '                    pendingSession = connectedSession\n',
    'lastLeaseAt = os.clock()',
    'ScriptEditorService:UpdateSourceAsync(target, function(currentSource)',
])
def test_anchor_tamper_denied(h2,anchor):
    assert anchor in h2
    with pytest.raises(H21UpgradeError):
        generate_h21_plugin(h2.replace(anchor,'MISSING_ANCHOR'))


def test_unknown_new_editor_callback_denied(h2):
    injection='ScriptEditorService:UpdateSourceAsync(target, function(currentSource)'
    with pytest.raises(H21UpgradeError):
        generate_h21_plugin(h2+'\n--'+injection)


def test_output_file_separate_and_both_prior_sources_unchanged(tmp_path,h2):
    plugin=tmp_path/'studio_plugin'
    plugin.mkdir()
    h2_file=plugin/H2_NAME
    h2_file.write_bytes(h2.encode())
    v1_file=plugin/'RobloxAI_Scoped_CAS_Lab.lua'
    v1_file.write_bytes(b'preserve V1 exactly')
    a,b=v1_file.read_bytes(),h2_file.read_bytes()
    check=run_h21_upgrade(repository_root=tmp_path,enforce_known_h2_hash=False)
    assert not check.created and not (plugin/H21_NAME).exists()
    done=run_h21_upgrade(repository_root=tmp_path,generate=True,enforce_known_h2_hash=False)
    assert done.created
    assert (plugin/H21_NAME).read_bytes()==generate_h21_plugin(h2).encode()
    assert v1_file.read_bytes()==a and h2_file.read_bytes()==b
    again=run_h21_upgrade(repository_root=tmp_path,generate=True,enforce_known_h2_hash=False)
    assert not again.created
    assert again.h21_sha256==done.h21_sha256


def test_default_pinned_h2_hash_refuses_unreviewed_fixture(tmp_path,h2):
    (tmp_path/'studio_plugin').mkdir()
    (tmp_path/'studio_plugin'/H2_NAME).write_bytes(h2.encode())
    assert sha256(h2.encode()).hexdigest()!=PINNED_H2_SHA256
    with pytest.raises(H21UpgradeError,match='unreviewed_h2_source_hash'):
        run_h21_upgrade(repository_root=tmp_path,generate=True)
    assert not (tmp_path/'studio_plugin'/H21_NAME).exists()


def test_divergent_output_is_not_overwritten(tmp_path,h2):
    base=tmp_path/'studio_plugin';base.mkdir()
    (base/H2_NAME).write_bytes(h2.encode())
    out=base/H21_NAME;out.write_bytes(b'HUMAN MODIFICATION')
    with pytest.raises(H21UpgradeError,match='conflict'):
        run_h21_upgrade(repository_root=tmp_path,generate=True,enforce_known_h2_hash=False)
    assert out.read_bytes()==b'HUMAN MODIFICATION'


@pytest.mark.parametrize('name',[H2_NAME,H21_NAME])
def test_plugin_symlinks_denied(tmp_path,h2,name):
    folder=tmp_path/'studio_plugin'; folder.mkdir()
    (folder/H2_NAME).write_bytes(h2.encode())
    p=folder/name
    if p.exists():p.unlink()
    try:p.symlink_to(tmp_path/'elsewhere.lua')
    except (OSError,NotImplementedError):pytest.skip('symlink unsupported')
    with pytest.raises(H21UpgradeError):
        run_h21_upgrade(repository_root=tmp_path,enforce_known_h2_hash=False)


def test_crlf_h2_normalized_and_prior_bytes_retained(tmp_path,h2):
    folder=tmp_path/'studio_plugin';folder.mkdir()
    source=(folder/H2_NAME)
    raw=h2.encode().replace(b'\n',b'\r\n'); source.write_bytes(raw)
    result=run_h21_upgrade(repository_root=tmp_path,generate=True,enforce_known_h2_hash=False)
    assert result.created and raw==source.read_bytes()
    assert (folder/H21_NAME).read_bytes()==generate_h21_plugin(h2).encode()


def test_mixed_line_endings_denied(tmp_path,h2):
    folder=tmp_path/'studio_plugin';folder.mkdir()
    (folder/H2_NAME).write_bytes(h2.encode()+b'\r')
    with pytest.raises(H21UpgradeError,match='line_endings'):
        run_h21_upgrade(repository_root=tmp_path,enforce_known_h2_hash=False)


@dataclass
class _SyntheticCallbackGate:
    """Test-only clock model of source guard; does NOT run Luau or Studio."""
    received_at: float = 1000.0
    timeout: float = 150.0
    last_probe: float = 1000.0
    session_live: bool = True
    source_matches: bool = True
    target_matches: bool = True
    running: bool = True

    def allowed(self, t: float) -> bool:
        return (self.running and self.session_live and self.target_matches
                and self.source_matches and t < self.received_at+self.timeout
                and 0 <= t-self.last_probe <= 2.0)


@pytest.mark.parametrize('when,expected',[
    (1149.0,True), (1149.999,True), (1150.0,False), (1150.001,False),
    (1151.0,False), (1200.0,False),
])
def test_synthetic_callback_deadline_boundary(when,expected):
    gate=_SyntheticCallbackGate(last_probe=when)
    assert gate.allowed(when) is expected


def test_synthetic_delayed_or_repeated_callback_is_rejected():
    gate=_SyntheticCallbackGate(last_probe=1149.7)
    assert gate.allowed(1149.8)
    assert not gate.allowed(1150.0)
    assert not gate.allowed(1150.1)


def test_synthetic_failed_heartbeat_and_plugin_shutdown_reject():
    gate=_SyntheticCallbackGate(last_probe=1149.0)
    gate.session_live=False
    assert not gate.allowed(1149.5)
    gate.session_live=True
    gate.running=False
    assert not gate.allowed(1149.5)


def test_synthetic_approval_race_and_wrong_identity_reject():
    gate=_SyntheticCallbackGate(last_probe=1147.0)
    assert not gate.allowed(1149.5)  # stale probe
    gate.last_probe=1149.2
    gate.target_matches=False
    assert not gate.allowed(1149.5)
    gate.target_matches=True
    gate.source_matches=False
    assert not gate.allowed(1149.5)


def test_synthetic_server_crash_after_probe_is_not_atomically_fenced():
    # Explicitly document residual TOCTOU: a cached lease by itself remains
    # fresh at t=1010.1 even if Python dies immediately after t=1010.0.
    gate=_SyntheticCallbackGate(last_probe=1010.0, session_live=True)
    assert gate.allowed(1010.1)
    # The model lacks independent knowledge of server death. This is an open
    # safety limitation, not proof of a guarantee from UpdateSourceAsync.


def test_real_repository_h2_pinned_hash_and_candidate_when_available():
    # The isolated ZIP lacks the full repo. On Windows, this must run against
    # the actual pre-existing H2 file without creating the H2.1 candidate.
    repo = Path(__file__).resolve().parents[2]
    source = repo / 'studio_plugin' / H2_NAME
    if not source.is_file():
        pytest.skip('Full repository H2 Luau input not present in isolated tests')
    raw = source.read_bytes()
    canonical = raw.replace(b'\r\n', b'\n')
    assert sha256(canonical).hexdigest() == PINNED_H2_SHA256
    report = run_h21_upgrade(repository_root=repo, generate=False)
    assert report.created is False
    assert report.h2_sha256 == sha256(raw).hexdigest()
    assert report.h2_modified is False
    assert report.studio_connected is False
    assert report.production_writes_enabled is False
