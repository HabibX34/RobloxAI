# ============================================================================
# ROBLOXAI | STEP 18.2 LOCALHOST HTTP INTEGRATION TESTS
# File: server/tests/test_studio_sandbox_cas_transport_http.py
# Version: 0.1.1 (complete-frame client fixture)
# Purpose: Verify real HTTP header authentication, replay, bounded JSON and
#          one-shot queued commands with a FAKE plugin, never real Studio.
# ============================================================================

from __future__ import annotations

from contextlib import closing
import http.client
import json
import select
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.tools import studio_cas_lab_contract as fixture
from app.tools import studio_sandbox_cas_transport as cas


@pytest.fixture
def transport():
    with cas.LocalSandboxCASTransport(port=0) as transport:
        yield transport


def request(transport, endpoint, body=None, *, token=None, session=None,
            origin=None, content_type="application/json", method="POST", host=None,
            raw=None):
    if body is None:
        body = {}
    encoded = raw if raw is not None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": content_type, "Host": host or f"127.0.0.1:{transport.port}",
               "Content-Length": str(len(encoded)), "Connection": "close"}
    if token is not None:
        headers["X-RobloxAI-Token"] = token
    if session is not None:
        headers["X-RobloxAI-Session"] = session
    if origin is not None:
        headers["Origin"] = origin
    # These tests inspect complete-frame responses, including the 4 KiB+1
    # body-limit fixture. Separate header/body sends can race early server
    # rejection on Windows. Keep every existing strict status assertion;
    # this does not promise a JSON reply to split malformed traffic.
    head = (f"{method} {endpoint} HTTP/1.1\r\n" + "".join(
        f"{key}: {value}\r\n" for key, value in headers.items()) + "\r\n").encode("ascii")
    with closing(socket.create_connection(("127.0.0.1", transport.port), timeout=5)) as channel:
        channel.sendall(head + encoded)
        with http.client.HTTPResponse(channel) as result:
            result.begin()
            return result.status, json.loads(result.read())


def pair(t):
    status, body = request(t, "/pair", {"protocol": cas.PROTOCOL},
                           token=t.coordinator.pairing_token_for_local_console_only)
    assert status == 200
    return body["session"]


def test_real_loopback_pair_poll_report_without_arbitrary_code(transport):
    session = pair(transport)
    rid = transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    code, command = request(transport, "/poll", {"seq": 1}, session=session)
    assert code == 200 and command["type"] == "command"
    assert command["request_id"] == rid and command["operation"] == "apply"
    assert command["target"] == cas.TARGET
    assert command["expected_sha256"] == fixture.ORIGINAL_SHA256
    assert "source" not in command and "lua" not in command
    code, result = request(transport, "/result", {
        "seq": 2, "request_id": rid, "outcome": "succeeded",
        "code": "applied", "observed_sha256": fixture.PROPOSED_SHA256,
    }, session=session)
    assert code == 200 and result["result"] == "finished"
    assert transport.coordinator.status().outcome == "succeeded"
    assert not transport.coordinator.status().independently_attested


def test_real_loopback_restore_is_only_other_possible_command(transport):
    session = pair(transport)
    transport.coordinator.queue("restore", fixture.RESTORE_CONFIRMATION)
    code, command = request(transport, "/poll", {"seq": 1}, session=session)
    assert code == 200 and command["operation"] == "restore"
    assert command["expected_sha256"] == fixture.PROPOSED_SHA256
    assert command["proposed_sha256"] == fixture.ORIGINAL_SHA256


def test_real_loopback_pair_rejects_bad_token(transport):
    code, data = request(transport, "/pair", {"protocol": cas.PROTOCOL}, token="incorrect")
    assert code == 400 and data["code"] == "authentication_failed"
    assert not transport.coordinator.status().paired


def test_real_loopback_pair_rejects_second_pairing(transport):
    pair(transport)
    code, data = request(transport, "/pair", {"protocol": cas.PROTOCOL},
                         token=transport.coordinator.pairing_token_for_local_console_only)
    assert code == 400 and data["code"] == "pairing_unavailable"


def test_real_loopback_poll_rejects_wrong_session(transport):
    pair(transport)
    code, data = request(transport, "/poll", {"seq": 1}, session="incorrect")
    assert code == 400 and data["code"] == "authentication_failed"


