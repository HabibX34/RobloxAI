# ============================================================================
# ROBLOXAI | V2 HOST BINDING HTTP AND CLI REGRESSION
# File: server/tests/test_v2_host_binding_http.py
# Version: 0.1.0
# Purpose: Exercise bound integration through real loopback and default CLI.
# ============================================================================
import json
from pathlib import Path
import subprocess
import sys
import pytest
from try_v2_host_binding import self_test


def test_bound_http_disconnect_and_restart():
    report=self_test()
    assert report['disconnect_revoked'] and report['durable_context_correlated']
    assert report['commands_enabled'] is False and report['lease_granted'] is False


def test_default_and_self_test_from_unrelated_directory(tmp_path):
    cli=Path(__file__).resolve().parents[1]/'try_v2_host_binding.py'
    for args in ([],['--self-test']):
        result=subprocess.run([sys.executable,str(cli),*args],cwd=tmp_path,capture_output=True,text=True,timeout=15)
        assert result.returncode==0,result.stdout+result.stderr
        if args:assert json.loads(result.stdout)['restart_quarantine_observed']
        else:assert 'DISABLED' in result.stdout


@pytest.mark.parametrize('flag',['--serve','--write','--journal','--install','--resolve'])
def test_no_live_or_recovery_flags(flag):
    cli=Path(__file__).resolve().parents[1]/'try_v2_host_binding.py'
    result=subprocess.run([sys.executable,str(cli),flag],capture_output=True,text=True,timeout=10)
    assert result.returncode==2
