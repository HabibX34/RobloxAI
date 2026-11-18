# -----------------============================-----------------
# ROBLOXAI | LOOPBACK STUDIO HTTP BRIDGE TESTS
# File: server/tests/test_studio_bridge_http.py
# Version: 0.1.1  (complete-frame client fixture)
# Description: Exercise real 127.0.0.1 sockets with a simulated plugin,
#              including unauthenticated requests and replay protection.
#              NO Roblox Studio runtime or game modifications are involved.
# -----------------============================-----------------

from __future__ import annotations
# Allows the helper return annotations to use modern syntax.

from contextlib import closing
# Close the real test socket on response parsing or assertion errors too.

import http.client
# Parses the real local HTTP response without third-party dependencies.

import socket
# Sends each bounded fixture's headers and body in one complete frame.

import json
# Builds the exact request envelopes consumed by the local server.

from uuid import uuid4
# Generates unique handshake IDs without sharing secrets between tests.

import pytest
# Creates isolated servers and parametrizes malformed transport inputs.

from app.tools import studio_bridge as b
# The real HTTP server and session registry under test.

from app.tools import studio_contract as c
# The existing read-only wire validation and request factory.


# ============================================================
# Start/stop isolated loopback servers and exercise transport
# ============================================================

TOKEN = "P" * 48


@pytest.fixture
def server():
    """Start an ephemeral IPv4-loopback HTTP listener, then close cleanly."""

    core = b.StudioBridge(pairing_token=TOKEN)
    host = b.LocalStudioBridgeServer(core, port=0)
    host.start()
    yield core, host
    host.close()


def request(host, route, payload=None, *, method="POST", token=TOKEN,
            content_type="application/json", extra_headers=None,
            encode_body=True):
    """Perform a real HTTP request, retaining the returned status and JSON."""

    data = json.dumps(payload).encode("utf-8") if encode_body and payload is not None else payload
    data = data or b""
    headers = {"Host": f"127.0.0.1:{host.port}", "Content-Length": str(len(data)),
               "Connection": "close"}
    if token is not None:
        headers["X-RobloxAI-Token"] = token
    if content_type is not None:
        headers["Content-Type"] = content_type
    if extra_headers:
        headers.update(extra_headers)
    # These assertions inspect complete-frame protocol responses. Separate
    # client sends can race the frozen server's early rejection on Windows.
    # Coalescing preserves every existing authentication/route assertion;
    # it does not claim that split invalid requests always receive JSON.
    head = (f"{method} {route} HTTP/1.1\r\n" + "".join(
        f"{key}: {value}\r\n" for key, value in headers.items()) + "\r\n").encode("ascii")
    with closing(socket.create_connection(("127.0.0.1", host.port), timeout=3)) as channel:
        channel.sendall(head + data)
        with http.client.HTTPResponse(channel) as response:
            response.begin()
            return response.status, json.loads(response.read())


def connect(host, *, token=TOKEN, nonce=None, caps=None):
    """Simulate a plugin's exact hello and unique handshake nonce."""

    hello = {
        "type": "hello", "versions": [1],
        "capabilities": sorted(c.READ_OPERATIONS) if caps is None else caps,
        "plugin_version": "0.1.0-step13",
    }
    return request(host, "/v1/connect", hello, token=token,
                   extra_headers={"X-RobloxAI-Nonce": nonce or str(uuid4())})


def poll(host, session_id, seq):
    return request(host, "/v1/poll", {
        "type": "poll", "session_id": session_id, "sequence": seq,
    })


def error_response(request_obj):
    """Build a Step 11 valid error instead of inventing a Studio result."""

    return {
        "type": "response", "version": 1,
        "request_id": request_obj.request_id,
        "operation": request_obj.operation,
        "status": "error", "result": None,
        "error": {"code": "permission_denied", "message": "Step 14 not implemented yet"},
    }


# ============================================================
# Local binding, transport authentication, and browser hardening
# ============================================================

def test_listens_on_ipv4_loopback_only(server):
    core, host = server
    assert host._httpd.socket.getsockname()[0] == "127.0.0.1"
    code, result = request(host, "/v1/health", method="GET", token=None, payload=None)
    assert code == 200
    assert result == {"service": "RobloxAI Studio Bridge", "protocol_version": 1}
    assert "token" not in str(result).lower()


@pytest.mark.parametrize("token", [None, "", "incorrect", "p" * 48, "P" * 47])
def test_connect_rejects_wrong_or_missing_authentication(server, token):
    core, host = server
    code, result = connect(host, token=token)
    assert code == 401
    assert result == {"error": "authentication_failed"}
    assert not core.connected


def test_valid_handshake_returns_usable_session_and_version(server):
    core, host = server
    code, result = connect(host)
    assert code == 200
    assert result["type"] == "connected"
    assert result["version"] == 1
    assert result["poll_interval_ms"] > 0
    assert set(result["capabilities"]) == c.READ_OPERATIONS
    assert core.connected


def test_replayed_handshake_nonce_remains_invalid_after_disconnect(server):
    core, host = server
    nonce = str(uuid4())
    first_status, response = connect(host, nonce=nonce)
    assert first_status == 200
    session = response["session_id"]
    code, _ = request(host, "/v1/disconnect", {
        "type": "disconnect", "session_id": session, "sequence": 1,
    })
    assert code == 200
    second_status, error = connect(host, nonce=nonce)
    assert second_status == 409
    assert error == {"error": "session_rejected"}


def test_second_simultaneous_plugin_rejected(server):
    _, host = server
    assert connect(host)[0] == 200
    assert connect(host)[0] == 409


