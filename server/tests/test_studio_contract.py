# -----------------============================-----------------
# ROBLOXAI | STUDIO WIRE CONTRACT TESTS
# File: server/tests/test_studio_contract.py
# Version: 0.1.0  (development Step 11)
# Description: Validates protocol versions, typed request/response data,
#              bounded UTF-8 JSON, target correlation, and read-only rules.
#              No Ollama calls, Studio plugin, files, or database writes.
# -----------------============================-----------------

from __future__ import annotations
# Allows type annotations to refer to the module's immutable records.

import hashlib
# Computes the reference digest for synthetic Luau source snapshots.

import json
# Constructs controlled malicious/valid wire envelopes in tests only.

from dataclasses import FrozenInstanceError, replace
# Confirms returned records cannot be assigned and makes altered fixtures.

from uuid import uuid4
# Produces an intentionally different request identifier.

import pytest
# Supplies parametrized adversarial cases and expected errors.

from app.tools import studio_contract as c
# The read-only protocol module under test; never a Studio executor.


# ============================================================
# Pure fixture creators (no model or network)
# ============================================================

def dump(value: object) -> bytes:
    """Build a synthetic JSON packet for a pretend plugin."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def inspect_request() -> c.StudioToolRequest:
    """A safe and bounded hierarchy-inspection request."""
    return c.make_request("studio.inspect_hierarchy", ("ServerScriptService",), max_depth=2)


def script_request() -> c.StudioToolRequest:
    """A safe read-only request for one named script."""
    return c.make_request("studio.read_script", ("ServerScriptService", "CheckpointManager"))


def request_dict(request: c.StudioToolRequest) -> dict:
    """Return a mutable copy of the complete valid request envelope."""
    return json.loads(c.encode_request(request))


def success_hierarchy(request: c.StudioToolRequest) -> dict:
    """Synthetic hierarchy returned by a *mock* Studio plugin."""
    root = list(request.target)
    return {
        "type": "response", "version": 1, "request_id": request.request_id,
        "operation": request.operation, "status": "ok", "error": None,
        "result": {
            "root": root, "truncated": False,
            "nodes": [
                {"path": root, "class_name": "ServerScriptService", "child_count": 1},
                {"path": [*root, "CheckpointManager"], "class_name": "ModuleScript", "child_count": 0},
            ],
        },
    }


def success_script(request: c.StudioToolRequest, source: str = "return {}") -> dict:
    """Synthetic source and its SHA-256; not read from a real game."""
    return {
        "type": "response", "version": 1, "request_id": request.request_id,
        "operation": request.operation, "status": "ok", "error": None,
        "result": {
            "target": list(request.target), "class_name": "ModuleScript",
            "source": source, "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        },
    }


def failed_response(request: c.StudioToolRequest) -> dict:
    """Synthetic error response to test failures as typed data."""
    return {
        "type": "response", "version": 1, "request_id": request.request_id,
        "operation": request.operation, "status": "error", "result": None,
        "error": {"code": "target_not_found", "message": "The requested object does not exist"},
    }


# ============================================================
# Hello and strict version negotiation
# ============================================================

def test_hello_roundtrip() -> None:
    """A version-1 read-only peer can advertise its interface safely."""
    hello = c.StudioHello((1,), ("studio.read_script", "studio.inspect_hierarchy"), "0.1.0")
    assert c.decode_hello(c.encode_hello(hello)) == hello


def test_hello_negotiation_returns_only_read_operations() -> None:
    """Negotiation is capability intersection, not tool authorization."""
    hello = c.StudioHello((2, 1), ("studio.read_script",), "0.1.0")
    negotiation = c.negotiate_hello(hello)
    assert negotiation.version == 1
    assert negotiation.capabilities == ("studio.read_script",)


def test_hello_empty_capabilities_allowed() -> None:
    """An available plugin is not required to support either read command."""
    hello = c.StudioHello((1,), (), "dev")
    assert c.negotiate_hello(hello).capabilities == ()


def test_hello_future_version_without_overlap_rejected() -> None:
    """Do not downgrade by guessing unknown message layouts."""
    with pytest.raises(c.StudioProtocolVersionError):
        c.negotiate_hello(c.StudioHello((2,), (), "dev"))


@pytest.mark.parametrize("versions", [[], [True], [0], [-1], [1, 1], ["1"], list(range(1, 11)), "1", None])
def test_hello_rejects_invalid_versions(versions) -> None:
    """Reject duplicate, boolean, oversized and non-integer version lists."""
    with pytest.raises(c.StudioProtocolError):
        c.decode_hello(dump({"type": "hello", "versions": versions, "capabilities": [], "plugin_version": "dev"}))


@pytest.mark.parametrize("capabilities", [
    ["studio.replace_script_source"], ["os.execute"],
    ["studio.read_script", "studio.read_script"], [True], "studio.read_script", None,
    ["studio.inspect_hierarchy", "studio.read_script", "unknown"],
])
def test_hello_rejects_unsupported_capabilities(capabilities) -> None:
    """An unknown plugin capability cannot expand the read-only allowlist."""
    with pytest.raises(c.StudioProtocolError):
        c.decode_hello(dump({"type": "hello", "versions": [1], "capabilities": capabilities, "plugin_version": "dev"}))


@pytest.mark.parametrize("label", ["", " dev", "dev\n", "dev\u0000x", "A" * 65, None, 2])
def test_hello_rejects_unprintable_or_bad_plugin_labels(label) -> None:
    """An advertised plugin version is informational but still bounded."""
    with pytest.raises(c.StudioProtocolError):
        c.decode_hello(dump({"type": "hello", "versions": [1], "capabilities": [], "plugin_version": label}))


@pytest.mark.parametrize("mutation", [
    {"type": "response"}, {"unexpected": True}, {"versions": [1, 1]},
])
def test_hello_strict_top_level_schema(mutation) -> None:
    """No capability, approval, or execution fields can hide in hello."""
    value = {"type": "hello", "versions": [1], "capabilities": [], "plugin_version": "dev"}
    value.update(mutation)
    with pytest.raises(c.StudioProtocolError):
        c.decode_hello(dump(value))


# ============================================================
# Request factories and immutable values
# ============================================================

def test_hierarchy_request_roundtrip() -> None:
    """The root and depth survive strict JSON transport serialization."""
    request = inspect_request()
    assert request.version == 1
    assert request.max_depth == 2
    assert c.decode_request(c.encode_request(request)) == request


def test_read_script_request_roundtrip() -> None:
    """Reading a specific script never has a hidden depth parameter."""
    request = script_request()
    assert request.max_depth is None
    assert c.decode_request(c.encode_request(request)) == request


def test_request_factory_ids_are_unique_canonical_uuids() -> None:
    """Correlation uses fresh IDs instead of user/model-controlled tokens."""
    a = inspect_request()
    b = inspect_request()
    assert a.request_id != b.request_id
    assert c.decode_request(c.encode_request(a)).request_id == a.request_id


def test_factory_accepts_preset_valid_request_id() -> None:
    """A trusted caller may assign a UUID for its own outstanding-request table."""
    request_id = str(uuid4())
    assert c.make_request("studio.inspect_hierarchy", ["Workspace"], max_depth=1, request_id=request_id).request_id == request_id


def test_successful_request_is_frozen() -> None:
    """Request target/action cannot be changed by property assignment."""
    with pytest.raises(FrozenInstanceError):
        inspect_request().operation = "studio.replace_script_source"


def test_allowed_game_root_for_hierarchy_only() -> None:
    """game may be inspected only as the root, never as a dotted path."""
    assert c.make_request("studio.inspect_hierarchy", ("game",), max_depth=1).target == ("game",)


@pytest.mark.parametrize("operation", [
    "studio.replace_script_source", "studio.execute_luau", "file.write", "", None, True,
])
def test_read_only_allowlist_rejects_mutation_operations(operation) -> None:
    """No write-like operation can become a tool request at Step 11."""
    with pytest.raises(c.StudioProtocolError):
        c.make_request(operation, ("Workspace",), max_depth=2)


@pytest.mark.parametrize("depth", [0, -1, 7, 1.0, True, False, "2", None])
def test_inspection_requires_integer_depth_one_to_six(depth) -> None:
    """Guard against bool-as-int and unbounded hierarchy recursion."""
    with pytest.raises(c.StudioProtocolError):
        c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=depth)


def test_read_script_refuses_max_depth() -> None:
    """Even a syntactically valid extra option is forbidden for script reads."""
    with pytest.raises(c.StudioProtocolError):
        c.make_request("studio.read_script", ("ServerScriptService", "X"), max_depth=1)


@pytest.mark.parametrize("target", [
    [], ["UnknownService"], ["game", "Workspace"],
    ["Workspace", ".."], ["Workspace", "."],
    ["Workspace", " A"], ["Workspace", "A "],
    ["Workspace", "A/B"], ["Workspace", "A\\B"],
    ["Workspace", "A\nB"], ["Workspace", "A\x00B"],
    ["Workspace", "A" * 101], ["Workspace"] + ["A"] * 12,
    ["Workspace", 5], ["Workspace", True], "Workspace", None,
    ["Workspace", "e\u0301"],
])
def test_invalid_paths_are_rejected(target) -> None:
    """Never interpret dotted Luau expressions or filesystem-like paths."""
    with pytest.raises(c.StudioProtocolError):
        c.make_request("studio.inspect_hierarchy", target, max_depth=1)


@pytest.mark.parametrize("target", [
    ["Workspace"], ["game", "Script"], ["ServerScriptService", ".."],
    ["Workspace", "bad/script"], ["Workspace", ""],
])
def test_script_reads_require_specific_valid_service_target(target) -> None:
    """A script read cannot target a whole service or ambiguous hierarchy."""
    with pytest.raises(c.StudioProtocolError):
        c.make_request("studio.read_script", target)


@pytest.mark.parametrize("field,value", [
    ("version", 2), ("version", True), ("request_id", "not-a-uuid"),
    ("request_id", str(uuid4()).upper()), ("request_id", True),
    ("operation", "studio.replace_script_source"), ("type", "hello"),
])
def test_decode_request_rejects_wrong_metadata(field, value) -> None:
    """Version, request identity, and read operation are mandatory."""
    payload = request_dict(inspect_request())
    payload[field] = value
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(dump(payload))


def test_decode_request_rejects_extra_field() -> None:
    """Remote data cannot sneak 'approved' into an otherwise valid request."""
    payload = request_dict(inspect_request())
    payload["approved"] = True
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(dump(payload))


def test_decode_request_rejects_duplicate_json_keys() -> None:
    """The JSON decoder must not silently choose the latter operation."""
    request = request_dict(inspect_request())
    raw = c.encode_request(inspect_request()).decode("utf-8")
    raw = raw.replace('"operation":', '"operation":"studio.replace_script_source","operation":', 1)
    with pytest.raises(c.StudioProtocolError, match="Duplicate"):
        c.decode_request(raw)


@pytest.mark.parametrize("raw", [
    b"", b"{", b"\xff", b"[]", "null", '"hello"',
    b"{" + b" " * c.MAX_REQUEST_BYTES + b"}",
    '{"version": NaN}', '{"version": Infinity}',
])
def test_bad_or_oversized_request_json_rejected(raw) -> None:
    """Reject invalid/oversized input before any typed handling."""
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(raw)


def test_request_rejects_unknown_parameters() -> None:
    """A caller cannot embed source text or write instructions in a read."""
    payload = request_dict(inspect_request())
    payload["parameters"]["source"] = "print('unsafe')"
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(dump(payload))


def test_read_script_rejects_any_parameters() -> None:
    """Script reading is parameterless, by design."""
    payload = request_dict(script_request())
    payload["parameters"] = {"allow_write": False}
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(dump(payload))


# ============================================================
# Read-only hierarchy responses (never verified as live Studio)
# ============================================================

def test_successful_hierarchy_response() -> None:
    """A valid mock reply yields a frozen, root-anchored snapshot."""
    req = inspect_request()
    result = c.decode_response(dump(success_hierarchy(req)), expected_request=req)
    assert result.status == "ok" and result.error is None
    assert len(result.result.nodes) == 2
    assert result.result.nodes[0].path == req.target
    with pytest.raises(FrozenInstanceError):
        result.result.truncated = True


def test_hierarchy_response_allows_accurate_truncation_flag() -> None:
    """A plugin may explicitly report that its node list is truncated."""
    req = inspect_request()
    packet = success_hierarchy(req)
    packet["result"]["truncated"] = True
    assert c.decode_response(dump(packet), expected_request=req).result.truncated is True


def test_hierarchy_response_allows_only_root() -> None:
    """Empty services can return a node list containing just their root."""
    req = inspect_request()
    packet = success_hierarchy(req)
    packet["result"]["nodes"] = packet["result"]["nodes"][:1]
    assert len(c.decode_response(dump(packet), expected_request=req).result.nodes) == 1


@pytest.mark.parametrize("mutation", [
    lambda r: r["result"].update(root=["Workspace"]),
    lambda r: r["result"]["nodes"].append({"path": ["Workspace"], "class_name": "Folder", "child_count": 0}),
    lambda r: r["result"]["nodes"].append({"path": ["ServerScriptService", "A", "B", "C"], "class_name": "Part", "child_count": 0}),
    lambda r: r["result"]["nodes"].append(r["result"]["nodes"][0]),
    lambda r: r["result"]["nodes"].reverse(),
    lambda r: r["result"].update(nodes=[]),
    lambda r: r["result"].update(truncated=1),
    lambda r: r["result"]["nodes"][0].update(child_count=True),
    lambda r: r["result"]["nodes"][0].update(class_name="Folder;os.execute"),
    lambda r: r["result"]["nodes"][0].update(code="print('hello')"),
])
def test_invalid_hierarchy_snapshots_are_rejected(mutation) -> None:
    """Check exact root, node uniqueness, depth, class and field schemas."""
    req = inspect_request()
    packet = success_hierarchy(req)
    mutation(packet)
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(packet), expected_request=req)


def test_hierarchy_node_limit_enforced() -> None:
    """Reject more than the maximum number of entries in a hierarchy."""
    req = inspect_request()
    packet = success_hierarchy(req)
    nodes = packet["result"]["nodes"][:1]
    nodes.extend({"path": ["ServerScriptService", f"Child{i}"], "class_name": "Part", "child_count": 0} for i in range(501))
    packet["result"]["nodes"] = nodes
    with pytest.raises(c.StudioProtocolError, match="500"):
        c.decode_response(dump(packet), expected_request=req)


# ============================================================
# Script source responses, hash integrity and strict correlation
# ============================================================

def test_successful_script_read_with_hash() -> None:
    """The exact returned UTF-8 source must match its digest."""
    req = script_request()
    response = c.decode_response(dump(success_script(req)), expected_request=req)
    assert response.status == "ok" and response.error is None
    assert response.result.source == "return {}"
    assert len(response.result.sha256) == 64


def test_empty_script_source_is_valid() -> None:
    """An existing empty ModuleScript is a valid observed script."""
    req = script_request()
    assert c.decode_response(dump(success_script(req, "")), expected_request=req).result.source == ""


def test_unicode_luau_source_hash_uses_exact_utf8() -> None:
    """Emoji/non-ASCII source bytes are counted before hashing."""
    req = script_request()
    source = "return 'مرحبا 🌟'"
    result = c.decode_response(dump(success_script(req, source)), expected_request=req).result
    assert result.sha256 == hashlib.sha256(source.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("mutation", [
    lambda r: r["result"].update(source="changed"),
    lambda r: r["result"].update(sha256="0" * 64),
    lambda r: r["result"].update(sha256="A" * 64),
    lambda r: r["result"].update(sha256="oops"),
    lambda r: r["result"].update(target=["ServerScriptService", "Different"]),
    lambda r: r["result"].update(class_name="Folder"),
    lambda r: r["result"].update(source=123),
    lambda r: r["result"].update(execute=True),
])
def test_script_data_mismatch_is_rejected(mutation) -> None:
    """No forged SHA, target drift, hidden operations or wrong classes."""
    req = script_request()
    packet = success_script(req)
    mutation(packet)
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(packet), expected_request=req)


def test_script_source_byte_limit_enforced() -> None:
    """A 64-KiB bound applies to encoded bytes, not just codepoints."""
    req = script_request()
    packet = success_script(req, "🌟" * (c.MAX_SCRIPT_SOURCE_BYTES // 4 + 1))
    with pytest.raises(c.StudioProtocolError, match="64-KiB"):
        c.decode_response(dump(packet), expected_request=req)


def test_script_source_exact_boundary_succeeds() -> None:
    """A source exactly 65,536 UTF-8 bytes is allowed."""
    req = script_request()
    source = "a" * c.MAX_SCRIPT_SOURCE_BYTES
    assert len(c.decode_response(dump(success_script(req, source)), expected_request=req).result.source) == c.MAX_SCRIPT_SOURCE_BYTES


def test_read_reply_cannot_claim_a_different_request_id() -> None:
    """An unrelated valid UUID must never satisfy an outstanding read."""
    req = script_request()
    packet = success_script(req)
    packet["request_id"] = str(uuid4())
    with pytest.raises(c.StudioResponseMismatchError):
        c.decode_response(dump(packet), expected_request=req)


def test_read_reply_cannot_claim_a_different_operation() -> None:
    """Correlation includes operation as well as UUID."""
    req = script_request()
    packet = success_script(req)
    packet["operation"] = "studio.inspect_hierarchy"
    with pytest.raises(c.StudioResponseMismatchError):
        c.decode_response(dump(packet), expected_request=req)


@pytest.mark.parametrize("field,value", [
    ("version", 2), ("version", True), ("status", "approved"),
    ("type", "request"), ("request_id", "invalid"),
])
def test_bad_response_metadata_is_rejected(field, value) -> None:
    """A response never carries approvals or unsupported wire versions."""
    req = script_request()
    packet = success_script(req)
    packet[field] = value
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(packet), expected_request=req)


def test_result_with_extra_approval_field_is_rejected() -> None:
    """A plugin must not define executable 'permission granted' fields."""
    req = script_request()
    packet = success_script(req)
    packet["authorized"] = True
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(packet), expected_request=req)


def test_response_requires_matching_valid_expected_request() -> None:
    """Malformed Python requests aren't allowed to validate real responses."""
    req = script_request()
    forged = replace(req, operation="studio.replace_script_source")
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(success_script(req)), expected_request=forged)


