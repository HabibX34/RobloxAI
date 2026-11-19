# ============================================================================
# ROBLOXAI | LOCAL EDITOR SOURCE PACKAGING AND PURE GUARD TEST ASSEMBLY
# File: server/app/services/local_editor_plugin_source.py
# Purpose: Deterministic plugin XML and exact extracted Luau callback tests.
# Security: Builds text only; never installs/runs a plugin or game script.
# ============================================================================
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "studio_plugin/RobloxAI_Trusted_Local_Editor.lua"


def source_text():
    return SOURCE.read_text(encoding="utf-8")


def plugin_asset():
    """Return deterministic .rbxmx bytes; deployment is a separate action."""
    root = ET.Element("roblox", {"version": "4"})
    item = ET.SubElement(root, "Item", {"class": "Script", "referent": "RBXRobloxAITrustedLocalEditor"})
    properties = ET.SubElement(item, "Properties")
    ET.SubElement(properties, "string", {"name": "Name"}).text = "RobloxAI_Trusted_Local_Editor"
    ET.SubElement(properties, "ProtectedString", {"name": "Source"}).text = source_text()
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def compile_only_source():
    # The native MCP compiler parses the function body without invoking it.
    return "local function compile_only_candidate()\n" + source_text() + "\nend\nreturn {compiled=true,executed=false}\n"


def guard_test_source():
    """Actual functions plus fake dependencies; never real editor evidence."""
    source = source_text()
    harness = (ROOT / "server/tests/fixtures/local_editor_guard.luau").read_text(encoding="utf-8")
    blocks = {
        "SHA_HELPER": source[source.index("local SHA_K = {"):source.index("local hashOK")],
        "PURE_HELPERS": source[source.index("local function exact("):source.index("local toolbar")],
        "SELECTION_HELPERS": source[source.index("local function matchesContext("):source.index("local function readPacket(")],
        "APPLY_FUNCTION": source[source.index("local COMMAND_FIELDS"):source.index("local function sequenceBody(")],
    }
    for name, block in blocks.items():
        marker = "--[[" + name + "]]"
        if harness.count(marker) != 1:
            raise ValueError("Guard harness marker changed: " + name)
        harness = harness.replace(marker, block)
    return harness.replace("PLUGIN_SOURCE_SHA256", sha256(source.encode("utf-8")).hexdigest())