def test_real_loopback_poll_rejects_replay(transport):
    session = pair(transport)
    request(transport, "/poll", {"seq": 1}, session=session)
    code, data = request(transport, "/poll", {"seq": 1}, session=session)
    assert code == 400 and data["code"] == "invalid_sequence"


@pytest.mark.parametrize("route", ["/write", "/execute", "/apply", "/restore", "/script", "/queue", "/poll/../../write"],
                         ids=["write", "execute", "apply", "restore", "script", "queue", "traversal"])
def test_http_has_no_write_or_queue_endpoints(transport, route):
    code, data = request(transport, route, {"source": "return 99"})
    assert code == 404 and data["code"] == "unknown_route"


def split_rejected_request(transport, length):
    """Send headers separately to expose an early-close/unread-body race."""
    connection = http.client.HTTPConnection("127.0.0.1", transport.port, timeout=3)
    connection.putrequest("POST", "/queue")
    connection.putheader("Content-Type", "application/json")
    connection.putheader("Content-Length", str(length))
    connection.endheaders()
    return connection


def test_small_split_body_is_drained_before_unknown_route_reply(transport):
    payload = b'{"source":"inert test text"}'
    connection = split_rejected_request(transport, len(payload))
    try:
        # Closing before the second send can abort a Windows connection before
        # the caller receives its 404. The bounded drain must allow this split.
        ready, _, _ = select.select([connection.sock], [], [], 0.03)
        assert not ready
        connection.send(payload)
        response = connection.getresponse()
        assert response.status == 404
        assert json.loads(response.read())["code"] == "unknown_route"
        assert not transport.coordinator.status().paired
    finally:
        connection.close()


def test_rejection_drain_does_not_wait_forever_for_missing_body(transport):
    connection = split_rejected_request(transport, cas.MAX_JSON_BYTES)
    started = time.monotonic()
    try:
        response = connection.getresponse()
        assert response.status == 404
        response.read()
        assert time.monotonic() - started < 2
    finally:
        connection.close()


def test_rejection_drain_refuses_oversize_lengths_without_reading(transport):
    connection = split_rejected_request(transport, cas.MAX_JSON_BYTES + 1)
    started = time.monotonic()
    try:
        response = connection.getresponse()
        assert response.status == 404
        response.read()
        assert time.monotonic() - started < 2
    finally:
        connection.close()


def test_drip_fed_rejected_body_cannot_extend_absolute_drain_deadline(transport):
    connection = split_rejected_request(transport, cas.MAX_JSON_BYTES)
    started = time.monotonic()
    try:
        sent = 0
        status, disconnected = None, False
        try:
            while time.monotonic() - started < 2:
                ready, _, _ = select.select([connection.sock], [], [], 0.06)
                if ready:
                    break
                connection.send(b'x')
                sent += 1
            response = connection.getresponse()
            status = response.status
            response.read()
        except (ConnectionError, http.client.RemoteDisconnected):
            # After the absolute cleanup deadline, a deliberately incomplete
            # sender can race connection teardown. Windows may reset instead
            # of delivering the error body; either outcome must reject work.
            disconnected = True
        # Some input arrived, but rejection did not wait for all 4 KiB or
        # reset its total wait budget whenever another byte appeared.
        assert 1 <= sent < 20
        assert status == 404 or (status is None and disconnected)
        assert time.monotonic() - started < 2
        assert not transport.coordinator.status().paired
    finally:
        connection.close()


def test_pair_rejects_cross_site_origin(transport):
    code, data = request(transport, "/pair", {"protocol": cas.PROTOCOL},
                         token=transport.coordinator.pairing_token_for_local_console_only,
                         origin="https://evil.example")
    assert code == 403 and data["code"] == "invalid_origin"


def test_http_rejects_bad_host(transport):
    code, data = request(transport, "/pair", {"protocol": cas.PROTOCOL},
                         token=transport.coordinator.pairing_token_for_local_console_only,
                         host="attacker.test")
    assert code == 403 and data["code"] == "invalid_origin"


def test_http_rejects_non_json_content_type(transport):
    code, data = request(transport, "/pair", {"protocol": cas.PROTOCOL},
                         token=transport.coordinator.pairing_token_for_local_console_only,
                         content_type="text/plain")
    assert code == 415 and data["code"] == "json_required"


def test_http_rejects_unknown_fields(transport):
    code, data = request(transport, "/pair", {"protocol": cas.PROTOCOL, "source": "return 99"},
                         token=transport.coordinator.pairing_token_for_local_console_only)
    assert code == 400 and data["code"] == "unexpected_pair_fields"


