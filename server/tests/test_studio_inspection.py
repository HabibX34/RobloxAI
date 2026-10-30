# -----------------============================-----------------
# ROBLOXAI | LIVE STUDIO READ-ONLY INSPECTION TESTS
# File: server/tests/test_studio_inspection.py
# Version: 0.1.0  (development Step 14)
# Description: Validate bridge-backed inspection receipts and their honest
#              provenance with a FAKE plugin. Roblox Studio is not contacted.
# -----------------============================-----------------

from __future__ import annotations
# Allows annotation references without eager evaluation.

import hashlib
# Builds genuine SHA-256 digests for strict Step 11 response validation.

from dataclasses import FrozenInstanceError, replace
# Checks immutable receipts and mutated payload handling.

from datetime import timezone
# Checks explicit local UTC receipt metadata.

from uuid import uuid4
# Produces fresh fake-plugin handshake nonces.

from unittest.mock import Mock
# Verifies the facade only uses the expected bridge APIs.

import pytest
# Supports parametrized negative tests and fixtures.

from app.tools import studio_contract as c
# Read-only wire type and strict response decoder.

from app.tools.studio_bridge import (
    BridgeTimeoutError, BridgeUnavailableError, StudioBridge, StudioBridgeError,
)
# Real in-process bridge with authenticated-session simulation.

from app.tools.studio_inspection import InspectionReceipt, StudioInspector
# New developer-facing inspection facade under test.


TOKEN = "I" * 48  # Only a fixed test secret, NOT a reusable production token.


def connect() -> tuple[StudioBridge, str]:
    """Pair a locally simulated plugin with the real session registry."""
    bridge = StudioBridge(pairing_token=TOKEN)
    hello = c.encode_hello(c.StudioHello(
        versions=(1,), capabilities=tuple(sorted(c.READ_OPERATIONS)),
        plugin_version="0.2.0-step14-fake",
    ))
    session = bridge.connect(hello, nonce=str(uuid4()), token=TOKEN)
    return bridge, session["session_id"]


