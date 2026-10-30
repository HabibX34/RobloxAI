# ============================================================================
# ROBLOXAI | AUTHENTICATED SANDBOX CAS LAB — UNIT AND SAFETY TESTS
# File: server/tests/test_studio_sandbox_cas_transport.py
# Version: 0.1.0 (Step 18.2)
# Purpose: Validate the one-shot, non-general-writing protocol, manual consent
#          and the static constraints of its disposable Studio Luau plugin.
# ============================================================================

from __future__ import annotations

import dataclasses
import hashlib
import os
from pathlib import Path

import pytest

from app.tools import studio_cas_lab_contract as fixture
from app.tools import studio_sandbox_cas_transport as cas

LUA = Path(__file__).resolve().parents[2] / "studio_plugin" / "RobloxAI_CAS_Transport_Lab.lua"


class FakeClock:
    def __init__(self):
        self.now = 20.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def coordinator(clock):
    return cas.SandboxCASCoordinator(clock=clock)


def paired(c):
    reply = c.pair(c.pairing_token_for_local_console_only, cas.PROTOCOL)
    return reply["session"]


def ready(c, operation="apply"):
    session = paired(c)
    phrase = fixture.APPLY_CONFIRMATION if operation == "apply" else fixture.RESTORE_CONFIRMATION
    rid = c.queue(operation, phrase)
    cmd = c.poll(session, 1)
    assert cmd["request_id"] == rid
    return session, cmd


@pytest.mark.parametrize("operation,expected,proposed", [
    ("apply", fixture.ORIGINAL_SHA256, fixture.PROPOSED_SHA256),
    ("restore", fixture.PROPOSED_SHA256, fixture.ORIGINAL_SHA256),
])
def test_fixed_expected_proposed_hashes(coordinator, operation, expected, proposed):
    _, cmd = ready(coordinator, operation)
    assert cmd["expected_sha256"] == expected and cmd["proposed_sha256"] == proposed
    assert cmd["target"] == cas.TARGET


def test_one_command_per_process(coordinator):
    session, cmd = ready(coordinator)
    reply = coordinator.report(session, 2, request_id=cmd["request_id"],
                               outcome="succeeded", code="applied", observed_sha256=fixture.PROPOSED_SHA256)
    assert reply["result"] == "finished"
    with pytest.raises(cas.SandboxTransportError, match="one_transaction"):
        coordinator.queue("restore", fixture.RESTORE_CONFIRMATION)


def test_pair_never_leaks_token():
    c = cas.SandboxCASCoordinator()
    secret = c.pairing_token_for_local_console_only
    resp = c.pair(secret, cas.PROTOCOL)
    assert secret not in str(resp) and secret not in str(c.status())
    assert secret not in repr(c)


def test_session_not_exposed_by_status(coordinator):
    session = paired(coordinator)
    assert session not in repr(coordinator.status())


def test_pair_only_once(coordinator):
    paired(coordinator)
    with pytest.raises(cas.SandboxTransportError):
        paired(coordinator)


def test_wrong_pair_token_fails(coordinator):
    with pytest.raises(cas.SandboxTransportError, match="authentication_failed"):
        coordinator.pair("bad", cas.PROTOCOL)


def test_wrong_protocol_fails(coordinator):
    with pytest.raises(cas.SandboxTransportError, match="unsupported_protocol"):
        coordinator.pair(coordinator.pairing_token_for_local_console_only, "other")


@pytest.mark.parametrize("bad", [None, 0, 2.3, True, [], {}, "", "not-allowed"],
                         ids=["null", "int", "float", "bool", "list", "object", "blank", "text"])
def test_bad_pair_token_rejected(coordinator, bad):
    with pytest.raises(cas.SandboxTransportError):
        coordinator.pair(bad, cas.PROTOCOL)


@pytest.mark.parametrize("op", [None, "delete", "write", "studio.replace_script_source", "", [], True],
                         ids=["null", "delete", "write", "studio-write", "blank", "list", "bool"])
def test_unapproved_operations_never_queue(coordinator, op):
    paired(coordinator)
    with pytest.raises(cas.SandboxTransportError):
        coordinator.queue(op, "APPLY SANDBOX")
    assert coordinator.status().state == "idle"


