# -----------------============================-----------------
# ROBLOXAI | TRUSTED STUDIO MESSAGE CONTRACT
# File: server/app/tools/studio_contract.py
# Version: 0.1.0  (development Step 11)
# Description: Describes and validates VERSIONED, READ-ONLY messages
#              for a future local Roblox Studio plugin bridge.
#
# Security boundaries:
# - No HTTP server, plugin connection, dispatcher, or Studio API calls.
# - Messages are data; parsing a message DOES NOT perform an action.
# - No script replacements, arbitrary code execution, or file writes.
# - Plugin-reported results are NOT authenticated or independently verified.
# - An action draft, approval, or request ID is NOT an execution capability.
# -----------------============================-----------------

from __future__ import annotations
# Postpones evaluation of annotations, including later-defined result types.

import hashlib
# Independently checks SHA-256 digests of UTF-8 Luau source text.

import json
# Encodes strict JSON wire messages without interpreting them as code.

import re
# Validates stable request identifiers and Roblox class names.

import unicodedata
# Rejects ambiguous noncanonical Unicode instance-name segments.

from dataclasses import dataclass
# Creates immutable message/value objects for callers to inspect.

from typing import TYPE_CHECKING
# Allows an ActionService type hint without importing it on every request.

from uuid import UUID, uuid4
# Creates unique request identifiers and validates received UUID strings.

if TYPE_CHECKING:
    # Only a type hint: the actual ProposedAction is imported only when
    # the optional draft adapter is explicitly called.
    from app.services.action_service import ProposedAction


# ============================================================
# Fixed v0.1 protocol capabilities and resource limits
# ============================================================

# Version 1 is the ONLY wire format supported by this module. Future
# revisions must negotiate explicitly rather than silently guessing fields.
PROTOCOL_VERSION = 1

# Studio execution and mutations do not appear in the wire allowlist.
# This should match the read-only subset of ActionService.SUPPORTED_ACTIONS.
READ_OPERATIONS = frozenset({"studio.inspect_hierarchy", "studio.read_script"})

# The target roots mirror ActionService's current allowed service roots.
# A compatibility test guards against accidental drift between modules.
ALLOWED_ROOTS = frozenset({
    "game", "Workspace", "ReplicatedStorage", "ReplicatedFirst",
    "ServerScriptService", "ServerStorage", "StarterPlayer", "StarterGui",
    "StarterPack", "Lighting", "SoundService", "Teams", "Players",
    "TestService", "Chat", "TextChatService",
})

# Keep requests small; script/hierarchy replies need a larger bound.
MAX_REQUEST_BYTES = 8192
MAX_HELLO_BYTES = 4096
MAX_RESPONSE_BYTES = 262144
MAX_SCRIPT_SOURCE_BYTES = 65536
MAX_HIERARCHY_NODES = 500
MAX_TARGET_SEGMENTS = 12
MAX_TARGET_SEGMENT_CHARS = 100
MAX_HIERARCHY_DEPTH = 6

# Values returned by a future plugin, not executable exception types.
ERROR_CODES = frozenset({
    "invalid_request", "unsupported_operation", "target_not_found",
    "not_script", "permission_denied", "timeout", "internal_error",
    "not_connected", "target_changed",
})

# A defensive class-name syntax; Studio classes such as ModuleScript,
# Folder, Part, and ServerScriptService fit this ordinary pattern.
_CLASS_NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,79}\Z")
_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
_BAD_SEGMENT_RE = re.compile(r"[\x00-\x1f\x7f/\\]")


# ============================================================
# Distinguishable validation and correlation failures
# ============================================================

class StudioProtocolError(ValueError):
    """An encoded Studio message violates the strict v0.1 contract."""


class StudioProtocolVersionError(StudioProtocolError):
    """No mutually supported or permitted protocol version exists."""


class StudioResponseMismatchError(StudioProtocolError):
    """A response does not match the exact outstanding read request."""


# ============================================================
# Immutable, NON-EXECUTING protocol objects
# ============================================================

