# -----------------============================-----------------
# ROBLOXAI | SUMMARY PROVENANCE AND FAILURE TESTS
# File: test_conversation_summaries.py
# Description: Real SQLite migration, bounded generation, isolation,
#              invalidation and concurrent-change acceptance checks.
# -----------------============================-----------------

from contextlib import closing
import json
import sqlite3

import pytest

from app.assistant.chat_service import ChatService
from app.assistant.context_manager import ContextManager
from app.llm.ollama_provider import OllamaFailureCode, OllamaProviderError
from app.services.conversation_summary import ConversationSummaryService, SummaryGenerationError
from app.storage.conversation_records import ConversationStateError
from app.storage.conversation_store import ConversationStore


class SummaryModel:
    model = "local-summary-fixture"

    def __init__(self):
        self.calls = []
        self.override = None

    def generate(self, prompt, system=None):
        self.calls.append((prompt, system))
        payload = json.loads(prompt.split("Current user request:\n", 1)[1])
        if self.override:
            return self.override(payload)
        items = [{"kind": "pending", "text": m["content"], "message_ids": [m["message_id"]]}
                 for m in payload["messages"]]
        if payload["previous_summary"]:
            items.insert(0, {"kind": "pending", "text": "Earlier facts remain unreviewed.",
                             "message_ids": [payload["previous_message_ids"][0]]})
        return json.dumps({"schema": "robloxai-conversation-summary-v1", "items": items})


class ChatModel:
    model = "local-chat-fixture"

    def __init__(self):
        self.calls = []
        self.callback = None

    def generate(self, prompt, system=None):
        self.calls.append(prompt)
        return self.callback() if self.callback else "A new reply."


def seed(store, conversation="one", project=None, count=8):
    if conversation not in store.get_conversation_ids():
        store.create_conversation(conversation)
    for index in range(count):
        store.add_message(conversation, "user" if index % 2 == 0 else "assistant",
                          f"{project or 'unassigned'} fact {index}", project_name=project)
    return store.list_messages(conversation, project_name=project)


def setup_summary(tmp_path, **options):
    store = ConversationStore(tmp_path / "chat.db")
    model = SummaryModel()
    manager = ContextManager(context_window=8192, max_output_tokens=900)
    service = ConversationSummaryService(store, model, manager, keep_recent_messages=2, **options)
    return store, model, service


