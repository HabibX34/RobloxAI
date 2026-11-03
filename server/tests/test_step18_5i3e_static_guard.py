# ============================================================================
# ROBLOXAI | STEP 18.5I3E NEW-FILE-ONLY STATIC NO-WRITE GUARDS
# File: server/tests/test_step18_5i3e_static_guard.py
# Version: 0.1.0
# Purpose: Assert absence of command delivery and preserve reviewed defaults.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]


def read(path: str, *, optional: bool = False) -> str:
    p = ROOT / path
    if not p.is_file():
        if optional:
            pytest.skip("Full repository source unavailable in isolated candidate: " + path)
        pytest.fail("Required I3E candidate source missing: " + path)
    return p.read_text("utf-8")


def test_new_module_has_no_source_write_network_journal_or_queue():
    source = read("server/app/services/scoped_v2_host_role_correlation.py")
    for forbidden in (
        "UpdateSourceAsync", "ScriptEditorService", "RequestAsync", "HTTPServer(",
        "ThreadingHTTPServer", "LocalStudioBridgeServer(", "LocalV2ShadowTransport(",
        "subprocess", "socket", "urllib.request", "open(", "eval(", "exec(",
        "def queue(", "def write(", "def deliver(", "def apply(",
        "def retry(", "def rollback(", "def reconcile(", "def enqueue_read(",
        "def report_success(", "os.unlink", "journal_dir", "backup_dir",
    ):
        assert forbidden not in source, forbidden
    assert "class ScopedV2HostRoleCorrelation:" in source
    assert "ReadonlyBridgeSnapshotAdapter" in source
    assert "V2ShadowCoordinator" in source
    assert "self._readonly.check_current(" in source
    assert "self._shadow.poll(" in source
    assert "commands_enabled" in source
    for line in (
        "independently_attested: bool = False",
        "studio_identity_verified: bool = False",
        "can_deliver_commands: bool = False",
        "permits_studio_mutation: bool = False",
        "production_writes_enabled: bool = False",
        "source_modified: bool = False",
        "journal_modified: bool = False",
    ):
        assert line in source


def test_host_readonly_bridge_adapter_still_nonauthorizing():
    source = read("server/app/services/readonly_bridge_snapshot.py", optional=True)
    assert "type(bridge) is not StudioBridge" in source
    assert "with self._bridge._lock:" in source
    assert "hmac.new(self._local_key" in source
    assert "permits_studio_mutation: bool = False" in source


def test_shadow_transport_stays_default_disabled_idle_only():
    source = read("server/app/tools/scoped_v2_shadow_transport.py", optional=True)
    assert "shadow_enabled: bool = False" in source
    assert "DEFAULT_PORT = 8768" in source
    assert "self.path not in (\"/pair\", \"/poll\", \"/disconnect\")" in source
    assert '"commands_enabled": False' in source


def test_shadow_plugin_stays_disabled_and_cannot_edit_source():
    source = read("studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua", optional=True)
    assert "local ENABLE_SHADOW_TRANSPORT = false" in source
    assert "ScriptEditorService" not in source
    assert "UpdateSourceAsync" not in source


def test_legacy_scoped_transport_not_replaced_by_shadow():
    source = read("server/app/tools/scoped_cas_transport.py", optional=True)
    assert 'SCOPED_PROTOCOL = "robloxai-scoped-cas-lab-v1"' in source
    assert "PORT = 8767" in source
    assert "v2-shadow" not in source


def test_new_cross_role_file_not_imported_by_legacy_writer():
    for path in (
        "server/app/services/trusted_scoped_dispatch_adapter.py",
        "server/app/services/scoped_cas_lab_session.py",
    ):
        source = read(path, optional=True)
        assert "scoped_v2_host_role_correlation" not in source
        assert "ScopedV2HostRoleCorrelation" not in source
