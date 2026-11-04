# ============================================================================
# ROBLOXAI | STEP 18.5 NEXT V2 DESIGN CLI TESTS
# File: server/tests/test_v2_live_protocol_design_cli.py
# Version: 0.1.0
# Purpose: Verify a concrete read-only design report and rejected live options.
# ============================================================================
import json
from pathlib import Path
import subprocess
import sys
import pytest
CLI = Path(__file__).resolve().parents[1] / 'try_v2_live_protocol_design.py'


@pytest.mark.parametrize('args', [[], ['--pretty']])
def test_real_cli_from_unrelated_directory(tmp_path, args):
    result = subprocess.run([sys.executable, str(CLI), *args], cwd=tmp_path,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0 and result.stderr == ''
    report = json.loads(result.stdout)
    assert report['design_checks_passed'] is True
    assert report['production_writes_enabled'] is False
    assert report['live_implementation_ready'] is False


@pytest.mark.parametrize('flag', ['--serve', '--enable', '--queue', '--journal',
                                  '--input', '--approve', '--install-plugin'])
def test_operational_flags_are_not_supported(flag):
    result = subprocess.run([sys.executable, str(CLI), flag],
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 2 and result.stdout == ''
