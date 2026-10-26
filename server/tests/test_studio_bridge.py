# -----------------============================-----------------
# ROBLOXAI | STUDIO BRIDGE STATE AND SECURITY TESTS
# File: server/tests/test_studio_bridge.py
# Version: 0.1.0  (development Step 13)
# Description: Deterministic tests for authentication, read-only queues,
#              session replay controls, request correlation and timeouts.
#              Does NOT launch Studio or perform game modifications.
# -----------------============================-----------------

from __future__ import annotations
# Keeps Python type annotations independent of definition order.

import hashlib
# Produces reference SHA-256 values for valid script replies.

import json
# Encodes handshakes and reported responses without executing them.

from dataclasses import replace
# Creates malformed frozen request records without mutating originals.

from uuid import uuid4
# Provides fresh UUID4 request/session identifiers for replay tests.

import pytest
# Parametrizes diverse malformed inputs and checks fail-closed exceptions.

from app.tools import studio_contract as c
# Reuses the actual Step 11 validated request/response implementation.

from app.tools import studio_bridge as b
# The system under test: a session registry with no dispatch or game edits.


# ============================================================
# Shared deterministic clock, valid handshakes and response helpers
# ============================================================

TOKEN = "P" * 48
# Clearly test-only; production always generates a random in-memory token.


class FakeClock:
    """Allows timeouts and expiration to be tested without real waiting."""

    def __init__(self):
        self.now = 1_000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def bridge(clock=None, **options):
    """Create a registry with a valid deterministic pairing secret."""

    return b.StudioBridge(pairing_token=TOKEN, clock=clock, **options)


def hello(*, caps=None, versions=None):
    """Build a strict Step 11 hello message with the intended read caps."""

    return c.encode_hello(c.StudioHello(
        versions=tuple([1] if versions is None else versions),
        capabilities=tuple(sorted(c.READ_OPERATIONS) if caps is None else caps),
        plugin_version="0.1.0-step13",
    ))


def connect(core, *, nonce=None, caps=None):
    """Pair with a unique nonce and return the public session envelope."""

    return core.connect(hello(caps=caps), nonce=nonce or str(uuid4()), token=TOKEN)


def poll(session_id, sequence):
    return {"type": "poll", "session_id": session_id, "sequence": sequence}


def result_envelope(session_id, sequence, response):
    return {"type": "result", "session_id": session_id,
            "sequence": sequence, "response": response}


def error_packet(request, code="permission_denied"):
    """Return exactly the error schema required by Step 11."""

    return {
        "type": "response", "version": 1,
        "request_id": request.request_id, "operation": request.operation,
        "status": "error", "result": None,
        "error": {"code": code, "message": "Read handler not implemented yet"},
    }


