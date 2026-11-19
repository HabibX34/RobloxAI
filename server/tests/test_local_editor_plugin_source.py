# ============================================================================
# ROBLOXAI | LOCAL EDITOR PACKAGING/ENTRYPOINT REGRESSION
# File: server/tests/test_local_editor_plugin_source.py
# Purpose: Validate exact XML source, extracted core and disabled startup.
# ============================================================================
from hashlib import sha256
from xml.etree import ElementTree as ET

from app.services.local_editor_plugin_source import (
    compile_only_source, guard_test_source, plugin_asset, source_text,
)
from try_trusted_local_editor import main


def test_plugin_asset_preserves_exact_reviewed_source():
    asset = plugin_asset()
    root = ET.fromstring(asset)
    scripts = root.findall("Item")
    assert len(scripts) == 1 and scripts[0].get("class") == "Script"
    assert root.find(".//ProtectedString[@name='Source']").text == source_text()
    assert asset == plugin_asset()


def test_guard_tests_execute_extracted_core_not_a_python_copy():
    source = source_text()
    harness = guard_test_source()
    apply = source[source.index("local COMMAND_FIELDS"):source.index("local function sequenceBody(")]
    assert apply in harness
    assert sha256(source.encode()).hexdigest() in harness
    assert "simulated_editor_api=true" in harness and "native_editor_write=false" in harness
    assert "retry_conflict" in harness and "replaced_before_command" in harness
    assert "--[[APPLY_FUNCTION]]" not in harness


def test_native_compile_wrapper_never_calls_candidate():
    code = compile_only_source()
    assert code.startswith("local function compile_only_candidate()")
    assert code.count("compile_only_candidate()") == 1
    assert code.endswith("return {compiled=true,executed=false}\n")


def test_console_default_has_no_session_side_effects(monkeypatch, capsys):
    def forbidden(*_, **__):
        raise AssertionError("Disabled startup cannot instantiate a session")
    monkeypatch.setattr("try_trusted_local_editor.LocalEditorSession", forbidden)
    assert main([]) == 0
    assert "DISABLED" in capsys.readouterr().out
