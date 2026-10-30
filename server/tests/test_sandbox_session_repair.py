# ============================================================================
# ROBLOXAI | STEP 18.3 LAB SESSION REUSE + OFFLINE JOURNAL AUDIT TESTS
# File: server/tests/test_sandbox_session_repair.py
# Version: 0.1.1
# Purpose: Regression guards for safe re-pairing without restarting a Studio
#          place, while never clearing unresolved journal writes automatically.
# Security: Tests exercise only static Luau structure and offline Python audit;
#          they do not execute Luau or touch any live Roblox Studio project.
# ============================================================================

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from app.services.sandbox_transaction_journal import SandboxTransactionJournal
from app.tools.studio_cas_lab_contract import ORIGINAL_SHA256, PROPOSED_SHA256


SERVER_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = SERVER_DIR.parent
PLUGIN_FILE = REPO_DIR / "studio_plugin" / "RobloxAI_CAS_Transport_Lab.lua"
CLI_FILE = SERVER_DIR / "try_sandbox_write_transaction.py"


@pytest.fixture
def lab_source() -> str:
    return PLUGIN_FILE.read_text(encoding="utf-8")


@pytest.fixture
def roots(tmp_path):
    backups = tmp_path / "backups"
    journals = tmp_path / "journals"
    backups.mkdir()
    journals.mkdir()
    return backups, SandboxTransactionJournal(journals)


def audit(backups: Path, journal: SandboxTransactionJournal):
    # Python CLI's --audit MUST be offline: no localhost listener, no token,
    # no invocation of the Studio callback and no write or restore attempt.
    return subprocess.run(
        [sys.executable, str(CLI_FILE), "--audit", "--backup-dir", str(backups),
         "--journal-dir", str(journal.root)],
        capture_output=True, text=True, timeout=10, cwd=SERVER_DIR,
        check=False,
    )


def verified_transaction(journal: SandboxTransactionJournal):
    tx = journal.create(operation="apply", backup_id=str(uuid4()))
    journal.append(tx.transaction_id, "queue_intent")
    request = str(uuid4())
    journal.append(tx.transaction_id, "queued", request_id=request)
    journal.append(tx.transaction_id, "delivered", request_id=request)
    journal.append(tx.transaction_id, "plugin_succeeded", observed_sha256=PROPOSED_SHA256)
    journal.append(tx.transaction_id, "verified", observed_sha256=PROPOSED_SHA256)
    return tx


def test_reset_latch_requires_server_confirmed_finished_response(lab_source):
    portion = lab_source[lab_source.index("local function report("):lab_source.index("local function guardedUpdate(")]
    assert 'if reply.result ~= "finished" then' in portion
    assert 'completedSession = true' in portion
    assert portion.index('if reply.result ~= "finished" then') < portion.index('completedSession = true')


def test_repair_blocked_when_prior_command_lacks_final_ack(lab_source):
    connect = lab_source[lab_source.index("connectButton.MouseButton1Click:Connect"):lab_source.index("inspectButton.MouseButton1Click:Connect")]
    assert "if everReceived and not completedSession then" in connect
    assert connect.index("if everReceived and not completedSession then") < connect.index('post("/pair"')
    assert "previous command has no confirmed final acknowledgement" in connect


def test_new_latch_reset_happens_only_after_successful_new_pair(lab_source):
    connect = lab_source[lab_source.index("connectButton.MouseButton1Click:Connect"):lab_source.index("inspectButton.MouseButton1Click:Connect")]
    assert connect.index('result.type ~= "paired"') < connect.index('everReceived = false')
    assert connect.index('everReceived = false') < connect.index('completedSession = false')
    assert connect.index('completedSession = false') < connect.index('pending = nil')


def test_disconnect_does_not_erase_unfinished_command_latch(lab_source):
    disconnect = lab_source[lab_source.index("local function disconnect("):lab_source.index("local function post(")]
    assert "everReceived = false" not in disconnect
    assert "completedSession = false" not in disconnect
    assert "pending = nil" in disconnect  # Old commands cannot be approved later.


def test_plugin_still_accepts_only_one_command_per_paired_session(lab_source):
    poll = lab_source[lab_source.index("task.spawn(function()"):lab_source.index("plugin.Unloading:Connect")]
    assert "if everReceived or not validateCommand(value) then" in poll
    assert "everReceived = true" in poll
    assert "pending = value" in poll
    assert "never retry" in lab_source.lower()


