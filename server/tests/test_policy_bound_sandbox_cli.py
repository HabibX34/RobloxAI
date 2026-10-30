# ============================================================================
# ROBLOXAI | STEP 18.4 POLICY-BOUND FIXED SANDBOX CLI TESTS
# File: server/tests/test_policy_bound_sandbox_cli.py
# Version: 0.1.2
# Purpose: Verify the human-only CLI defaults to policy deny and never
#          supplies general Studio source/target or network mutation routes.
# ============================================================================

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


SERVER = Path(__file__).resolve().parents[1]
CLI = SERVER / 'try_policy_bound_sandbox.py'


def invoke(*flags, input_text='status\nexit\n', timeout=12):
    return subprocess.run([sys.executable, str(CLI), *map(str, flags)], cwd=SERVER,
                          input=input_text, text=True, capture_output=True, timeout=timeout)


def dirs(tmp_path):
    backup = tmp_path/'private_backup';backup.mkdir()
    journal = tmp_path/'private_journal';journal.mkdir()
    policy = tmp_path/'private_policy';policy.mkdir()
    return ('--backup-dir', backup, '--journal-dir', journal, '--policy-dir', policy)


def test_help_discloses_fixed_sandbox_only():
    run = invoke('--help')
    assert run.returncode == 0
    assert '--enable-sandbox-policy' in run.stdout
    assert '--policy-dir' in run.stdout
    assert '--operation' in run.stdout


def test_default_policy_denied_and_no_network_write_cli(tmp_path):
    run=invoke('--operation','apply',*dirs(tmp_path),'--read-port','0','--lab-port','0')
    assert run.returncode == 0, run.stderr[-300:]
    assert 'LAB POLICY: BLOCKED' in run.stdout
    assert 'All general Studio write permissions: False' in run.stdout
    assert 'General RobloxAI Studio writes remain disabled' in run.stdout


def test_enabled_lab_still_requires_two_reviews(tmp_path):
    run=invoke('--operation','apply',*dirs(tmp_path),'--enable-sandbox-policy',
               '--read-port','0','--lab-port','0',input_text='prepare\ngate\nexit\n')
    assert run.returncode == 0,run.stderr[-300:]
    assert 'LAB POLICY: ENABLED' in run.stdout
    assert 'Run preview and both reviews first' in run.stdout
    assert 'General RobloxAI Studio writes remain disabled' in run.stdout


@pytest.mark.parametrize('extra',[
    ('--operation','delete'),('--operation','Apply'),('--source','return {evil=true}'),
    ('--target','ServerScriptService/Production'),('--execute','true'),
])
def test_no_arbitrary_or_invalid_operations_supported(tmp_path, extra):
    run=invoke('--operation','apply',*dirs(tmp_path),*extra)
    assert run.returncode != 0


def test_never_autoreviews_or_autocommits(tmp_path):
    run=invoke('--operation','restore',*dirs(tmp_path),'--enable-sandbox-policy',
               '--read-port','0','--lab-port','0', input_text='authorize_action\nqueue\nexit\n')
    assert run.returncode == 0
    assert 'Run action_review first' in run.stdout
    assert 'Run preview/approve/prepare first' in run.stdout


def test_files_not_created_by_launch_or_exit(tmp_path):
    flags=dirs(tmp_path)
    run=invoke('--operation','apply',*flags,'--read-port','0','--lab-port','0')
    assert run.returncode == 0
    assert list((tmp_path/'private_backup').iterdir()) == []
    assert list((tmp_path/'private_journal').iterdir()) == []
    assert list((tmp_path/'private_policy').iterdir()) == []


def test_missing_private_policy_dir_blocks_before_listeners(tmp_path):
    backup=tmp_path/'backups';backup.mkdir()
    journal=tmp_path/'journal';journal.mkdir()
    run=invoke('--operation','apply','--backup-dir',backup,'--journal-dir',journal,
               '--policy-dir',tmp_path/'missing','--read-port','0','--lab-port','0')
    assert run.returncode != 0
    assert 'policy_receipt_directory_missing_or_symlink' in run.stderr


def test_policy_dir_must_differ_from_journal_and_backup(tmp_path):
    backup=tmp_path/'backups';backup.mkdir()
    journal=tmp_path/'journal';journal.mkdir()
    run=invoke('--operation','apply','--backup-dir',backup,'--journal-dir',journal,
               '--policy-dir',backup,'--read-port','0','--lab-port','0')
    assert run.returncode != 0
    assert 'must be distinct' in run.stderr


def test_existing_normal_bridge_source_is_unchanged():
    src=(SERVER.parent/'studio_plugin'/'RobloxAI_Bridge.lua').read_text()
    assert 'READ-ONLY' in src.upper()
    assert ':UpdateSourceAsync(' not in src


def test_gate_refreshes_expired_preview_before_trusted_preflight():
    text = CLI.read_text(encoding='utf-8')
    assert 'ctrl.ensure_fresh_preview()' in text
    assert "ctx['gate'].preflight(ctrl.preview_id)" in text
    assert 'preview expires' not in text.lower()  # No global preview TTL disabling.
