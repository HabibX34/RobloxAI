# ============================================================================
# ROBLOXAI | STEP 18.5E1 NON-EXECUTING AUDIT CLI TESTS
# File: server/tests/test_production_boundary_audit_cli.py
# Version: 0.1.0
# Purpose: Prove production write route cannot be enabled by flags or identity.
# ============================================================================
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'try_production_boundary_audit.py'


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str,args)],
                          cwd=SCRIPT.parent,capture_output=True,text=True,timeout=10)


def test_help_only_advertises_inert_operations():
    result=run('--help')
    assert result.returncode == 0
    assert '--identity-check' in result.stdout
    assert '--rollback-assess' in result.stdout
    assert '--recovery-assess' in result.stdout


def test_production_write_flag_always_denied_even_with_synthetic_ids():
    result=run('--production-write','--identity-check','--universe-id','123','--place-id','456',
               '--reported-universe-id','123','--reported-place-id','456')
    assert result.returncode==2
    assert 'PRODUCTION WRITES: BLOCKED' in result.stdout


def test_matching_plugin_identity_never_enables_production():
    result=run('--identity-check','--universe-id','123','--place-id','456',
               '--reported-universe-id','123','--reported-place-id','456')
    assert result.returncode==0
    assert 'STUDIO IDENTITY: blocked' in result.stdout
    assert 'INDEPENDENTLY ATTESTED: False' in result.stdout
    assert 'PRODUCTION WRITES ENABLED: False' in result.stdout


def test_no_identity_claim_fails_closed():
    result=run('--identity-check','--universe-id','123','--place-id','456')
    assert result.returncode==0
    assert 'no_studio_identity_observation' in result.stdout


def test_mismatched_identity_fails_closed():
    result=run('--identity-check','--universe-id','123','--place-id','456',
               '--reported-universe-id','123','--reported-place-id','789')
    assert result.returncode==0
    assert 'studio_identity_claim_mismatch' in result.stdout


@pytest.mark.parametrize('opts', [('--identity-check',),
                                  ('--identity-check','--universe-id','123'),
                                  ('--identity-check','--universe-id','123','--place-id','456',
                                   '--reported-universe-id','123')])
def test_incomplete_identity_fails_closed(opts):
    r=run(*opts)
    assert r.returncode==2


def test_unknown_api_flags_rejected():
    for name in ('--enable-production-writes','--model-source','--studio-execute','--apply'):
        assert run(name).returncode != 0


def test_offline_audit_requires_all_private_roots():
    result=run('--transaction','37dfd298-5de6-4234-a954-8beb96648b2d')
    assert result.returncode==2
    assert 'all four off-Git private directories' in result.stdout


def test_rollback_assessment_requires_tx_and_hash():
    assert run('--rollback-assess').returncode==2
    assert run('--rollback-assess','--transaction','37dfd298-5de6-4234-a954-8beb96648b2d').returncode==2


def test_cli_does_not_import_studio_write_tools_or_start_listeners():
    script=SCRIPT.read_text(encoding='utf-8')
    for forbidden in ['UpdateSourceAsync', 'LocalScopedCASTransport', 'LocalStudioBridgeServer',
                      'queue_reviewed_from_local_cli', '.queue(', 'requests.post(',
                      'server.start(', 'studio.connect(']:
        assert forbidden not in script, forbidden
    assert 'StudioTargetLock' in script
    assert 'with ExitStack()' in script


def test_invalid_identity_with_bool_like_arguments_denied():
    assert run('--identity-check','--universe-id','True','--place-id','123').returncode!=0
