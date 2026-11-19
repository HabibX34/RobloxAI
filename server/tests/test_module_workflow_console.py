# ============================================================================
# ROBLOXAI | MODULE CONSOLE CONFIGURATION ACCEPTANCE
# File: server/tests/test_module_workflow_console.py
# Purpose: Default denial, explicit test registration and local provider binding.
# Security: No real Studio or Ollama process is launched by these tests.
# ============================================================================
import json
from pathlib import Path

import pytest

import try_module_workflow as cli


def test_default_is_inert_before_configuration_or_private_storage(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    def forbidden(*args, **kwargs): raise AssertionError('Default must remain inert')
    monkeypatch.setattr(cli, 'load_config', forbidden)
    monkeypatch.setattr(cli, 'LocalEditorSession', forbidden)
    assert cli.main([]) == 0
    assert 'DISABLED' in capsys.readouterr().out and list(tmp_path.iterdir()) == []


def test_example_registry_is_explicit_ordinary_module_cases():
    path = Path(__file__).resolve().parents[2] / 'examples/arithmetic-module-tests.json'
    suite, = cli.load_suites(path)
    assert suite.id == 'Arithmetic' and [case.id for case in suite.cases] == ['Positive', 'Negative', 'Zero']


@pytest.mark.parametrize('raw', [
    '{"schema":"robloxai-operator-module-tests-v1","schema":"other","suites":[]}',
    '{"schema":"robloxai-operator-module-tests-v1","suites":[],"approved":true}',
    '{"schema":"robloxai-operator-module-tests-v1","suites":[{"id":"X","cases":[{"id":"C","body":"check(true)","run_as_plugin":true}]}]}',
])
def test_registry_cannot_smuggle_authority_or_duplicate_keys(tmp_path, raw):
    path = tmp_path / 'tests.json'
    path.write_text(raw, encoding='utf-8')
    with pytest.raises(ValueError): cli.load_suites(path)


@pytest.mark.parametrize('base_url', ['https://example.com', 'http://user:secret@127.0.0.1:11434',
                                     'http://127.0.0.1:11434/?credential=secret'])
def test_module_console_refuses_remote_or_credential_url_before_generation(base_url):
    with pytest.raises(ValueError, match='local Ollama'):
        cli.local_provider_factory({'llm': {'provider': 'ollama', 'base_url': base_url, 'model': 'fixture'}})


def test_provider_factory_preserves_model_and_caps_reserved_output():
    factory = cli.local_provider_factory({'llm': {'provider': 'ollama', 'base_url': 'http://127.0.0.1:11434',
        'model': 'fixture', 'timeout_seconds': 60}, 'generation': {'num_ctx': 8192, 'num_predict': 9999}})
    provider = factory(2048, 30)
    assert provider._configuration['model'] == 'fixture'
    assert provider._configuration['generation']['num_predict'] == 2048
    assert provider._timeout == 30 and provider.transport_report['status'] == 'not_started'
