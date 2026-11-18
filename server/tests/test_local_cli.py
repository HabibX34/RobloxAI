# ============================================================================
# ROBLOXAI | CHECKOUT CLI STORAGE AND STARTUP TESTS
# File: server/tests/test_local_cli.py
# Purpose: Verify offline checks and private history selection without a model.
# ============================================================================

import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock

import pytest
import robloxai
import test_chat_service as legacy


def test_check_subprocess_creates_no_data_and_needs_no_running_model(tmp_path):
    destination = tmp_path / "private-chat"
    result = subprocess.run(
        [sys.executable, "-B", str(Path(robloxai.__file__)), "--check", "--data-dir", str(destination)],
        cwd=tmp_path, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert "runtime imports OK" in result.stdout
    assert not destination.exists()


def test_help_works_without_importing_third_party_dependencies(tmp_path):
    # -S hides site packages. Argument help must still be available.
    result = subprocess.run(
        [sys.executable, "-S", str(Path(robloxai.__file__)), "--help"],
        cwd=tmp_path, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0
    assert "--data-dir" in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_selected_directory_takes_precedence_without_creating_it(tmp_path, monkeypatch):
    monkeypatch.setenv("ROBLOXAI_DATA_DIR", str(tmp_path / "environment"))
    selected = tmp_path / "selected"
    assert robloxai.data_directory(selected) == selected
    assert robloxai.data_directory() == tmp_path / "environment"
    assert list(tmp_path.iterdir()) == []


def test_platform_default_uses_user_data_not_checkout(tmp_path, monkeypatch):
    monkeypatch.delenv("ROBLOXAI_DATA_DIR", raising=False)
    monkeypatch.setenv("LOCALAPPDATA" if os.name == "nt" else "XDG_DATA_HOME", str(tmp_path))
    expected = tmp_path / ("RobloxAI" if os.name == "nt" else "robloxai") / "chat"
    assert robloxai.data_directory() == expected
    assert not expected.exists()


def test_relative_paths_and_git_checkout_paths_are_refused(tmp_path):
    with pytest.raises(ValueError, match="absolute"):
        robloxai.data_directory(Path("relative"))
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError, match="outside a Git checkout"):
        robloxai.data_directory(tmp_path / "chat")
    assert not (tmp_path / "chat").exists()


def test_launcher_passes_only_selected_database_to_existing_chat(tmp_path, monkeypatch):
    run = Mock()
    monkeypatch.setattr(legacy, "main", run)
    assert robloxai.main(["--data-dir", str(tmp_path)]) == 0
    run.assert_called_once_with(database_path=tmp_path / "robloxai.db")


def test_missing_generation_limits_fail_before_chat_or_database_creation(tmp_path, monkeypatch, capsys):
    from app.core import config
    from tests.test_cli_context_manager import make_config
    invalid = make_config()
    del invalid["generation"]["num_predict"]
    monkeypatch.setattr(config, "load_config", lambda: invalid)
    run = Mock()
    monkeypatch.setattr(legacy, "main", run)
    assert robloxai.main(["--data-dir", str(tmp_path / "uncreated")]) == 1
    assert "num_ctx and num_predict" in capsys.readouterr().err
    run.assert_not_called()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("interruption", [EOFError, KeyboardInterrupt])
def test_terminal_exit_is_clean(tmp_path, monkeypatch, interruption):
    monkeypatch.setattr(legacy, "main", Mock(side_effect=interruption))
    assert robloxai.main(["--data-dir", str(tmp_path)]) == 0


def test_legacy_service_uses_supplied_database_for_both_stores(tmp_path, monkeypatch):
    from tests.test_cli_context_manager import make_config
    config = make_config()
    config["llm"]["active_profile"] = "test-only"
    monkeypatch.setattr(legacy, "load_config", lambda: config)
    conversations, memory = Mock(), Mock()
    monkeypatch.setattr(legacy, "ConversationStore", conversations)
    monkeypatch.setattr(legacy, "ProjectMemoryStore", memory)
    provider = Mock()
    monkeypatch.setattr(legacy, "OllamaProvider", lambda **kwargs: provider)
    service = Mock(active_conversation_id="test-only")
    monkeypatch.setattr(legacy, "ChatService", lambda **kwargs: service)
    monkeypatch.setattr("builtins.input", lambda prompt: "/exit")
    selected = tmp_path / "chat.sqlite"
    legacy.main(database_path=selected)
    conversations.assert_called_once_with(selected)
    memory.assert_called_once_with(selected)
    provider.close.assert_called_once()