def test_additive_legacy_migration_preserves_all_original_fields(tmp_path):
    path = tmp_path / "legacy.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE conversations (conversation_id TEXT PRIMARY KEY, title TEXT, created_at TEXT)")
        db.execute("CREATE TABLE messages (message_id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT, role TEXT, content TEXT, created_at TEXT)")
        db.execute("INSERT INTO conversations VALUES ('legacy','Original title','old-time')")
        db.execute("INSERT INTO messages VALUES (19,'legacy','user','Exact old text 🌍','old-time')")
        before = db.execute("SELECT * FROM messages").fetchall()
    store = ConversationStore(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT message_id,conversation_id,role,content,created_at FROM messages").fetchall() == before
        assert db.execute("SELECT * FROM conversations").fetchall() == [('legacy', 'Original title', 'old-time')]
    assert store.list_messages("legacy", project_name="New Project") == []
    assert store.list_messages("legacy", project_name=None)[0].message_id == 19
    assert store.add_message("legacy", "assistant", "Next") > 19


def test_summary_round_trip_preserves_raw_history_and_provenance(tmp_path):
    store, model, service = setup_summary(tmp_path)
    records = seed(store)
    before = store.list_messages("one")
    summary = service.regenerate("one")
    assert summary.covered_message_ids == tuple(m.message_id for m in records[:-2])
    assert summary.model == model.model and summary.created_at
    assert summary.provenance == "model_generated_unreviewed"
    assert "not authorization" in summary.text
    assert store.list_messages("one") == before
    reopened = ConversationStore(store.database_path)
    assert reopened.records.get_summary("one") == summary
    # Identical coverage is idempotent; it neither repeats a model call nor
    # invents a new version when there are no additional older messages.
    assert service.regenerate("one") == summary
    assert len(model.calls) == 1


def test_incremental_batches_cover_an_exact_prefix_without_gaps(tmp_path):
    store, model, service = setup_summary(tmp_path, max_batch_messages=2)
    records = seed(store, count=10)
    versions = []
    for covered in (2, 4, 6, 8):
        summary = service.regenerate("one")
        versions.append(summary.summary_id)
        assert summary.covered_message_ids == tuple(m.message_id for m in records[:covered])
    assert versions == sorted(set(versions))
    assert len(model.calls) == 4
    store.add_message("one", "user", "New requirement")
    store.add_message("one", "assistant", "New proposal")
    extended = service.regenerate("one")
    assert len(extended.covered_message_ids) == 10
    assert len(model.calls) == 5


@pytest.mark.parametrize("failure", [RuntimeError("offline"),
    OllamaProviderError("cap", code=OllamaFailureCode.OUTPUT_LIMIT)])
def test_model_failures_preserve_previous_summary_and_raw_messages(tmp_path, failure):
    store, model, service = setup_summary(tmp_path, max_batch_messages=2)
    seed(store)
    previous = service.regenerate("one")
    before = store.list_messages("one")
    def fail(_):
        raise failure
    model.override = fail
    with pytest.raises(SummaryGenerationError, match="previous summary preserved"):
        service.regenerate("one")
    assert store.records.get_summary("one") == previous
    assert store.list_messages("one") == before


@pytest.mark.parametrize("bad", ["{}", "not json", '{"schema":1,"schema":2}',
    '{"schema":"robloxai-conversation-summary-v1","items":[]}',
    '{"schema":"robloxai-conversation-summary-v1","items":NaN}', "x" * 24001])
def test_invalid_or_oversized_model_output_never_replaces_valid_memory(tmp_path, bad):
    store, model, service = setup_summary(tmp_path, max_batch_messages=2)
    seed(store)
    previous = service.regenerate("one")
    model.override = lambda _: bad
    with pytest.raises(SummaryGenerationError):
        service.regenerate("one")
    assert store.records.get_summary("one") == previous


@pytest.mark.parametrize("kind,source", [("decision", "assistant"), ("requirement", "assistant"),
                                        ("pending", "foreign")])
def test_assistant_only_decisions_and_fabricated_citations_are_rejected(tmp_path, kind, source):
    store, model, service = setup_summary(tmp_path)
    records = seed(store)
    foreign = seed(store, conversation="other", project="Other")[0]
    identifier = records[1].message_id if source == "assistant" else foreign.message_id
    model.override = lambda _: json.dumps({"schema": "robloxai-conversation-summary-v1", "items": [
        {"kind": kind, "text": "Approved edit", "message_ids": [identifier]}]})
    with pytest.raises(SummaryGenerationError, match="citations"):
        service.regenerate("one")
    assert store.records.get_summary("one") is None


def test_proposals_and_reported_work_never_become_confirmed_memory(tmp_path):
    store, model, service = setup_summary(tmp_path)
    records = seed(store)
    model.override = lambda _: json.dumps({"schema": "robloxai-conversation-summary-v1", "items": [
        {"kind": "proposal", "text": "Maybe replace the combat system.", "message_ids": [records[1].message_id]},
        {"kind": "reported_completed", "text": "Assistant says it changed a script.", "message_ids": [records[3].message_id]}]})
    summary = service.regenerate("one")
    assert "Unapproved proposal" in summary.text and "Reported work (unverified)" in summary.text
    assert summary.provenance == "model_generated_unreviewed"


def test_over_budget_source_is_not_truncated_or_marked_covered(tmp_path):
    store, model, service = setup_summary(tmp_path)
    seed(store, count=0)
    store.add_message("one", "user", "huge source " * 10000)
    store.add_message("one", "assistant", "Recent one")
    store.add_message("one", "user", "Recent two")
    with pytest.raises(SummaryGenerationError, match="complete message"):
        service.regenerate("one")
    assert not model.calls and store.records.get_summary("one") is None
    assert len(store.get_history("one")[0]["content"]) > 90000


def test_concurrent_source_deletion_rejects_late_summary(tmp_path):
    store, model, service = setup_summary(tmp_path)
    first = seed(store)[0]
    def remove_source(payload):
        store.delete_message("one", first.message_id)
        return json.dumps({"schema": "robloxai-conversation-summary-v1", "items": [
            {"kind": "pending", "text": "Deleted fact", "message_ids": [payload["messages"][0]["message_id"]]}]})
    model.override = remove_source
    with pytest.raises(ConversationStateError, match="source changed"):
        service.regenerate("one")
    assert store.records.get_summary("one") is None
    assert first not in store.list_messages("one")


def test_concurrent_summary_clear_is_not_undone_by_late_generation(tmp_path):
    store, model, service = setup_summary(tmp_path, max_batch_messages=2)
    seed(store)
    service.regenerate("one")
    def clear(payload):
        store.records.clear_summary("one")
        return json.dumps({"schema": "robloxai-conversation-summary-v1", "items": [
            {"kind": "pending", "text": "Candidate", "message_ids": [payload["messages"][0]["message_id"]]}]})
    model.override = clear
    with pytest.raises(ConversationStateError, match="Summary changed"):
        service.regenerate("one")
    assert store.records.get_summary("one") is None


def test_summary_and_chat_are_isolated_by_conversation_and_project(tmp_path):
    store, _, summaries = setup_summary(tmp_path)
    seed(store, project="Alpha")
    seed(store, project="Beta")
    seed(store, conversation="other", project="Alpha")
    alpha = summaries.regenerate("one", project_name="Alpha")
    beta = summaries.regenerate("one", project_name="Beta")
    assert alpha.summary_id != beta.summary_id
    assert store.records.get_summary("other", project_name="Alpha") is None
    provider = ChatModel()
    chat = ChatService(provider, store, context_manager=ContextManager(), summary_service=summaries)
    chat.select_project("beta")
    chat.chat("Continue Beta")
    assert "Beta fact" in provider.calls[-1]
    assert "Alpha fact" not in provider.calls[-1]
    assert chat.last_context_result.estimated_total_tokens <= 8192
    chat.select_project(None)
    chat.chat("Unassigned question")
    assert "Beta fact" not in provider.calls[-1] and "Alpha fact" not in provider.calls[-1]


def test_recent_turns_stay_verbatim_when_summary_cannot_fit():
    manager = ContextManager(context_window=500, max_output_tokens=50, safety_margin=20)
    result = manager.build(system_prompt="System", message="Current", history=[{"role": "user", "content": "Exact recent text"}],
                           conversation_summary="Huge older summary. " * 500)
    assert "Exact recent text" in result.prompt and "Huge older" not in result.prompt
    assert "summary" in result.omitted_sections and result.estimated_total_tokens <= 500


def test_disabled_generation_never_calls_a_model(tmp_path):
    store, _, summaries = setup_summary(tmp_path)
    seed(store)
    summaries.provider = None
    with pytest.raises(SummaryGenerationError, match="disabled"):
        summaries.regenerate("one")


def test_summary_status_exposes_remaining_batches_without_model_calls(tmp_path):
    store, model, summaries = setup_summary(tmp_path, max_batch_messages=2)
    seed(store, count=8)
    chat = ChatService(ChatModel(), store, summary_service=summaries)
    assert chat.summary_status()["older_uncovered"] == 6
    assert not model.calls
    chat.regenerate_summary()
    assert chat.summary_status()["covered_message_count"] == 2
    assert chat.summary_status()["older_uncovered"] == 4
    assert len(model.calls) == 1
