# ============================================================================
# ROBLOXAI | DIRECT WINDOWS PYTHON RUNNER CONTRACT TESTS
# File: server/tests/test_robloxai_python_process_runner.py
# Version: 0.1.1
# Purpose: Check pinned single-interpreter process runner's non-writing guards.
# Security: Tests never start/stop a real dispatcher or contact Roblox Studio.
# ============================================================================

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


RUNNER = Path(__file__).resolve().parents[1] / 'RobloxAI-Python.ps1'


def script_text() -> str:
    return RUNNER.read_text(encoding='utf-8')


def test_pinned_absolute_python_no_py_launcher_execution():
    source = script_text()
    assert 'ROBLOXAI_PYTHON' in source
    assert '[System.IO.Path]::IsPathRooted($PythonExe)' in source
    assert 'sys.executable' in source
    assert '& $PythonExe @cliArgs' in source
    assert "'-u', $trustedCli" in source
    assert 'Start-Process' not in source
    assert '& py ' not in source


def test_only_explicit_launch_with_clear_journal():
    source = script_text()
    assert "if (-not $PermitLaunch)" in source
    assert "if ($startManaged.Count -ne 0 -or $startLegacy.Count -ne 0)" in source
    assert "if ([string]::IsNullOrWhiteSpace($ProposedFile))" in source
    assert 'unresolved:\\s+0' in source
    assert 'Refuse \'Unresolved scoped journal transactions;' in source


def test_stop_revalidates_identity_and_requires_human_phrase():
    source = script_text()
    assert "if (-not $PermitStop)" in source
    assert 'Read-Host "To terminate exactly this worker' in source
    assert 'STOP $candidatePid $Target' in source
    assert '$fresh = @(Find-ManagedWorkers)' in source
    assert '$candidateCreated' in source
    assert 'Worker identity changed during confirmation' in source
    assert source.count('Stop-Process') == 1


def test_no_lock_deletion_or_studio_source_mutation():
    source = script_text()
    assert 'Remove-Item' not in source
    assert 'UpdateSourceAsync' not in source
    assert 'Set-Content' not in source
    assert 'Out-File' not in source
    assert 'WriteAllText' not in source
    assert '--production-write' not in source


def test_disposable_cli_only_and_audit_uses_same_python():
    source = script_text()
    assert "'try_trusted_scoped_dispatch.py'" in source
    assert "'try_scoped_cas_lab.py'" in source
    assert '--enable-disposable-trusted-dispatch' in source
    assert "& $PythonExe -u $auditCli --audit" in source
    assert "[ValidateSet('A', 'B')]" in source


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows PowerShell parser is only present on Windows')
def test_windows_powershell_parser_accepts_script():
    powershell = shutil.which('powershell.exe') or shutil.which('powershell')
    if not powershell:
        pytest.skip('Windows PowerShell unavailable')
    code = (
        '$tokens=$null;$errors=$null;'
        '[System.Management.Automation.Language.Parser]::ParseFile('
        '$env:ROBLOXAI_PROCESS_RUNNER_PS1,[ref]$tokens,[ref]$errors)|Out-Null;'
        'if($errors.Count -gt 0){'
        '$errors|ForEach-Object{Write-Output $_.Message};exit 2}'
    )
    env = dict(os.environ)
    env['ROBLOXAI_PROCESS_RUNNER_PS1'] = str(RUNNER)
    result = subprocess.run(
        [powershell, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', code],
        env=env, capture_output=True, text=True, timeout=20, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_status_has_action_local_strictmode_safe_variables():
    source = script_text()
    start = source.index("if ($Action -eq 'status') {")
    end = source.index("if ($Action -eq 'audit') {", start)
    status = source[start:end]
    assert '$statusManaged = @(Find-ManagedWorkers)' in status
    assert '$statusLegacy = @(Find-LegacyWorkers)' in status
    assert '$statusManaged.Count' in status
    assert '$statusLegacy.Count' in status
    assert '$allManaged' not in source
    assert 'Stop-Process' not in status
    assert '& $PythonExe -u $trustedCli' not in status


def test_start_and_stop_worker_variables_are_action_scoped():
    source = script_text()
    start = source.index("if ($Action -eq 'start') {")
    stop = source.index("if ($Action -eq 'stop') {", start)
    assert '$startManaged = @(Find-ManagedWorkers -AnyTarget)' in source[start:stop]
    assert '$startLegacy = @(Find-LegacyWorkers)' in source[start:stop]
    assert '$stopWorkers = @(Find-ManagedWorkers)' in source[stop:]
    assert '$stopWorkers.Count' in source[stop:]


@pytest.mark.skipif(sys.platform != 'win32', reason='Read-only CIM status integration is Windows-only')
def test_windows_status_action_runs_under_strictmode_without_undefined_variables():
    powershell = shutil.which('powershell.exe') or shutil.which('powershell')
    if not powershell:
        pytest.skip('Windows PowerShell unavailable')
    if Path(sys.executable).name.casefold() != 'python.exe':
        pytest.skip('Only pinned concrete python.exe is accepted')
    env = dict(os.environ)
    # Safe environment fallback: runner requires LOCALAPPDATA but does not mutate it.
    if not env.get('LOCALAPPDATA'):
        pytest.skip('LOCALAPPDATA unavailable')
    result = subprocess.run(
        [powershell, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
         '-File', str(RUNNER), '-Action', 'status', '-Target', 'A',
         '-PythonExe', sys.executable],
        env=env, capture_output=True, text=True, errors='replace', timeout=25, check=False,
    )
    transcript = result.stdout + '\n' + result.stderr
    assert result.returncode == 0, transcript
    assert 'Matching managed worker count:' in transcript, transcript
    assert 'Legacy/unmanaged launcher or worker count:' in transcript, transcript
    assert 'No worker was started or stopped; no lock was touched.' in transcript
