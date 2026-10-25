# -----------------============================-----------------
# File: test_cli_planner.py
# Description: Tests proposal-only /plan command, project context,
#              display, CLI errors, and no chat or memory writes.
# -----------------============================-----------------

import json
# Produces a valid model response for CLI integration tests.

from types import SimpleNamespace
# Provides fake services with just the required public attributes.

from unittest.mock import Mock
# Prevents tests from running Ollama or touching the real database.

import pytest
# Supplies monkeypatching and captured terminal output.

import test_chat_service as cli
# Imports CLI helpers without starting its interactive main loop.

from app.assistant.planner import DevelopmentPlan, PlanStep
# Creates immutable plan output for preview tests.


# ============================================================
# Controlled plan and settings
# ============================================================

def make_plan():
    """Build an already-validated, one-step development proposal."""

    return DevelopmentPlan(
        schema_version=1,
        goal="Plan checkpoints",
        assumptions=("No existing module has been inspected",),
        open_questions=("Where should saves be stored?",),
        steps=(PlanStep("S1", "Inspect scripts", "Read current code", "inspect", ()),),
    )


def make_config():
    """Use the same settings shape as the production configuration."""

    return {
        "llm": {"model": "gpt-oss:20b", "base_url": "http://127.0.0.1:11434",
                "timeout_seconds": 300},
        "generation": {"num_ctx": 8192, "num_predict": 4096},
        "context": {"safety_margin_tokens": 384},
    }


def patch_cli_dependencies(monkeypatch, commands, *, model_reply=None):
    """Run the actual CLI loop without a model or SQLite connections."""

    monkeypatch.setattr(cli, "load_config", make_config)
    monkeypatch.setattr(cli, "ConversationStore", lambda path: object())
    monkeypatch.setattr(cli, "ProjectMemoryStore", lambda path: object())
    provider = Mock()
    provider.model = "gpt-oss:20b"
    provider.generate.return_value = model_reply or json.dumps({
        "schema_version": 1,
        "goal": "Plan checkpoints",
        "assumptions": [],
        "open_questions": [],
        "steps": [{"id": "S1", "title": "Inspect", "description": "Read scripts",
                   "kind": "inspect", "depends_on": []}],
    })
    monkeypatch.setattr(cli, "OllamaProvider", lambda **kwargs: provider)

    service = SimpleNamespace(
        active_conversation_id="demo", active_project_name="Neon Arena",
        last_context_result=None,
        get_history=Mock(return_value=[{"role": "user", "content": "Previous note"}]),
        get_active_project_memory=Mock(return_value="Confirmed: 7 maps"),
        chat=Mock(),
    )
    monkeypatch.setattr(cli, "ChatService", lambda **kwargs: service)
    inputs = iter(commands)
    monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
    return provider, service


# ============================================================
# Pure helpers
# ============================================================

def test_print_help_includes_plan_command(capsys):
    """Show the planning command in the built-in help list."""

    cli.print_help()
    assert "/plan REQUEST" in capsys.readouterr().out


def test_show_plan_never_indicates_approval(capsys):
    """Display assumptions, questions, dependencies and safe status."""

    cli.show_plan(make_plan())
    output = capsys.readouterr().out
    assert "Status: proposed (not approved)" in output
    assert "No existing module has been inspected" in output
    assert "Where should saves be stored?" in output
    assert "S1. Inspect scripts [inspect]" in output
    assert "No actions were executed" in output


def test_create_planner_shares_context_budget():
    """Use one model and one ContextManager for chat and planning."""

    provider = Mock()
    manager = cli.create_context_manager(make_config())
    planner = cli.create_planner(provider, manager)
    assert planner._provider is provider
    assert planner._context_manager is manager
    assert planner.max_steps == 5


def test_run_planner_request_reads_memory_and_last_eight_entries():
    """Pass a snapshot of active project data without saving it."""

    history = [{"role": "user", "content": f"Message {i}"} for i in range(12)]
    service = SimpleNamespace(
        active_project_name="Neon Arena",
        get_active_project_memory=Mock(return_value="Saved architecture"),
        get_history=Mock(return_value=history),
    )
    planner = Mock()
    planner.create_plan.return_value = make_plan()

    result = cli.run_planner_request(service, planner, "Plan a map")
    assert result.status == "proposed"
    planner.create_plan.assert_called_once_with(
        "Plan a map", project_name="Neon Arena",
        project_memory="Saved architecture", history=history[-8:],
    )
    assert len(history) == 12


# ============================================================
# CLI integration with mocked dependencies
# ============================================================

def test_plan_command_generates_without_chat_or_storage_writes(monkeypatch, capsys):
    """The full /plan path must not call ChatService.chat()."""

    provider, service = patch_cli_dependencies(
        monkeypatch, ["/plan Design checkpoints", "/exit"]
    )
    cli.main()

    output = capsys.readouterr().out
    assert "Status: proposed (not approved)" in output
    assert "Planner estimated input:" in output
    assert "Confirmed: 7 maps" in provider.generate.call_args.kwargs["prompt"]
    assert "Previous note" in provider.generate.call_args.kwargs["prompt"]
    service.chat.assert_not_called()
    provider.close.assert_called_once()


def test_empty_plan_command_never_contacts_model(monkeypatch, capsys):
    """Show usage instead of sending a blank planning request."""

    provider, service = patch_cli_dependencies(monkeypatch, ["/plan", "/exit"])
    cli.main()

    assert "Usage: /plan" in capsys.readouterr().out
    provider.generate.assert_not_called()
    service.chat.assert_not_called()
    provider.close.assert_called_once()


def test_bad_json_does_not_save_messages_and_keeps_cli_alive(monkeypatch, capsys):
    """A malformed model response is an error, not a saved plan."""

    provider, service = patch_cli_dependencies(
        monkeypatch, ["/plan Plan checkpoints", "/help", "/exit"],
        model_reply="Not JSON",
    )
    cli.main()

    output = capsys.readouterr().out
    assert "Invalid" in output or "Error:" in output
    assert "/plan REQUEST" in output
    service.chat.assert_not_called()
    provider.close.assert_called_once()


def test_generation_limit_error_does_not_crash_cli(monkeypatch, capsys):
    """The existing provider error is reported; no partial plan is used."""

    provider, service = patch_cli_dependencies(
        monkeypatch, ["/plan Design checkpoints", "/exit"]
    )
    provider.generate.side_effect = RuntimeError("generation-token limit")
    cli.main()

    assert "generation-token limit" in capsys.readouterr().out
    service.chat.assert_not_called()
    provider.close.assert_called_once()