def response(request: c.StudioToolRequest, *, source: str = "return {}", error: str | None = None) -> dict:
    """Construct a strict plugin-looking success/error reply as TEST DATA."""
    base = {
        "type": "response", "version": 1, "request_id": request.request_id,
        "operation": request.operation, "status": "ok", "result": None, "error": None,
    }
    if error is not None:
        base["status"] = "error"
        base["error"] = {"code": error, "message": "The read was denied by a test plugin"}
    elif request.operation == "studio.inspect_hierarchy":
        base["result"] = {
            "root": list(request.target), "truncated": False,
            "nodes": [{"path": list(request.target), "class_name": "ServerScriptService", "child_count": 0}],
        }
    else:
        base["result"] = {
            "target": list(request.target), "class_name": "ModuleScript",
            "source": source, "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        }
    return base


def complete(bridge: StudioBridge, session: str, req: c.StudioToolRequest, packet: dict) -> None:
    """Deliver one reply after a real session poll, in the tested sequence."""
    assert c.decode_request(__import__("json").dumps(bridge.poll({
        "type": "poll", "session_id": session, "sequence": 1,
    }))) == req
    bridge.submit_result({
        "type": "result", "session_id": session, "sequence": 2, "response": packet,
    })


def test_only_real_bridge_can_construct_an_inspector():
    """An arbitrary model-provided mock/dict cannot substitute a bridge."""
    for value in (None, {}, "localhost", Mock(), True, 42):
        with pytest.raises(TypeError, match="StudioBridge"):
            StudioInspector(value)


def test_unpaired_bridge_does_not_claim_to_read_studio():
    """No authentication means no read request can be queued."""
    inspector = StudioInspector(StudioBridge(pairing_token=TOKEN))
    with pytest.raises(BridgeUnavailableError, match="No Studio plugin"):
        inspector.inspect(("ServerScriptService",))
    with pytest.raises(BridgeUnavailableError):
        inspector.read_script(("ServerScriptService", "Main"))


@pytest.mark.parametrize("target", [
    (), ("OtherService",), ("ServerScriptService", ".."),
    ("ServerScriptService", "A/B"), ("game", "Child"),
    ("Workspace", "\x00"), ("ServerScriptService", "\ud800"),
    ("ServerScriptService", "a" * 101), ("ServerScriptService",) * 13,
    42, None, "ServerScriptService", {}, ("ServerScriptService", 0),
])
def test_invalid_targets_fail_before_bridge_dispatch(target):
    """Invalid Studio paths cannot be converted into queued requests."""
    bridge, _ = connect()
    inspector = StudioInspector(bridge)
    with pytest.raises(c.StudioProtocolError):
        inspector.inspect(target)
    assert bridge._tickets == {}


@pytest.mark.parametrize("target", [
    ("game",), ("ServerScriptService",),
    ("ServerScriptService", ".."), ("ServerScriptService", "Main", "x\x00"),
    ("NotAService", "Main"),
])
def test_script_reads_require_specific_valid_script_path(target):
    """The contract enforces an allowed service-rooted script target."""
    bridge, _ = connect()
    with pytest.raises(c.StudioProtocolError):
        StudioInspector(bridge).read_script(target)
    assert bridge._tickets == {}


@pytest.mark.parametrize("depth", [None, True, 0, 7, -1, "2", 1.5, {}, float("inf")])
def test_bad_depth_never_dispatches(depth):
    bridge, _ = connect()
    with pytest.raises(c.StudioProtocolError):
        StudioInspector(bridge).inspect(("ServerScriptService",), max_depth=depth)
    assert bridge._tickets == {}


@pytest.mark.parametrize("timeout", [None, True, 0, -1, 301, "1", [], float("nan"), float("inf")])
def test_bad_timeout_never_dispatches(timeout):
    bridge, _ = connect()
    with pytest.raises(ValueError, match="timeout"):
        StudioInspector(bridge).inspect(("ServerScriptService",), timeout=timeout)
    assert bridge._tickets == {}


def test_validated_hierarchy_returned_as_plugin_report_not_attestation():
    """A correct transport response is still NOT independent Studio proof."""
    bridge, session = connect()
    inspector = StudioInspector(bridge)
    request = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=2)
    bridge.enqueue_read(request)
    complete(bridge, session, request, response(request))
    observation = bridge.wait_result(request.request_id, timeout=0.1)
    receipt = InspectionReceipt(request, observation.response, __import__("datetime").datetime.now(timezone.utc))
    assert receipt.success
    assert receipt.transport_authenticated
    assert receipt.independently_verified is False
    assert receipt.hierarchy.root == ("Workspace",)
    assert receipt.script is None
    assert receipt.error is None
    assert not receipt.source_sha256_validated
    assert receipt.received_at.utcoffset().total_seconds() == 0
    with pytest.raises(FrozenInstanceError):
        receipt.success = False


def test_script_source_digest_rechecked_by_trusted_python_decoder():
    """A fake peer can only report source whose SHA256 matches the content."""
    bridge, session = connect()
    script = "return 'مرحبا 🟦'"
    req = c.make_request("studio.read_script", ("ServerScriptService", "Checkpoint"))
    bridge.enqueue_read(req)
    complete(bridge, session, req, response(req, source=script))
    obs = bridge.wait_result(req.request_id, timeout=0.1)
    rec = InspectionReceipt(req, obs.response, __import__("datetime").datetime.now(timezone.utc))
    assert rec.success
    assert rec.source_sha256_validated
    assert rec.script.source == script
    assert rec.script.sha256 == hashlib.sha256(script.encode("utf-8")).hexdigest()
    assert rec.hierarchy is None
    assert not rec.independently_verified


@pytest.mark.parametrize("error_code", [
    "target_not_found", "not_script", "permission_denied", "target_changed", "timeout", "internal_error",
])
def test_plugin_errors_are_not_confused_with_success(error_code):
    """Failed plugin reads have no data or claim of independent verification."""
    bridge, session = connect()
    req = c.make_request("studio.read_script", ("ServerScriptService", "Checkpoint"))
    bridge.enqueue_read(req)
    complete(bridge, session, req, response(req, error=error_code))
    obs = bridge.wait_result(req.request_id, timeout=0.1)
    rec = InspectionReceipt(req, obs.response, __import__("datetime").datetime.now(timezone.utc))
    assert not rec.success
    assert rec.error.code == error_code
    assert rec.hierarchy is None and rec.script is None
    assert not rec.source_sha256_validated


