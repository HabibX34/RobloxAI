# ============================================================================
# ROBLOXAI | TRUSTED LOCAL EDITOR HOST ACCEPTANCE
# File: server/tests/test_trusted_local_editor.py
# Purpose: Real loopback/SQLite/registries with a clearly synthetic peer.
# Security: No Studio launch or native mutation is claimed by these tests.
# ============================================================================
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import http.client
import json
from pathlib import Path
import socket
from threading import Event, Thread
import time
from uuid import uuid4

import pytest

from app.services.autonomy_policy import DEFAULT_ENABLED_OPERATIONS, TrustedWorkScope
from app.services.local_editor_session import LocalEditorSession
from app.services.local_editor_workspace import LocalEditorWorkspace
from app.storage.local_editor_journal import LocalEditorJournal
from app.tools.local_editor_contract import (
    EditorError, EditorScope, PROTOCOL, decode, source_digest,
)

READ_TOKEN, EDITOR_TOKEN = "R" * 48, "E" * 48
TARGET = ("ServerStorage", "RobloxAI_Scoped_Test_A")
OLD, NEW = "return {value=1}\n", "return {value=2}\n"


def post(port, route, body, token, *, header="X-RobloxAI-Token", extra=None):
    raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
    headers = {"Host": f"127.0.0.1:{port}", "Content-Type": "application/json",
               "Content-Length": str(len(raw)), "Connection": "close", header: token}
    if extra:
        headers.update(extra)
    head = (f"POST {route} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n").encode("ascii")
    with closing(socket.create_connection(("127.0.0.1", port), timeout=3)) as channel:
        channel.sendall(head + raw)
        with http.client.HTTPResponse(channel) as response:
            response.begin()
            return response.status, json.loads(response.read())


class SyntheticPeer:
    """An HTTP peer emulator, never native editor/CAS acceptance evidence."""
    def __init__(self, session):
        self.session = session
        self.sources = {path: OLD for path, _ in session.scope.targets}
        self.read_sequence = self.editor_sequence = 0
        self.pause_editor = Event()
        self.stop_event = Event()
        self.commands = []
        self.errors = []
        self.drop_result = False
        self.false_success = False
        self.denied = False
        code, reply = post(session.read_server.port, "/v1/connect", {
            "type": "hello", "versions": [1], "capabilities": ["studio.read_script"],
            "plugin_version": "synthetic-local-editor-tests",
        }, READ_TOKEN, extra={"X-RobloxAI-Nonce": str(uuid4())})
        assert code == 200
        self.read_id = reply["session_id"]
        code, reply = post(session.editor_server.port, "/editor/pair", {
            "protocol": PROTOCOL, "plugin_nonce": str(uuid4()), "read_session_id": self.read_id,
            "place": session.scope.place_claims,
        }, EDITOR_TOKEN)
        assert code == 200
        self.secret, self.context = reply["session"], reply["context"]
        self.instance_nonces = {path: str(uuid4()) for path, _ in session.scope.targets}
        code, reply = post(session.editor_server.port, "/editor/select", self.editor_body(targets=[
            {"path": list(path), "class_name": kind, "instance_nonce": self.instance_nonces[path]}
            for path, kind in session.scope.targets]), self.secret, header="X-RobloxAI-Editor-Session")
        assert code == 200 and reply["type"] == "scope_selected"
        self.thread = Thread(target=self.loop, daemon=True)
        self.thread.start()

    def editor_body(self, **extra):
        self.editor_sequence += 1
        return {"protocol": PROTOCOL, "context": self.context, "sequence": self.editor_sequence, **extra}

    def loop(self):
        try:
            while not self.stop_event.is_set():
                self.read_sequence += 1
                code, read = post(self.session.read_server.port, "/v1/poll", {
                    "type": "poll", "session_id": self.read_id, "sequence": self.read_sequence,
                }, READ_TOKEN)
                if code != 200:
                    return
                if read["type"] == "request":
                    target = tuple(read["target"])
                    source = self.sources[target]
                    result = {"target": list(target), "class_name": "ModuleScript", "source": source,
                              "sha256": sha256(source.encode()).hexdigest()}
                    response = {"type": "response", "version": 1, "request_id": read["request_id"],
                                "operation": "studio.read_script", "status": "ok", "result": result, "error": None}
                    self.read_sequence += 1
                    assert post(self.session.read_server.port, "/v1/result", {"type": "result",
                        "session_id": self.read_id, "sequence": self.read_sequence, "response": response}, READ_TOKEN)[0] == 200
                if not self.pause_editor.is_set():
                    code, command = post(self.session.editor_server.port, "/editor/poll", self.editor_body(),
                                         self.secret, header="X-RobloxAI-Editor-Session")
                    if code != 200:
                        return
                    if command["type"] == "replace_source":
                        self.commands.append(command)
                        target = tuple(command["target"])
                        if self.denied:
                            outcome, code = "denied", "session_stopped"
                        elif self.sources[target] != command["expected_source"]:
                            outcome, code = "conflict", "source_conflict"
                        else:
                            if not self.false_success:
                                self.sources[target] = command["proposed_source"]
                            outcome, code = "applied", "source_updated"
                        if not self.drop_result:
                            status, _ = post(self.session.editor_server.port, "/editor/result",
                                self.editor_body(request_id=command["request_id"], transaction_id=command["transaction_id"],
                                                 outcome=outcome, code=code), self.secret, header="X-RobloxAI-Editor-Session")
                            if status != 200:
                                return
                self.stop_event.wait(.005)
        except Exception as exc:
            if not self.stop_event.is_set():
                self.errors.append(type(exc).__name__)

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=4)
        assert not self.thread.is_alive()