@dataclass(frozen=True)
class StudioHello:
    """Plugin-advertised versions and capabilities, not authentication."""

    versions: tuple[int, ...]
    # Every wire version the sender claims to understand.

    capabilities: tuple[str, ...]
    # Operations the sender CLAIMS to support. Never grants permissions.

    plugin_version: str
    # Informational label. Do not trust it as plugin identity.


@dataclass(frozen=True)
class StudioNegotiation:
    """Version/capability overlap selected by trusted Python code."""

    version: int
    # Chosen shared message schema version; currently 1.

    capabilities: tuple[str, ...]
    # Intersection with our READ-ONLY operation allowlist.


@dataclass(frozen=True)
class StudioToolRequest:
    """One safely validated proposal for a read-only plugin operation."""

    version: int
    # Schema version, not the user's Roblox game version.

    request_id: str
    # UUID used for matching a single future plugin response.

    operation: str
    # Exact read-only operation from READ_OPERATIONS.

    target: tuple[str, ...]
    # Canonical Roblox Instance path as segments, never Luau code.

    max_depth: int | None
    # Only hierarchy inspection has a depth parameter (1–6).


@dataclass(frozen=True)
class StudioToolError:
    """Reported plugin failure, kept as ordinary untrusted data."""

    code: str
    # One bounded, documented error category.

    message: str
    # Short human-readable explanation; not a Python exception to run.


@dataclass(frozen=True)
class StudioHierarchyNode:
    """One plugin-reported node, bounded by the requested root/depth."""

    path: tuple[str, ...]
    # Full path of this node. It must stay beneath the requested root.

    class_name: str
    # Claimed Roblox class name, not confirmed without an authenticated bridge.

    child_count: int
    # Claimed immediate-child count, never used for authorization.


@dataclass(frozen=True)
class StudioHierarchyResult:
    """Read-only hierarchy snapshot reported by a future plugin."""

    root: tuple[str, ...]
    # Exact target requested by the client.

    nodes: tuple[StudioHierarchyNode, ...]
    # Includes the requested root as the FIRST entry.

    truncated: bool
    # Indicates the plugin says it omitted nodes to respect output limits.


@dataclass(frozen=True)
class StudioScriptResult:
    """Luau script source returned as DATA, never run by this module."""

    target: tuple[str, ...]
    # Exact requested script Instance path.

    class_name: str
    # Script, LocalScript, or ModuleScript only.

    source: str
    # UTF-8 text (may be empty), capped at 64 KiB.

    sha256: str
    # Computed digest of the *exact* UTF-8 source, checked on decode.


@dataclass(frozen=True)
class StudioToolResponse:
    """Correlated response; does not by itself prove live Studio execution."""

    version: int
    request_id: str
    operation: str
    status: str
    # Exactly "ok" or "error".

    result: StudioHierarchyResult | StudioScriptResult | None
    # Non-None only on success.

    error: StudioToolError | None
    # Non-None only on failure.


# ============================================================
# Strict JSON and elementary field-checking helpers
# ============================================================

def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    """Fail instead of allowing duplicate keys to override earlier data."""

    parsed: dict = {}
    for key, value in pairs:
        if key in parsed:
            raise StudioProtocolError(f"Duplicate JSON field: {key}")
        parsed[key] = value
    return parsed


def _reject_constant(value: str) -> None:
    """Disallow NaN/Infinity even when Python's JSON decoder accepts them."""

    raise StudioProtocolError(f"Invalid JSON numeric constant: {value}")


def _loads(data: bytes | str, *, max_bytes: int) -> object:
    """Decode one bounded complete UTF-8 JSON document."""

    # Encoding is validated BEFORE json.loads, preventing oversized input.
    if type(data) is str:
        try:
            raw = data.encode("utf-8")
        except UnicodeError as exc:
            raise StudioProtocolError("Message is not valid UTF-8 text") from exc
    elif type(data) is bytes:
        raw = data
    else:
        raise StudioProtocolError("Wire message must be UTF-8 bytes or text")

    if not raw or len(raw) > max_bytes:
        raise StudioProtocolError("Wire message is empty or exceeds its byte limit")
    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_keys,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        # json.loads can also raise ValueError on extremely long integers.
        # Preserve our deliberately specific errors for duplicate keys and
        # nonstandard constants instead of hiding their diagnostic message.
        if isinstance(exc, StudioProtocolError):
            raise
        raise StudioProtocolError("Wire message is not one valid UTF-8 JSON document") from exc


