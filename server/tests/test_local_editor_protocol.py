# ============================================================================
# ROBLOXAI | LOCAL EDITOR PROTOCOL NEGATIVE ACCEPTANCE
# File: server/tests/test_local_editor_protocol.py
# Purpose: Real HTTP binding/selection/replay tests, not native Studio proof.
# ============================================================================
from hashlib import sha256
from uuid import uuid4

import pytest

from app.services.local_editor_session import LocalEditorSession
from app.tools.local_editor_contract import EditorError, EditorScope, PROTOCOL
from tests.test_trusted_local_editor import READ_TOKEN, EDITOR_TOKEN, TARGET, OLD, NEW, post


@pytest.fixture
def raw_editor(tmp_path):
    scope = EditorScope("DisposableEditor", ((TARGET, "ModuleScript"),), 0, 0, "FixturePlace", True)
    session = LocalEditorSession(scope, tmp_path, enabled=True, read_port=0, editor_port=0,
                                 read_token=READ_TOKEN, editor_token=EDITOR_TOKEN)
    code, read = post(session.read_server.port, "/v1/connect", {"type": "hello", "versions": [1],
        "capabilities": ["studio.read_script"], "plugin_version": "synthetic-protocol-test"},
        READ_TOKEN, extra={"X-RobloxAI-Nonce": str(uuid4())})
    assert code == 200
    hello = {"protocol": PROTOCOL, "plugin_nonce": str(uuid4()), "read_session_id": read["session_id"],
             "place": scope.place_claims}
    try:
        yield session, hello
    finally:
        session.close()


def pair(session, hello):
    code, response = post(session.editor_server.port, "/editor/pair", hello, EDITOR_TOKEN)
    assert code == 200
    return response


def frame(paired, seq, **extra):
    return {"protocol": PROTOCOL, "context": paired["context"], "sequence": seq, **extra}


def selected(session, paired, seq=1):
    nonce = str(uuid4())
    data = frame(paired, seq, targets=[{"path": list(TARGET), "class_name": "ModuleScript", "instance_nonce": nonce}])
    assert post(session.editor_server.port, "/editor/select", data, paired["session"], header="X-RobloxAI-Editor-Session")[0] == 200
    return nonce


@pytest.mark.parametrize("change", ["token", "place", "read_session", "protocol", "extra"])
def test_pairing_rejects_invented_authority_and_wrong_context(raw_editor, change):
    session, hello = raw_editor
    token = EDITOR_TOKEN
    if change == "token": token = "wrong"
    if change == "place": hello["place"] = {**hello["place"], "place_id": 1}
    if change == "read_session": hello["read_session_id"] = str(uuid4())
    if change == "protocol": hello["protocol"] = "robloxai-v2-exchange-rehearsal"
    if change == "extra": hello["authorized"] = True
    assert post(session.editor_server.port, "/editor/pair", hello, token)[0] == 403
    assert session.channel._context is None


def test_pairing_does_not_select_instances_or_enable_a_write(raw_editor):
    session, hello = raw_editor
    paired = pair(session, hello)
    with pytest.raises(EditorError, match="selected_instances"):
        session.channel.binding()
    assert not session.journal.rows()
    selected(session, paired)
    assert session.channel.binding() == paired["context"]


@pytest.mark.parametrize("change", ["target", "class", "nonce", "duplicate", "missing"])
def test_instance_selection_cannot_expand_configured_scope(raw_editor, change):
    session, hello = raw_editor
    paired = pair(session, hello)
    target = {"path": list(TARGET), "class_name": "ModuleScript", "instance_nonce": str(uuid4())}
    targets = [target]
    if change == "target": target["path"] = ["ServerStorage", "Unselected"]
    if change == "class": target["class_name"] = "Script"
    if change == "nonce": target["instance_nonce"] = paired["context"]["plugin_nonce"]
    if change == "duplicate": targets.append(dict(target))
    if change == "missing": targets = []
    status, _ = post(session.editor_server.port, "/editor/select", frame(paired, 1, targets=targets),
                      paired["session"], header="X-RobloxAI-Editor-Session")
    assert status == 403 and not session.channel._instances