@pytest.mark.parametrize("confirm", ["", "apply sandbox", "APPLY SANDBOX ", None, True, [], {}],
                         ids=["blank", "case", "space", "null", "bool", "list", "dict"])
def test_exact_local_confirmation_required(coordinator, confirm):
    paired(coordinator)
    with pytest.raises(cas.SandboxTransportError):
        coordinator.queue("apply", confirm)
    assert coordinator.status().state == "idle"


def test_cannot_queue_until_paired(coordinator):
    with pytest.raises(cas.SandboxTransportError, match="not_paired"):
        coordinator.queue("apply", fixture.APPLY_CONFIRMATION)


def test_idle_poll_never_emits_command(coordinator):
    s = paired(coordinator)
    assert coordinator.poll(s, 1) == {"type": "idle"}


def test_command_delivered_exactly_once(coordinator):
    s, cmd = ready(coordinator)
    assert coordinator.poll(s, 2) == {"type": "idle"}
    assert coordinator.status().state == "delivered"


@pytest.mark.parametrize("bad", [0, 2, 1.0, "1", True, None, -1, 1000001],
                         ids=["zero", "skip", "float", "string", "bool", "null", "negative", "huge"])
def test_invalid_sequence_fails(coordinator, bad):
    s = paired(coordinator)
    with pytest.raises(cas.SandboxTransportError):
        coordinator.poll(s, bad)
    assert coordinator.poll(s, 1)["type"] == "idle"


def test_wrong_session_fails(coordinator):
    s = paired(coordinator)
    with pytest.raises(cas.SandboxTransportError, match="authentication_failed"):
        coordinator.poll("wrong", 1)
    assert coordinator.poll(s, 1)["type"] == "idle"


def test_replay_poll_fails(coordinator):
    s = paired(coordinator)
    coordinator.poll(s, 1)
    with pytest.raises(cas.SandboxTransportError, match="invalid_sequence"):
        coordinator.poll(s, 1)


def test_succeeded_only_with_correlated_exact_hash(coordinator):
    s, cmd = ready(coordinator)
    result = coordinator.report(s, 2, request_id=cmd["request_id"],
                                outcome="succeeded", code="applied", observed_sha256=fixture.PROPOSED_SHA256)
    assert result == {"type": "acknowledged", "result": "finished"}
    assert coordinator.status().outcome == "succeeded"
    assert not coordinator.status().real_studio_change_verified_independently


@pytest.mark.parametrize("hash_value", [fixture.ORIGINAL_SHA256, None, "", "a" * 64],
                         ids=["baseline", "null", "empty", "unrelated"])
def test_false_success_cannot_finish_as_success(clock, hash_value):
    c = cas.SandboxCASCoordinator(clock=clock)
    s, cmd = ready(c)
    c.report(s, 2, request_id=cmd["request_id"], outcome="succeeded", code="applied", observed_sha256=hash_value)
    assert c.status().outcome == "unknown"
    assert c.status().error_code == "inconsistent_success_report"


def test_wrong_success_code_is_unknown(coordinator):
    s, cmd = ready(coordinator)
    coordinator.report(s, 2, request_id=cmd["request_id"], outcome="succeeded", code="restored",
                       observed_sha256=fixture.PROPOSED_SHA256)
    assert coordinator.status().outcome == "unknown"


@pytest.mark.parametrize("bad", ["no", None, 3, False, ""], ids=["text", "null", "int", "bool", "empty"])
def test_invalid_reply_outcomes_rejected(clock, bad):
    c = cas.SandboxCASCoordinator(clock=clock)
    s, cmd = ready(c)
    with pytest.raises(cas.SandboxTransportError, match="invalid_outcome"):
        c.report(s, 2, request_id=cmd["request_id"], outcome=bad, code="applied",
                 observed_sha256=fixture.PROPOSED_SHA256)


@pytest.mark.parametrize("bad", ["foo", "", None, True], ids=["other", "blank", "null", "boolean"])
def test_invalid_reply_code_rejected(clock, bad):
    c = cas.SandboxCASCoordinator(clock=clock)
    s, cmd = ready(c)
    with pytest.raises(cas.SandboxTransportError, match="invalid_error_code"):
        c.report(s, 2, request_id=cmd["request_id"], outcome="blocked", code=bad, observed_sha256=None)