def _dumps(value: object, *, max_bytes: int) -> bytes:
    """Use deterministic JSON serialization and enforce exact byte length."""

    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise StudioProtocolError("Cannot encode this wire message") from exc

    if not encoded or len(encoded) > max_bytes:
        raise StudioProtocolError("Encoded wire message exceeds its byte limit")
    return encoded


def _object(value: object, *, keys: set[str], label: str) -> dict:
    """Require a dict with EXACT fields; ignore no unknown authority keys."""

    if type(value) is not dict or set(value) != keys:
        raise StudioProtocolError(f"{label} must contain exactly {sorted(keys)}")
    return value


def _version(value: object) -> int:
    """Require the current integer version, excluding boolean True."""

    if type(value) is not int or value != PROTOCOL_VERSION:
        raise StudioProtocolVersionError(f"Unsupported Studio protocol version: {value!r}")
    return value


def _uuid(value: object) -> str:
    """Accept canonical lowercase UUID4 identifiers only."""

    if type(value) is not str:
        raise StudioProtocolError("request_id must be a canonical UUID4 string")
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise StudioProtocolError("request_id must be a canonical UUID4 string") from exc
    if parsed.version != 4 or str(parsed) != value:
        raise StudioProtocolError("request_id must be a canonical UUID4 string")
    return value


def _target(value: object, *, script: bool) -> tuple[str, ...]:
    """Canonicalize and check bounded Instance-path segments."""

    # Accept a tuple from trusted Python callers or a list from JSON.
    if type(value) not in (list, tuple) or not 1 <= len(value) <= MAX_TARGET_SEGMENTS:
        raise StudioProtocolError("target requires 1 to 12 path segments")

    for segment in value:
        if (
            type(segment) is not str
            or not 1 <= len(segment) <= MAX_TARGET_SEGMENT_CHARS
            or segment != segment.strip()
            or segment in (".", "..")
            or _BAD_SEGMENT_RE.search(segment) is not None
            or unicodedata.normalize("NFC", segment) != segment
        ):
            raise StudioProtocolError("Invalid or noncanonical Roblox Instance path segment")
        try:
            segment.encode("utf-8")
        except UnicodeError as exc:
            raise StudioProtocolError("Invalid UTF-8 Instance path segment") from exc

    if value[0] not in ALLOWED_ROOTS:
        raise StudioProtocolError("Instance path must start with an allowed Roblox root")
    if script and (len(value) < 2 or value[0] == "game"):
        raise StudioProtocolError("Script reads require a service-rooted, specific script target")
    if not script and value[0] == "game" and len(value) != 1:
        raise StudioProtocolError("Use a service root instead of game for nested paths")

    return tuple(value)


def _class_name(value: object) -> str:
    """Reject non-string or control-filled claimed class names."""

    if type(value) is not str or _CLASS_NAME_RE.fullmatch(value) is None:
        raise StudioProtocolError("Invalid Roblox class_name")
    return value


# ============================================================
# Plugin hello: VERSION NEGOTIATION ONLY, never authentication
# ============================================================

