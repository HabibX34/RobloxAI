# ============================================================================
# ROBLOXAI | ISOLATED STUDIO CAS LAB TESTS
# File: server/tests/test_studio_cas_lab.py
# Version: 0.1.0 (Step 18.1)
# Purpose: Check deterministic fixed fixtures, fail-closed source matching,
#          no automatic retry, and static boundaries of the opt-in Luau lab.
# Security: These tests NEVER run Studio writes. Live Luau API validation is
#           separately required in a disposable Roblox Studio test place.
# ============================================================================

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from app.tools import studio_cas_lab_contract as lab

PLUGIN = Path(__file__).resolve().parents[2] / "studio_plugin" / "RobloxAI_CAS_Lab.lua"


def lua() -> str:
    return PLUGIN.read_text(encoding="utf-8")


def test_fixture_uses_only_specific_server_storage_sandbox():
    assert lab.SANDBOX_TARGET == ("ServerStorage", "RobloxAI_CAS_Sandbox")


def test_fixture_is_inert_module_return_value_not_gameplay_script():
    assert lab.ORIGINAL_SOURCE.startswith("-- ROBLOXAI CAS LAB TEST ONLY\n")
    assert lab.ORIGINAL_SOURCE.endswith("return { value = 1 }")
    assert lab.PROPOSED_SOURCE.endswith("return { value = 2 }")


def test_sha256_known_vector():
    assert lab.sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_sha256_original_fixture_agrees_with_hashlib():
    assert lab.ORIGINAL_SHA256 == hashlib.sha256(lab.ORIGINAL_SOURCE.encode()).hexdigest()


def test_sha256_proposed_fixture_agrees_with_hashlib():
    assert lab.PROPOSED_SHA256 == hashlib.sha256(lab.PROPOSED_SOURCE.encode()).hexdigest()


def test_fixture_digests_differ():
    assert lab.ORIGINAL_SHA256 != lab.PROPOSED_SHA256


@pytest.mark.parametrize("untrusted", [None, 1, b"x", True, ["source"], {}], ids=["none", "int", "bytes", "bool", "list", "dict"])
def test_non_string_source_rejected(untrusted):
    with pytest.raises(TypeError):
        lab.sha256(untrusted)


def test_surrogate_source_rejected():
    with pytest.raises(UnicodeError):
        lab.sha256("\ud800")


