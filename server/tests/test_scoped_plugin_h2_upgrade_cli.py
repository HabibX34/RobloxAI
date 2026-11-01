# ============================================================================
# ROBLOXAI | H2 SCOPED PLUGIN UPGRADE CLI TESTS
# File: server/tests/test_scoped_plugin_h2_upgrade_cli.py
# Version: 0.1.0
# Purpose: Default-deny CLI is source only, not a live Studio transport.
# ============================================================================
from __future__ import annotations

import pytest
from try_scoped_plugin_h2_upgrade import main


@pytest.mark.parametrize('flag', ['--production-write', '--queue', '--apply', '--reconcile', '--rollback', '--install-plugin'])
def test_forbidden_actions_denied(capsys, flag):
    assert main([flag])==2
    assert 'H2 DENIED' in capsys.readouterr().out


@pytest.mark.parametrize('flag', ['--check','--generate-h2-plugin'])
def test_missing_repository_is_fail_closed(capsys,tmp_path,flag):
    assert main([flag,'--repository-root',str(tmp_path)])==2
    assert 'H2 UPGRADE BLOCKED' in capsys.readouterr().out


def test_default_is_check_and_no_file_writes(capsys,tmp_path):
    assert main(['--repository-root',str(tmp_path)])==2
    assert list(tmp_path.iterdir())==[]


def test_unknown_args_rejected():
    with pytest.raises(SystemExit):
        main(['--write-source'])


def test_exclusive_check_and_generate():
    with pytest.raises(SystemExit):
        main(['--check','--generate-h2-plugin'])


def test_bad_empty_path_fails_closed(capsys):
    assert main(['--repository-root','/no-such-place'])==2


def test_unsafe_action_never_reads_file(capsys,tmp_path):
    assert main(['--production-write','--repository-root',str(tmp_path)])==2
    assert list(tmp_path.iterdir())==[]