def decode_hello(wire: bytes | str) -> StudioHello:
    """Validate a peer's claimed versions/capabilities."""

    value = _object(
        _loads(wire, max_bytes=MAX_HELLO_BYTES),
        keys={"type", "versions", "capabilities", "plugin_version"},
        label="hello",
    )
    if value["type"] != "hello":
        raise StudioProtocolError("Expected a hello message")

    # A peer can advertise future versions, but this module negotiates
    # only versions it actually supports. No duplicate/bool versions.
    versions = value["versions"]
    if (
        type(versions) is not list
        or not 1 <= len(versions) <= 8
        or any(type(v) is not int or not 1 <= v <= 1000 for v in versions)
        or len(versions) != len(set(versions))
    ):
        raise StudioProtocolError("hello.versions must contain distinct positive integers")

    # Unknown capabilities fail closed rather than being forwarded to a
    # future privileged connection or treated as permission to write.
    caps = value["capabilities"]
    if (
        type(caps) is not list
        or len(caps) > len(READ_OPERATIONS)
        or any(type(cap) is not str or cap not in READ_OPERATIONS for cap in caps)
        or len(caps) != len(set(caps))
    ):
        raise StudioProtocolError("hello.capabilities contains unsupported or duplicate operations")

    label = value["plugin_version"]
    if (
        type(label) is not str
        or not 1 <= len(label) <= 64
        or label != label.strip()
        or any(ord(c) < 32 or ord(c) == 127 for c in label)
    ):
        raise StudioProtocolError("plugin_version must be a short printable label")

    # JSON escapes may decode into isolated surrogate codepoints. Reject
    # those values before the label reaches logging or a future bridge.
    try:
        label.encode("utf-8")
    except UnicodeError as exc:
        raise StudioProtocolError("plugin_version is not valid UTF-8 text") from exc
    return StudioHello(tuple(versions), tuple(caps), label)


def encode_hello(hello: StudioHello) -> bytes:
    """Serialize the same strictly limited hello format for local tests."""

    if not isinstance(hello, StudioHello):
        raise StudioProtocolError("hello must be a StudioHello object")
    wire = _dumps({
        "type": "hello",
        "versions": list(hello.versions),
        "capabilities": list(hello.capabilities),
        "plugin_version": hello.plugin_version,
    }, max_bytes=MAX_HELLO_BYTES)
    decode_hello(wire)
    return wire


def negotiate_hello(hello: StudioHello) -> StudioNegotiation:
    """Choose a shared read-only version/capability set."""

    # Revalidate manually constructed dataclasses, not just parsed JSON.
    checked = decode_hello(encode_hello(hello))
    if PROTOCOL_VERSION not in checked.versions:
        raise StudioProtocolVersionError("No mutually supported Studio protocol version")
    return StudioNegotiation(
        version=PROTOCOL_VERSION,
        capabilities=tuple(sorted(set(checked.capabilities) & READ_OPERATIONS)),
    )


# ============================================================
# Request factory and wire validation
# ============================================================

def decode_request(wire: bytes | str) -> StudioToolRequest:
    """Validate a complete read-only request received as JSON."""

    payload = _object(
        _loads(wire, max_bytes=MAX_REQUEST_BYTES),
        keys={"type", "version", "request_id", "operation", "target", "parameters"},
        label="request",
    )
    if payload["type"] != "request":
        raise StudioProtocolError("Expected a request message")
    version = _version(payload["version"])
    request_id = _uuid(payload["request_id"])
    operation = payload["operation"]

    # 'studio.replace_script_source' and arbitrary commands NEVER pass.
    if type(operation) is not str or operation not in READ_OPERATIONS:
        raise StudioProtocolError("Only explicitly allowlisted read operations are supported")
    target = _target(payload["target"], script=(operation == "studio.read_script"))
    parameters = payload["parameters"]

    if operation == "studio.inspect_hierarchy":
        _object(parameters, keys={"max_depth"}, label="inspect parameters")
        depth = parameters["max_depth"]
        if type(depth) is not int or not 1 <= depth <= MAX_HIERARCHY_DEPTH:
            raise StudioProtocolError("max_depth must be an integer from 1 to 6")
    else:
        _object(parameters, keys=set(), label="read_script parameters")
        depth = None

    return StudioToolRequest(version, request_id, operation, target, depth)


def encode_request(request: StudioToolRequest) -> bytes:
    """Encode and revalidate a trusted Python request before any transfer."""

    if not isinstance(request, StudioToolRequest):
        raise StudioProtocolError("Expected a StudioToolRequest")
    # Manually constructed frozen records may contain invalid values.
    # Check type before list() so None cannot leak a raw TypeError.
    if type(request.target) not in (tuple, list):
        raise StudioProtocolError("target requires a list or tuple of Instance segments")
    wire = _dumps({
        "type": "request",
        "version": request.version,
        "request_id": request.request_id,
        "operation": request.operation,
        "target": list(request.target),
        "parameters": (
            {"max_depth": request.max_depth}
            if request.operation == "studio.inspect_hierarchy" else {}
        ),
    }, max_bytes=MAX_REQUEST_BYTES)
    parsed = decode_request(wire)
    if parsed != request:
        raise StudioProtocolError("Request contains noncanonical Python values")
    return wire