@pytest.fixture
def setup_editor(tmp_path):
    sessions, peers = [], []

    def create(*, approval=False, enabled=True, writable=True, scoped=False, read_enabled=True):
        directory = tmp_path / str(uuid4())
        directory.mkdir()
        scope = EditorScope("DisposableEditor", ((TARGET, "ModuleScript"),), 0, 0, "FixturePlace", True)
        session = LocalEditorSession(scope, directory, enabled=True, read_port=0, editor_port=0,
                                     read_token=READ_TOKEN, editor_token=EDITOR_TOKEN)
        sessions.append(session)
        peer = SyntheticPeer(session)
        peers.append(peer)
        operations = DEFAULT_ENABLED_OPERATIONS | ({"studio.replace_script_source"} if enabled else set())
        if not read_enabled:
            operations = operations - {"studio.read_script"}
        config = {"assistant": {"require_approval": approval, "autonomy": {
            "enabled_operations": sorted(operations),
            "writable_projects": [scope.project_name] if writable else [],
            "max_actions_per_run": 20, "max_run_seconds": 60}}}
        scopes = (TrustedWorkScope("operator-reviewed-scope", scope.project_name, "studio.replace_script_source", TARGET,
            datetime.now(timezone.utc)+timedelta(minutes=10)),) if scoped else ()
        workspace = LocalEditorWorkspace(session, config, trusted_scopes=scopes)
        return session, peer, workspace

    yield create
    for peer in peers:
        peer.close()
    for session in sessions:
        session.close()


def authorize(workspace, preview):
    request = workspace.orchestrator.request_review(preview.proposal_id, step_id=preview.step_id)
    shown = workspace.orchestrator.preview_review(preview.proposal_id, request.request_id)
    workspace.orchestrator.approve_review(preview.proposal_id, request.request_id,
        confirmation=shown.approve_phrase, reviewed_fingerprint=shown.request.fingerprint)
    request = workspace.authorizations.request_action(preview.batch_id, preview.action_id)
    shown = workspace.authorizations.preview(request.request_id)
    workspace.authorizations.authorize(request.request_id, confirmation=shown.authorize_phrase,
        reviewed_action_fingerprint=shown.request.action_fingerprint,
        reviewed_plan_fingerprint=shown.request.plan_fingerprint)


