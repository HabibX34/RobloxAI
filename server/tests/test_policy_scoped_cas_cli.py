# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 2 HUMAN-ONLY CLI SAFETY TESTS
# File: server/tests/test_policy_scoped_cas_cli.py
# Version: 0.1.0
# Purpose: Reject unreviewed/modeled sources, default deny and unsafe dirs.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest

SERVER = Path(__file__).resolve().parents[1]
SCRIPT = SERVER/'try_policy_scoped_cas.py'


def call(*flags, commands='status\nexit\n', timeout=15):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,flags)],
                          cwd=SERVER,input=commands,text=True,capture_output=True,timeout=timeout)


@pytest.fixture
def ctx(tmp_path):
    roots={}
    for n in ('backups','journals','policy','locks'):
        roots[n]=tmp_path/n;roots[n].mkdir()
    source=tmp_path/'proposal.lua'
    source.write_bytes(b'-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 3 }')
    args=['--target','A','--proposed-file',source,'--backup-dir',roots['backups'],
          '--journal-dir',roots['journals'],'--policy-dir',roots['policy'],'--lock-dir',roots['locks']]
    return roots, source, args


def test_help_mentions_exact_lab_only():
    run=call('--help')
    assert run.returncode==0
    assert '--enable-disposable-scoped-policy' in run.stdout
    assert '--target {A,B}' in run.stdout
    assert '--policy-dir' in run.stdout


def test_default_deny_no_local_servers_or_backups(ctx):
    roots, source, args=ctx
    result=call(*args)
    assert result.returncode==0,result.stderr
    assert 'LAB POLICY: BLOCKED' in result.stdout
    assert 'no servers, backups or transactions' in result.stdout
    assert all(not list(root.iterdir()) for root in roots.values())


def test_opt_in_still_requires_both_reviews(ctx):
    _, _, args=ctx
    run=call(*args,'--enable-disposable-scoped-policy',
             '--read-port','0',commands='prepare\nqueue\nexit\n')
    assert run.returncode==0,run.stderr[-400:]
    assert 'LAB POLICY: ENABLED' in run.stdout
    assert 'Run preview and two human reviews first' in run.stdout
    assert 'Run preview and prepare first' in run.stdout
    assert 'production Studio writes remain DISABLED' in run.stdout


@pytest.mark.parametrize('extras', [('--target','Production'),('--model-action','true'),
                                    ('--target-path','ServerScriptService/Evil'),
                                    ('--source','return true'),('--execute','yes'),
                                    ('--project','RealGame')])
def test_arbitrary_model_and_project_flags_refused(ctx,extras):
    _,_,args=ctx
    run=call(*args,*extras)
    assert run.returncode!=0


def test_wrong_scoped_port_rejected(ctx):
    _,_,args=ctx
    run=call(*args,'--scoped-port','8766','--enable-disposable-scoped-policy')
    assert run.returncode!=0
    assert '8767' in run.stderr


def test_policy_directory_missing_fails_before_listeners(ctx):
    roots, _, args=ctx
    roots['policy'].rmdir()
    run=call(*args,'--enable-disposable-scoped-policy')
    assert run.returncode!=0
    assert 'private_policy_directory_missing_or_symlink' in run.stderr


def test_policy_directory_alias_fails_before_listeners(ctx):
    roots, source, args=ctx
    args=list(args)
    args[args.index('--policy-dir')+1]=str(roots['journals'])
    run=call(*args,'--enable-disposable-scoped-policy')
    assert run.returncode!=0
    assert 'four_separate_private_directories_required' in run.stderr


def test_untrusted_source_file_symlink_refused(ctx,tmp_path):
    roots, source, args=ctx
    alias=tmp_path/'source_link.lua'
    try:alias.symlink_to(source)
    except OSError:pytest.skip('symlinks unavailable')
    args=list(args);args[args.index('--proposed-file')+1]=str(alias)
    run=call(*args,'--enable-disposable-scoped-policy')
    assert run.returncode!=0
    assert 'local_source_path_symlink_refused' in run.stderr


def test_normal_studio_bridge_still_read_only():
    bridge=(SERVER.parent/'studio_plugin'/'RobloxAI_Bridge.lua').read_text(encoding='utf-8')
    assert ':UpdateSourceAsync(' not in bridge


def test_scoped_cas_plugin_unchanged_and_studio_approval_required():
    plugin=(SERVER.parent/'studio_plugin'/'RobloxAI_Scoped_CAS_Lab.lua').read_text(encoding='utf-8')
    assert 'UpdateSourceAsync' in plugin
    assert 'studio_confirmation' in plugin
    assert 'WRITE ' in plugin


def test_cli_never_autoconfirms_or_autoexecutes():
    source=SCRIPT.read_text(encoding='utf-8')
    assert 'input("Type exact APPROVE' in source
    assert 'input("Type exact AUTHORIZE' in source
    assert 'input("Type " + phrase' in source
    assert 'Approved pending' not in source
    assert 'ScopedCASIntent.for_disposable_test(\n                        preview.target, preview.original_source, preview.proposed_source)' in source
