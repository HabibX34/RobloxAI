# ============================================================================
# ROBLOXAI | STEP 18.5H1 OFFLINE SESSION DEMONSTRATOR CLI TESTS
# File: server/tests/test_studio_pending_epoch_cli.py
# Version: 0.1.0
# Purpose: Confirm default-deny CLI and all synthetic invalidation scenarios.
# ============================================================================
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
import pytest

CLI=Path(__file__).resolve().parents[1]/'try_studio_pending_epoch.py'


def invoke(*args):
    return subprocess.run([sys.executable,str(CLI),*args],capture_output=True,text=True,
                          timeout=10,check=False)


def test_missing_optin_refused():
    r=invoke()
    assert r.returncode==2 and 'explicit --demo required' in r.stdout

@pytest.mark.parametrize('flag',['--production-write','--studio-apply','--requeue','--reconcile'])
def test_unsafe_commands_refused(flag):
    for args in ((flag,),('--demo',flag)):
        r=invoke(*args)
        assert r.returncode==2 and 'H1 DENIED' in r.stdout
        assert 'Traceback' not in r.stderr

@pytest.mark.parametrize('scenario',['disconnect','restart','replay','expired','wrong-place'])
@pytest.mark.parametrize('target',['A','B'])
def test_offline_scenarios_are_nonexecuting(scenario,target):
    r=invoke('--demo','--scenario',scenario,'--target',target)
    assert r.returncode==0,(r.stdout,r.stderr)
    assert r.stdout.startswith('OFFLINE H1:')
    assert 'Traceback' not in r.stderr
    assert 'TOKEN:' not in r.stdout and 'epoch_id' not in r.stdout
    assert 'write permitted' not in r.stdout.lower()


def test_invalid_target_refused_before_any_work():
    r=invoke('--demo','--target','C')
    assert r.returncode!=0 and 'invalid choice' in r.stderr


def test_no_network_or_studio_dependency_imported():
    source=CLI.read_text('utf-8')
    for x in ('LocalScopedCASTransport','LocalStudioBridgeServer','StudioInspector',
              'ScriptEditorService','http.server','urllib.request','requests.post'):
        assert x not in source
