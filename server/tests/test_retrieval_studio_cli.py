# -----------------============================-----------------
# ROBLOXAI | READ-ONLY RETRIEVAL INTEGRATION TESTS
# File: test_retrieval_studio_cli.py
# Description: Real Bridge request/result correlation, explicit
#              listener ownership, CLI source selection and planning.
# -----------------============================-----------------

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import http.client
import socket
import sys
import time
from uuid import uuid4

import pytest

from app.assistant.chat_service import ChatService
from app.assistant.context_manager import ContextManager
from app.services.project_retrieval import KnowledgeRegistry, ProjectRetrieval, RetrievalError, StudioReadSources, StudioTarget
from app.services.studio_retrieval_session import StudioRetrievalSession
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore
from app.tools import studio_contract as contract
from app.tools.studio_bridge import StudioBridge, LocalStudioBridgeServer
import test_chat_service as cli


def paired_bridge():
    bridge = StudioBridge()
    hello = contract.encode_hello(contract.StudioHello((1,), tuple(sorted(contract.READ_OPERATIONS)), "retrieval-fixture"))
    session = bridge.connect(hello, nonce=str(uuid4()), token=bridge.pairing_token)["session_id"]
    return bridge, session


def complete_read(call, bridge, session, source="return {RaceService = true}"):
    """Exercise the real queue and correlated result parser with a Python peer."""
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(call)
        sequence, packet = 0, None
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            sequence += 1
            packet = bridge.poll({"type": "poll", "session_id": session, "sequence": sequence})
            if packet["type"] == "request":
                break
            time.sleep(.001)
        assert packet["type"] == "request"
        result = {"target": packet["target"], "class_name": "ModuleScript", "source": source,
                  "sha256": sha256(source.encode("utf-8")).hexdigest()}
        if packet["operation"] == "studio.inspect_hierarchy":
            result = {"root": packet["target"], "nodes": [
                {"path": packet["target"], "class_name": "Workspace", "child_count": 1},
                {"path": [*packet["target"], "SpawnLocation"], "class_name": "SpawnLocation", "child_count": 0}],
                "truncated": False}
        bridge.submit_result({"type": "result", "session_id": session, "sequence": sequence + 1,
            "response": {"type": "response", "version": 1, "request_id": packet["request_id"],
                         "operation": packet["operation"], "status": "ok", "result": result, "error": None}})
        return pending.result(timeout=2)


@pytest.mark.parametrize("operation,target,depth", [
    ("studio.read_script", ("ServerScriptService", "RaceService"), None),
    ("studio.inspect_hierarchy", ("Workspace",), 1)])
def test_fresh_bridge_reads_have_exact_correlated_source_pointers(operation, target, depth):
    bridge, session = paired_bridge()
    try:
        reader = StudioReadSources(bridge, "Alpha", [StudioTarget(operation, target, depth)])
        docs, unavailable = complete_read(lambda: reader.read("Alpha"), bridge, session)
        assert not unavailable and len(docs) == 1
        doc = docs[0]
        assert doc.origin == "paired_studio_plugin_unverified" and doc.project_key == "alpha"
        assert doc.locator == "/".join(target)
        assert doc.sha256 == sha256(doc.text.encode("utf-8")).hexdigest()
        assert not bridge._tickets
    finally:
        bridge.stop()


def test_studio_reader_rejects_wrong_project_and_disconnect_without_reusing_old_text(tmp_path):
    bridge, session = paired_bridge()
    store = ConversationStore(tmp_path / "chat.db")
    memory = ProjectMemoryStore(store.database_path)
    registry = KnowledgeRegistry(store)
    reader = StudioReadSources(bridge, "Alpha", [StudioTarget("studio.read_script", ("ServerScriptService", "RaceService"))])
    retrieval = ProjectRetrieval(store, memory, registry, studio_sources=reader)
    assert not retrieval.search("Beta", "RaceService").hits
    first = complete_read(lambda: retrieval.search("Alpha", "RaceService"), bridge, session)
    assert first.hits and first.hits[0].origin == "paired_studio_plugin_unverified"
    bridge.stop()
    second = retrieval.search("Alpha", "RaceService")
    assert not second.hits and second.unavailable_sources and second.missing_sources
    assert "RaceService = true" not in second.render()