def test_http_rejects_duplicate_json_keys(transport):
    code, data = request(transport, "/pair", token=transport.coordinator.pairing_token_for_local_console_only,
                         raw=b'{"protocol":"robloxai-sandbox-cas-v1","protocol":"robloxai-sandbox-cas-v1"}')
    assert code == 400 and data["code"] == "duplicate_json_key"


def test_http_rejects_oversized_body(transport):
    code, data = request(transport, "/pair", token=transport.coordinator.pairing_token_for_local_console_only,
                         raw=b"x" * (cas.MAX_JSON_BYTES + 1))
    assert code == 400 and data["code"] == "invalid_content_length"


def test_http_only_allows_post(transport):
    code, data = request(transport, "/pair", method="GET")
    assert code == 405 and data["code"] == "post_only"


def test_result_must_match_pending_uuid(transport):
    session = pair(transport)
    rid = transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    request(transport, "/poll", {"seq": 1}, session=session)
    code, data = request(transport, "/result", {
        "seq": 2, "request_id": "not-uuid", "outcome": "succeeded",
        "code": "applied", "observed_sha256": fixture.PROPOSED_SHA256,
    }, session=session)
    assert code == 400 and data["code"] == "request_mismatch"
    assert transport.coordinator.status().state == "delivered"


def test_no_unsolicited_fake_success(transport):
    session = pair(transport)
    code, data = request(transport, "/result", {
        "seq": 1, "request_id": "attacker", "outcome": "succeeded",
        "code": "applied", "observed_sha256": fixture.PROPOSED_SHA256,
    }, session=session)
    assert code == 400 and data["code"] == "no_outstanding_delivered_command"


def test_spoofed_success_with_old_hash_becomes_unknown(transport):
    session = pair(transport)
    rid = transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    request(transport, "/poll", {"seq": 1}, session=session)
    code, response = request(transport, "/result", {
        "seq": 2, "request_id": rid, "outcome": "succeeded",
        "code": "applied", "observed_sha256": fixture.ORIGINAL_SHA256,
    }, session=session)
    assert code == 200 and response["result"] == "unknown"
    assert transport.coordinator.status().error_code == "inconsistent_success_report"


def test_conflict_is_recognized_as_no_success(transport):
    session = pair(transport)
    rid = transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    request(transport, "/poll", {"seq": 1}, session=session)
    code, response = request(transport, "/result", {
        "seq": 2, "request_id": rid, "outcome": "conflict",
        "code": "conflict", "observed_sha256": fixture.ORIGINAL_SHA256,
    }, session=session)
    assert code == 200 and response["result"] == "finished"
    assert transport.coordinator.status().outcome == "conflict"


def test_report_with_empty_digest_is_explicitly_no_source(transport):
    session = pair(transport)
    rid = transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    request(transport, "/poll", {"seq": 1}, session=session)
    code, data = request(transport, "/result", {
        "seq": 2, "request_id": rid, "outcome": "blocked",
        "code": "timeout", "observed_sha256": "",
    }, session=session)
    assert code == 200
    assert transport.coordinator.status().observed_sha256 is None


def test_concurrent_polls_do_not_duplicate_command(transport):
    session = pair(transport)
    transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    # Serial sequence by definition: simultaneous duplicate seq cannot both pass.
    def poll_once():
        return request(transport, "/poll", {"seq": 1}, session=session)
    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(pool.map(lambda _: poll_once(), range(2)))
    assert sum(1 for status, body in outputs if status == 200 and body["type"] == "command") == 1
    assert sum(1 for status, body in outputs if status == 400 and body["code"] == "invalid_sequence") == 1


def test_replay_result_fails_http(transport):
    session = pair(transport)
    rid = transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    request(transport, "/poll", {"seq": 1}, session=session)
    data = {"seq": 2, "request_id": rid, "outcome": "succeeded", "code": "applied",
            "observed_sha256": fixture.PROPOSED_SHA256}
    assert request(transport, "/result", data, session=session)[0] == 200
    assert request(transport, "/result", data, session=session)[0] == 400


def test_no_automatic_retry_after_lost_result(transport):
    session = pair(transport)
    transport.coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    request(transport, "/poll", {"seq": 1}, session=session)
    assert request(transport, "/poll", {"seq": 2}, session=session)[1]["type"] == "idle"
    assert transport.coordinator.status().state == "delivered"
