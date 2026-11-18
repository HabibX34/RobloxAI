# ============================================================================
# ROBLOXAI | LOCAL CHAT ENTRYPOINT
# File: server/robloxai.py
# Purpose: Launch the existing bounded chat/planner with private user storage.
# Notes: --check reads configuration only; it does not call a model or Studio.
# ============================================================================

import argparse
import os
from pathlib import Path
import sys


def data_directory(selected=None):
    """Resolve user storage without creating or migrating anything.

    Explicit CLI selection takes precedence over ROBLOXAI_DATA_DIR, then
    platform defaults. Refuse checkout paths, including symlinked aliases,
    so new conversation data stays separate from versioned project files.
    """
    location = selected or os.environ.get("ROBLOXAI_DATA_DIR")
    if location is None:
        if os.name == "nt":
            base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
            location = base / "RobloxAI" / "chat"
        else:
            base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
            location = base / "robloxai" / "chat"
    directory = Path(location).expanduser()
    if not directory.is_absolute():
        raise ValueError("The data directory must be an absolute path.")
    directory = directory.resolve()
    if any((parent / ".git").exists() for parent in (directory, *directory.parents)):
        raise ValueError("Choose a data directory outside a Git checkout.")
    return directory


def main(argv=None):
    """Check the checkout or run the existing interactive service.

    Import the chat implementation only after parsing arguments: --help
    remains usable before dependencies are installed. Startup and shutdown
    do not install packages, launch Ollama or change Studio permissions.
    """
    parser = argparse.ArgumentParser(description="RobloxAI local chat and planning CLI")
    parser.add_argument("--check", action="store_true", help="validate imports and configuration without running a model")
    parser.add_argument("--data-dir", type=Path, help="absolute private directory for chat history")
    options = parser.parse_args(argv)
    if sys.version_info < (3, 11):
        print("RobloxAI requires Python 3.11 or newer.", file=sys.stderr)
        return 2
    try:
        # The original entrypoint owns provider cleanup and the existing
        # conversation/context/planner behavior; no second service is built.
        from app.core.config import ConfigurationError, load_config
        import test_chat_service as chat
    except ImportError:
        print("Install server/requirements.txt with this Python interpreter first.", file=sys.stderr)
        return 2
    try:
        directory = data_directory(options.data_dir)
        # Validate before constructing either SQLite store. Missing context
        # limits must produce a startup error before creating a conversation.
        chat.create_context_manager(load_config())
        if options.check:
            print("RobloxAI configuration and runtime imports OK. No model or Studio connection started.")
            return 0
        chat.main(database_path=directory / "robloxai.db")
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nRobloxAI chat closed.")
        return 0
    except KeyError:
        print("The active model profile requires num_ctx and num_predict generation limits.", file=sys.stderr)
        return 1
    except (ConfigurationError, OSError, ValueError, RuntimeError) as error:
        print(f"RobloxAI startup failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
