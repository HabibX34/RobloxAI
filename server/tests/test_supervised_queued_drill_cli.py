# ============================================================================
# ROBLOXAI | STEP 18.5G2 QUEUED DRILL DEFAULT-DENY CLI TESTS
# File: server/tests/test_supervised_queued_drill_cli.py
# Version: 0.1.0
# Purpose: Ensure guide and refusal paths do not instantiate a Studio service.
# ============================================================================
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT=Path(__file__).resolve().parents[1]/'try_supervised_queued_drill.py'


def run(*args):
    return subprocess.run([sys.executable,str(SCRIPT),*args],text=True,
                          capture_output=True,timeout=12)


def test_default_is_guide():
    r=run();assert r.returncode==0 and 'HUMAN SUPERVISION ONLY' in r.stdout


def test_guide_no_files_network_or_studio():
    r=run('--guide')
    assert r.returncode==0
    assert 'NO network, disk or Roblox Studio operation' in r.stdout
    assert 'DO NOT type Studio WRITE' in r.stdout
    assert '190-second MINIMUM' in r.stdout
    assert 'independent human review' in r.stdout
    assert 'python.exe worker' in r.stdout


@pytest.mark.parametrize('flag',('--production-write','--queue','--requeue','--reconcile','--restore','--kill-process'))
def test_every_forbidden_action_is_rejected(flag):
    r=run(flag)
    assert r.returncode==2 and 'G2 DRILL: BLOCKED' in r.stdout


@pytest.mark.parametrize('flags',[(),('--enable-offline-preflight',),('--acknowledge-isolated-disposable-place',)])
def test_preflight_requires_both_confirmations(flags):
    r=run('--preflight',*flags)
    assert r.returncode==2 and 'Explicit opt-in AND' in r.stdout


def test_preflight_requires_both_private_paths():
    r=run('--preflight','--enable-offline-preflight','--acknowledge-isolated-disposable-place')
    assert r.returncode==2 and 'private journal and lock roots required' in r.stdout


@pytest.mark.parametrize('flags',[('--journal-dir','x'),('--lock-dir','y')])
def test_one_path_is_not_enough(flags):
    r=run('--preflight','--enable-offline-preflight','--acknowledge-isolated-disposable-place',*flags)
    assert r.returncode==2 and 'private journal and lock roots required' in r.stdout


def test_cli_no_mutation_surface():
    s=SCRIPT.read_text(encoding='utf-8')
    assert 'LocalScopedCASTransport' not in s
    assert 'queue_reviewed_from_local_cli' not in s
    assert '.reconcile(' not in s
    assert 'subprocess.kill' not in s
    assert 'os.kill(' not in s
    assert 'Stop-Process -Id' not in s
    assert 'LocalStudioBridgeServer' not in s


def test_service_no_mutation_surface():
    path=SCRIPT.parent/'app/services/queued_live_supervision.py'
    s=path.read_text(encoding='utf-8')
    assert '.append(' not in s.replace('reviewed.append(', '') # no journal append
    assert '.reconcile(' not in s
    assert 'queue_reviewed' not in s
    assert 'LocalStudioBridgeServer' not in s
    assert 'Stop-Process' not in s
