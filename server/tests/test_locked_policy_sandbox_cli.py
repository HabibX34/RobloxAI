# ============================================================================
# ROBLOXAI | STEP 18.5B HUMAN-ONLY LOCKED SANDBOX CLI TESTS
# File: server/tests/test_locked_policy_sandbox_cli.py
# Version: 0.1.0
# Purpose: Require distinct private OS lock root, fixed fixture, explicit
#          opt-in, and two approvals; never expose arbitrary Studio writes.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest

SERVER = Path(__file__).resolve().parents[1]
CLI = SERVER/'try_locked_policy_sandbox.py'


def roots(root):
    folders=[]
    for name in ('backups','journals','policy','locks'):
        p=root/name;p.mkdir()
        folders.append(p)
    return ['--backup-dir',str(folders[0]),'--journal-dir',str(folders[1]),
            '--policy-dir',str(folders[2]),'--lock-dir',str(folders[3])]


def run(*args, input_text='status\nexit\n', timeout=15):
    return subprocess.run([sys.executable,str(CLI),*map(str,args)],cwd=SERVER,
                          capture_output=True,text=True,input=input_text,timeout=timeout)


def test_cli_help_documents_exact_lock_and_sandbox():
    p=run('--help')
    assert p.returncode==0
    assert '--lock-dir' in p.stdout
    assert '--enable-sandbox-policy' in p.stdout
    assert '--operation' in p.stdout
    assert '--source' not in p.stdout and '--target' not in p.stdout


def test_cli_default_deny_and_no_side_effect(tmp_path):
    flags=roots(tmp_path)
    p=run('--operation','apply',*flags,'--read-port','0','--lab-port','0')
    assert p.returncode==0,p.stderr
    assert 'LAB POLICY: BLOCKED' in p.stdout
    assert 'Exact-target OS lock held: False' in p.stdout
    assert 'General RobloxAI Studio writes remain disabled' in p.stdout
    for name in ('backups','journals','policy','locks'):
        assert list((tmp_path/name).iterdir())==[]


def test_cli_opt_in_does_not_grant_unapproved_source_change(tmp_path):
    p=run('--operation','apply',*roots(tmp_path),'--enable-sandbox-policy',
          '--read-port','0','--lab-port','0',input_text='prepare\nqueue\nexit\n')
    assert p.returncode==0,p.stderr
    assert 'Run preview and both reviews first' in p.stdout
    assert 'Run preview/approve/prepare first' in p.stdout
    assert list((tmp_path/'journals').iterdir())==[]


def test_invalid_lock_directory_rejected_before_network(tmp_path):
    flags=roots(tmp_path)
    flags[-1]=str(tmp_path/'missing')
    p=run('--operation','apply',*flags,'--read-port','0','--lab-port','0')
    assert p.returncode!=0
    assert 'private_lock_directory_must_preexist_without_symlink' in p.stderr
    assert not (tmp_path/'locks'/'.git').exists()


def test_lock_store_cannot_equal_backup_or_journal_or_policy(tmp_path):
    base=roots(tmp_path)
    for path in (base[1],base[3],base[5]):
        flags=base[:]
        flags[-1]=path
        p=run('--operation','apply',*flags,'--read-port','0','--lab-port','0')
        assert p.returncode!=0
        assert 'lock directory must differ' in p.stderr


@pytest.mark.parametrize('extra',[('--source','return {}'),('--target','ServerScriptService/X'),
                                  ('--operation','delete'),('--model','auto')])
def test_arbitrary_source_target_model_and_operations_forbidden(tmp_path,extra):
    p=run('--operation','apply',*roots(tmp_path),*extra)
    assert p.returncode!=0


def test_cli_inspection_and_no_normal_plugin_write(tmp_path):
    source=CLI.read_text()
    assert 'LockedSandboxTransaction' in source
    assert 'StudioTargetLock' in source
    assert 'ctrl.close()' in source
    assert 'UpdateSourceAsync' not in source
    assert 'PolicyBoundSandboxSession' in source


def test_lock_directory_inside_git_rejected(tmp_path):
    (tmp_path/'.git').mkdir()
    flags=roots(tmp_path)
    p=run('--operation','apply',*flags,'--read-port','0','--lab-port','0')
    assert p.returncode!=0
    assert 'lock_directory_must_be_outside_git_and_symlinks' in p.stderr