@pytest.mark.parametrize("approval", [False, True])
def test_registered_apply_backup_fresh_read_and_conditional_restore(setup_editor, approval):
    session, peer, workspace = setup_editor(approval=approval)
    preview = workspace.propose(TARGET, NEW)
    if approval:
        authorize(workspace, preview)
    pending = workspace.editor.prepare(preview.preview_id)
    result = workspace.editor.finish(pending)
    assert result.outcome == "verified"
    assert peer.sources[TARGET] == NEW
    assert session.vault.load(result.backup_id).original_source == OLD
    assert session.journal.rows()[0]["state"] == "verified"
    with pytest.raises(EditorError, match="already_attempted"):
        workspace.editor.prepare(preview.preview_id)
    restore = workspace.propose_restore(result.backup_id)
    if approval:
        authorize(workspace, restore)
    restored = workspace.editor.finish(workspace.editor.prepare(restore.preview_id))
    assert restored.outcome == "verified" and peer.sources[TARGET] == OLD
    assert len(peer.commands) == 2
    assert len(session.journal.rows()) == 2
    assert result.independently_attested is False
    assert OLD not in repr(result) and NEW not in repr(session.journal.rows())
    assert not peer.errors


@pytest.mark.parametrize("mode", ["review", "disabled", "project"])
def test_default_policy_or_missing_review_blocks_before_backup(setup_editor, mode):
    session, peer, workspace = setup_editor(approval=mode=="review", enabled=mode!="disabled", writable=mode!="project")
    preview = workspace.propose(TARGET, NEW)
    with pytest.raises(EditorError, match="policy_or_review"):
        workspace.editor.prepare(preview.preview_id)
    assert not peer.commands and not session.journal.rows() and not session.vault.list_ids()


def test_changed_baseline_blocks_before_intent(setup_editor):
    session, peer, workspace = setup_editor()
    preview = workspace.propose(TARGET, NEW)
    peer.sources[TARGET] = "return {external=true}\n"
    with pytest.raises(Exception):
        workspace.editor.prepare(preview.preview_id)
    assert not peer.commands and not session.journal.rows()


def test_source_conflict_after_preparation_does_not_overwrite(setup_editor):
    session, peer, workspace = setup_editor()
    peer.pause_editor.set()
    preview = workspace.propose(TARGET, NEW)
    pending = workspace.editor.prepare(preview.preview_id)
    peer.sources[TARGET] = "return {external=true}\n"
    peer.pause_editor.clear()
    result = workspace.editor.finish(pending)
    assert result.outcome == "conflict" and peer.sources[TARGET] != NEW
    assert not session.journal.unresolved()


def test_expiry_before_delivery_is_known_nondelivery(setup_editor):
    session, peer, workspace = setup_editor()
    peer.pause_editor.set()
    preview = workspace.propose(TARGET, NEW)
    pending = workspace.editor.prepare(preview.preview_id)
    session.channel._clock = lambda: pending.ticket.deadline + 1
    peer.pause_editor.clear()
    result = workspace.editor.finish(pending)
    assert result.outcome == "not_delivered" and not peer.commands
    assert peer.sources[TARGET] == OLD and not session.journal.unresolved()


def test_discarded_action_is_rechecked_at_delivery(setup_editor):
    session, peer, workspace = setup_editor()
    peer.pause_editor.set()
    preview = workspace.propose(TARGET, NEW)
    pending = workspace.editor.prepare(preview.preview_id)
    workspace.actions.discard_batch(preview.batch_id)
    peer.pause_editor.clear()
    # The dispatcher must finish source-free even if the registry entry was
    # revoked/removed after preparation; no network delivery is allowed.
    assert pending.ticket.ready.wait(3)
    assert not pending.ticket.delivered and not peer.commands
    result = workspace.editor.finish(pending)
    assert result.outcome == "not_delivered"
    assert session.journal.rows()[0]["state"] == "not_delivered"