def test_incompatible_version_rejected_without_session(server):
    core, host = server
    packet = {"type": "hello", "versions": [2], "capabilities": [], "plugin_version": "1"}
    code, _ = request(host, "/v1/connect", packet,
                      extra_headers={"X-RobloxAI-Nonce": str(uuid4())})
    assert code == 400
    assert not core.connected


@pytest.mark.parametrize("path", ["/", "/admin", "/v1/execute", "/v1/write", "/v1/hello", "/v1/poll?debug=true"])
def test_unknown_or_write_like_routes_not_exposed(server, path):
    _, host = server
    code, response = request(host, path, {"type": "execute"})
    assert code == 404
    assert response["error"] == "not_found"


def test_host_header_rejected_to_reduce_dns_rebinding_risk(server):
    _, host = server
    code, result = request(host, "/v1/health", method="GET", token=None,
                           extra_headers={"Host": "evil.example"})
    assert code == 403
    assert result["error"] == "host_rejected"


def test_browser_origin_header_rejected(server):
    _, host = server
    code, result = request(host, "/v1/health", method="GET", token=None,
                           extra_headers={"Origin": "http://evil.example"})
    assert code == 403
    assert result["error"] == "browser_origin_rejected"


def test_no_cors_preflight_permissions(server):
    _, host = server
    code, result = request(host, "/v1/poll", method="OPTIONS", token=None)
    assert code == 405
    assert result["error"] == "method_not_allowed"


def test_wrong_content_type_rejected_after_auth(server):
    _, host = server
    code, result = request(host, "/v1/poll", b"{}",
                           content_type="text/plain", encode_body=False)
    assert code == 415
    assert result["error"] == "json_required"


@pytest.mark.parametrize("body", [b"", b"{bad", b"[]", b'{"x":1,"x":2}', b'{"x":NaN}', b"\xff"])
def test_invalid_json_or_empty_body_rejected(server, body):
    _, host = server
    code, _ = request(host, "/v1/poll", body, encode_body=False)
    assert code in (400, 413)


def test_bounded_body_rejected_before_reading_oversized_content(server):
    _, host = server
    code, result = request(host, "/v1/poll", b"x" * (b.MAX_POLL_BYTES + 1), encode_body=False)
    assert code == 413
    assert result["error"] == "body_limit_exceeded"


def test_large_reply_or_invalid_metadata_does_not_complete_ticket(server):
    core, host = server
    _, session = connect(host)
    sid = session["session_id"]
    read = c.make_request("studio.read_script", ("ServerScriptService", "X"))
    core.enqueue_read(read)
    assert poll(host, sid, 1)[0] == 200
    invalid = error_response(read)
    invalid["operation"] = "studio.replace_script_source"
    code, _ = request(host, "/v1/result", {
        "type": "result", "session_id": sid, "sequence": 2,
        "response": invalid,
    })
    assert code == 400
    code, receipt = request(host, "/v1/result", {
        "type": "result", "session_id": sid, "sequence": 3,
        "response": error_response(read),
    })
    assert code == 200
    assert receipt["type"] == "ack"
    assert core.wait_result(read.request_id, timeout=0.1).response.status == "error"


# ============================================================
# Genuine local transport exchange with simulated plugin responses
# ============================================================

def test_read_request_delivered_and_correlated_over_http(server):
    core, host = server
    code, session = connect(host)
    assert code == 200
    sid = session["session_id"]
    request_obj = c.make_request("studio.inspect_hierarchy", ("ServerScriptService",), max_depth=2)
    rid = core.enqueue_read(request_obj)
    code, packet = poll(host, sid, 1)
    assert code == 200
    assert c.decode_request(json.dumps(packet).encode()) == request_obj
    code, receipt = request(host, "/v1/result", {
        "type": "result", "session_id": sid,
        "sequence": 2, "response": error_response(request_obj),
    })
    assert code == 200
    assert receipt == {"type": "ack", "request_id": rid}
    observation = core.wait_result(rid, timeout=1)
    assert observation.response.error.code == "permission_denied"
    assert observation.live_target_verified is False


def test_replay_result_rejected_at_http_layer(server):
    core, host = server
    _, session = connect(host)
    sid = session["session_id"]
    read = c.make_request("studio.inspect_hierarchy", ("Workspace",), max_depth=1)
    core.enqueue_read(read)
    poll(host, sid, 1)
    payload = {"type": "result", "session_id": sid, "sequence": 2,
               "response": error_response(read)}
    assert request(host, "/v1/result", payload)[0] == 200
    assert request(host, "/v1/result", payload)[0] == 409


def test_stale_session_cannot_use_older_cookie_or_token_alone(server):
    core, host = server
    _, session = connect(host)
    sid = session["session_id"]
    assert request(host, "/v1/disconnect", {
        "type": "disconnect", "session_id": sid, "sequence": 1,
    })[0] == 200
    assert poll(host, sid, 2)[0] == 401


def test_queue_rejects_read_capability_not_advertised_by_plugin(server):
    core, host = server
    assert connect(host, caps=["studio.inspect_hierarchy"])[0] == 200
    read = c.make_request("studio.read_script", ("ServerScriptService", "X"))
    with pytest.raises(b.BridgeUnavailableError, match="capability"):
        core.enqueue_read(read)


def test_health_does_not_reveal_connection_state_or_pairing_secret(server):
    core, host = server
    _, before = request(host, "/v1/health", method="GET", token=None)
    connect(host)
    _, after = request(host, "/v1/health", method="GET", token=None)
    assert before == after
    assert TOKEN not in str(after)


def test_policy_switch_does_not_create_write_route(server):
    _, host = server
    # Even an explicitly approved-looking JSON cannot create a write API.
    payload = {"type": "request", "operation": "studio.replace_script_source",
               "require_approval": False, "authorized": True}
    code, _ = request(host, "/v1/execute", payload)
    assert code == 404
