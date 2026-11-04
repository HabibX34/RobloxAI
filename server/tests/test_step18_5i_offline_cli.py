# ============================================================================
# ROBLOXAI | STEP 18.5I OFFLINE CLI REGRESSION
# File: server/tests/test_step18_5i_offline_cli.py
# Version: 0.1.0
# Purpose: Verify JSON, exit codes, cwd independence and rejected operational flags.
# ============================================================================
import json
from pathlib import Path
import shutil
import subprocess
import sys
import pytest
ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / 'server/try_step18_5i_acceptance.py'


def run(*args, cwd=None, cli=CLI):
    return subprocess.run([sys.executable, str(cli), *args], cwd=cwd,
                          text=True, capture_output=True, timeout=20)


@pytest.mark.parametrize('pretty', [False, True])
def test_success_json_from_unrelated_directory(tmp_path, pretty):
    result = run(*(['--pretty'] if pretty else []), cwd=tmp_path)
    assert result.returncode == 0 and result.stderr == ''
    report = json.loads(result.stdout)
    assert report['offline_checks_passed'] is True
    assert report['production_writes_enabled'] is False and report['step18_complete'] is False


@pytest.mark.parametrize('flag', ['--serve-shadow', '--queue', '--production-write',
                                  '--journal', '--input', '--output', '--run-tests'])
def test_operational_or_input_flags_rejected(flag):
    result = run(flag)
    assert result.returncode == 2 and result.stdout == ''


def test_partial_install_fails_closed_with_json(tmp_path):
    server = tmp_path / 'server'
    (server / 'offline_checks').mkdir(parents=True)
    for name in ('__init__.py', 'step18_5i_manifest.py', 'step18_5i_acceptance.py'):
        shutil.copyfile(CLI.parent / 'offline_checks' / name,
                        server / 'offline_checks' / name)
    shutil.copyfile(CLI, server / CLI.name)
    result = run(cli=server / CLI.name)
    assert result.returncode == 1 and result.stderr == ''
    report = json.loads(result.stdout)
    assert report['candidate_status'] == 'blocked_source_integrity'
    assert report['offline_checks_passed'] is False
