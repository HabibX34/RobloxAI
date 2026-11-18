# -----------------============================-----------------
# ROBLOXAI | SCOPED MESSAGE DELETION TESTS
# File: test_message_deletion.py
# Description: Permanent deletion, exact previews, restart behavior,
#              cache synchronization and derived-memory invalidation.
# -----------------============================-----------------

from contextlib import closing
import sqlite3

import pytest

from app.assistant.chat_service import ChatService
from app.assistant.context_manager import ContextManager
from app.storage.conversation_records import ConversationStateError, messages_digest
from app.storage.conversation_store import ConversationStore
from app.storage.project_memory_store import ProjectMemoryStore
import test_chat_service as cli


class Model:
    model = "no-network-fixture"

    def __init__(self):
        self.calls = []
        self.callback = None

    def generate(self, prompt, system=None):
        self.calls.append(prompt)
        return self.callback() if self.callback else "Retained reply"


def populated(tmp_path):
    store = ConversationStore(tmp_path / "chat.db")
    model = Model()
    service = ChatService(model, store, context_manager=ContextManager())
    cid = service.active_conversation_id
    for role, content in [("user", "Unique deleted requirement"), ("assistant", "Retained suggestion"),
                          ("user", "Latest requirement"), ("assistant", "Latest reply")]:
        store.add_message(cid, role, content)
    records = store.list_messages(cid)
    store.records.save_summary(cid, project_name=None, text="Unreviewed: Unique deleted requirement",
                               covered_message_ids=[records[0].message_id, records[1].message_id],
                               source_digest=messages_digest(records[:2]), model="fixture",
                               expected_summary_id=None)
    return store, model, service, records


def test_exact_deletion_preserves_neighbors_other_conversations_and_project_memory(tmp_path):
    store, model, service, records = populated(tmp_path)
    cid = service.active_conversation_id
    store.create_conversation("other")
    other_id = store.add_message("other", "user", "Other conversation text")
    memory = ProjectMemoryStore(store.database_path)
    memory.save_memory("Project", "Separate confirmed project memory")
    before_memory = memory.get_memory("Project")
    service.delete_message(cid, records[0].message_id, expected_fingerprint=records[0].fingerprint)
    reopened = ConversationStore(store.database_path)
    assert reopened.list_messages(cid) == records[1:]
    assert reopened.list_messages("other")[0].message_id == other_id
    assert reopened.records.get_summary(cid) is None
    assert memory.get_memory("Project") == before_memory
    assert not model.calls
    assert service._conversations[cid].history == store.get_history(cid)


@pytest.mark.parametrize("offset", [0, -1])
def test_any_deleted_source_or_recent_message_invalidates_summary(tmp_path, offset):
    store, _, service, records = populated(tmp_path)
    service.delete_message(service.active_conversation_id, records[offset].message_id)
    assert service.get_summary() is None


@pytest.mark.parametrize("identifier", [0, -1, True, "1", 2**63])
def test_invalid_message_ids_are_rejected_without_storage_changes(tmp_path, identifier):
    store, _, service, before = populated(tmp_path)
    with pytest.raises(ValueError):
        store.delete_message(service.active_conversation_id, identifier)
    assert store.list_messages(service.active_conversation_id) == before
    assert service.get_summary() is not None


def test_wrong_conversation_id_cannot_delete_a_valid_message(tmp_path):
    store, _, service, before = populated(tmp_path)
    store.create_conversation("other")
    foreign = store.add_message("other", "user", "Foreign")
    with pytest.raises(KeyError, match="this conversation"):
        store.delete_message(service.active_conversation_id, foreign)
    assert store.list_messages(service.active_conversation_id) == before
    assert store.list_messages("other")[0].message_id == foreign


def test_changed_preview_is_refused_and_does_not_delete_new_content(tmp_path):
    store, _, service, records = populated(tmp_path)
    with closing(sqlite3.connect(store.database_path)) as db, db:
        db.execute("UPDATE messages SET content='Changed after preview' WHERE message_id=?", (records[0].message_id,))
    with pytest.raises(ConversationStateError, match="changed after preview"):
        service.delete_message(service.active_conversation_id, records[0].message_id,
                               expected_fingerprint=records[0].fingerprint)
    assert store.list_messages(service.active_conversation_id)[0].content == "Changed after preview"
    assert service.get_summary() is None