def make_request(
    operation: str,
    target: tuple[str, ...] | list[str],
    *,
    max_depth: int | None = None,
    request_id: str | None = None,
) -> StudioToolRequest:
    """Construct a safe INERT read request; do NOT dispatch it."""

    # Check caller input early; do not try to iterate arbitrary strings,
    # None, or untrusted objects as though they were Instance paths.
    if type(target) not in (list, tuple):
        raise StudioProtocolError("target requires a list or tuple of Instance segments")

    # UUIDs only correlate messages; they are not capabilities, secrets,
    # authorizations, or evidence that a tool actually ran.
    candidate = StudioToolRequest(
        version=PROTOCOL_VERSION,
        request_id=str(uuid4()) if request_id is None else request_id,
        operation=operation,
        target=tuple(target),
        max_depth=max_depth,
    )

    # A script-read request cannot carry a hidden depth parameter.
    if operation == "studio.read_script" and max_depth is not None:
        raise StudioProtocolError("read_script does not accept max_depth")
    return decode_request(encode_request(candidate))


def draft_request_from_action(
    action: ProposedAction,
    *,
    request_id: str | None = None,
) -> StudioToolRequest:
    """Convert an ActionService draft into NON-EXECUTING read-only JSON.

    This adapter does not prove the draft still belongs to a registered
    plan or that any permission has been granted. A future executor must
    check registry identity, policies, authorization, and live Studio state.
    """

    # Lazy import keeps the core wire protocol independent of the local
    # planner, approval service, and Ollama provider at import time.
    from app.services.action_service import ProposedAction

    if not isinstance(action, ProposedAction):
        raise StudioProtocolError("Only a ProposedAction may be adapted")
    if action.kind not in READ_OPERATIONS:
        raise StudioProtocolError("Write action drafts cannot become read-only requests")
    if action.source is not None or action.expected_sha256 is not None:
        raise StudioProtocolError("A read-only request cannot contain replacement source")
    return make_request(
        action.kind,
        action.target,
        max_depth=action.max_depth,
        request_id=request_id,
    )


# ============================================================
# Response decoder: check correlation AND operation-specific results
# ============================================================

def _script_result(payload: object, expected: StudioToolRequest) -> StudioScriptResult:
    """Validate UTF-8 source, reported class, exact path, and SHA-256."""

    result = _object(
        payload,
        keys={"target", "class_name", "source", "sha256"},
        label="read_script result",
    )
    target = _target(result["target"], script=True)
    if target != expected.target:
        raise StudioResponseMismatchError("Script response refers to a different target")
    name = _class_name(result["class_name"])
    if name not in {"Script", "LocalScript", "ModuleScript"}:
        raise StudioProtocolError("read_script result must report a script class")

    source = result["source"]
    if type(source) is not str:
        raise StudioProtocolError("Script source must be text")
    try:
        source_bytes = source.encode("utf-8")
    except UnicodeError as exc:
        raise StudioProtocolError("Script source is not valid UTF-8 text") from exc
    if len(source_bytes) > MAX_SCRIPT_SOURCE_BYTES:
        raise StudioProtocolError("Script source exceeds the 64-KiB limit")

    digest = hashlib.sha256(source_bytes).hexdigest()
    if type(result["sha256"]) is not str or _SHA256_RE.fullmatch(result["sha256"]) is None:
        raise StudioProtocolError("Script SHA-256 must be 64 lowercase hex characters")
    if digest != result["sha256"]:
        raise StudioResponseMismatchError("Script content does not match its reported SHA-256")
    return StudioScriptResult(target, name, source, digest)