# ============================================================
# Error packets and invalid success/error combinations
# ============================================================

def test_plugin_error_decoded_as_data() -> None:
    """A missing object is a result status, never a Python command."""
    req = script_request()
    response = c.decode_response(dump(failed_response(req)), expected_request=req)
    assert response.status == "error" and response.result is None
    assert response.error.code == "target_not_found"


@pytest.mark.parametrize("mutation", [
    lambda r: r.update(result={}),
    lambda r: r.update(error=None),
    lambda r: r["error"].update(code="run_luau"),
    lambda r: r["error"].update(message="bad\nlog injection"),
    lambda r: r["error"].update(message=""),
    lambda r: r["error"].update(message="x" * 301),
    lambda r: r["error"].update(extra=True),
    lambda r: r.update(status="approved"),
])
def test_invalid_error_response_rejected(mutation) -> None:
    """Error messages stay bounded data with a strict code allowlist."""
    req = script_request()
    packet = failed_response(req)
    mutation(packet)
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(packet), expected_request=req)


def test_success_cannot_contain_error() -> None:
    """Conflicting status fields must not be silently interpreted."""
    req = script_request()
    packet = success_script(req)
    packet["error"] = {"code": "timeout", "message": "slow"}
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(dump(packet), expected_request=req)


def test_response_size_is_bounded() -> None:
    """Even syntactically valid JSON is rejected above the response limit."""
    req = script_request()
    packet = success_script(req)
    packet["result"]["source"] = "a" * c.MAX_RESPONSE_BYTES
    with pytest.raises(c.StudioProtocolError, match="byte limit"):
        c.decode_response(dump(packet), expected_request=req)