def success_script(request, source="return {}"):
    return {
        "type": "response", "version": 1,
        "request_id": request.request_id, "operation": request.operation,
        "status": "ok", "error": None,
        "result": {
            "target": list(request.target), "class_name": "ModuleScript",
            "source": source,
            "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        },
    }


# ============================================================
# Pairing secret generation, validation and session handshake
# ============================================================

def test_new_pairing_token_is_random_not_a_fixed_project_secret():
    first, second = b.StudioBridge(), b.StudioBridge()
    assert first.pairing_token != second.pairing_token
    assert len(first.pairing_token) >= 32


@pytest.mark.parametrize("candidate", ["short", "a" * 31, "a" * 129,
                                     "a" * 31 + " ", "x" * 31 + "\n", 15, True, "ü" * 40])
def test_invalid_configured_pairing_secrets_rejected(candidate):
    with pytest.raises(ValueError):
        b.StudioBridge(pairing_token=candidate)


@pytest.mark.parametrize("submitted", [None, "", "P" * 47, "p" * 48, 42, True, [], {}])
def test_wrong_or_missing_secret_never_pairs(submitted):
    core = bridge()
    with pytest.raises(b.BridgeAuthenticationError):
        core.authenticate(submitted)
    assert not core.connected


def test_handshake_negotiates_only_read_only_capabilities():
    core = bridge()
    session = connect(core)
    assert session["type"] == "connected"
    assert session["version"] == 1
    assert set(session["capabilities"]) == c.READ_OPERATIONS
    assert b.POLL_INTERVAL_MS == session["poll_interval_ms"]
    assert core.connected


def test_no_capabilities_allowed_but_read_requests_cannot_be_queued():
    core = bridge()
    connect(core, caps=[])
    request = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    with pytest.raises(b.BridgeUnavailableError, match="capability"):
        core.enqueue_read(request)


def test_unauthenticated_hello_denied_even_with_valid_wire():
    core = bridge()
    with pytest.raises(b.BridgeAuthenticationError):
        core.connect(hello(), nonce=str(uuid4()), token="bad-token")
    assert not core.connected


@pytest.mark.parametrize("nonce", [None, "", "not-an-id", str(uuid4()).upper(), True, 2, {}])
def test_invalid_handshake_nonce_fails_closed(nonce):
    core = bridge()
    with pytest.raises(b.StudioBridgeError):
        core.connect(hello(), nonce=nonce, token=TOKEN)
    assert not core.connected


def test_replayed_connect_nonce_rejected_after_disconnect():
    core = bridge()
    nonce = str(uuid4())
    s1 = connect(core, nonce=nonce)["session_id"]
    core.disconnect({"type": "disconnect", "session_id": s1, "sequence": 1})
    with pytest.raises(b.BridgeStateError, match="nonce"):
        connect(core, nonce=nonce)


def test_single_active_session_rejects_second_pairing():
    core = bridge()
    connect(core)
    with pytest.raises(b.BridgeStateError, match="already connected"):
        connect(core)


def test_unsupported_wire_version_does_not_create_session():
    core = bridge()
    with pytest.raises(c.StudioProtocolVersionError):
        core.connect(hello(versions=[2]), nonce=str(uuid4()), token=TOKEN)
    assert not core.connected


def test_unknown_capability_never_enters_session():
    core = bridge()
    raw = json.dumps({"type": "hello", "versions": [1],
                      "capabilities": ["studio.replace_script_source"],
                      "plugin_version": "1"}).encode()
    with pytest.raises(c.StudioProtocolError):
        core.connect(raw, nonce=str(uuid4()), token=TOKEN)
    assert not core.connected


@pytest.mark.parametrize("field,value", [
    ("type", "execute"), ("versions", [True]),
    ("capabilities", ["studio.run_luau"]),
    ("plugin_version", "with\nnewline"),
])
def test_malformed_hello_contract_is_rejected(field, value):
    raw = json.dumps({"type": "hello", "versions": [1],
                      "capabilities": [], "plugin_version": "1", field: value}).encode()
    core = bridge()
    with pytest.raises(c.StudioProtocolError):
        core.connect(raw, nonce=str(uuid4()), token=TOKEN)


def test_session_expires_without_relying_on_wall_clock():
    clock = FakeClock()
    core = bridge(clock=clock)
    connect(core)
    clock.advance(31)
    assert not core.connected


def test_disconnect_revokes_old_session_and_reconnect_changes_identifier():
    core = bridge()
    first = connect(core)["session_id"]
    assert core.disconnect({"type": "disconnect", "session_id": first, "sequence": 1})["type"] == "disconnected"
    second = connect(core)["session_id"]
    assert second != first
    with pytest.raises(b.BridgeAuthenticationError):
        core.poll(poll(first, 2))


# ============================================================
# Request queue, exact reply matching and observation provenance
# ============================================================

def test_enqueue_requires_existing_paired_plugin():
    core = bridge()
    with pytest.raises(b.BridgeUnavailableError, match="paired"):
        core.enqueue_read(c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1))


def test_read_request_roundtrip_returns_unverified_plugin_observation():
    core = bridge()
    session_id = connect(core)["session_id"]
    request = c.make_request("studio.read_script", ("ServerScriptService", "Module"))
    request_id = core.enqueue_read(request)
    reply = core.poll(poll(session_id, 1))
    assert c.decode_request(json.dumps(reply).encode()) == request
    ack = core.submit_result(result_envelope(session_id, 2, error_packet(request)))
    assert ack == {"type": "ack", "request_id": request_id}
    observed = core.wait_result(request_id, timeout=0.1)
    assert observed.response.status == "error"
    assert observed.response.error.code == "permission_denied"
    assert observed.source == "paired_studio_plugin"
    assert observed.live_target_verified is False