@pytest.mark.parametrize("mode", ["lost_reply", "false_success"])
def test_uncertain_outcome_remains_quarantined_across_restart(setup_editor, mode):
    session, peer, workspace = setup_editor()
    peer.drop_result = mode == "lost_reply"
    peer.false_success = mode == "false_success"
    preview = workspace.propose(TARGET, NEW)
    pending = workspace.editor.prepare(preview.preview_id)
    if mode == "lost_reply":
        limit = time.monotonic() + 3
        while not peer.commands and time.monotonic() < limit:
            time.sleep(.01)
        assert peer.commands
    result = workspace.editor.finish(pending, timeout=.2 if mode == "lost_reply" else 8)
    assert result.outcome == "unknown" and session.journal.unresolved()
    peer.close()
    session.close()
    before = sha256(session.journal.path.read_bytes()).hexdigest()
    with pytest.raises(EditorError, match="blocks_restart_before_listeners"):
        LocalEditorSession(session.scope, session.root, enabled=True, read_port=0, editor_port=0)
    assert sha256(session.journal.path.read_bytes()).hexdigest() == before
    assert LocalEditorJournal(session.root).unresolved()


def test_cancel_before_delivery_cannot_later_reactivate(setup_editor):
    session, peer, workspace = setup_editor()
    peer.pause_editor.set()
    preview = workspace.propose(TARGET, NEW)
    pending = workspace.editor.prepare(preview.preview_id)
    workspace.editor.cancel()
    result = workspace.editor.finish(pending)
    assert result.outcome == "not_delivered" and not peer.commands
    assert peer.sources[TARGET] == OLD


def test_wrong_http_secret_cannot_revoke_the_real_session(setup_editor):
    session, peer, _ = setup_editor()
    before = session.channel.binding()
    code, _ = post(session.editor_server.port, "/editor/poll", {
        "protocol": PROTOCOL, "context": peer.context, "sequence": 1,
    }, "wrong", header="X-RobloxAI-Editor-Session")
    assert code == 403 and session.channel.binding() == before


@pytest.mark.parametrize("route", ["/editor/queue", "/editor/execute", "/v1/write", "/editor/poll?execute=true"])
def test_no_model_or_http_dispatch_route(setup_editor, route):
    session, _, _ = setup_editor()
    code, _ = post(session.editor_server.port, route, {"authorized": True, "source": NEW}, EDITOR_TOKEN)
    assert code == 404
    assert not session.journal.rows()


def test_server_defaults_to_disabled_without_files(tmp_path):
    scope = EditorScope("DisposableEditor", ((TARGET, "ModuleScript"),), 0, 0, "FixturePlace", True)
    with pytest.raises(EditorError, match="opt_in"):
        LocalEditorSession(scope, tmp_path / "missing", read_port=0, editor_port=0)
    assert not list(tmp_path.iterdir())


def test_private_journal_refuses_repository_storage(tmp_path):
    (tmp_path / ".git").mkdir()
    data = tmp_path / "private"
    data.mkdir()
    with pytest.raises(EditorError, match="off_git"):
        LocalEditorJournal(data)
    assert not list(data.iterdir())


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'{"x":NaN}', b'[]', b'\xff', b'{'*5000])
def test_strict_request_json(raw):
    with pytest.raises(EditorError):
        decode(raw)


def test_source_bytes_bound_and_empty_baseline():
    assert source_digest("") == sha256(b"").hexdigest()
    with pytest.raises(EditorError, match="byte_limit"):
        source_digest("\u263a" * 6000)


def test_unpublished_place_requires_explicit_selection():
    with pytest.raises(EditorError, match="unpublished"):
        EditorScope("DisposableEditor", ((TARGET, "ModuleScript"),), 0, 0, "FixturePlace")