def test_oversized_source_rejected_by_utf8_bytes_not_character_count():
    with pytest.raises(ValueError):
        lab.sha256("é" * (lab.MAX_SOURCE_BYTES // 2 + 1))


def test_utf8_exact_max_accepted():
    assert len(lab.sha256("x" * lab.MAX_SOURCE_BYTES)) == 64


def test_classify_exact_original():
    v = lab.classify_source(lab.ORIGINAL_SOURCE)
    assert v.state == "original" and v.digest == lab.ORIGINAL_SHA256
    assert not v.can_execute_studio and not v.independently_attested


def test_classify_exact_proposed():
    assert lab.classify_source(lab.PROPOSED_SOURCE).state == "proposed"


@pytest.mark.parametrize("source", [
    "", "return { value = 1 }", lab.ORIGINAL_SOURCE + "\n",
    lab.ORIGINAL_SOURCE.replace("\n", "\r\n"),
    lab.ORIGINAL_SOURCE + "-- comment", "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 3 }",
    lab.ORIGINAL_SOURCE.lower(), "write protected source", "-- ROBLOXAI CAS LAB TEST ONLY\nloadstring('x')",
], ids=["empty", "missing-marker", "trailing-newline", "crlf", "extra-comment", "other-value", "lowercase", "unrelated", "untrusted-code"])
def test_unrecognized_sources_cannot_qualify(source):
    assert lab.classify_source(source).state == "unrecognized"
    assert lab.lab_callback_result("apply", source) is None
    assert lab.lab_callback_result("restore", source) is None


def test_apply_only_when_editor_callback_sees_original():
    assert lab.lab_callback_result("apply", lab.ORIGINAL_SOURCE) == lab.PROPOSED_SOURCE


def test_apply_again_does_not_write():
    assert lab.lab_callback_result("apply", lab.PROPOSED_SOURCE) is None


def test_restore_only_when_editor_callback_sees_proposed():
    assert lab.lab_callback_result("restore", lab.PROPOSED_SOURCE) == lab.ORIGINAL_SOURCE


def test_restore_again_does_not_write():
    assert lab.lab_callback_result("restore", lab.ORIGINAL_SOURCE) is None


@pytest.mark.parametrize("action", ["", "delete", "studio.replace_script_source", "execute", None, True], ids=["blank", "delete", "write-op", "execute", "none", "boolean"])
def test_no_arbitrary_actions(action):
    with pytest.raises(ValueError):
        lab.lab_callback_result(action, lab.ORIGINAL_SOURCE)


def test_after_apply_success_is_a_read_observation_only():
    result = lab.classify_after("apply", lab.PROPOSED_SOURCE)
    assert result.outcome == "matching_desired"
    assert not result.should_automatically_retry and not result.can_execute_studio


def test_after_apply_not_applied_is_not_success():
    assert lab.classify_after("apply", lab.ORIGINAL_SOURCE).outcome == "still_expected"


def test_after_apply_unrelated_editor_edit_is_unknown():
    assert lab.classify_after("apply", "-- human edit").outcome == "unknown"


def test_after_restore_matches_original():
    assert lab.classify_after("restore", lab.ORIGINAL_SOURCE).outcome == "matching_desired"


def test_after_restore_still_proposed():
    assert lab.classify_after("restore", lab.PROPOSED_SOURCE).outcome == "still_expected"


def test_after_restore_another_editor_edit_unknown():
    assert lab.classify_after("restore", "-- human edit").outcome == "unknown"


def test_post_update_observation_is_frozen():
    record = lab.classify_after("apply", lab.PROPOSED_SOURCE)
    with pytest.raises(FrozenInstanceError):
        record.outcome = "changed"


def test_sandbox_observation_is_frozen():
    record = lab.classify_source(lab.ORIGINAL_SOURCE)
    with pytest.raises(FrozenInstanceError):
        record.state = "proposed"


def test_plugin_is_present_at_canonical_studio_plugin_path():
    assert PLUGIN.is_file() and PLUGIN.parent.name == "studio_plugin"


def test_plugin_contains_decorative_banner():
    assert "ROBLOXAI | ISOLATED STUDIO SOURCE CAS LAB" in lua()


def test_plugin_does_not_connect_to_network_or_persist_secrets():
    script = lua()
    for unsafe in ("HttpService", "RequestAsync(", "GetAsync(", "PostAsync(", "SetSetting(", "GetSetting(", "loadstring(", "require("):
        assert unsafe not in script


def test_plugin_does_not_change_direct_script_source_or_create_game_objects():
    script = lua()
    assert "Script.Source =" not in script
    assert "target.Source =" not in script
    assert "Instance.new(\"ModuleScript\")" not in script
    assert "UpdateSourceAsync" in script


def test_plugin_has_fixed_scope_and_script_class_check():
    script = lua()
    assert 'local SERVICE_NAME = "ServerStorage"' in script
    assert 'local SCRIPT_NAME = "RobloxAI_CAS_Sandbox"' in script
    assert 'target.ClassName ~= "ModuleScript"' in script
    assert "uniqueChild(parent, name)" in script


def test_plugin_fixtures_byte_identical_to_python_contract():
    script = lua()
    for name, value in (("ORIGINAL_SOURCE", lab.ORIGINAL_SOURCE), ("PROPOSED_SOURCE", lab.PROPOSED_SOURCE)):
        match = re.search(rf'local {name} = "([^"\r\n]+)"', script)
        assert match, f"Lua fixed {name} not found"
        assert match.group(1).replace(r"\n", "\n") == value


def test_plugin_sha256_known_vectors_before_write():
    script = lua()
    assert "HASH_SELF_TEST_OK" in script
    assert 'sha256("abc")' in script
    assert 'sha256("")' in script
    assert "not HASH_SELF_TEST_OK" in script


def test_plugin_checks_fresh_editor_text_inside_callback():
    script = lua()
    callback = script.split("ScriptEditorService:UpdateSourceAsync(target, function(currentSource)", 1)[1].split("end)", 1)[0]
    assert "currentSource ~= expectedSource" in callback
    assert "sha256(currentSource) ~= expectedDigest" in callback
    assert "return nil" in callback
    assert "return desiredSource" in callback


def test_plugin_explicit_two_human_confirmation_phrases():
    script = lua()
    assert lab.APPLY_CONFIRMATION in script and lab.RESTORE_CONFIRMATION in script
    assert "if confirmation.Text ~= expectedPhrase then" in script
    assert 'confirmation.Text = ""' in script


def test_plugin_checks_edit_mode_and_busy_state():
    script = lua()
    assert "RunService:IsRunning()" in script
    assert "if busy then" in script
    assert "busy = true" in script and "busy = false" in script


def test_plugin_reads_after_update_and_never_retries_automatically():
    script = lua()
    assert "local observed, postError = editorSource(target)" in script
    assert "No automatic retry" in script
    assert "UNKNOWN OUTCOME" in script
    assert "GetEditorSource(target)" in script


def test_python_contract_has_no_studio_writer_methods():
    assert not any(name in vars(lab) for name in ("apply", "execute", "write_script", "connect", "enqueue_write", "dispatch"))


def test_offline_demo_runs_without_studio_or_project_mutations():
    demo = Path(__file__).resolve().parents[1] / "try_studio_cas_lab.py"
    proc = subprocess.run([sys.executable, str(demo)], cwd=demo.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
    assert proc.returncode == 0, proc.stderr
    assert lab.ORIGINAL_SHA256 in proc.stdout and lab.PROPOSED_SHA256 in proc.stdout
    assert "does NOT connect" in proc.stdout


def test_plugin_rechecks_fixed_target_inside_callback():
    script = lua()
    callback = script.split("ScriptEditorService:UpdateSourceAsync(target, function(currentSource)", 1)[1].split("end)", 1)[0]
    assert "local stillAtPath = findSandbox()" in callback
    assert "stillAtPath ~= target" in callback