def test_clear_and_whole_conversation_delete_also_invalidate_memory(tmp_path):
    store, _, service, _ = populated(tmp_path)
    cid = service.active_conversation_id
    service.clear_history()
    assert store.get_history(cid) == [] and service.get_summary() is None
    records = []
    for role in ("user", "assistant"):
        store.add_message(cid, role, "New")
    records = store.list_messages(cid)
    store.records.save_summary(cid, project_name=None, text="Derived", covered_message_ids=[m.message_id for m in records],
                               source_digest=messages_digest(records), model="fixture", expected_summary_id=None)
    service.create_conversation()
    service.delete_conversation(cid)
    assert store.records.get_summary(cid) is None and store.list_messages(cid) == []


def test_new_prompt_refreshes_storage_instead_of_reusing_deleted_cached_text(tmp_path):
    store, model, service, records = populated(tmp_path)
    cid = service.active_conversation_id
    # Populate the legacy cache first, then delete from a second store.
    restored = ChatService(model, store, context_manager=ContextManager())
    assert "Unique deleted" in str(restored._conversations[cid].history)
    ConversationStore(store.database_path).delete_message(cid, records[0].message_id)
    restored.chat("Continue")
    assert "Unique deleted" not in model.calls[-1]
    assert "Unique deleted" not in str(store.get_history(cid))


def test_inflight_chat_cannot_save_response_derived_from_a_deleted_message(tmp_path):
    store, model, service, records = populated(tmp_path)
    cid = service.active_conversation_id
    def delete_during_generation():
        store.delete_message(cid, records[0].message_id)
        return "Unique deleted requirement echoed by late model"
    model.callback = delete_during_generation
    with pytest.raises(ConversationStateError, match="changed during generation"):
        service.chat("New request must not be half-saved")
    assert store.list_messages(cid) == records[1:]
    assert service.get_summary() is None


@pytest.mark.parametrize("answer", ["", "y", "yes", "DELETE 999", "auto"])
def test_cli_cancellation_preserves_every_record_and_summary(tmp_path, monkeypatch, answer):
    store, model, service, before = populated(tmp_path)
    previous = service.get_summary()
    monkeypatch.setattr("builtins.input", lambda _: answer)
    cli.delete_message_command(service, str(before[0].message_id))
    assert store.list_messages(service.active_conversation_id) == before
    assert service.get_summary() == previous and not model.calls


def test_cli_requires_exact_id_confirmation_and_does_not_change_delete_conversation_semantics(tmp_path, monkeypatch, capsys):
    store, model, service, before = populated(tmp_path)
    identifier = before[0].message_id
    monkeypatch.setattr("builtins.input", lambda _: f"DELETE {identifier}")
    cli.show_messages(service)
    cli.delete_message_command(service, str(identifier))
    assert store.list_messages(service.active_conversation_id) == before[1:]
    assert len(service.get_conversation_ids()) == 1
    assert "Preview:" in capsys.readouterr().out and not model.calls


@pytest.mark.parametrize("argument", ["", "all", "-1", "1.0", "999999", "١"])
def test_cli_bad_or_unknown_selection_never_requests_confirmation(tmp_path, monkeypatch, argument):
    store, _, service, before = populated(tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("No valid preview; must not ask confirmation"))
    cli.delete_message_command(service, argument)
    assert store.list_messages(service.active_conversation_id) == before


def test_summary_clear_is_a_reversible_view_operation(tmp_path, monkeypatch):
    store, _, service, before = populated(tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: "CLEAR SUMMARY")
    cli.summary_command(service, "clear")
    assert service.get_summary() is None
    assert store.list_messages(service.active_conversation_id) == before


def test_in_memory_store_preserves_records_across_operations():
    store = ConversationStore(":memory:")
    try:
        store.create_conversation("one")
        identifier = store.add_message("one", "user", "Saved")
        assert store.list_messages("one")[0].message_id == identifier
        store.delete_message("one", identifier)
        assert store.get_history("one") == []
    finally:
        store.close()


def test_cli_source_review_reads_exact_stable_id_without_model_or_writes(tmp_path, capsys):
    store, model, service, before = populated(tmp_path)
    cli.show_messages(service, str(before[0].message_id))
    assert repr(before[0].content) in capsys.readouterr().out
    assert store.list_messages(service.active_conversation_id) == before and not model.calls
