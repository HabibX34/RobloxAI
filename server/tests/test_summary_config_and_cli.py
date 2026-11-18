# -----------------============================-----------------
# ROBLOXAI | SUMMARY CONFIGURATION AND CLI INTEGRATION
# File: test_summary_config_and_cli.py
# Description: Explicit profile selection, no automatic generation,
#              client cleanup and real SQLite command-path checks.
# -----------------============================-----------------

import json

import pytest

from app.core.config import ConfigurationError, resolve_summary_profile
from app.storage.conversation_store import ConversationStore
import test_chat_service as cli


MAIN = {"model": "main", "provider": "ollama", "num_ctx": 8192, "num_predict": 1200}
LLM = {"active_profile": "main", "provider": "ollama"}


def test_summary_model_requires_an_explicit_profile_or_main_fallback():
    assert resolve_summary_profile({}, {}, MAIN, LLM) == {"enabled": False}
    with pytest.raises(ConfigurationError, match="explicitly"):
        resolve_summary_profile({"summaries": {"enabled": True}}, {}, MAIN, LLM)
    resolved = resolve_summary_profile({"summaries": {"enabled": True, "fallback_to_main": True}}, {}, MAIN, LLM)
    assert resolved["model"] == "main" and resolved["generation"] == MAIN
    resolved["generation"]["num_predict"] = 1
    assert MAIN["num_predict"] == 1200


@pytest.mark.parametrize("profile", [{"model": "summary", "num_ctx": 8192},
    {"model": "summary", "num_ctx": 0, "num_predict": 1},
    {"model": "summary", "num_ctx": 1024, "num_predict": 900},
    {"model": "summary", "num_ctx": True, "num_predict": 1},
    {"provider": "other", "model": "remote", "num_ctx": 8192, "num_predict": 900}])
def test_invalid_summary_profiles_do_not_silently_fall_back(profile):
    with pytest.raises(ConfigurationError):
        resolve_summary_profile({"summaries": {"enabled": True, "profile": "summary", "fallback_to_main": True}},
                                {"summary": profile}, MAIN, LLM)


def test_unknown_profile_and_nonboolean_enable_are_explicit_errors():
    with pytest.raises(ConfigurationError, match="Unknown summary"):
        resolve_summary_profile({"summaries": {"enabled": True, "profile": "missing"}}, {}, MAIN, LLM)
    with pytest.raises(ConfigurationError, match="boolean"):
        resolve_summary_profile({"summaries": {"enabled": "yes"}}, {}, MAIN, LLM)


class Provider:
    def __init__(self, **options):
        self.options, self.model = options, options["model"]
        self.calls, self.closed = [], False

    def generate(self, prompt, system=None):
        self.calls.append(prompt)
        assert self.options.get("json_mode") is True
        payload = json.loads(prompt.split("Current user request:\n", 1)[1])
        source = payload["messages"][0]
        return json.dumps({"schema": "robloxai-conversation-summary-v1", "items": [
            {"kind": "requirement", "text": "Keep the fixture requirement.", "message_ids": [source["message_id"]]}]})

    def close(self):
        self.closed = True


def config():
    return {"llm": {"model": "main", "base_url": "http://127.0.0.1:11434", "timeout_seconds": 3},
            "generation": {"num_ctx": 8192, "num_predict": 1200}, "context": {},
            "assistant": {"require_approval": False},
            "summaries": {"enabled": True, "model": "summary", "generation": {
                "model": "summary", "num_ctx": 8192, "num_predict": 900}}}


def test_real_cli_lists_summarizes_and_deletes_only_after_exact_confirmation(tmp_path, monkeypatch, capsys):
    path = tmp_path / "cli.db"
    store = ConversationStore(path)
    store.create_conversation("existing")
    for index in range(12):
        store.add_message("existing", "user" if index % 2 == 0 else "assistant", f"Fixture message {index}")
    before = store.list_messages("existing")
    providers = []
    def factory(**options):
        result = Provider(**options)
        providers.append(result)
        return result
    monkeypatch.setattr(cli, "load_config", config)
    monkeypatch.setattr(cli, "OllamaProvider", factory)
    commands = iter(["/messages", "/summary", "/summary regenerate", "/summary show",
                     f"/delete-message {before[0].message_id}", f"DELETE {before[0].message_id}",
                     "/summary", "/exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    cli.main(database_path=path)
    assert len(providers) == 2 and all(p.closed for p in providers)
    assert not providers[0].calls and len(providers[1].calls) == 1
    assert store.list_messages("existing") == before[1:]
    assert store.records.get_summary("existing") is None
    output = capsys.readouterr().out
    assert "Summary version" in output and "Preview:" in output
    assert output.count("No valid summary") == 2


def test_startup_status_and_exit_never_generate_a_summary(tmp_path, monkeypatch):
    providers = []
    def factory(**options):
        result = Provider(**options)
        providers.append(result)
        return result
    monkeypatch.setattr(cli, "load_config", config)
    monkeypatch.setattr(cli, "OllamaProvider", factory)
    commands = iter(["/summary", "/context", "/exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    cli.main(database_path=tmp_path / "fresh.db")
    assert providers and all(p.closed and not p.calls for p in providers)