def test_request_id_mismatch_cannot_complete(coordinator):
    s, cmd = ready(coordinator)
    with pytest.raises(cas.SandboxTransportError, match="request_mismatch"):
        coordinator.report(s, 2, request_id="wrong", outcome="succeeded", code="applied",
                           observed_sha256=fixture.PROPOSED_SHA256)
    assert coordinator.status().state == "delivered"


@pytest.mark.parametrize("bad", ["zz" * 32, "A" * 64, "a" * 65, 12, [], True],
                         ids=["badhex", "upper", "long", "number", "list", "boolean"])
def test_bad_digest_rejected(clock, bad):
    c = cas.SandboxCASCoordinator(clock=clock)
    s, cmd = ready(c)
    with pytest.raises(cas.SandboxTransportError, match="invalid_digest"):
        c.report(s, 2, request_id=cmd["request_id"], outcome="conflict", code="conflict",
                 observed_sha256=bad)


def test_unsolicited_result_rejected(coordinator):
    s = paired(coordinator)
    with pytest.raises(cas.SandboxTransportError, match="no_outstanding"):
        coordinator.report(s, 1, request_id="unknown", outcome="failed", code="update_error",
                           observed_sha256=None)


def test_result_replay_is_rejected(coordinator):
    s, cmd = ready(coordinator)
    coordinator.report(s, 2, request_id=cmd["request_id"], outcome="succeeded", code="applied",
                       observed_sha256=fixture.PROPOSED_SHA256)
    with pytest.raises(cas.SandboxTransportError):
        coordinator.report(s, 3, request_id=cmd["request_id"], outcome="succeeded", code="applied",
                           observed_sha256=fixture.PROPOSED_SHA256)


def test_queue_expiry_is_blocked(clock):
    c = cas.SandboxCASCoordinator(clock=clock)
    s = paired(c)
    c.queue("apply", fixture.APPLY_CONFIRMATION)
    clock.advance(cas.QUEUE_TTL_SECONDS + 1)
    assert c.poll(s, 1) == {"type": "idle"}
    assert c.status().state == "expired"


def test_delivered_timeout_is_unknown_and_never_redelivered(clock):
    c = cas.SandboxCASCoordinator(clock=clock)
    s, _ = ready(c)
    clock.advance(cas.DELIVERED_TTL_SECONDS + 1)
    assert c.poll(s, 2) == {"type": "idle"}
    assert c.status().outcome == "unknown"


def test_late_report_cannot_reverse_unknown(clock):
    c = cas.SandboxCASCoordinator(clock=clock)
    s, cmd = ready(c)
    clock.advance(cas.DELIVERED_TTL_SECONDS + 1)
    with pytest.raises(cas.SandboxTransportError):
        c.report(s, 2, request_id=cmd["request_id"], outcome="succeeded", code="applied",
                 observed_sha256=fixture.PROPOSED_SHA256)
    assert c.status().state == "unknown"


def test_cancel_queued_only(coordinator):
    paired(coordinator)
    coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    coordinator.abort_queued_for_local_cli()
    assert coordinator.status().state == "expired"


def test_cannot_cancel_delivered(coordinator):
    ready(coordinator)
    with pytest.raises(cas.SandboxTransportError):
        coordinator.abort_queued_for_local_cli()
    assert coordinator.status().state == "delivered"


def test_close_delivered_marks_unknown(coordinator):
    ready(coordinator)
    coordinator.close()
    assert coordinator.status().state == "unknown"
    assert coordinator.pairing_token_for_local_console_only == ""


def test_close_queued_prevents_poll(coordinator):
    s = paired(coordinator)
    coordinator.queue("apply", fixture.APPLY_CONFIRMATION)
    coordinator.close()
    with pytest.raises(cas.SandboxTransportError):
        coordinator.poll(s, 1)


def test_status_dataclass_is_frozen(coordinator):
    with pytest.raises(dataclasses.FrozenInstanceError):
        coordinator.status().outcome = "succeeded"


@pytest.mark.parametrize("raw", [b"[]", b"123", b'"str"', b"", b"{}{}", b"{bad}", b'{"a":1,"a":2}',
                                  b'{"v":NaN}', b" " * (cas.MAX_JSON_BYTES + 1)],
                         ids=["array", "number", "str", "empty", "concatenated", "invalid", "duplicate", "nan", "oversized"])