def test_selection_is_one_time_and_pairing_is_one_shot(raw_editor):
    session, hello = raw_editor
    paired = pair(session, hello)
    selected(session, paired)
    before = dict(session.channel._instances)
    status, _ = post(session.editor_server.port, "/editor/select", frame(paired, 2, targets=[]),
                      paired["session"], header="X-RobloxAI-Editor-Session")
    assert status == 403 and session.channel._instances == before
    assert post(session.editor_server.port, "/editor/pair", hello, EDITOR_TOKEN)[0] == 403


def offer(session, paired, nonce):
    events = []
    command = {"transaction_id": str(uuid4()), "request_id": str(uuid4()), "context": paired["context"],
        "target": list(TARGET), "class_name": "ModuleScript", "project": session.scope.project_name,
        "instance_nonce": nonce, "expected_source": OLD, "proposed_source": NEW,
        "expected_sha256": sha256(OLD.encode()).hexdigest(), "proposed_sha256": sha256(NEW.encode()).hexdigest()}
    ticket = session.channel.offer(command, deadline=session.channel._clock()+5,
                                   guard=lambda: events.append("guard"), before_delivery=lambda: events.append("durable_delivery"))
    return ticket, events


def test_offer_is_delivered_once_after_durable_callback_and_is_not_mutable(raw_editor):
    session, hello = raw_editor
    paired = pair(session, hello)
    nonce = selected(session, paired)
    ticket, events = offer(session, paired, nonce)
    detached = ticket.command
    detached["proposed_source"] = "unregistered content"
    detached["target"][1] = "OtherTarget"
    code, packet = post(session.editor_server.port, "/editor/poll", frame(paired, 2),
                        paired["session"], header="X-RobloxAI-Editor-Session")
    assert code == 200 and packet["proposed_source"] == NEW and tuple(packet["target"]) == TARGET
    assert packet["instance_nonce"] == nonce and events == ["guard", "durable_delivery"]
    code, packet = post(session.editor_server.port, "/editor/poll", frame(paired, 3),
                        paired["session"], header="X-RobloxAI-Editor-Session")
    assert packet["type"] == "idle" and ticket.delivered


@pytest.mark.parametrize("fault", ["sequence", "context", "bool_sequence"])
def test_authenticated_replay_or_context_change_revokes_pending_offer(raw_editor, fault):
    session, hello = raw_editor
    paired = pair(session, hello)
    ticket, _ = offer(session, paired, selected(session, paired))
    data = frame(paired, 2)
    if fault == "sequence": data["sequence"] = 1
    if fault == "bool_sequence": data["sequence"] = True
    if fault == "context": data["context"] = {**paired["context"], "plugin_nonce": str(uuid4())}
    code, _ = post(session.editor_server.port, "/editor/poll", data,
                   paired["session"], header="X-RobloxAI-Editor-Session")
    assert code == 403 and ticket.ready.is_set() and not ticket.delivered
    with pytest.raises(EditorError):
        session.channel.binding()


def test_a_result_after_lease_expiry_cannot_be_success(raw_editor):
    session, hello = raw_editor
    paired = pair(session, hello)
    ticket, _ = offer(session, paired, selected(session, paired))
    assert post(session.editor_server.port, "/editor/poll", frame(paired, 2),
                paired["session"], header="X-RobloxAI-Editor-Session")[0] == 200
    session.channel._clock = lambda: ticket.deadline + 1
    code, _ = post(session.editor_server.port, "/editor/result", frame(paired, 3,
        request_id=ticket.request_id, transaction_id=ticket.transaction_id, outcome="applied", code="source_updated"),
        paired["session"], header="X-RobloxAI-Editor-Session")
    assert code == 200 and ticket.result["outcome"] == "unknown"


def test_read_session_loss_revokes_editor(raw_editor):
    session, hello = raw_editor
    paired = pair(session, hello)
    ticket, _ = offer(session, paired, selected(session, paired))
    session.bridge.stop()
    with pytest.raises(EditorError):
        session.channel.binding()
    assert ticket.ready.is_set() and ticket.result["outcome"] == "not_delivered"


def test_two_hosts_cannot_own_the_same_private_journal(raw_editor):
    session, _ = raw_editor
    with pytest.raises(Exception, match="locked|busy"):
        LocalEditorSession(session.scope, session.root, enabled=True, read_port=0, editor_port=0)
