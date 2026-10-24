# -----------------============================-----------------
# File: test_cli_context_manager.py
# Description: Tests CLI Context Manager configuration, activation,
#              and diagnostic display without invoking Ollama.
# -----------------============================-----------------

from types import SimpleNamespace
# Builds lightweight fake service responses for CLI tests.

from unittest.mock import Mock
# Replaces providers, stores, and service implementations safely.

import pytest
# Provides isolated monkeypatch fixtures and exception assertions.

import test_chat_service as cli
# Imports CLI helpers without executing main() automatically.


# ============================================================
# Shared model settings for tests
# ============================================================

def make_config() -> dict:
    """Create minimal resolved configuration for the active model."""

    # Match the gpt-oss settings without reading the user's files.
    return {
        "llm": {
            "model": "gpt-oss:20b",
            "base_url": "http://127.0.0.1:11434",
            "timeout_seconds": 300,
        },
        "generation": {"num_ctx": 8192, "num_predict": 4096},
        "context": {"safety_margin_tokens": 384},
    }


# ============================================================
# Context Manager factory tests
# ============================================================

def test_factory_uses_active_model_limits():
    """Ensure the context budget agrees with model-generation limits."""

    manager = cli.create_context_manager(make_config())

    assert manager.context_window == 8192
    assert manager.max_output_tokens == 4096
    assert manager.safety_margin == 384
    assert manager.input_budget == 3712


def test_factory_rejects_impossible_limits():
    """Reject settings that reserve all available context for output."""

    config = make_config()

    # This window is too small for its configured output reservation.
    config["generation"]["num_ctx"] = 4096

    with pytest.raises(ValueError, match="leave no input capacity"):
        cli.create_context_manager(config)


# ============================================================
# Diagnostics tests
# ============================================================

def test_context_command_displays_estimates_and_omissions(capsys):
    """Make omitted context visible without changing stored messages."""

    manager = cli.create_context_manager(make_config())

    # Use the same public shape as ChatService's last_context_result.
    service = SimpleNamespace(
        last_context_result=SimpleNamespace(
            estimated_input_tokens=420,
            estimated_total_tokens=4900,
            omitted_sections=("older_history", "scripts"),
        )
    )

    cli.show_context_status(service, manager)
    output = capsys.readouterr().out

    assert "Estimated input budget: 3712 tokens" in output
    assert "Last estimated input: 420 tokens" in output
    assert "older_history, scripts" in output


def test_context_command_handles_no_previous_request(capsys):
    """Display a useful message before the first model request."""

    service = SimpleNamespace(last_context_result=None)
    manager = cli.create_context_manager(make_config())

    cli.show_context_status(service, manager)

    assert "No completed context assembly yet" in capsys.readouterr().out


# ============================================================
# CLI wiring test
# ============================================================

def test_main_injects_context_manager_into_chat_service(monkeypatch, capsys):
    """Verify dependency injection without a live model or SQLite writes."""

    config = make_config()
    monkeypatch.setattr(cli, "load_config", lambda: config)

    # No real databases should be opened by this integration test.
    monkeypatch.setattr(cli, "ConversationStore", lambda path: object())
    monkeypatch.setattr(cli, "ProjectMemoryStore", lambda path: object())

    # Fake the provider while recording whether it was closed.
    provider = Mock()
    monkeypatch.setattr(cli, "OllamaProvider", lambda **kwargs: provider)

    captured = {}

    def fake_chat_service(**kwargs):
        # Record the constructor arguments to inspect the injected manager.
        captured.update(kwargs)
        return SimpleNamespace(
            active_conversation_id="test-id",
            last_context_result=None,
        )

    monkeypatch.setattr(cli, "ChatService", fake_chat_service)

    # Check context diagnostics, then exit without generating any text.
    commands = iter(["/context", "/exit"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(commands))

    cli.main()

    # Ensure the CLI passed the same effective settings as Ollama.
    manager = captured["context_manager"]
    assert manager.context_window == config["generation"]["num_ctx"]
    assert manager.max_output_tokens == config["generation"]["num_predict"]

    # Finally-block cleanup must run when the interactive loop exits.
    provider.close.assert_called_once()
    assert "Context Manager: enabled" in capsys.readouterr().out
