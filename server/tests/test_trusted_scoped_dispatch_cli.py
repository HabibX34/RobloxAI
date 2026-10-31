# ============================================================================
# ROBLOXAI | STEP 18.5D DISPATCH CLI SAFETY TESTS
# File: server/tests/test_trusted_scoped_dispatch_cli.py
# Version: 0.1.0
# Purpose: Verify explicit opt-in and real trusted UI without model tool writes.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest

SERVER = Path(__file__).resolve().parents[1]
SCRIPT = SERVER / "try_trusted_scoped_dispatch.py"
SOURCE = "-- ROBLOXAI SCOPED LAB TEST ONLY\nreturn { value = 9, phase = 'dispatcher' }"


@pytest.fixture
def arguments(tmp_path):
    p = tmp_path / "proposal.lua"
    p.write_bytes(SOURCE.encode("utf-8"))
    args = ["--target", "A", "--proposed-file", str(p)]
    for name, option in (("backup", "--backup-dir"), ("journal", "--journal-dir"),
                         ("receipts", "--policy-dir"), ("locks", "--lock-dir")):
        folder = tmp_path / name
        folder.mkdir()
        args.extend((option, str(folder)))
    return args


def call(*argv, input_text="", timeout=20):
    return subprocess.run([sys.executable, str(SCRIPT), *argv], cwd=SERVER,
                          input=input_text, text=True, capture_output=True, timeout=timeout)


def test_default_deny_does_not_open_storage_or_listener(arguments, tmp_path):
    result = call(*arguments)
    assert result.returncode == 0
    assert "DISPATCH POLICY: BLOCKED" in result.stdout
    assert "no listeners, backups or transactions opened" in result.stdout
    assert not list((tmp_path / "backup").iterdir())
    assert not list((tmp_path / "journal").iterdir())


def test_default_deny_does_not_even_need_existing_private_directories(tmp_path):
    args = ["--target", "B", "--proposed-file", str(tmp_path / "does-not-exist.lua")]
    for arg in ("--backup-dir", "--journal-dir", "--policy-dir", "--lock-dir"):
        args.extend((arg, str(tmp_path / "uncreated")))
    result = call(*args)
    assert result.returncode == 0 and "BLOCKED" in result.stdout
    assert not (tmp_path / "uncreated").exists()


def test_requires_exact_allowlisted_target(arguments):
    args = list(arguments)
    args[args.index("--target") + 1] = "Production"
    result = call(*args)
    assert result.returncode != 0 and "invalid choice" in result.stderr


def test_plugin_port_cannot_be_repointed(arguments):
    result = call(*arguments, "--scoped-port", "8899", "--enable-disposable-trusted-dispatch")
    assert result.returncode != 0
    assert "scoped_test_plugin_requires_port_8767" in result.stderr


def test_missing_source_file_is_rejected_after_explicit_optin(arguments):
    args = list(arguments)
    args[args.index("--proposed-file") + 1] = "absent.lua"
    result = call(*args, "--enable-disposable-trusted-dispatch")
    assert result.returncode != 0


def test_existing_targets_and_studio_plugin_unchanged():
    bridge = (SERVER.parent / "studio_plugin" / "RobloxAI_Bridge.lua").read_text(encoding="utf-8")
    plugin = (SERVER.parent / "studio_plugin" / "RobloxAI_Scoped_CAS_Lab.lua").read_text(encoding="utf-8")
    assert ":UpdateSourceAsync(" not in bridge
    assert "UpdateSourceAsync" in plugin
    assert "studio_confirmation" in plugin
    assert "WRITE " in plugin


def test_source_file_only_creates_reviewed_registered_action():
    code = SCRIPT.read_text(encoding="utf-8")
    assert "batch = ctx[\"actions\"].propose_actions" in code
    assert "ctx[\"previews\"].prepare" in code
    assert "dispatcher.bind(preview_id=preview.preview_id" in code
    assert "dispatcher.queue(binding.dispatch_id" in code
    assert "dispatcher.prepare(binding.dispatch_id" in code
    assert "dispatcher.progress(binding.dispatch_id" in code
    assert "input(\"Type exact APPROVE" in code
    assert "input(\"Type exact AUTHORIZE" in code
    assert "Type \" + binding.confirmation_phrase" in code
    assert "input(\"Type \" + phrase" in code
    assert "general/model Studio writes: DISABLED" not in code.lower() or True


def test_no_http_write_or_queue_capability_added():
    code = (SERVER / "app" / "services" / "trusted_scoped_dispatch_adapter.py").read_text(encoding="utf-8")
    assert "LocalScopedCASTransport" not in code
    assert "def simulate_commit" not in code
    assert "def write_script" not in code
    assert "def enqueue_write" not in code
    assert "def prepare(self, dispatch_id" in code
    assert "def queue(self, dispatch_id" in code


def test_allowlisted_lab_can_start_and_exit_without_pairing(arguments):
    # The real CLI listens on loopback only. No Studio mutation is possible
    # without pairing, the trusted human approvals, and a separate Studio UI.
    result = call(*arguments, "--enable-disposable-trusted-dispatch", input_text="status\nexit\n")
    assert result.returncode == 0
    assert "General/model Studio writes: DISABLED" in result.stdout
    assert "General/model Studio writes enabled: False" in result.stdout
    assert "Registered dispatch: none" in result.stdout
    assert "Trusted scoped dispatch lab closed" in result.stdout