def test_timed_out_read_removes_its_ticket():
    bridge, _ = paired_bridge()
    try:
        reader = StudioReadSources(bridge, "Alpha", [StudioTarget("studio.read_script", ("ServerScriptService", "RaceService"))], timeout_seconds=.1)
        docs, unavailable = reader.read("Alpha")
        assert not docs and unavailable and not bridge._tickets
    finally:
        bridge.stop()


def test_session_opens_no_listener_until_explicit_start(monkeypatch):
    import app.services.studio_retrieval_session as module
    monkeypatch.setattr(module, "ExclusiveLocalStudioBridgeServer", lambda *_, **__: pytest.fail("Startup opened a listener"))
    session = StudioRetrievalSession()
    assert not session.status()["running"]
    assert session.read("Alpha") == ([], [])
    session.close()


def test_live_listener_is_owned_bound_and_closed_without_exposing_token_in_status():
    session = StudioRetrievalSession()
    try:
        port = session.start("Alpha", port=0)
        token = session.local_pairing_token
        assert token not in repr(session.status())
        session.add_target("Alpha", "studio.inspect_hierarchy", ("Workspace",), max_depth=1)
        session.add_target("alpha", "studio.inspect_hierarchy", ("Workspace",), max_depth=2)
        assert len(session.status()["targets"]) == 1
        with pytest.raises(RetrievalError, match="another project"):
            session.add_target("Beta", "studio.read_script", ("ServerScriptService", "Main"))
        with pytest.raises(RetrievalError, match="Stop"):
            session.start("Beta", port=0)
        assert session.server.port == port
    finally:
        session.close()
    assert not session.status()["running"] and not session.status()["targets"]
    with pytest.raises(RetrievalError, match="stopped"):
        _ = session.local_pairing_token
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=.2)


def test_port_conflict_preserves_the_existing_listener():
    first, second = StudioRetrievalSession(), StudioRetrievalSession()
    try:
        port = first.start("Alpha", port=0)
        with pytest.raises(RetrievalError, match="preserved"):
            second.start("Beta", port=port)
        assert first.status()["running"] and not second.status()["running"]
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            pass
    finally:
        second.close()
        first.close()


def test_reader_refuses_a_port_already_owned_by_legacy_transport():
    bridge = StudioBridge()
    legacy = LocalStudioBridgeServer(bridge, port=0)
    session = StudioRetrievalSession()
    try:
        legacy.start()
        with pytest.raises(RetrievalError, match="preserved"):
            session.start("Alpha", port=legacy.port)
        assert not session.status()["running"]
        with socket.create_connection(("127.0.0.1", legacy.port), timeout=1):
            pass
    finally:
        session.close()
        legacy.close()


def test_exclusive_socket_keeps_existing_authenticated_read_routes():
    session = StudioRetrievalSession()
    connection = None
    try:
        port = session.start("Alpha", port=0)
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        hello = {"type": "hello", "versions": [1], "capabilities": sorted(contract.READ_OPERATIONS),
                 "plugin_version": "exclusive-reader-fixture"}
        connection.request("POST", "/v1/connect", json.dumps(hello),
            {"Content-Type": "application/json", "X-RobloxAI-Token": session.local_pairing_token,
             "X-RobloxAI-Nonce": str(uuid4())})
        response = connection.getresponse()
        assert response.status == 200 and json.loads(response.read())["type"] == "connected"
        assert session.status()["connected"]
    finally:
        if connection is not None:
            connection.close()
        session.close()