def test_plugin_still_uses_atomic_editor_cas_and_no_new_write_paths(lab_source):
    assert lab_source.count('ScriptEditorService:UpdateSourceAsync(') == 1
    assert "currentSource ~= expected" in lab_source
    assert "return nil" in lab_source
    assert "findSandbox()" in lab_source
    assert "ServerStorage/RobloxAI_CAS_Sandbox" in lab_source
    assert '"apply"' in lab_source and '"restore"' in lab_source
    assert 'post("/queue"' not in lab_source and 'post("/write"' not in lab_source


def test_fresh_pair_starts_new_sequence_zero_without_changing_target(lab_source):
    connect = lab_source[lab_source.index("connectButton.MouseButton1Click:Connect"):lab_source.index("inspectButton.MouseButton1Click:Connect")]
    assert "sequence = 0" in connect
    assert "connectedSession = result.session" in connect
    assert "pairToken = nil" in connect
    assert "local TARGET = \"ServerStorage/RobloxAI_CAS_Sandbox\"" in lab_source


def test_audit_empty_ledger_is_offline_and_read_only(roots):
    backups, journal = roots
    result = audit(backups, journal)
    assert result.returncode == 0, result.stderr
    assert "Transactions examined: 0 | unresolved: 0" in result.stdout
    assert "No unresolved journal transactions" in result.stdout
    assert "PAIRING TOKEN" not in result.stdout and "TOKEN:" not in result.stdout
    assert journal.list_ids() == ()


def test_audit_verified_transaction_does_not_block_next_operation(roots):
    backups, journal = roots
    tx = verified_transaction(journal)
    output = audit(backups, journal)
    assert output.returncode == 0, output.stderr
    assert "unresolved: 0" in output.stdout
    assert "UNRESOLVED:" not in output.stdout
    assert journal.load(tx.transaction_id).state == "verified"
    # This classifies a ledger state only; the next session still must pass
    # exact script hash, mandatory backup and Studio consent checks.


def test_audit_exposes_only_unresolved_transaction_id_and_state(roots):
    backups, journal = roots
    tx = journal.create(operation="apply", backup_id=str(uuid4()))
    output = audit(backups, journal)
    assert output.returncode == 0, output.stderr
    assert f"UNRESOLVED: {tx.transaction_id} | operation: apply | state: prepared" in output.stdout
    assert "--recover UUID --acknowledge-old-session-stopped" in output.stdout
    assert "PAIRING TOKEN" not in output.stdout
    assert journal.load(tx.transaction_id).state == "prepared"
    assert len(journal.history(tx.transaction_id)) == 1


@pytest.mark.parametrize("last_state", ["prepared", "queue_intent", "queued", "delivered", "plugin_succeeded", "unknown"])
def test_audit_reports_all_uncertain_states_without_modifying_history(roots, last_state):
    backups, journal = roots
    tx = journal.create(operation="restore", backup_id=str(uuid4()))
    if last_state != "prepared":
        journal.append(tx.transaction_id, "queue_intent")
    if last_state in {"queued", "delivered", "plugin_succeeded"}:
        journal.append(tx.transaction_id, "queued", request_id=str(uuid4()))
    if last_state in {"delivered", "plugin_succeeded"}:
        journal.append(tx.transaction_id, "delivered")
    if last_state == "plugin_succeeded":
        journal.append(tx.transaction_id, "plugin_succeeded", observed_sha256=ORIGINAL_SHA256)
    if last_state == "unknown":
        journal.append(tx.transaction_id, "unknown", reason="session_closed")
    before = journal.history(tx.transaction_id)
    output = audit(backups, journal)
    assert output.returncode == 0, output.stderr
    assert f"| state: {last_state}" in output.stdout
    assert "unresolved: 1" in output.stdout
    assert journal.history(tx.transaction_id) == before


def test_audit_only_shows_unresolved_when_multiple_transactions(roots):
    backups, journal = roots
    completed = verified_transaction(journal)
    pending = journal.create(operation="restore", backup_id=str(uuid4()))
    result = audit(backups, journal)
    assert result.returncode == 0, result.stderr
    assert "Transactions examined: 2 | unresolved: 1" in result.stdout
    assert pending.transaction_id in result.stdout
    assert completed.transaction_id not in result.stdout


def test_audit_rejects_corrupted_journal_instead_of_auto_clearing(roots):
    backups, journal = roots
    tx = journal.create(operation="apply", backup_id=str(uuid4()))
    (journal.root / tx.transaction_id / "0000.json").write_text("not-json", encoding="utf-8")
    output = audit(backups, journal)
    assert output.returncode != 0
    assert "No unresolved journal transactions" not in output.stdout


def test_audit_rejects_missing_backup_directory_without_creating_it(roots):
    backups, journal = roots
    backups.rmdir()
    result = audit(backups, journal)
    assert result.returncode != 0
    assert not backups.exists()