def test_strict_json_rejects_bad_json(raw):
    with pytest.raises((ValueError, TypeError)):
        cas.strict_json(raw)


def test_strict_json_handles_valid_object():
    assert cas.strict_json(b'{"seq":2}') == {"seq": 2}


def test_fixture_not_derived_from_user_input():
    assert cas.TARGET == "ServerStorage/RobloxAI_CAS_Sandbox"
    assert fixture.sha256(fixture.ORIGINAL_SOURCE) == fixture.ORIGINAL_SHA256


def test_plugin_uses_new_distinct_filename_and_no_general_writes():
    lua = LUA.read_text(encoding="utf-8")
    assert "RobloxAI_CAS_Transport_Lab.lua" in lua
    assert "UpdateSourceAsync(script, function(currentSource)" in lua
    assert "return nil" in lua
    assert "currentSource ~= expected" in lua
    assert "cmd.target ~= TARGET" in lua
    assert "pending = nil" in lua
    assert "confirmation.Text ~= phrase" in lua
    assert "not RunService:IsRunning()" in lua
    assert "sha256(\"abc\")" in lua
    assert 'ScriptEditorService:UpdateSourceAsync(script' in lua
    assert "loadstring(" not in lua
    assert "UpdateSourceAsync(target" not in lua
    assert "HttpService:RequestAsync" in lua
    assert '"http://127.0.0.1:"' in lua
    assert "RobloxAI_Bridge.lua" not in lua.split("local PROTOCOL")[1]


def test_plugin_and_python_exactly_agree_on_hash_literals():
    lua = LUA.read_text(encoding="utf-8")
    assert fixture.ORIGINAL_SHA256 in lua
    assert fixture.PROPOSED_SHA256 in lua
    assert "-- ROBLOXAI CAS LAB TEST ONLY\\nreturn { value = 1 }" in lua
    assert "-- ROBLOXAI CAS LAB TEST ONLY\\nreturn { value = 2 }" in lua


def test_python_does_not_import_normal_studio_bridge_or_action_model():
    source = Path(cas.__file__).read_text(encoding="utf-8")
    assert "from app.tools.studio_bridge" not in source
    assert "from app.services.trusted_write_dispatcher" not in source
    assert "from app.assistant" not in source
    assert "eval(" not in source
    assert "subprocess." not in source
    assert 'self.path not in ("/pair", "/poll", "/result")' in source
    assert '"/write"' not in source


def test_python_never_exposes_pairing_secrets_in_repr(coordinator):
    s = paired(coordinator)
    assert s not in repr(coordinator.status())


def test_source_text_never_travels_over_protocol(coordinator):
    s, cmd = ready(coordinator)
    for source in (fixture.ORIGINAL_SOURCE, fixture.PROPOSED_SOURCE):
        assert source not in repr(cmd)
    result = coordinator.report(s, 2, request_id=cmd["request_id"], outcome="succeeded", code="applied",
                                observed_sha256=fixture.PROPOSED_SHA256)
    assert fixture.PROPOSED_SOURCE not in repr(result)


def test_plugin_status_uses_explicit_high_contrast_colors():
    lua = LUA.read_text(encoding="utf-8")
    assert "v.TextColor3 = color or TEXT" in lua
    assert "v.PlaceholderColor3 = MUTED" in lua
    assert "statusLabel.TextColor3 = if isWarning then AMBER else GREEN" in lua


def test_studio_callback_checks_size_and_utf8_before_hash():
    lua = LUA.read_text(encoding="utf-8")
    assert 'type(currentSource) ~= "string" or #currentSource > MAX_SOURCE_BYTES' in lua
    assert 'or utf8.len(currentSource) == nil or currentSource ~= expected' in lua


def test_uncertain_python_ack_never_displays_green_success():
    lua = LUA.read_text(encoding="utf-8")
    assert 'if reply.result ~= "finished" then' in lua
    assert 'UNKNOWN: Python did not confirm a finished transaction' in lua


def test_local_confirmation_expires_before_backend_window():
    lua = LUA.read_text(encoding="utf-8")
    assert 'local MAX_LOCAL_PENDING_SECONDS = 150' in lua
    assert 'local SERVER_DELIVERED_TTL_SECONDS = 180' in lua
