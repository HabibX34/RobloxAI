# ============================================================================
# ROBLOXAI | STEP 18.5G1 DEFAULT-DENY QUEUED INCIDENT CLI TESTS
# File: server/tests/test_queued_interruption_cli.py
# Version: 0.1.0
# Purpose: Deny write/requeue/reconciliation and unreviewed bridge start.
# ============================================================================
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1]/'try_queued_interruption_audit.py'


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, timeout=12)


def test_guide_has_no_runtime_imports():
    r=run('--guide')
    assert r.returncode==0
    assert 'NEVER clears quarantine' in r.stdout
    assert '190-second' in r.stdout


@pytest.mark.parametrize('flag', ('--production-write','--requeue','--reconcile'))
def test_prohibited_capabilities_always_denied(flag):
    r=run(flag)
    assert r.returncode==2 and 'BLOCKED' in r.stdout
    assert 'No write, retry, requeue or reconciliation' in r.stdout


def test_standalone_default_is_nonmutating_guide():
    r=run()
    assert r.returncode==0 and 'SAFE RUNBOOK' in r.stdout


@pytest.mark.parametrize('extra', [(),('--observe',),('--transaction', 'b'*36),('--enable-readonly-bridge',)])
def test_no_inspection_without_audit(extra):
    r=run(*extra)
    if extra:
        assert r.returncode==2 and 'BLOCKED' in r.stdout
    else:
        assert r.returncode==0


def test_audit_without_opt_in_is_denied():
    r=run('--audit')
    assert r.returncode==2 and 'Explicit isolated opt-in required' in r.stdout


@pytest.mark.parametrize('extra',[(),('--acknowledge-old-session-stopped',),('--acknowledge-old-cas-plugin-disabled',)])
def test_audit_requires_two_shutdown_attestations(extra):
    r=run('--audit','--enable-disposable-queued-audit',*extra)
    assert r.returncode==2 and 'Old writer stopped AND old scoped CAS plugin disabled' in r.stdout


def test_audit_without_exact_identity_and_roots_denied():
    r=run('--audit','--enable-disposable-queued-audit',
          '--acknowledge-old-session-stopped','--acknowledge-old-cas-plugin-disabled')
    assert r.returncode==2 and 'Exact UUID and four existing private roots required' in r.stdout


def test_observe_requires_separate_bridge_optin():
    r=run('--audit','--enable-disposable-queued-audit',
          '--acknowledge-old-session-stopped','--acknowledge-old-cas-plugin-disabled',
          '--transaction','a', '--backup-dir','x', '--journal-dir','y',
          '--policy-dir','z', '--lock-dir','w','--observe')
    assert r.returncode==2 and 'Separate explicit read-only Bridge opt-in required' in r.stdout


@pytest.mark.parametrize('port', ('0', '-1', '65536'))
def test_invalid_readonly_port_refused_before_imports(port):
    r=run('--audit','--enable-disposable-queued-audit',
          '--acknowledge-old-session-stopped','--acknowledge-old-cas-plugin-disabled',
          '--transaction','a', '--backup-dir','x', '--journal-dir','y',
          '--policy-dir','z', '--lock-dir','w', '--read-port',port)
    assert r.returncode==2 and 'Invalid read-only port' in r.stdout


def test_no_source_write_surface_in_this_cli():
    src=SCRIPT.read_text(encoding='utf-8')
    assert 'LocalScopedCASTransport' not in src
    assert 'queue_reviewed_from_local_cli' not in src
    assert '.reconcile(' not in src
    assert 'Stop-Process -Id' not in src