def _hierarchy_result(payload: object, expected: StudioToolRequest) -> StudioHierarchyResult:
    """Validate a bounded, duplicate-free, target-anchored node snapshot."""

    result = _object(
        payload,
        keys={"root", "nodes", "truncated"},
        label="hierarchy result",
    )
    root = _target(result["root"], script=False)
    if root != expected.target:
        raise StudioResponseMismatchError("Hierarchy response refers to a different root")
    if type(result["truncated"]) is not bool:
        raise StudioProtocolError("Hierarchy truncated must be a boolean")
    rows = result["nodes"]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_HIERARCHY_NODES:
        raise StudioProtocolError("Hierarchy must have 1 to 500 nodes including the root")

    nodes: list[StudioHierarchyNode] = []
    seen: set[tuple[str, ...]] = set()
    for index, raw in enumerate(rows):
        row = _object(
            raw,
            keys={"path", "class_name", "child_count"},
            label=f"hierarchy node {index}",
        )
        path = _target(row["path"], script=False)
        if len(path) < len(root) or path[:len(root)] != root:
            raise StudioResponseMismatchError("Hierarchy node escapes the requested root")
        if len(path) - len(root) > expected.max_depth:
            raise StudioResponseMismatchError("Hierarchy node exceeds requested depth")
        if (index == 0 and path != root) or (index > 0 and path == root):
            raise StudioResponseMismatchError("Hierarchy root must be the first node only")
        if path in seen:
            raise StudioProtocolError("Hierarchy contains duplicate paths")
        seen.add(path)
        class_name = _class_name(row["class_name"])
        count = row["child_count"]
        if type(count) is not int or not 0 <= count <= 1_000_000:
            raise StudioProtocolError("child_count must be an integer from 0 to 1000000")
        nodes.append(StudioHierarchyNode(path, class_name, count))

    return StudioHierarchyResult(root, tuple(nodes), result["truncated"])


def decode_response(
    wire: bytes | str,
    *,
    expected_request: StudioToolRequest,
) -> StudioToolResponse:
    """Parse a reported plugin reply only for an EXACT outstanding request.

    This checks content validity and request correlation. Until the
    authenticated loopback Studio bridge is implemented in Step 13,
    even an 'ok' response is UNVERIFIED SIMULATED/PEER-REPORTED DATA.
    """

    # Validate the expected request as well: frozen dataclasses can be
    # instantiated directly by Python code without calling the factory.
    encode_request(expected_request)
    payload = _object(
        _loads(wire, max_bytes=MAX_RESPONSE_BYTES),
        keys={"type", "version", "request_id", "operation", "status", "result", "error"},
        label="response",
    )
    if payload["type"] != "response":
        raise StudioProtocolError("Expected a response message")
    version = _version(payload["version"])
    request_id = _uuid(payload["request_id"])
    operation = payload["operation"]
    if request_id != expected_request.request_id or operation != expected_request.operation:
        raise StudioResponseMismatchError("Response request_id/operation does not match outstanding request")

    if payload["status"] == "error":
        if payload["result"] is not None:
            raise StudioProtocolError("Error response must have result=null")
        details = _object(
            payload["error"], keys={"code", "message"}, label="response error",
        )
        code, message = details["code"], details["message"]
        if type(code) is not str or code not in ERROR_CODES:
            raise StudioProtocolError("Unsupported response error code")
        if (
            type(message) is not str
            or not 1 <= len(message) <= 300
            or message != message.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in message)
        ):
            raise StudioProtocolError("Response error message must be short printable text")
        # Prevent malformed escaped surrogate characters from getting into
        # diagnostics or a future user-facing error display.
        try:
            message.encode("utf-8")
        except UnicodeError as exc:
            raise StudioProtocolError("Response error message is not valid UTF-8") from exc
        return StudioToolResponse(version, request_id, operation, "error", None, StudioToolError(code, message))

    if payload["status"] != "ok":
        raise StudioProtocolError("Response status must be ok or error")
    if payload["error"] is not None:
        raise StudioProtocolError("Successful response must have error=null")

    result = (
        _hierarchy_result(payload["result"], expected_request)
        if operation == "studio.inspect_hierarchy"
        else _script_result(payload["result"], expected_request)
    )
    return StudioToolResponse(version, request_id, operation, "ok", result, None)