def test_reader_stop_allows_same_port_restart_after_a_completed_request():
    first, second = StudioRetrievalSession(), StudioRetrievalSession()
    connection = None
    try:
        port = first.start("Alpha", port=0)
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        hello = {"type": "hello", "versions": [1], "capabilities": sorted(contract.READ_OPERATIONS),
                 "plugin_version": "keepalive-fixture"}
        connection.request("POST", "/v1/connect", json.dumps(hello),
            {"Content-Type": "application/json", "X-RobloxAI-Token": first.local_pairing_token,
             "X-RobloxAI-Nonce": str(uuid4())})
        response = connection.getresponse()
        assert response.status == 200
        assert response.getheader("Connection") == "close"
        response.read()
        first.close()
        assert second.start("Alpha", port=port) == port
    finally:
        if connection is not None:
            connection.close()
        first.close()
        second.close()


def test_reader_socket_policy_keeps_live_port_exclusion():
    """Check actual kernel socket options, not only the server class flags."""
    session = StudioRetrievalSession()
    try:
        session.start("Alpha", port=0)
        channel = session.server._httpd.socket
        assert channel.getsockname()[0] == "127.0.0.1"
        if sys.platform == "win32":
            assert channel.getsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE) == 1
            assert channel.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR) == 0
        else:
            assert channel.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR) == 1
        if hasattr(socket, "SO_REUSEPORT"):
            assert channel.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT) == 0
    finally:
        session.close()


class Model:
    model = "retrieval-cli-fixture"

    def __init__(self, **_):
        self.calls = []
        self.closed = False

    def generate(self, prompt, system=None):
        self.calls.append(prompt)
        return json.dumps({"schema_version": 1, "goal": "Inspect race module", "assumptions": [],
                           "open_questions": [], "steps": [{"id": "S1", "title": "Inspect", "description": "Review current sources",
                           "kind": "inspect", "depends_on": []}]})

    def close(self):
        self.closed = True


def cli_config():
    return {"llm": {"model": "fixture", "base_url": "http://127.0.0.1:11434", "timeout_seconds": 1},
            "generation": {"num_ctx": 8192, "num_predict": 1200}, "context": {},
            "retrieval": {"enabled": True}}


def test_cli_file_registration_search_chat_and_planner_use_real_sources(tmp_path, monkeypatch, capsys):
    path = tmp_path / "guide.md"
    path.write_text("RaceService SOURCE_FIXTURE_912 handles checkpoints.", encoding="utf-8")
    provider = Model()
    monkeypatch.setattr(cli, "load_config", cli_config)
    monkeypatch.setattr(cli, "OllamaProvider", lambda **_: provider)
    commands = iter(["/project Alpha", "/knowledge add " + str(path), "/retrieve RaceService",
                     "Explain RaceService", "/plan Inspect RaceService", "/studio status", "/exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    cli.main(database_path=tmp_path / "cli.db")
    assert provider.closed and len(provider.calls) == 2
    assert all("SOURCE_FIXTURE_912" in prompt and "knowledge:" in prompt for prompt in provider.calls)
    output = capsys.readouterr().out
    assert "Registered knowledge source" in output and "Status: proposed (not approved)" in output
    store = ConversationStore(tmp_path / "cli.db")
    assert len(KnowledgeRegistry(store).list_files("Alpha")) == 1
    assert len(store.get_history(store.get_conversation_ids()[0])) == 2


def test_planning_uses_scoped_history_instead_of_other_project_cache(tmp_path):
    store = ConversationStore(tmp_path / "chat.db")
    store.create_conversation("one")
    store.add_message("one", "user", "ALPHA_UNIQUE", project_name="Alpha")
    store.add_message("one", "user", "BETA_UNIQUE", project_name="Beta")
    model = Model()
    chat = ChatService(model, store, context_manager=ContextManager())
    chat.select_project("Beta")
    planner = cli.create_planner(model, ContextManager())
    cli.run_planner_request(chat, planner, "Plan Beta")
    assert "BETA_UNIQUE" in model.calls[-1] and "ALPHA_UNIQUE" not in model.calls[-1]