def test_fake_plugin_success_still_is_not_live_attested():
    core = bridge()
    session = connect(core)["session_id"]
    req = c.make_request("studio.read_script", ("ServerScriptService", "Module"))
    rid = core.enqueue_read(req)
    core.poll(poll(session, 1))
    core.submit_result(result_envelope(session, 2, success_script(req)))
    output = core.wait_result(rid, timeout=0.1)
    assert output.response.result.source == "return {}"
    assert output.live_target_verified is False


def test_read_contract_blocks_proposed_script_replacement():
    core = bridge()
    connect(core)
    invalid = replace(c.make_request("studio.read_script", ("ServerScriptService", "Module")),
                      operation="studio.replace_script_source")
    with pytest.raises(c.StudioProtocolError):
        core.enqueue_read(invalid)


def test_duplicate_inflight_id_cannot_be_queued():
    core = bridge()
    connect(core)
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    with pytest.raises(b.BridgeStateError, match="Duplicate"):
        core.enqueue_read(req)


def test_fifo_queue_and_idle_when_waiting_for_first_result():
    core = bridge()
    session = connect(core)["session_id"]
    a = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    b_req = c.make_request("studio.inspect_hierarchy", ("Lighting",), max_depth=1)
    core.enqueue_read(a)
    core.enqueue_read(b_req)
    assert core.poll(poll(session, 1))["request_id"] == a.request_id
    assert core.poll(poll(session, 2))["type"] == "idle"
    core.submit_result(result_envelope(session, 3, error_packet(a)))
    assert core.poll(poll(session, 4))["request_id"] == b_req.request_id


def test_idle_poll_without_requests_does_not_create_an_action():
    core = bridge()
    session = connect(core)["session_id"]
    assert core.poll(poll(session, 1)) == {"type": "idle", "version": 1}
    assert core.poll(poll(session, 2))["type"] == "idle"


def test_retry_returns_same_read_request_id_after_lease():
    clock = FakeClock()
    core = bridge(clock=clock, retry_seconds=3)
    session = connect(core)["session_id"]
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=2)
    core.enqueue_read(req)
    assert core.poll(poll(session, 1))["request_id"] == req.request_id
    clock.advance(2)
    assert core.poll(poll(session, 2))["type"] == "idle"
    clock.advance(1.1)
    assert core.poll(poll(session, 3))["request_id"] == req.request_id


def test_disconnect_requeues_unfinished_read_for_new_session():
    core = bridge()
    first = connect(core)["session_id"]
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    core.poll(poll(first, 1))
    core.disconnect({"type": "disconnect", "session_id": first, "sequence": 2})
    second = connect(core)["session_id"]
    assert core.poll(poll(second, 1))["request_id"] == req.request_id


def test_repeated_result_delivery_rejected_not_double_acked():
    core = bridge()
    session = connect(core)["session_id"]
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    core.poll(poll(session, 1))
    payload = result_envelope(session, 2, error_packet(req))
    core.submit_result(payload)
    with pytest.raises(b.BridgeStateError):
        core.submit_result(payload)


@pytest.mark.parametrize("change", [
    lambda packet: packet.update(request_id=str(uuid4())),
    lambda packet: packet.update(operation="studio.read_script"),
    lambda packet: packet.update(version=2),
    lambda packet: packet.update(status="approved"),
    lambda packet: packet.update(execute=True),
    lambda packet: packet.update(result={}),
    lambda packet: packet["error"].update(code="eval"),
])
def test_malformed_or_wrong_correlation_result_keeps_request_pending(change):
    core = bridge()
    session = connect(core)["session_id"]
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    core.poll(poll(session, 1))
    packet = error_packet(req)
    change(packet)
    with pytest.raises((c.StudioProtocolError, b.StudioBridgeError)):
        core.submit_result(result_envelope(session, 2, packet))
    # Retry with the next counter; the invalid response didn't complete it.
    assert core.submit_result(result_envelope(session, 3, error_packet(req)))["type"] == "ack"
    assert core.wait_result(req.request_id, timeout=0.1).response.status == "error"


@pytest.mark.parametrize("bad_id", ["unknown", "", None, True, str(uuid4())])
def test_wait_for_unknown_or_consumed_requests_is_rejected(bad_id):
    with pytest.raises(b.BridgeStateError):
        bridge().wait_result(bad_id, timeout=0.01)


