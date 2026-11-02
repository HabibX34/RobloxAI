# ============================================================================
# ROBLOXAI | STEP 18.5H2.1 OFFLINE GENERATOR CLI TESTS
# File: server/tests/test_scoped_plugin_h21_upgrade_cli.py
# Version: 0.1.0
# Purpose: CLI refuses any write-capable or Studio-affecting action.
# ============================================================================
from __future__ import annotations
import pytest
from try_scoped_plugin_h21_upgrade import main


@pytest.mark.parametrize('flag',[
    '--production-write','--queue','--apply','--reconcile','--rollback','--install-plugin',
])
def test_unsafe_actions_denied_before_root_access(flag,capsys,tmp_path):
    assert main([flag,'--repository-root',str(tmp_path)]) == 2
    assert 'H2.1 DENIED' in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('action',['--check','--generate-h21-plugin'])
def test_missing_h2_file_fails_closed(action,capsys,tmp_path):
    assert main([action,'--repository-root',str(tmp_path)]) == 2
    assert 'H2.1 UPGRADE BLOCKED' in capsys.readouterr().out


def test_no_unsafe_argument_supported():
    with pytest.raises(SystemExit):
        main(['--write-source'])


def test_check_and_generate_are_exclusive():
    with pytest.raises(SystemExit):
        main(['--check','--generate-h21-plugin'])
