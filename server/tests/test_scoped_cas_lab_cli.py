# ============================================================================
# ROBLOXAI | STEP 18.5C PHASE 1 LOCAL CLI SAFETY TESTS
# File: server/tests/test_scoped_cas_lab_cli.py
# Version: 0.1.0
# ============================================================================
from pathlib import Path
import subprocess
import sys
import json

import pytest

SCRIPT=Path(__file__).resolve().parents[1]/'try_scoped_cas_lab.py'

def run_cli(*args):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],capture_output=True,text=True,timeout=12,cwd=SCRIPT.parent)

@pytest.fixture
def dirs(tmp_path):
    roots=[tmp_path/n for n in ['backups','journals','locks']]
    for p in roots:p.mkdir()
    text=tmp_path/'proposal.lua'
    text.write_bytes(b'-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 7 }')
    return roots,text


def args(roots):
    return ['--backup-dir',roots[0],'--journal-dir',roots[1],'--lock-dir',roots[2]]


def test_help_has_bounded_modes():
    out=run_cli('--help')
    assert out.returncode==0
    assert '--target {A,B}' in out.stdout
    assert '--enable-disposable-scoped-lab' in out.stdout
    assert '--audit' in out.stdout and '--recover' in out.stdout


def test_default_deny_never_starts_listeners_or_writes(dirs):
    roots,source=dirs
    out=run_cli('--target','A','--proposed-file',source,*args(roots))
    assert out.returncode==0
    assert 'LAB WRITE POLICY: BLOCKED' in out.stdout
    assert list(roots[0].iterdir())==[]
    assert list(roots[1].iterdir())==[]
    assert list(roots[2].iterdir())==[]


def test_offline_audit_has_no_token_and_no_server(dirs):
    roots,_=dirs
    out=run_cli('--audit',*args(roots))
    assert out.returncode==0
    assert 'Transactions: 0 | unresolved: 0' in out.stdout
    assert 'TOKEN' not in out.stdout

@pytest.mark.parametrize('flag', ['--source','--target-path','--script','--model-action','--project'])
def test_no_arbitrary_target_or_model_arguments(dirs,flag):
    roots,source=dirs
    out=run_cli('--target','A','--proposed-file',source,flag,'Important',*args(roots))
    assert out.returncode!=0
    assert 'unrecognized arguments' in out.stderr


def test_recover_requires_explicit_ack(dirs):
    roots,_=dirs
    out=run_cli('--recover','12345678-1234-4234-8234-123456789abc',*args(roots))
    assert out.returncode!=0
    assert '--acknowledge-old-session-stopped' in out.stderr


def test_missing_proposed_file_rejected(dirs):
    roots,_=dirs
    out=run_cli('--target','A',*args(roots))
    assert out.returncode!=0
    assert '--proposed-file' in out.stderr


def test_root_must_preexist(dirs):
    roots,source=dirs
    root=roots[0]/'missing'
    out=run_cli('--audit','--backup-dir',root,'--journal-dir',roots[1],'--lock-dir',roots[2])
    assert out.returncode!=0
    assert not root.exists()


def test_executable_sources_cannot_be_fetched_by_http():
    content=SCRIPT.read_text()
    assert 'http://' not in content and 'requests.get' not in content
    assert 'Path(args.proposed_file)' not in content or '_source(args.proposed_file)' in content
    assert 'model' not in ' '.join(['--model','--llm']) or '--model-action' not in content


def test_no_source_bundled_in_journal():
    code=(SCRIPT.parent/'app'/'services'/'scoped_cas_lab_journal.py').read_text()
    assert '"expected_source"' not in code and '"proposed_source"' not in code