def test_approved_work_scope_allows_routine_edits_with_approval_mode_on(setup_editor):
    session, peer, workspace = setup_editor(approval=True, scoped=True)
    preview = workspace.propose(TARGET, NEW)
    result = workspace.editor.finish(workspace.editor.prepare(preview.preview_id, scope_id="operator-reviewed-scope"))
    assert result.outcome == "verified" and peer.sources[TARGET] == NEW
    assert not workspace.authorizations.list_requests() and not workspace.approvals.list_requests()


def test_scope_cannot_replace_a_deliberately_pending_plan_review(setup_editor):
    session, peer, workspace = setup_editor(approval=True, scoped=True)
    preview = workspace.propose(TARGET, NEW)
    workspace.orchestrator.request_review(preview.proposal_id, step_id=preview.step_id)
    with pytest.raises(Exception, match="review"):
        workspace.editor.prepare(preview.preview_id, scope_id="operator-reviewed-scope")
    assert not peer.commands and not session.journal.rows()


def test_unselected_target_and_disabled_read_are_blocked_before_source_read(setup_editor):
    session, peer, workspace = setup_editor()
    with pytest.raises(EditorError, match="selected_read_target"):
        workspace.propose(("ServerStorage", "Other"), NEW)
    session2, peer2, workspace2 = setup_editor(read_enabled=False)
    with pytest.raises(EditorError, match="policy_blocks_source_read"):
        workspace2.propose(TARGET, NEW)
    assert not peer.errors and not peer2.errors
    assert not session.journal.rows() and not session2.journal.rows()


def test_restore_refuses_a_backup_from_another_project(setup_editor):
    session, peer, workspace = setup_editor()
    preview = workspace.propose(TARGET, NEW)
    backup = session.vault.save(replace(preview, project_name="OtherProject"))
    with pytest.raises(EditorError, match="different_project"):
        workspace.propose_restore(backup.backup_id)
    assert not peer.commands and not session.journal.rows()


def test_empty_editor_baseline_can_be_backed_up_and_replaced(setup_editor):
    session, peer, workspace = setup_editor()
    peer.sources[TARGET] = ""
    preview = workspace.propose(TARGET, NEW)
    result = workspace.editor.finish(workspace.editor.prepare(preview.preview_id))
    assert result.outcome == "verified" and session.vault.load(result.backup_id).original_source == ""


def answer_current_review(workspace):
    def answer(_):
        actions = [r for r in workspace.authorizations.list_requests() if workspace.authorizations.get_status(r.request_id)=="pending"]
        if actions:
            return workspace.authorizations.preview(actions[0].request_id).authorize_phrase
        plans = [r for r in workspace.approvals.list_requests() if workspace.approvals.get_status(r.request_id)=="pending"]
        return workspace.approvals.review(plans[0].request_id).approve_phrase
    return answer


def test_console_wrong_confirmation_can_resume_the_same_pending_review(setup_editor):
    from try_trusted_local_editor import review
    session, peer, workspace = setup_editor(approval=True)
    preview = workspace.propose(TARGET, NEW)
    with pytest.raises(Exception):
        review(workspace, preview, input_fn=lambda _: "WRONG")
    assert not peer.commands and not session.journal.rows()
    assert len(workspace.approvals.list_requests()) == 1
    review(workspace, preview, input_fn=answer_current_review(workspace))
    assert len(workspace.approvals.list_requests()) == 1
    assert len(workspace.authorizations.list_requests()) == 1
    assert workspace.editor.finish(workspace.editor.prepare(preview.preview_id)).outcome == "verified"


def test_console_false_mode_does_not_skip_a_pending_explicit_review(setup_editor):
    from try_trusted_local_editor import review
    session, peer, workspace = setup_editor(approval=False)
    preview = workspace.propose(TARGET, NEW)
    workspace.orchestrator.request_review(preview.proposal_id, step_id=preview.step_id)
    review(workspace, preview, input_fn=answer_current_review(workspace))
    assert not peer.commands
    assert workspace.gate.preflight(preview.preview_id).outcome == "eligible"
