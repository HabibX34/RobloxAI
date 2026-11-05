# ============================================================================
# ROBLOXAI | CONNECTION PEER SOURCE INTEGRITY AND STATIC GUARDS
# File: server/tests/test_v2_connection_peer_source.py
# Version: 0.1.0
# Purpose: Pin disabled source and explicit-copy delta; constrain peer capabilities.
# Notes: Text inspection only. These tests do not execute or compile Luau.
# ============================================================================
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import pytest
import try_v2_connection_peer_source as checker


def test_reviewed_disabled_bytes_and_only_enabled_delta(tmp_path):
    raw=checker.checked_bytes()
    out=tmp_path/'lab.lua'
    result=checker.create_lab_copy(out)
    assert out.read_bytes()==raw.replace(checker.DISABLED,checker.ENABLED)
    assert result==sha256(out.read_bytes()).hexdigest()
    with pytest.raises(FileExistsError):checker.create_lab_copy(out)
    assert checker.checked_bytes()==raw


def test_crlf_normalization_is_explicit(tmp_path):
    source=tmp_path/'disabled.lua'
    source.write_bytes(checker.checked_bytes().replace(b'\n',b'\r\n'))
    assert checker.checked_bytes(source)==checker.checked_bytes()


@pytest.mark.parametrize('change',[b'-- extra\n',b'local ENABLE_CONNECTION_PEER = true\n',b''])
def test_source_drift_or_empty_refuses_copy(tmp_path,change):
    source=tmp_path/'drift.lua';source.write_bytes(change)
    with pytest.raises(ValueError):checker.create_lab_copy(tmp_path/'out.lua',source)
    assert not (tmp_path/'out.lua').exists()


def test_symlink_destination_refused(tmp_path):
    target=tmp_path/'real';target.mkdir()
    link=tmp_path/'link'
    try:link.symlink_to(target,target_is_directory=True)
    except OSError:pytest.skip('symlink creation unavailable to this Windows user')
    with pytest.raises(ValueError):checker.create_lab_copy(link/'out.lua')
    assert not list(target.iterdir())


def test_checker_cli_default_is_offline_and_no_copy(tmp_path):
    result=subprocess.run([sys.executable,str(Path(checker.__file__))],cwd=tmp_path,
        capture_output=True,text=True,timeout=10)
    report=json.loads(result.stdout)
    assert result.returncode==0 and report['source_matches']
    assert report['copy_created'] is False and report['plugin_installed'] is False
    assert report['luau_execution_verified'] is False and not list(tmp_path.iterdir())


def test_checker_cli_explicit_copy_then_refuses_overwrite(tmp_path):
    destination=tmp_path/'lab.lua'
    args=[sys.executable,str(Path(checker.__file__)),'--make-lab-copy',str(destination)]
    first=subprocess.run(args,capture_output=True,text=True,timeout=10)
    assert first.returncode==0 and json.loads(first.stdout)['copy_created']
    before=destination.read_bytes()
    second=subprocess.run(args,capture_output=True,text=True,timeout=10)
    assert second.returncode==1 and destination.read_bytes()==before


@pytest.fixture
def code():return checker.checked_bytes().decode()


def test_only_fixed_loopback_and_four_routes(code):
    assert re.findall(r'game:GetService\("([^"]+)"\)',code)==['HttpService']
    assert code.count('HttpService:RequestAsync(')==1
    assert '"http://127.0.0.1:"..tostring(PORT)..path' in code and 'local PORT = 8769' in code
    assert set(re.findall(r'"(/v2/[a-z]+)"',code))=={'/v2/pair','/v2/poll','/v2/probe','/v2/disconnect'}
    assert 'GetSetting' not in code and 'SetSetting' not in code


@pytest.mark.parametrize('forbidden',[
    'ScriptEditorService','UpdateSourceAsync','GetEditorSource','Source =',
    'loadstring(', 'require(', 'InsertService','Selection','ChangeHistoryService',
    'GetDescendants(', 'GetChildren(', 'PlaceId','GameId','workspace',
    'print(', 'warn(', 'GetAsync(', 'PostAsync(', 'HttpGet(',
])
def test_no_source_execution_target_discovery_or_payload_logging(code,forbidden):
    assert forbidden not in code


def test_disabled_network_guard_and_serialized_no_retry_path(code):
    assert 'local ENABLE_CONNECTION_PEER = false' in code
    assert 'if not ENABLE_CONNECTION_PEER or not running then return nil,nil end' in code
    assert 'if not running or busy or spent then return end' in code
    assert 'spent, busy = true, true' in code and 'spent = false' not in code
    assert 'if running and session and context and not busy then' in code
    assert 'local ticket = generation' in code and 'if not alive(ticket) then return end' in code
    assert 'generation = generation + 1' in code and 'plugin.Unloading:Connect' in code


def test_strict_reply_shape_context_sequence_and_deadline_checks(code):
    for guard in ('seen[key]', 'count > 12', '#raw > MAX_BODY', 'index ~= #raw + 1',
        'not shape(result,pairKeys)', 'not shape(result,idleKeys)',
        'result.commands_enabled~=false', 'result.lease_granted~=false',
        'result.seq~=sequence', 'result[key]~=context[key]',
        'os.clock()<started', 'os.clock()-started>=MAX_WINDOW',
        'result.plugin_nonce ~= nonce', 'result.pair_challenge ~= challenge'):
        assert guard in code
    assert 'local MAX_WINDOW = 20' in code and 'local MAX_BODY = 4096' in code
