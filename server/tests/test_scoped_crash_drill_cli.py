# ============================================================================
# ROBLOXAI | STEP 18.5F1 SUBPROCESS DRILL CLI SAFETY TESTS
# File: server/tests/test_scoped_crash_drill_cli.py
# Version: 0.1.0
# Purpose: Explicit opt-in; only exact A/B targets and synthetic transitions.
# ============================================================================
import subprocess
import sys
from pathlib import Path
import pytest

from app.services.scoped_crash_drill import DRILL_DIRECTORY_NAME,SCENARIOS

ROOT=Path(__file__).resolve().parents[1]

def call(tmp_path,*extra):
    root=tmp_path/DRILL_DIRECTORY_NAME
    args=[sys.executable,'-m','app.services.scoped_crash_drill','--root',str(root),
          '--target','A','--scenario','queued',*extra]
    result=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=22)
    return result,root


def test_default_deny_no_files(tmp_path):
    result,root=call(tmp_path)
    assert result.returncode==2
    assert 'CRASH DRILL: BLOCKED' in result.stdout
    assert not root.exists()


def test_opt_in_runs_real_kill(tmp_path):
    result,root=call(tmp_path,'--enable-disposable-crash-drill')
    assert result.returncode==0,result.stderr[-500:]
    assert 'ISOLATED CRASH VERIFIED:' in result.stdout
    assert 'KERNEL LOCK REACQUIRED: True' in result.stdout
    assert 'DURABLE REENTRY DENIED: True' in result.stdout
    assert 'PRODUCTION WRITES: False' in result.stdout
    assert len(list(root.glob('*/journal/*.jsonl'))) == 1


@pytest.mark.parametrize('flag', ['--production-write','--restore','--reconcile','--execute','--script','--model-source'])
def test_no_production_or_mutation_flags(tmp_path,flag):
    result,root=call(tmp_path,flag,'x','--enable-disposable-crash-drill')
    assert result.returncode != 0
    assert not root.exists()


def test_wrong_root_refused_even_with_optin(tmp_path):
    path=tmp_path/'ROBLOXAI_REAL_JOURNAL'
    args=[sys.executable,'-m','app.services.scoped_crash_drill','--root',str(path),
          '--target','A','--scenario','queued','--enable-disposable-crash-drill']
    result=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,timeout=10)
    assert result.returncode==2
    assert not path.exists()


def test_missing_or_unknown_scenario_rejected(tmp_path):
    result,root=call(tmp_path,'--scenario','verified','--enable-disposable-crash-drill')
    assert result.returncode!=0
    assert not root.exists()


def test_module_has_no_write_tool():
    import app.services.scoped_crash_drill as x
    assert not hasattr(x,'execute_write') and not hasattr(x,'rollback')
