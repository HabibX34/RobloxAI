# -----------------============================-----------------
# ROBLOXAI | REAL LOCALHOST TRANSPORT + READ-ONLY REPLY TESTS
# File: server/tests/test_studio_inspection_http.py
# Version: 0.1.0  (development Step 14)
# Description: Test real HTTP sockets with a FAKE plugin reporting valid
#              hierarchy/source responses; does not open Roblox Studio.
# -----------------============================-----------------

from __future__ import annotations
# Allows standard test helpers without import-order tricks.

import hashlib
# Computes exact source hashes for contract-compliant fake replies.

import http.client
# Tests the existing local-only HTTP bridge over actual TCP loopback.

import json
# Encodes and decodes the exact Step 11+13 wire structures.

import threading
# Runs the trusted Python inspector concurrently with the fake plugin.

from uuid import uuid4
# Creates new pairing nonces for independent test sessions.

import pytest
# Parameterized positive/negative cases and short-lived fixture servers.

from app.tools import studio_contract as c
# Strict response decoder for real and fake plugin results.

from app.tools.studio_bridge import LocalStudioBridgeServer, StudioBridge
# Original Step 13 implementation; not replaced by this package.

from app.tools.studio_inspection import StudioInspector
# New Step 14 authenticated read facade.


TOKEN = "Z" * 48


@pytest.fixture
def server():
    """Start a new ephemeral HTTP listener and close it after the test."""
    core = StudioBridge(pairing_token=TOKEN)
    listener = LocalStudioBridgeServer(core, port=0)
    listener.start()
    yield core, listener
    listener.close()


def post(listener, route: str, packet: dict, *, token: str = TOKEN, nonce: str | None = None):
    """Send a JSON message exactly as a local Studio plugin would."""
    headers = {"X-RobloxAI-Token": token, "Content-Type": "application/json"}
    if nonce is not None:
        headers["X-RobloxAI-Nonce"] = nonce
    conn = http.client.HTTPConnection("127.0.0.1", listener.port, timeout=4)
    try:
        conn.request("POST", route, body=json.dumps(packet).encode(), headers=headers)
        reply = conn.getresponse()
        return reply.status, json.loads(reply.read())
    finally:
        conn.close()


def paired(listener):
    """Pair a fake plugin using the production Step 13 HTTP handshake."""
    return post(listener, "/v1/connect", {
        "type": "hello", "versions": [1],
        "capabilities": sorted(c.READ_OPERATIONS), "plugin_version": "0.2.0-step14-test",
    }, nonce=str(uuid4()))


def fake_reply(packet: dict, *, source: str = "return true", mode: str = "ok") -> dict:
    """Return a strict read-only reply, or a deliberate test corruption."""
    result = {"type": "response", "version": 1, "request_id": packet["request_id"],
              "operation": packet["operation"], "status": "ok", "result": None, "error": None}
    if packet["operation"] == "studio.read_script":
        result["result"] = {
            "target": packet["target"], "class_name": "ModuleScript",
            "source": source, "sha256": hashlib.sha256(source.encode()).hexdigest(),
        }
    else:
        root = packet["target"]
        result["result"] = {"root": root, "truncated": False, "nodes": [
            {"path": root, "class_name": "ServerScriptService", "child_count": 1},
            {"path": root + ["Checkpoint"], "class_name": "ModuleScript", "child_count": 0},
        ]}
    if mode == "bad_hash":
        result["result"]["sha256"] = "0" * 64
    if mode == "foreign":
        result["request_id"] = str(uuid4())
    return result


def perform_read(core, listener, *, script: bool, mode: str = "ok"):
    """Drive a real HTTP request/response exchange with a fake peer."""
    status, session = paired(listener)
    assert status == 200
    sid = session["session_id"]
    inspector = StudioInspector(core)
    outcome = {}
    def human_controller():
        try:
            outcome["receipt"] = (
                inspector.read_script(("ServerScriptService", "Checkpoint"), timeout=1.5)
                if script else inspector.inspect(("ServerScriptService",), max_depth=2, timeout=1.5)
            )
        except Exception as exc:
            outcome["error"] = exc
    worker = threading.Thread(target=human_controller)
    worker.start()
    # Wait only as long as required for the worker to queue the read.
    for attempt in range(40):
        status, message = post(listener, "/v1/poll", {
            "type": "poll", "session_id": sid, "sequence": attempt + 1,
        })
        assert status == 200
        if message["type"] == "request":
            break
        import time
        time.sleep(0.005)
    else:
        pytest.fail("Read was never delivered to the fake plugin")
    server_result, details = post(listener, "/v1/result", {
        "type": "result", "session_id": sid, "sequence": attempt + 2,
        "response": fake_reply(message, mode=mode),
    })
    worker.join(timeout=3)
    assert not worker.is_alive()
    return outcome, server_result, details


def test_real_http_hierarchy_exchange_is_reported_not_independently_verified(server):
    """Check actual paired localhost transport + strict hierarchy parsing."""
    core, listener = server
    outcome, status, details = perform_read(core, listener, script=False)
    assert status == 200 and details["type"] == "ack"
    receipt = outcome["receipt"]
    assert receipt.success and receipt.transport_authenticated
    assert receipt.hierarchy.nodes[1].path == ("ServerScriptService", "Checkpoint")
    assert receipt.independently_verified is False


def test_real_http_script_read_validates_source_hash(server):
    """Check a full script-source response over real loopback HTTP."""
    core, listener = server
    outcome, status, details = perform_read(core, listener, script=True)
    assert status == 200 and details["type"] == "ack"
    receipt = outcome["receipt"]
    assert receipt.source_sha256_validated
    assert receipt.script.source == "return true"
    assert receipt.script.sha256 == hashlib.sha256(b"return true").hexdigest()
    assert not receipt.independently_verified


@pytest.mark.parametrize("script,mode", [(True, "bad_hash"), (True, "foreign")])
def test_corrupted_http_reply_is_rejected_and_does_not_claim_success(server, script, mode):
    """A wrong source digest/request ID never becomes a successful receipt."""
    core, listener = server
    outcome, status, details = perform_read(core, listener, script=script, mode=mode)
    assert status == 400
    assert "error" in outcome
    assert "receipt" not in outcome


def test_bad_token_cannot_forge_reported_live_source(server):
    """The protocol refuses a result unless a plugin is authenticated."""
    core, listener = server
    assert paired(listener)[0] == 200
    code, data = post(listener, "/v1/result", {
        "type": "result", "session_id": str(uuid4()), "sequence": 1, "response": {},
    }, token="wrong")
    assert code == 401
    assert data["error"] == "authentication_failed"