def test_truncated_invalid_unicode_rejected() -> None:
    """Malformed byte sequences never become partial source content."""
    req = script_request()
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(b"\xff", expected_request=req)


def test_no_execution_entrypoints() -> None:
    """The contract cannot dispatch requests, run Luau or edit Studio."""
    for attribute in ("execute", "dispatch", "apply", "write_script", "run_luau", "connect", "send_request"):
        assert not hasattr(c, attribute)


# ============================================================
# Additional UTF-8 and JSON parser hardening
# ============================================================

def test_extremely_long_json_integer_is_a_protocol_error() -> None:
    """Python 3.11+ protects huge integers; expose only our error type."""
    req = request_dict(inspect_request())
    # Manually construct a long numeric field within the 8-KiB wire cap.
    raw = c.encode_request(inspect_request()).decode("utf-8")
    raw = raw.replace('"version":1', '"version":' + '9' * 5000)
    with pytest.raises(c.StudioProtocolError):
        c.decode_request(raw)


def test_surrogate_plugin_version_is_rejected() -> None:
    """Escaped invalid Unicode must not leak into logs or the bridge."""
    raw = b'{"type":"hello","versions":[1],"capabilities":[],"plugin_version":"\\ud800"}'
    with pytest.raises(c.StudioProtocolError):
        c.decode_hello(raw)


def test_surrogate_error_message_is_rejected() -> None:
    """A malformed remote error must not contaminate human-facing output."""
    req = script_request()
    packet = failed_response(req)
    packet["error"]["message"] = "\ud800"
    # Escaped JSON can represent a lone surrogate, even though UTF-8 cannot.
    wire = json.dumps(packet, ensure_ascii=True).encode("utf-8")
    with pytest.raises(c.StudioProtocolError):
        c.decode_response(wire, expected_request=req)
