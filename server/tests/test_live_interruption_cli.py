# ============================================================================
# ROBLOXAI | STEP 18.5F2 SUPERVISED LIVE INTERRUPTION CLI SAFETY TESTS
# File: server/tests/test_live_interruption_cli.py
# Version: 0.1.0
# ============================================================================
from pathlib import Path
import subprocess
import sys
import pytest

SCRIPT=Path(__file__).resolve().parents[1]/'try_live_interruption_audit.py'


def call(*args):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],
                          cwd=SCRIPT.parent,text=True,capture_output=True,timeout=12)


def test_help():
    p=call('--help')
    assert p.returncode==0 and '--audit' in p.stdout and '--observe' in p.stdout


@pytest.mark.parametrize('scenario',('prepared','queued'))
def test_guide_is_readonly(scenario):
    p=call('--guide','--scenario',scenario)
    assert p.returncode==0
    assert 'NO' not in p.stderr
    assert 'Stop-Process' in p.stdout and 'Production/model writes: False' in p.stdout


def test_guide_rejects_transaction_target():
    assert call('--guide','--transaction','not-a-uuid').returncode==2


def test_guide_observe_rejected():
    assert call('--guide','--observe').returncode==2


def test_audit_without_optin_denied():
    p=call('--audit')
    assert p.returncode==2 and 'explicit opt-in' in p.stdout


def test_ack_required():
    p=call('--audit','--enable-disposable-interruption-audit')
    assert p.returncode==2 and 'stop old writer' in p.stdout


def test_directories_required():
    p=call('--audit','--enable-disposable-interruption-audit',
           '--acknowledge-old-session-stopped')
    assert p.returncode==2 and 'four private directories' in p.stdout


def test_readonly_bridge_requires_extra_optin():
    p=call('--audit','--enable-disposable-interruption-audit',
           '--acknowledge-old-session-stopped','--transaction','test',
           '--backup-dir','a','--journal-dir','b','--policy-dir','c','--lock-dir','d',
           '--observe')
    assert p.returncode==2 and 'read-only Bridge opt-in' in p.stdout


def test_production_write_is_denied_first():
    p=call('--production-write')
    assert p.returncode==2 and 'PRODUCTION WRITES: BLOCKED' in p.stdout


@pytest.mark.parametrize('flag',('--write','--rollback','--restore','--execute','--model-action',
                                 '--enable-general-writes','--source','--scoped-port',
                                 '--studio-approve','--reconcile','--kill-process'))
def test_arbitrary_mutation_flags_are_unknown(flag):
    assert call(flag,'true').returncode!=0


def test_no_mutation_transport_or_journal_append_in_cli():
    source=SCRIPT.read_text(encoding='utf-8')
    for forbidden in ('LocalScopedCASTransport','queue_reviewed_from_local_cli',
                      'journal.reconcile(', 'journal.append(', 'Stop-Process -Id 0',
                      'proc.kill(', 'subprocess.Popen(', 'UpdateSourceAsync'):
        assert forbidden not in source
    assert 'with lock:' in source
    assert 'LocalStudioBridgeServer' in source


def test_both_modes_cannot_be_used_together():
    assert call('--guide','--audit').returncode==2