def test_timeouts_drop_only_timed_out_ticket():
    core = bridge()
    connect(core)
    first = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    second = c.make_request("studio.inspect_hierarchy", ("Lighting",), max_depth=1)
    core.enqueue_read(first)
    core.enqueue_read(second)
    with pytest.raises(b.BridgeTimeoutError):
        core.wait_result(first.request_id, timeout=0.01)
    assert core.poll(poll(core._session_id, 1))["request_id"] == second.request_id


def test_max_pending_limit_fails_without_losing_first_ticket():
    core = bridge(max_pending=1)
    connect(core)
    first = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    second = c.make_request("studio.inspect_hierarchy", ("Lighting",), max_depth=1)
    core.enqueue_read(first)
    with pytest.raises(b.BridgeStateError, match="capacity"):
        core.enqueue_read(second)
    assert len(core._tickets) == 1


def test_stop_unblocks_waiters_without_fake_success():
    core = bridge()
    connect(core)
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    core.stop()
    assert not core.connected
    with pytest.raises(b.BridgeTimeoutError):
        core.wait_result(req.request_id, timeout=0.01)
    with pytest.raises(b.BridgeStateError):
        connect(core)


# ============================================================
# Strict sequence/UUID types, bounds and replay protections
# ============================================================

@pytest.mark.parametrize("invalid", [0, -1, True, 1.1, "1", None, [], {}, 2**53])
def test_invalid_session_counters_rejected(invalid):
    core = bridge()
    session = connect(core)["session_id"]
    with pytest.raises(b.StudioBridgeError):
        core.poll(poll(session, invalid))


def test_monotonic_sequence_rejects_equal_or_lower_after_success():
    core = bridge()
    session = connect(core)["session_id"]
    core.poll(poll(session, 3))
    for value in (3, 2, 1):
        with pytest.raises(b.BridgeStateError, match="Replayed"):
            core.poll(poll(session, value))
    assert core.poll(poll(session, 4))["type"] == "idle"


@pytest.mark.parametrize("mutated", [
    {"type": "execute"}, {"extra": True}, {"type": "poll", "approved": True},
])
def test_unknown_poll_envelope_fields_refused(mutated):
    core = bridge()
    session = connect(core)["session_id"]
    data = poll(session, 1)
    data.update(mutated)
    with pytest.raises(b.StudioBridgeError):
        core.poll(data)


def test_stale_session_result_cannot_satisfy_current_ticket():
    core = bridge()
    old = connect(core)["session_id"]
    core.disconnect({"type": "disconnect", "session_id": old, "sequence": 1})
    new = connect(core)["session_id"]
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    core.poll(poll(new, 1))
    with pytest.raises(b.BridgeAuthenticationError):
        core.submit_result(result_envelope(old, 2, error_packet(req)))
    core.submit_result(result_envelope(new, 2, error_packet(req)))


def test_idle_expiry_releases_session_with_unfinished_read():
    clock = FakeClock()
    core = bridge(clock=clock)
    old = connect(core)["session_id"]
    req = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(req)
    core.poll(poll(old, 1))
    clock.advance(31)
    new = connect(core)["session_id"]
    assert new != old
    assert core.poll(poll(new, 1))["request_id"] == req.request_id


@pytest.mark.parametrize("bad", [0, True, -1, 65, "2", None])
def test_invalid_queue_limit_rejected(bad):
    with pytest.raises(ValueError):
        bridge(max_pending=bad)


@pytest.mark.parametrize("bad", [1, -5, False, "40", 3601, None])
def test_invalid_idle_configuration_rejected(bad):
    with pytest.raises(ValueError):
        bridge(session_idle_seconds=bad)


@pytest.mark.parametrize("bad", [0, -1, True, "1", 121, None])
def test_invalid_retry_configuration_rejected(bad):
    with pytest.raises(ValueError):
        bridge(retry_seconds=bad)


@pytest.mark.parametrize("invalid", ["", b"", b"{bad", b"[]", b'{"a":1,"a":2}', b'{"x":NaN}', b"\xff"])
def test_strict_envelope_decoder_rejects_bad_json(invalid):
    with pytest.raises(b.StudioBridgeError):
        b._json_loads(invalid, limit=100)


def test_python_side_transport_exposes_no_studio_edit_executor():
    core = bridge()
    for forbidden in ("execute", "write_script", "apply", "dispatch_tool", "run_luau", "approve"):
        assert not hasattr(core, forbidden)