def test_facade_enqueues_and_waits_using_exact_request(monkeypatch):
    """Simulate a correctly paired, already-validated bridge result."""
    bridge, _ = connect()
    seen = []
    def fake_queue(req):
        seen.append(req)
        return req.request_id
    def fake_wait(request_id, *, timeout):
        assert request_id == seen[0].request_id
        assert timeout == 2
        import json
        parsed = c.decode_response(json.dumps(response(seen[0])), expected_request=seen[0])
        return type("FakeObservation", (), {"response": parsed})()
    monkeypatch.setattr(bridge, "enqueue_read", fake_queue)
    monkeypatch.setattr(bridge, "wait_result", fake_wait)
    receipt = StudioInspector(bridge).inspect(("ServerScriptService",), max_depth=2, timeout=2)
    assert receipt.success
    assert seen[0].operation == "studio.inspect_hierarchy"
    assert seen[0].max_depth == 2


def test_facade_passes_script_query_without_exposing_write_params(monkeypatch):
    bridge, _ = connect()
    seen = []
    def fake_queue(req):
        seen.append(req)
        return req.request_id
    def fake_wait(request_id, *, timeout):
        import json
        return type("FakeObs", (), {"response": c.decode_response(
            json.dumps(response(seen[0])), expected_request=seen[0],
        )})()
    monkeypatch.setattr(bridge, "enqueue_read", fake_queue)
    monkeypatch.setattr(bridge, "wait_result", fake_wait)
    receipt = StudioInspector(bridge).read_script(("ServerScriptService", "Checkpoint"))
    assert receipt.source_sha256_validated
    assert seen[0].operation == "studio.read_script"
    assert seen[0].max_depth is None
    assert b'"source"' not in c.encode_request(seen[0])


def test_mismatched_internal_result_is_caught(monkeypatch):
    """Defense-in-depth even when a broken bridge returns a wrong receipt."""
    bridge, _ = connect()
    foreign = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    import json
    parsed = c.decode_response(json.dumps(response(foreign)), expected_request=foreign)
    monkeypatch.setattr(bridge, "enqueue_read", lambda req: req.request_id)
    monkeypatch.setattr(bridge, "wait_result", lambda *args, **kwargs: type("Fake", (), {"response": parsed})())
    with pytest.raises(StudioBridgeError, match="Mismatched"):
        StudioInspector(bridge).inspect(("Workspace",))


def test_timeout_propagates_without_fake_result(monkeypatch):
    bridge, _ = connect()
    monkeypatch.setattr(bridge, "enqueue_read", lambda req: req.request_id)
    def blocked(*args, **kwargs):
        raise BridgeTimeoutError("Timed out")
    monkeypatch.setattr(bridge, "wait_result", blocked)
    with pytest.raises(BridgeTimeoutError):
        StudioInspector(bridge).inspect(("Workspace",), timeout=0.1)


def test_read_facade_exposes_no_mutating_entrypoints():
    """This step does not implement arbitrary model-triggered execution."""
    bridge, _ = connect()
    inspector = StudioInspector(bridge)
    for name in ("execute", "write", "replace_script", "delete", "create", "apply", "dispatch"):
        assert not hasattr(inspector, name)


def test_plugin_script_has_only_read_handlers_and_hash_self_tests():
    """Static guard until a real Roblox Studio test can execute Luau."""
    from pathlib import Path
    plugin_file = Path(__file__).resolve().parents[2] / "studio-plugin" / "RobloxAI_Bridge.lua"
    lua = plugin_file.read_text(encoding="utf-8")
    assert "ScriptEditorService:GetEditorSource(instance)" in lua
    assert "sha256(\"abc\")" in lua
    assert "utf8.nfcnormalize(segment) == segment" in lua
    assert "studio.inspect_hierarchy" in lua and "studio.read_script" in lua
    assert 'readEditorScript(instance, request.target)' in lua
    assert "ScriptEditorService:UpdateSourceAsync" not in lua
    assert "loadstring(" not in lua
    assert "RespondWithDisabledRead" not in lua
    assert "respondWithDisabledRead" not in lua
    assert "Script.Source =" not in lua
